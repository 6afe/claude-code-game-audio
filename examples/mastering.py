#!/usr/bin/env python3
"""Mixing/mastering chain from scratch (numpy only) — game-audio v1.9.0.

The chain every rendered mix in this plugin goes through, in order:

  DC block -> high-pass (rumble eats headroom) -> EQ carves
  (mud 300 Hz cut, presence 3.5 kHz dip so SFX cut through,
  gentle air shelf) -> bus compressor (2:1, transients through)
  -> loudness gain to an RMS target -> lookahead limiter
  (ceiling -1 dBFS) -> peak/RMS/LUFS-approx report.

Why this order: EQ before compression so the compressor does not
react to rumble you were going to cut anyway; loudness gain before
the limiter so the limiter is the last safety, not the loudness
strategy; limiter last so nothing downstream can clip.

True peak (v1.9.0): sample peak lies. A waveform can peak BETWEEN
samples (inter-sample peak) and clip a DAC / lossy encoder while
every sample sits under the ceiling. `true_peak_db` oversamples 4x
(FFT zero-padding) and `master()` trims to the ceiling on TRUE peak,
not sample peak; the trim amount is reported, never silent.

Loudness here is an *approximation*: K-weighting-style shelf +
high-pass, then RMS with the -0.691 offset. It is close enough to
match a pack against itself; it is NOT a certified BS.1770 meter.
The ear at fixed monitor volume is still the final judge.

    python3 examples/mastering.py     # self-test on a synthetic mix

Importable:  from mastering import master, report
Accepts mono (n,) or stereo (n, 2) float arrays.
"""
import numpy as np

SR = 44100


# --------------------------------------------------------------------------
# Biquads (RBJ cookbook) via truncated impulse response + FFT convolution
# --------------------------------------------------------------------------

def _coeffs(kind, f, q=0.707, gain_db=0.0):
    w = 2 * np.pi * f / SR
    alpha = np.sin(w) / (2 * q)
    cw = np.cos(w)
    if kind == "lowpass":
        b = [(1 - cw) / 2, 1 - cw, (1 - cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "highpass":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "bandpass":  # constant 0 dB peak gain
        b = [alpha, 0, -alpha]
        a = [1 + alpha, -2 * cw, 1 - alpha]
    elif kind == "peaking":
        big_a = 10 ** (gain_db / 40)
        b = [1 + alpha * big_a, -2 * cw, 1 - alpha * big_a]
        a = [1 + alpha / big_a, -2 * cw, 1 - alpha / big_a]
    elif kind == "highshelf":
        big_a = 10 ** (gain_db / 40)
        sq = 2 * np.sqrt(big_a) * alpha
        b = [big_a * ((big_a + 1) + (big_a - 1) * cw + sq),
             -2 * big_a * ((big_a - 1) + (big_a + 1) * cw),
             big_a * ((big_a + 1) + (big_a - 1) * cw - sq)]
        a = [(big_a + 1) - (big_a - 1) * cw + sq,
             2 * ((big_a - 1) - (big_a + 1) * cw),
             (big_a + 1) - (big_a - 1) * cw - sq]
    else:
        raise ValueError(kind)
    return [x / a[0] for x in b], [x / a[0] for x in a]


def _biquad_1ch(x, kind, f, q=0.707, gain_db=0.0, circular=False):
    (b0, b1, b2), (_, a1, a2) = _coeffs(kind, f, q, gain_db)
    ir_len = int(np.clip(SR * max(q, 1.0) / max(f, 40.0) * 6, 1024, 32768))
    ir = np.zeros(ir_len)
    x1 = x2 = y1 = y2 = 0.0
    for i in range(ir_len):
        xi = 1.0 if i == 0 else 0.0
        yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        ir[i] = yi
        x2, x1 = x1, xi
        y2, y1 = y1, yi
    if circular:
        # Wrap the filter tail into the head: loop seam stays seamless.
        n = len(x)
        return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(ir, n), n)
    n = len(x) + ir_len - 1
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(ir, n), n)[:len(x)]


def biquad(x, kind, f, q=0.707, gain_db=0.0, circular=False):
    x = np.asarray(x, float)
    if x.ndim == 1:
        return _biquad_1ch(x, kind, f, q, gain_db, circular)
    return np.column_stack([
        _biquad_1ch(x[:, c], kind, f, q, gain_db, circular)
        for c in range(x.shape[1])])


# --------------------------------------------------------------------------
# Dynamics — block-based, stereo-linked (one gain for both channels,
# so the stereo image never wobbles)
# --------------------------------------------------------------------------

def _block_envelope(x, block=256):
    """Per-block peak of the loudest channel."""
    mono_peak = np.max(np.abs(x), axis=1) if x.ndim == 2 else np.abs(x)
    n_blocks = int(np.ceil(len(mono_peak) / block))
    padded = np.pad(mono_peak, (0, n_blocks * block - len(mono_peak)))
    return padded.reshape(n_blocks, block).max(axis=1), block


def _smooth_gain(gain_blocks, attack_blocks, release_blocks):
    """One-pole smoothing: fast down (attack), slow up (release)."""
    out = np.empty_like(gain_blocks)
    g = 1.0
    a_att = np.exp(-1.0 / max(attack_blocks, 0.1))
    a_rel = np.exp(-1.0 / max(release_blocks, 0.1))
    for i, target in enumerate(gain_blocks):
        coef = a_att if target < g else a_rel
        g = coef * g + (1 - coef) * target
        out[i] = g
    return out


def _apply_block_gain(x, gain_blocks, block):
    gain = np.repeat(gain_blocks, block)[:len(x)]
    # de-zipper: short moving average so block steps are inaudible
    kernel = np.ones(128) / 128
    gain = np.convolve(np.pad(gain, 64, mode="edge"), kernel,
                       mode="valid")[:len(x)]
    return x * gain[:, None] if x.ndim == 2 else x * gain


def compressor(x, threshold_db=-14.0, ratio=2.0, attack_ms=18,
               release_ms=180, makeup_db=0.0):
    """Feedforward bus compressor. Returns (y, max_gain_reduction_db)."""
    env, block = _block_envelope(x)
    env_db = 20 * np.log10(env + 1e-12)
    over = np.maximum(env_db - threshold_db, 0.0)
    gr_db = -over * (1.0 - 1.0 / ratio)
    gain = 10 ** (gr_db / 20)
    blocks_per_ms = SR / 1000 / block
    gain = _smooth_gain(gain, attack_ms * blocks_per_ms,
                        release_ms * blocks_per_ms)
    y = _apply_block_gain(x, gain, block)
    if makeup_db:
        y = y * 10 ** (makeup_db / 20)
    return y, float(-np.min(gr_db)) if len(gr_db) else 0.0


def limiter(x, ceiling=0.89, lookahead_ms=4, release_ms=90):
    """Lookahead peak limiter: gain drops BEFORE the peak arrives."""
    env, block = _block_envelope(x)
    look = max(1, int(lookahead_ms * SR / 1000 / block))
    # gain needed per block, then pulled earlier by the lookahead
    need = np.minimum(1.0, ceiling / np.maximum(env, 1e-12))
    shifted = np.ones_like(need)
    for i in range(len(need)):
        shifted[i] = np.min(need[i:i + look + 1])
    blocks_per_ms = SR / 1000 / block
    gain = _smooth_gain(shifted, 0.5, release_ms * blocks_per_ms)
    y = _apply_block_gain(x, gain, block)
    # safety: smoothing can let a hair through; hard ceiling last
    return np.clip(y, -ceiling, ceiling)


# --------------------------------------------------------------------------
# Measurement
# --------------------------------------------------------------------------

def rms_db(x):
    return float(20 * np.log10(np.sqrt(np.mean(np.asarray(x) ** 2))
                               + 1e-12))


def peak_db(x):
    return float(20 * np.log10(np.max(np.abs(x)) + 1e-12))


def true_peak(x, oversample=4):
    """Inter-sample peak via FFT oversampling (zero-pad the spectrum).

    A sine at SR/4 sampled 45 degrees off phase reads 0.707 sample
    peak while its true peak is 1.0 (+3 dB) — exactly the overshoot
    that clips converters and OGG/MP3 encodes downstream."""
    x = np.asarray(x, float)
    cols = [x] if x.ndim == 1 else [x[:, c] for c in range(x.shape[1])]
    worst = 0.0
    for col in cols:
        n = len(col)
        spec = np.fft.rfft(col)
        padded = np.zeros(n * oversample // 2 + 1, complex)
        padded[:len(spec)] = spec
        up = np.fft.irfft(padded, n * oversample) * oversample
        worst = max(worst, float(np.max(np.abs(up))))
    return worst


def true_peak_db(x):
    return float(20 * np.log10(true_peak(x) + 1e-12))


def loudness_range_db(x, block_s=0.4):
    """Short-term loudness spread (10th..95th pct of block RMS, dB).

    A master can hit its RMS target while pumping or sitting flat;
    LRA says whether dynamics survived the chain."""
    x = np.asarray(x, float)
    mono = np.mean(x, axis=1) if x.ndim == 2 else x
    block = max(1, int(block_s * SR))
    n_blocks = len(mono) // block
    if n_blocks < 4:
        return 0.0
    blocks = mono[:n_blocks * block].reshape(n_blocks, block)
    rms = np.sqrt(np.mean(blocks ** 2, axis=1)) + 1e-12
    db = 20 * np.log10(rms)
    return float(np.percentile(db, 95) - np.percentile(db, 10))


def lufs_approx(x):
    """K-weighting-flavoured loudness estimate (not BS.1770 certified)."""
    y = biquad(x, "highshelf", 1680, 0.707, 4.0)
    y = biquad(y, "highpass", 60)
    return rms_db(y) - 0.691


def report(x):
    return {"peak_db": round(peak_db(x), 2),
            "true_peak_db": round(true_peak_db(x), 2),
            "rms_db": round(rms_db(x), 2),
            "lufs_approx": round(lufs_approx(x), 2),
            "lra_db": round(loudness_range_db(x), 2),
            "crest_db": round(peak_db(x) - rms_db(x), 2)}


# --------------------------------------------------------------------------
# The chain
# --------------------------------------------------------------------------

def master(x, target_rms_db=-14.0, ceiling=0.89, hp_hz=32,
           mud_db=-1.5, presence_db=-2.0, air_db=1.0,
           threshold_db=-14.0, ratio=2.0, circular=False):
    """Full chain. circular=True keeps loop seams seamless (tails wrap).

    Returns (y, info) where info carries before/after measurements and
    the compressor's max gain reduction — mastering you can audit.
    """
    x = np.asarray(x, float)
    before = report(x)
    y = x - np.mean(x, axis=0)                       # DC block
    y = biquad(y, "highpass", hp_hz, circular=circular)
    if mud_db:
        y = biquad(y, "peaking", 300, 0.9, mud_db, circular=circular)
    if presence_db:
        y = biquad(y, "peaking", 3500, 0.8, presence_db,
                   circular=circular)
    if air_db:
        y = biquad(y, "highshelf", 9000, 0.707, air_db,
                   circular=circular)
    y, gr = compressor(y, threshold_db, ratio)
    # loudness gain, then limiter; iterate once because the limiter
    # shaves a little RMS back off
    for _ in range(2):
        gain_db = target_rms_db - rms_db(y)
        y = limiter(y * 10 ** (gain_db / 20), ceiling)
    # true-peak guard: inter-sample overshoot survives a sample-peak
    # limiter; trim (and report) rather than ship a DAC-clipping file
    tp = true_peak(y)
    trim_db = 0.0
    if tp > ceiling:
        trim_db = float(20 * np.log10(tp / ceiling))
        y = y * (ceiling / tp)
    info = {"before": before, "after": report(y),
            "comp_gr_db": round(gr, 2), "ceiling": ceiling,
            "true_peak_trim_db": round(trim_db, 2)}
    return y, info


if __name__ == "__main__":
    rng = np.random.default_rng(7)
    t = np.arange(SR * 2) / SR
    # synthetic "mix": sub + chord + noise hats, deliberately hot
    mix = (0.7 * np.sin(2 * np.pi * 55 * t)
           + 0.4 * np.sin(2 * np.pi * 220 * t)
           + 0.3 * np.sin(2 * np.pi * 331 * t)
           + 0.25 * rng.standard_normal(len(t))
           * (np.sin(2 * np.pi * 4 * t) > 0.8))
    stereo = np.column_stack([mix, mix * 0.92]) * 0.42  # peaks ~0 dBFS
    y, info = master(stereo, target_rms_db=-13.0)
    print("before", info["before"])
    print("after ", info["after"], "comp GR dB", info["comp_gr_db"])
    assert np.max(np.abs(y)) <= 0.8901, "ceiling breached"
    assert abs(rms_db(y) - (-13.0)) < 1.0, "loudness target missed"
    assert info["after"]["crest_db"] < info["before"]["crest_db"], \
        "compressor/limiter must reduce crest factor"
    # true-peak proof: SR/4 sine 45deg off phase hides +3 dB between
    # samples; sample-peak metering alone would ship it clipping
    sneaky = 0.95 * np.sin(2 * np.pi * (SR / 4) * t + np.pi / 4)
    assert true_peak_db(sneaky) > peak_db(sneaky) + 2.0, \
        "true peak must expose inter-sample overshoot"
    y2, info2 = master(np.column_stack([sneaky, sneaky]),
                       target_rms_db=-2.0)  # hot: forces limiter + true-peak trim
    assert true_peak(y2) <= 0.8901, \
        f"mastered true peak {true_peak(y2):.3f} breaches ceiling"
    assert info["after"]["true_peak_db"] <= -0.9, info["after"]
    print(f"true-peak: sneaky sample {peak_db(sneaky):.1f} dB vs true "
          f"{true_peak_db(sneaky):.1f} dB; mastered trim "
          f"{info2['true_peak_trim_db']} dB, LRA {info['after']['lra_db']} dB")
    print("mastering self-test PASS "
          "(ceiling held on true peak, loudness on target, "
          "crest reduced)")
