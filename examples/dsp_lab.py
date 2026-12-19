#!/usr/bin/env python3
"""DSP from scratch — Python standard library only.

Four first-principles demonstrations, no sample packs, no numpy/scipy:

    fm_bell.wav              FM synthesis: carrier/modulator, index envelope
    karplus_pluck.wav        Karplus-Strong plucked-string physical model
    filtered_noise_sweep.wav RBJ biquad resonant lowpass sweeping over noise
    reverb_tail.wav          Schroeder reverb: feedback combs + allpasses

    python3 examples/dsp_lab.py [output_dir]

Every sound is generated from parameters (frequencies, ratios, filter
cutoffs, delay lengths) so you can change one number and hear what it does.
Sample rate 22050 Hz, 16-bit mono — small files, plenty for learning the
algorithms. Bump SAMPLE_RATE to 44100 and the delay lengths scale with it.
"""
import math
import os
import random
import struct
import sys
import wave

SAMPLE_RATE = 22050
random.seed(7)  # deterministic output; change the seed for new noise bursts


# --------------------------------------------------------------------------
# Output helpers
# --------------------------------------------------------------------------

def write_wav(path, samples, peak_target=0.89):
    """Peak-normalize to peak_target (-1 dBFS) and write 16-bit mono WAV."""
    peak = max((abs(v) for v in samples), default=0.0) or 1.0
    gain = peak_target / peak
    frames = b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, v * gain)) * 32767))
        for v in samples
    )
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(frames)
    return os.path.getsize(path), peak


def verify_wav(path):
    """Re-open a WAV and report (seconds, peak, rms) from the actual file."""
    with wave.open(path, "rb") as wav:
        n = wav.getnframes()
        raw = wav.readframes(n)
        rate = wav.getframerate()
    ints = struct.unpack("<%dh" % n, raw)
    peak = max((abs(v) for v in ints), default=0) / 32767.0
    rms = math.sqrt(sum(v * v for v in ints) / max(1, n)) / 32767.0
    return n / rate, peak, rms


def dc_block(samples, coeff=0.995):
    """One-pole DC blocker: y[i] = x[i] - x[i-1] + coeff*y[i-1].

    Feedback structures (KS loops, combs) accumulate DC offset, which
    wastes headroom and thumps on playback. Always block DC after them.
    """
    out, x1, y1 = [], 0.0, 0.0
    for x in samples:
        y = x - x1 + coeff * y1
        out.append(y)
        x1, y1 = x, y
    return out


def exp_decay(n, tau_seconds):
    """Exponential decay envelope: exp(-t/tau). tau = time to fall to 37%."""
    return [math.exp(-i / (tau_seconds * SAMPLE_RATE)) for i in range(n)]


# --------------------------------------------------------------------------
# 1. FM bell — frequency modulation with a decaying modulation index
# --------------------------------------------------------------------------

def fm_bell(duration=1.6, carrier_hz=523.25, ratio=1.41, index0=9.0):
    """y = sin(2*pi*fc*t + I(t)*sin(2*pi*fm*t)), fm = ratio * fc.

    An integer ratio gives harmonic (brass/organ-like) spectra; the
    inharmonic ratio 1.41 scatters sidebands like a real bell. The index
    I(t) starts high (bright metallic strike) and decays faster than the
    amplitude, so the tone mellows as it rings — the bell signature.
    """
    n = int(duration * SAMPLE_RATE)
    mod_hz = carrier_hz * ratio
    amp = exp_decay(n, tau_seconds=0.45)
    index_env = exp_decay(n, tau_seconds=0.18)
    out = []
    for i in range(n):
        t = i / SAMPLE_RATE
        index = 0.4 + index0 * index_env[i]
        phase = 2 * math.pi * carrier_hz * t \
            + index * math.sin(2 * math.pi * mod_hz * t)
        # A quiet octave-up partial adds strike definition.
        out.append((math.sin(phase)
                    + 0.25 * math.sin(2 * phase) * index_env[i]) * amp[i])
    return out


# --------------------------------------------------------------------------
# 2. Karplus-Strong plucked string — physical modeling with a delay line
# --------------------------------------------------------------------------

def karplus_strong(freq_hz, duration, damping=0.996, brightness=0.5):
    """A noise burst circulating in a delay line of length SR/freq.

    Each trip around the loop the signal is averaged with its neighbour
    (a one-pole lowpass), so high harmonics die first — exactly how a real
    string loses brightness. `damping` < 1 sets the overall ring time;
    `brightness` in [0,1] blends the averaging (1 = no averaging, harsh;
    0.5 = classic KS). Pitch is set purely by the delay length.
    """
    n = int(duration * SAMPLE_RATE)
    period = max(2, round(SAMPLE_RATE / freq_hz))
    buf = [random.uniform(-1.0, 1.0) for _ in range(period)]
    mean = sum(buf) / period  # zero-mean burst: DC would ring in the loop
    buf = [v - mean for v in buf]
    out = []
    idx = 0
    for _ in range(n):
        cur = buf[idx]
        nxt = buf[(idx + 1) % period]
        averaged = (1.0 - brightness) * 0.5 * (cur + nxt) + brightness * cur
        buf[idx] = damping * averaged
        out.append(cur)
        idx = (idx + 1) % period
    out = dc_block(out)
    # Short fade-out so the tail never clicks if damping left it audible.
    fade = min(n, int(0.02 * SAMPLE_RATE))
    for i in range(fade):
        out[n - fade + i] *= 1.0 - i / fade
    return out


def karplus_pluck():
    """Three plucks (E4, A4, B4) overlapping into one buffer."""
    notes = [(329.63, 0.0), (440.0, 0.45), (493.88, 0.9)]
    total = int(1.9 * SAMPLE_RATE)
    out = [0.0] * total
    for freq, start in notes:
        tone = karplus_strong(freq, duration=1.0)
        offset = int(start * SAMPLE_RATE)
        for i, v in enumerate(tone):
            if offset + i < total:
                out[offset + i] += 0.8 * v
    return out


# --------------------------------------------------------------------------
# 3. RBJ biquad — resonant lowpass sweeping over white noise
# --------------------------------------------------------------------------

class Biquad:
    """Direct-form-I biquad with RBJ Audio EQ Cookbook coefficients.

    Recompute coefficients with set_lowpass()/set_highpass() whenever the
    cutoff moves; the x/y history is kept, so sweeps don't click.
    """

    def __init__(self):
        self.b0, self.b1, self.b2 = 1.0, 0.0, 0.0
        self.a1, self.a2 = 0.0, 0.0
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0

    def _set(self, b0, b1, b2, a0, a1, a2):
        self.b0, self.b1, self.b2 = b0 / a0, b1 / a0, b2 / a0
        self.a1, self.a2 = a1 / a0, a2 / a0

    def set_lowpass(self, cutoff_hz, q=0.707):
        w = 2 * math.pi * min(cutoff_hz, SAMPLE_RATE * 0.49) / SAMPLE_RATE
        alpha = math.sin(w) / (2 * q)
        cos_w = math.cos(w)
        self._set((1 - cos_w) / 2, 1 - cos_w, (1 - cos_w) / 2,
                  1 + alpha, -2 * cos_w, 1 - alpha)

    def set_highpass(self, cutoff_hz, q=0.707):
        w = 2 * math.pi * min(cutoff_hz, SAMPLE_RATE * 0.49) / SAMPLE_RATE
        alpha = math.sin(w) / (2 * q)
        cos_w = math.cos(w)
        self._set((1 + cos_w) / 2, -(1 + cos_w), (1 + cos_w) / 2,
                  1 + alpha, -2 * cos_w, 1 - alpha)

    def process(self, x):
        y = (self.b0 * x + self.b1 * self.x1 + self.b2 * self.x2
             - self.a1 * self.y1 - self.a2 * self.y2)
        self.x2, self.x1 = self.x1, x
        self.y2, self.y1 = self.y1, y
        return y


def filtered_noise_sweep(duration=1.2):
    """White noise through a resonant (Q=9) lowpass sweeping 150 -> 7000 Hz.

    The exponential sweep spends equal time per octave, matching pitch
    perception. High Q makes the cutoff frequency ring as a whistling
    peak riding on the noise — the classic synth 'whoosh'.
    """
    n = int(duration * SAMPLE_RATE)
    filt = Biquad()
    out = []
    for i in range(n):
        if i % 32 == 0:  # update coefficients in blocks; state is preserved
            t = i / n
            cutoff = 150.0 * (7000.0 / 150.0) ** t
            filt.set_lowpass(cutoff, q=9.0)
        env = math.sin(math.pi * i / n) ** 1.5  # smooth in/out, no clicks
        out.append(filt.process(random.uniform(-1.0, 1.0)) * env)
    return out


# --------------------------------------------------------------------------
# 4. Schroeder reverb — parallel feedback combs into series allpasses
# --------------------------------------------------------------------------

class FeedbackComb:
    """Delay line with feedback and a one-pole lowpass in the loop.

    The lowpass (damp) makes each repeat darker, like air/wall absorption.
    Delay lengths are mutually prime-ish so echoes don't pile up into a
    metallic buzz at one frequency.
    """

    def __init__(self, delay_samples, feedback=0.78, damp=0.35):
        self.buf = [0.0] * max(1, delay_samples)
        self.idx = 0
        self.feedback = feedback
        self.damp = damp
        self.lowpass_state = 0.0

    def process(self, x):
        delayed = self.buf[self.idx]
        self.lowpass_state = (delayed * (1.0 - self.damp)
                              + self.lowpass_state * self.damp)
        self.buf[self.idx] = x + self.lowpass_state * self.feedback
        self.idx = (self.idx + 1) % len(self.buf)
        return delayed


class Allpass:
    """Schroeder allpass: smears transients without changing magnitude."""

    def __init__(self, delay_samples, gain=0.5):
        self.buf = [0.0] * max(1, delay_samples)
        self.idx = 0
        self.gain = gain

    def process(self, x):
        delayed = self.buf[self.idx]
        y = -self.gain * x + delayed
        self.buf[self.idx] = x + delayed * self.gain
        self.idx = (self.idx + 1) % len(self.buf)
        return y


def schroeder_reverb(samples, wet=0.45, feedback=0.78):
    """Classic Schroeder topology: 4 parallel combs -> 2 series allpasses.

    Delay lengths are the well-known 44.1 kHz values scaled to SAMPLE_RATE.
    Note the coupling: halving the sample rate halves the delays, so the
    signal loops twice as often per second and decays twice as fast —
    compensate by raising `feedback` (0.84 at 44.1 kHz ~ 0.90 at 22.05 kHz).
    Past ~0.95 the tail stops decaying and howls.
    """
    scale = SAMPLE_RATE / 44100.0
    combs = [FeedbackComb(int(d * scale), feedback=feedback)
             for d in (1116, 1188, 1277, 1356)]
    allpasses = [Allpass(int(d * scale)) for d in (556, 441)]
    out = []
    for x in samples:
        y = sum(c.process(x) for c in combs) / len(combs)
        for ap in allpasses:
            y = ap.process(y)
        out.append((1.0 - wet) * x + wet * y)
    return out


def reverb_tail(duration=2.0):
    """One dry pluck at t=0, then silence — everything after is the room."""
    n = int(duration * SAMPLE_RATE)
    dry = [0.0] * n
    pluck = karplus_strong(261.63, duration=0.7, damping=0.994)
    for i, v in enumerate(pluck):
        dry[i] += 0.9 * v
    return dc_block(schroeder_reverb(dry, wet=0.5, feedback=0.90))


# --------------------------------------------------------------------------

DEMOS = {
    "fm_bell": fm_bell,
    "karplus_pluck": karplus_pluck,
    "filtered_noise_sweep": filtered_noise_sweep,
    "reverb_tail": reverb_tail,
}


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)
    total = 0
    for name, demo in DEMOS.items():
        path = os.path.join(out_dir, name + ".wav")
        size, raw_peak = write_wav(path, demo())
        seconds, peak, rms = verify_wav(path)
        assert peak <= 0.90, f"{name} clips: peak {peak:.3f}"
        assert rms > 0.01, f"{name} is near-silent: rms {rms:.4f}"
        total += size
        print(f"{name:22s} {seconds:4.2f}s  {size:7d} bytes  "
              f"peak {peak:.3f}  rms {rms:.3f}  (pre-normalize peak {raw_peak:.2f})")
    print(f"total {total} bytes across {len(DEMOS)} files; "
          f"all peaks <= 0.90, none near-silent")


if __name__ == "__main__":
    main()
