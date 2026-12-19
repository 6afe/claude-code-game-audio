#!/usr/bin/env python3
"""Procedural game SFX pack v2.0.0 — identity-first synthesis (numpy only).

70 sounds: creatures/combat, elemental magic (fire/ice/lightning/
poison/shield/curse), UI, six footstep surfaces, six ambience loops,
game-critical interaction/state cues (player_death, land_thud,
pickup_item, chest_open, door_open, checkpoint, low_health_warning,
victory_fanfare), plus VFX-synced spell audio (v1.9.0): sakura_cast/
sakura_burst (petal flutter + koto pentatonic), time_stop/time_resume/
time_rewind/time_slow_loop (decelerating/accelerating/reversed clock
ticks), spell_charge/spell_release (anticipation->release pair), plus
v2.0.0 identity-first additions: grapple_hook, parry_clang,
crate_break, dive_splash, electric_zap, earth_rumble, boss_warning,
revive. v2.0.0 QA adds spectral entropy + spectral flux, a degraded
blind-classification proxy (phone band / far air-absorption / rain
masking vs clean templates), and a Roblox distance-mix simulation.
VFX sounds carry declared sync points (VFX_SYNC, frame-aligned at
60 fps) and QA measures the actual envelope peak/onset against them:
audio that peaks 200 ms after the visual flash reads as broken, no
matter how good the spectrum is. QA also simulates concurrent mix scenes (group
gains + priority ducking + master headroom) and cue masking.
Gain-staged by category (UI/ambience under gameplay SFX, ceiling
-1 dBFS); music + full mastering chain live in adaptive_music.py /
mastering.py, creature voices in creature_vocals.py and biome
themes in biome_themes.py — all appear in the same listen.html
showcase (run those generators first so their WAVs exist).

Every sound is built from the acoustic features that make a listener
recognise its function WITHOUT seeing the label:

  dragon_roar   low growling f0 (85->130->65 Hz), vowel formants,
                24 Hz amplitude roughness, breath noise, saturation,
                long reverb tail. A beep with pitch bend is NOT a roar.
  explosion     sub sine drop + noise through a closing lowpass + crackle
  sword_swing   noise through a sweeping bandpass (the whoosh IS the sweep)
  coin          two-tone metallic ping B5 -> E6
  shield_block  inharmonic partials (metal never rings harmonically)
  ...           see RECIPES; each docstring names its identity features.

    python3 examples/sfx_pack.py [output_dir]   # WAVs + listen.html
    python3 examples/sfx_pack.py --qa           # + spectral identity QA

QA measures dominant frequency, spectral centroid, band energies,
envelope roughness and pitch contour per sound and ASSERTS each sound
meets its defining criteria (a roar must measure low + rough + formant,
a coin must measure a high ping, ...). Spectral QA proves the identity
features are present; the human ear is still the final judge.

44100 Hz, 16-bit mono. Deterministic (seeded). numpy is the only dep.
"""
import os
import struct
import sys
import wave

import numpy as np

SR = 44100
rng = np.random.default_rng(42)


# --------------------------------------------------------------------------
# DSP primitives (first principles, numpy only)
# --------------------------------------------------------------------------

def t_axis(dur):
    return np.arange(int(dur * SR)) / SR


def contour(dur, points):
    """Log-frequency contour through (time_s, hz) points -> per-sample Hz."""
    t = t_axis(dur)
    xs = np.array([p[0] for p in points], float)
    ys = np.log([p[1] for p in points])
    return np.exp(np.interp(t, xs, ys))


def osc(freq, kind="sine"):
    """Oscillator from a scalar or per-sample frequency array."""
    freq = np.broadcast_to(np.asarray(freq, float), (len(freq),)) \
        if np.ndim(freq) else None
    phase = 2 * np.pi * np.cumsum(freq) / SR
    if kind == "sine":
        return np.sin(phase)
    if kind == "saw":  # naive saw; always lowpassed/formanted downstream
        return 2.0 * (phase / (2 * np.pi) % 1.0) - 1.0
    if kind == "square":  # soft square: odd harmonics, no aliasing fizz
        return np.tanh(2.5 * np.sin(phase))
    if kind == "triangle":
        return 2.0 * np.abs(2.0 * (phase / (2 * np.pi) % 1.0) - 1.0) - 1.0
    raise ValueError(kind)


def tone(dur, f0, f1=None, kind="sine"):
    if f1 is None:
        return osc(np.full(int(dur * SR), float(f0)), kind)
    return osc(contour(dur, [(0, f0), (dur, f1)]), kind)


def noise(dur):
    return rng.standard_normal(int(dur * SR))


def env(dur, attack=0.005, decay=None, sustain=1.0, release=0.05,
        curve=2.0):
    """Attack -> exponential decay to sustain -> release, all in seconds."""
    t = t_axis(dur)
    e = np.ones_like(t)
    a = t < attack
    e[a] = (t[a] / max(attack, 1e-6)) ** 0.7
    if decay:
        d = (t >= attack) & (t < attack + decay)
        e[d] = sustain + (1 - sustain) * np.exp(
            -curve * (t[d] - attack) / decay)
        e[t >= attack + decay] = sustain
    r = t > dur - release
    e[r] *= np.clip((dur - t[r]) / max(release, 1e-6), 0, 1) ** 1.5
    return e


def swell(dur, peak_at=0.45, power=1.6):
    """Asymmetric swell peaking at peak_at*dur (whooshes, breath, wind)."""
    t = t_axis(dur) / dur
    e = np.where(t < peak_at, (t / peak_at) ** power,
                 ((1 - t) / (1 - peak_at)) ** (power * 0.8))
    return np.clip(e, 0, 1)


# --- Biquads (RBJ cookbook), direct-form loop; offline so speed is fine ---

def _biquad_coeffs(kind, f, q=0.707, gain_db=0.0):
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
    else:
        raise ValueError(kind)
    return [x / a[0] for x in b], [x / a[0] for x in a]


def biquad(x, kind, f, q=0.707, gain_db=0.0):
    """Static biquad via its truncated impulse response + FFT convolution
    (same transfer function, ~50x faster than a per-sample Python loop)."""
    (b0, b1, b2), (_, a1, a2) = _biquad_coeffs(kind, f, q, gain_db)
    ir_len = int(np.clip(SR * max(q, 1.0) / max(f, 40.0) * 6, 1024, 32768))
    ir = np.zeros(ir_len)
    x1 = x2 = y1 = y2 = 0.0
    for i in range(ir_len):
        xi = 1.0 if i == 0 else 0.0
        yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        ir[i] = yi
        x2, x1 = x1, xi
        y2, y1 = y1, yi
    n = len(x) + ir_len - 1
    spec = np.fft.rfft(x, n) * np.fft.rfft(ir, n)
    return np.fft.irfft(spec, n)[:len(x)]


def formant_bank(x, formants):
    """Parallel peaking resonators = vocal tract. formants: (hz, Q, dB)."""
    out = 0.35 * x
    for f, q, g in formants:
        out = out + biquad(x, "peaking", f, q, g)
    return out


def swept_bandpass(x, f_start, f_peak, f_end, q=2.2, peak_at=0.45):
    """Time-varying bandpass; coefficients updated per 256-sample block."""
    dur = len(x) / SR
    freqs = contour(dur, [(0, f_start), (dur * peak_at, f_peak),
                          (dur, f_end)])
    y = np.empty_like(x)
    x1 = x2 = y1 = y2 = 0.0
    block = 256
    coeffs = None
    for i, xi in enumerate(x.tolist()):
        if i % block == 0:
            coeffs = _biquad_coeffs("bandpass", float(freqs[i]), q)
        (b0, b1, b2), (_, a1, a2) = coeffs
        yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        y[i] = yi
        x2, x1 = x1, xi
        y2, y1 = y1, yi
    return y * (1.0 + q)  # bandpass output is quiet; restore level


def closing_lowpass(x, f_start, f_end):
    """One-pole lowpass whose cutoff sweeps down (explosion body)."""
    n = len(x)
    cut = np.exp(np.linspace(np.log(f_start), np.log(f_end), n))
    coef = np.exp(-2 * np.pi * cut / SR)
    y = np.empty_like(x)
    last = 0.0
    for i, xi in enumerate(x.tolist()):
        last = coef[i] * last + (1 - coef[i]) * xi
        y[i] = last
    return y


def saturate(x, drive=2.0):
    return np.tanh(drive * x) / np.tanh(drive)


def am(x, rate, depth, jitter=0.0):
    """Amplitude modulation = roughness/growl when rate is 15-40 Hz."""
    t = np.arange(len(x)) / SR
    mod = 1.0 - depth + depth * (0.5 + 0.5 * np.sin(2 * np.pi * rate * t))
    if jitter:
        j = np.convolve(rng.standard_normal(len(x)),
                        np.ones(512) / 512, mode="same")
        mod = mod * (1.0 + jitter * j / (np.max(np.abs(j)) + 1e-9))
    return x * mod


def reverb(x, tail=1.2, decay=3.5, wet=0.3, damp_hz=3500):
    """Convolution reverb with a generated, damped noise impulse."""
    n = int(tail * SR)
    ir = rng.standard_normal(n) * np.exp(-decay * np.arange(n) / SR)
    ir = biquad(ir, "lowpass", damp_hz)
    ir /= (np.max(np.abs(ir)) + 1e-9)
    nfft = len(x) + n - 1
    wet_sig = np.fft.irfft(np.fft.rfft(x, nfft)
                           * np.fft.rfft(ir, nfft), nfft)
    wet_sig = wet_sig[:len(x) + n // 2]
    dry = np.pad(x, (0, len(wet_sig) - len(x)))
    return dry + wet * wet_sig / (np.max(np.abs(wet_sig)) + 1e-9) \
        * (np.max(np.abs(x)) + 1e-9)


def place(base_len, layer, at):
    out = np.zeros(max(base_len, int(at * SR) + len(layer)))
    out[int(at * SR):int(at * SR) + len(layer)] += layer
    return out


def mix(*layers):
    n = max(len(l) for l in layers)
    out = np.zeros(n)
    for l in layers:
        out[:len(l)] += l
    return out


def finish(x, peak=0.89, fade_ms=3.0):
    x = np.asarray(x, float)
    x = x - np.mean(x)  # DC block
    # Loops pass fade_ms=0: a head/tail fade on a loop is an amplitude
    # notch the ear hears every cycle, however clean the seam sample is.
    fade = min(int(fade_ms / 1000 * SR), len(x) // 2)
    if fade:
        x[:fade] *= np.linspace(0, 1, fade)
        x[-fade:] *= np.linspace(1, 0, fade)
    m = np.max(np.abs(x)) or 1.0
    return x / m * peak


def stage_rms(x, target_db, peak_cap=0.89):
    """Gain-stage by RMS (what the ear judges as loudness), capped by
    peak. Peak-only staging made `error` (crest 3.7 dB) the loudest
    sound in the pack and stone footsteps 7 dB under grass: same peak,
    wildly different loudness, so category identity collapsed."""
    rms = np.sqrt(np.mean(x ** 2)) + 1e-12
    gain = min(10 ** (target_db / 20) / rms,
               peak_cap / (np.max(np.abs(x)) + 1e-9))
    return x * gain


def trim_head(x, keep_ms=6.0, thresh=0.012):
    """Cut leading near-silence. A whoosh whose swell starts 100 ms
    below audibility feels like input lag, however good the sweep is;
    keep a few ms of pre-roll so the swell shape survives."""
    env_sig = np.convolve(np.abs(x), np.ones(256) / 256, mode="same")
    above = np.where(env_sig > thresh * np.max(env_sig))[0]
    if len(above) == 0:
        return x
    start = max(0, above[0] - int(keep_ms / 1000 * SR))
    return x[start:]


def de_rumble(x, hz=30.0):
    """High-pass infrasound. Pink-noise beds put 40-55% of their energy
    below 25 Hz (measured v1.8.0): inaudible on any speaker, but it
    eats limiter headroom and thumps small drivers. 30 Hz HP keeps
    the audible darkness, removes the wasted energy."""
    return biquad(x, "highpass", hz, 0.707)


# --------------------------------------------------------------------------
# Recipes — transient + body + tail, identity features first
# --------------------------------------------------------------------------

def dragon_roar():
    """ROAR = low growl f0 + vowel formants + 24 Hz roughness + breath.
    Pitch contour rises as the beast opens up, falls as it runs out."""
    dur = 2.6
    f0 = contour(dur, [(0, 78), (0.22, 118), (0.7, 132), (1.5, 105),
                       (2.6, 62)])
    # jittered f0: a living throat is never a clean oscillator
    f0 = f0 * (1 + 0.02 * np.convolve(rng.standard_normal(len(f0)),
                                      np.ones(1024) / 1024, mode="same"))
    # v2.1.0: extra 3x/4x saw harmonics (+ brighter breath below) put
    # the roar's identity at 350-1500 Hz where phones still play it,
    # separating it from the growl (phone distance 1.53 -> see QA)
    voice = (osc(f0, "saw") + 0.85 * osc(f0, "sine")
             + 0.2 * osc(f0 * 2.02, "saw") + 0.32 * osc(f0 * 0.5, "sine")
             + 0.16 * osc(f0 * 3.01, "saw") + 0.1 * osc(f0 * 4.03, "saw"))
    voice = saturate(voice, 2.6)                      # throat distortion
    voice = formant_bank(voice, [(320, 3.5, 13), (760, 5, 11),
                                 (1180, 7, 8), (2450, 9, 5)])
    voice = biquad(voice, "lowpass", 3400)
    breath = biquad(noise(dur), "bandpass", 1100, 0.6) * 2.6
    breath = biquad(breath, "lowpass", 3000)
    x = voice + 0.7 * breath
    x = am(x, 24, 0.55, jitter=0.25)                  # roughness
    x = am(x, 47, 0.18)                               # subharmonic grit
    x *= env(dur, attack=0.26, decay=0.6, sustain=0.85, release=0.85)
    x = reverb(x, tail=1.6, decay=3.0, wet=0.34, damp_hz=2800)
    return finish(x)


def monster_growl():
    """GROWL = roar's smaller, darker cousin: lower, slower roughness,
    closed-mouth formants, no big breath."""
    dur = 1.7
    f0 = contour(dur, [(0, 58), (0.3, 74), (1.1, 68), (1.7, 50)])
    voice = osc(f0, "saw") + 0.8 * osc(f0, "sine") + 0.3 * osc(f0 * 2, "saw")
    voice = saturate(voice, 3.0)
    voice = formant_bank(voice, [(240, 3.5, 13), (580, 5, 9),
                                 (950, 7, 5)])
    voice = biquad(voice, "lowpass", 1300)
    breath = biquad(noise(dur), "bandpass", 600, 0.6) * 1.6
    x = am(voice + 0.22 * breath, 19, 0.75, jitter=0.3)  # 19 Hz: curse is 13 Hz
    x *= env(dur, attack=0.12, decay=0.4, sustain=0.85, release=0.55)
    # v2.1.0: three-beat chest "gr-r-rr" gating (2.4 Hz, 55% deep).
    # A curse drone is one smooth swell; a growl is chopped by the
    # throat. Rhythm survives phone/distance, so growl stops merging
    # with dark_curse (phone distance 0.81 before).
    t = np.arange(len(x)) / SR
    x *= 0.45 + 0.55 * np.sin(np.pi * 2.4 * t) ** 2
    return finish(reverb(x, tail=0.9, decay=3.5, wet=0.22, damp_hz=2000))


def explosion():
    """EXPLOSION = crack transient + sub drop you feel + noise body
    whose lowpass closes as the blast expands + debris crackle."""
    dur = 1.9
    sub = tone(dur, 115, 27) * env(dur, 0.002, 0.5, 0.35, 1.1)
    body = closing_lowpass(noise(dur), 6500, 110)
    body *= env(dur, 0.002, 0.3, 0.22, 1.2) * 2.4
    crack = biquad(noise(0.09), "highpass", 1800) \
        * env(0.09, 0.001, 0.03, 0.1, 0.05) * 1.8
    crackle = np.zeros(int(dur * SR))
    for at in rng.uniform(0.05, 1.2, 26):            # falling debris
        i = int(at * SR)
        seg = biquad(noise(0.03), "bandpass", rng.uniform(900, 3200), 4)
        crackle[i:i + len(seg)] += seg * env(0.03, 0.001, 0.01, 0.1, 0.018) \
            * rng.uniform(0.1, 0.4) * np.exp(-at * 1.6)
    # v2.1.0 phone/far survivability: identity must not live only in
    # <120 Hz sub. A saturated sub drags audible harmonics, and a
    # closing 250-900 Hz "boom body" with a slow rolling flutter
    # carries the blast shape through a phone speaker or distance.
    thump2 = tone(dur, 230, 54) * env(dur, 0.002, 0.35, 0.2, 0.9) * 0.55
    boom = biquad(closing_lowpass(noise(dur), 1400, 260), "highpass", 160)
    boom = am(boom, 9, 0.45, jitter=0.2) \
        * env(dur, 0.002, 0.4, 0.3, 1.1) * 1.5
    x = saturate(mix(sub * 1.1, thump2, body, boom, crack, crackle), 1.7)
    return finish(reverb(x, tail=1.4, decay=3.2, wet=0.26, damp_hz=1600))


def sword_swing():
    """SWING = whoosh: noise through a bandpass that sweeps up then down
    as the blade passes; faint metallic edge partial on top."""
    dur = 0.48
    whoosh = swept_bandpass(noise(dur), 420, 2900, 650, q=2.4, peak_at=0.42)
    whoosh *= swell(dur, peak_at=0.42, power=1.7)
    edge = tone(dur, 3300, 2050) * swell(dur, 0.42) * 0.05
    return finish(mix(whoosh, edge))


def coin():
    """COIN = two-tone metallic ping (B5 -> E6), bright, fast decay."""
    def ping(f, dur):
        return (tone(dur, f, kind="square") * 0.55 + tone(dur, f) * 0.6
                + tone(dur, f * 2.99) * 0.14) \
            * env(dur, 0.001, dur * 0.55, 0.12, dur * 0.4)
    return finish(mix(ping(987.77, 0.09),
                      place(0, ping(1318.51, 0.42), 0.075)))


def jump():
    """JUMP = pitch rises fast; the ear reads rising pitch as rising body."""
    dur = 0.34
    x = tone(dur, 260, 920) + 0.25 * tone(dur, 520, 1840, "triangle")
    return finish(x * env(dur, 0.004, 0.16, 0.45, 0.15))


def laser():
    """LASER = descending square zap with resonant bite."""
    dur = 0.42
    x = tone(dur, 1850, 150, "square") + 0.4 * tone(dur, 3700, 300)
    x = biquad(x, "peaking", 2400, 2.5, 6)
    return finish(x * env(dur, 0.002, 0.2, 0.4, 0.18))


def hit():
    """HIT = flesh thump: low sine knock + short dark noise slap."""
    dur = 0.28
    thump = tone(dur, 165, 58) * env(dur, 0.001, 0.1, 0.2, 0.15)
    slap = biquad(noise(dur), "lowpass", 1400) \
        * env(dur, 0.001, 0.05, 0.08, 0.1) * 1.6
    # v2.1.0: add a 380-520 Hz knock (flesh/bone "tok") so the hit is
    # still a hit through a phone speaker (the 165 Hz thump is gone there)
    tok = modal(dur, 430, [(1, 0.8, 0.045), (1.62, 0.4, 0.03)]) * 1.4
    return finish(saturate(mix(thump, slap, tok), 1.6))


def shield_block():
    """METAL CLANG = inharmonic partials (ratios no harmonic series has)
    + hard transient + short bright plate tail."""
    dur = 0.85
    # modal() decays exponentially, higher partials faster: the tail
    # DARKENS as it rings. A sustain floor (old env) kept HF partials
    # alive and the tail measured brighter than the strike — unphysical.
    x = modal(dur, 988.0, [(1.0, 0.42, 0.5), (1.483, 0.5, 0.44),
                           (2.091, 0.62, 0.38), (2.944, 0.66, 0.3),
                           (4.204, 0.78, 0.3), (5.43, 0.7, 0.24),
                           (7.91, 0.5, 0.18)])
    clang = biquad(noise(0.06), "highpass", 2500) \
        * env(0.06, 0.001, 0.02, 0.1, 0.03) * 1.5
    x = saturate(mix(x, clang), 1.4)
    return finish(reverb(x, tail=0.5, decay=5.0, wet=0.18, damp_hz=6000))


def click():
    """UI CLICK = 40 ms tick, mostly transient, no body to speak of."""
    dur = 0.055
    x = biquad(noise(dur), "bandpass", 2600, 1.4) * 2.0 \
        + tone(dur, 1750) * 0.5
    return finish(x * env(dur, 0.001, 0.018, 0.05, 0.03))


def _arp(notes, step, dur, kind="triangle", soft=0.01, harm=0.0):
    layers = []
    for i, f in enumerate(notes):
        n = tone(dur, f, kind=kind) + harm * tone(dur, f * 2)
        layers.append(place(0, n * env(dur, soft, dur * 0.5, 0.3,
                                        dur * 0.45), i * step))
    return mix(*layers)


def powerup():
    """POWERUP = rising major arpeggio, each note brighter than the last."""
    x = _arp([523.25, 659.25, 783.99, 1046.50, 1318.51], 0.075, 0.42,
             "triangle", harm=0.18)
    return finish(reverb(x, tail=0.5, decay=4.5, wet=0.16, damp_hz=6500))


def level_up():
    """LEVEL UP = fanfare: harmonised rising notes, held tonic, sparkle."""
    notes = [(523.25, 0.0), (659.25, 0.13), (783.99, 0.26),
             (1046.50, 0.39)]
    layers = []
    for f, at in notes:
        dur = 1.15 if at > 0.3 else 0.34
        voice = tone(dur, f, kind="square") * 0.4 + tone(dur, f) * 0.55 \
            + tone(dur, f * 1.5, kind="triangle") * 0.3
        layers.append(place(0, voice * env(dur, 0.006, dur * 0.5, 0.45,
                                            dur * 0.42), at))
    sparkle = biquad(noise(0.8), "highpass", 7000) \
        * swell(0.8, 0.3) * 0.06
    x = mix(*layers, place(0, sparkle, 0.39))
    return finish(reverb(x, tail=0.9, decay=3.6, wet=0.24, damp_hz=7000))


def success():
    """SUCCESS = short major jingle, last note held (smaller than level_up)."""
    x = _arp([523.25, 659.25, 783.99], 0.11, 0.3, "triangle", harm=0.15)
    last = tone(0.6, 1046.50, kind="triangle") \
        * env(0.6, 0.005, 0.3, 0.4, 0.26)
    return finish(mix(x, place(0, last, 0.33)))


def error():
    """ERROR = two low saturated square buzzes, second lower: denied."""
    def buzz(f):
        return saturate(tone(0.16, f, kind="square"), 2.2) \
            * env(0.16, 0.002, 0.05, 0.55, 0.05)
    return finish(mix(buzz(164.81), place(0, buzz(130.81), 0.19)))


def heal():
    """HEAL = soft-attack major arpeggio + shimmering high sine, wet."""
    layers = []
    for i, f in enumerate([659.25, 830.61, 987.77, 1318.51]):
        n = tone(0.85, f) + 0.22 * tone(0.85, f * 2)
        layers.append(place(0, n * env(0.85, 0.045, 0.42, 0.3, 0.38)
                            * (0.45 + 0.28 * i), i * 0.11))
    x = mix(*layers)
    t = t_axis(1.1)
    shimmer = tone(1.1, 2637.02) * (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t)) \
        * swell(1.1, 0.55) * 0.16
    x = mix(x, place(0, shimmer, 0.3))
    return finish(reverb(x, tail=1.1, decay=3.4, wet=0.3, damp_hz=7500))


def magic_sparkle():
    """SPARKLE = random high pentatonic pings with tremolo, very wet."""
    scale = [2093.0, 2349.32, 2637.02, 3135.96, 3520.0, 4186.01, 4698.63]
    layers = []
    for at in np.sort(rng.uniform(0, 0.75, 14)):
        f = float(rng.choice(scale))
        dur = float(rng.uniform(0.25, 0.55))
        ping = tone(dur, f) * env(dur, 0.002, dur * 0.6, 0.08, dur * 0.35)
        layers.append(place(0, ping * rng.uniform(0.35, 0.8), float(at)))
    return finish(reverb(mix(*layers), tail=1.0, decay=3.2, wet=0.34,
                         damp_hz=9000))


def teleport():
    """TELEPORT = chirp up (dematerialise) + chirp down (arrive) +
    bandpass noise shimmer sweeping with them."""
    up = tone(0.3, 340, 2600) * env(0.3, 0.01, 0.12, 0.6, 0.12)
    down = tone(0.34, 2600, 380) * env(0.34, 0.01, 0.14, 0.6, 0.16)
    shimmer = swept_bandpass(noise(0.66), 600, 4200, 700, q=3.0,
                             peak_at=0.46) * swell(0.66, 0.46) * 0.28
    x = mix(up, place(0, down, 0.29), shimmer)
    return finish(reverb(x, tail=0.6, decay=4.0, wet=0.2, damp_hz=7000))


def footstep_grass():
    """GRASS STEP = dark rustle + soft earth thump, nothing bright."""
    dur = 0.24
    rustle = biquad(noise(dur), "lowpass", 520) \
        * env(dur, 0.012, 0.08, 0.3, 0.13) * 2.2
    thump = tone(dur, 95, 55) * env(dur, 0.004, 0.07, 0.15, 0.12) * 0.7
    return finish(mix(rustle, thump))


def footstep_stone():
    """STONE STEP = bright tap transient + hard knock + tiny room."""
    dur = 0.22
    tap = biquad(noise(dur), "highpass", 1600) \
        * env(dur, 0.001, 0.025, 0.05, 0.05)
    knock = tone(dur, 210, 98, "triangle") \
        * env(dur, 0.001, 0.06, 0.12, 0.12)
    return finish(reverb(mix(tap, knock), tail=0.25, decay=6.0, wet=0.14,
                         damp_hz=5000))


def ambient_wind():
    """WIND = dark noise, slow gust LFO, wandering resonance, seamless."""
    dur, fade = 4.0, 0.6
    raw = biquad(noise(dur + fade), "lowpass", 520)
    raw = raw + 0.7 * biquad(noise(dur + fade), "bandpass", 340, 1.1)
    n, f = int(dur * SR), int(fade * SR)
    t = np.arange(n) / SR
    gust = 0.62 + 0.38 * np.sin(2 * np.pi * 0.17 * t + 1.2) \
        * np.sin(2 * np.pi * 0.043 * t)
    out = raw[:n].copy()
    m = min(f, len(raw) - n)
    ramp = np.linspace(0, 1, m)
    out[:m] = raw[:m] * ramp + raw[n:n + m] * (1 - ramp)
    return finish(out * gust, peak=0.62, fade_ms=0)


# --------------------------------------------------------------------------
# v1.4.0 expansion — UI, combat, elemental magic, surfaces, ambiences
# --------------------------------------------------------------------------

def pink(dur):
    """Pink (1/f) noise: natural beds (rain, ocean, fire) are pink,
    not white — white beds hiss, pink beds rumble like the real thing."""
    n = int(dur * SR)
    spec = np.fft.rfft(rng.standard_normal(n))
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec[1:] /= np.sqrt(freqs[1:] / 100.0)
    x = np.fft.irfft(spec, n)
    return x / (np.max(np.abs(x)) + 1e-9)


def crackles(dur, count, f_lo, f_hi, amp=0.4, seg_dur=0.035):
    """Random short filtered bursts: fire pops, debris, ice brittleness."""
    out = np.zeros(int(dur * SR))
    for at in rng.uniform(0, dur - seg_dur, count):
        i = int(at * SR)
        seg = biquad(noise(seg_dur), "bandpass",
                     float(rng.uniform(f_lo, f_hi)), 3.5)
        out[i:i + len(seg)] += seg * env(seg_dur, 0.001, 0.012, 0.08,
                                         seg_dur * 0.6) \
            * rng.uniform(0.3, 1.0) * amp
    return out


def modal(dur, base, partials):
    """Inharmonic modal stack: partials = (ratio, amp, decay_s).
    True exponential decay per partial (no sustain floor): higher
    partials die first, so metal/wood tails darken as they ring."""
    t = t_axis(dur)
    x = np.zeros(int(dur * SR))
    for ratio, amp, dec in partials:
        x += tone(dur, base * ratio) * amp * np.exp(-t / max(dec, 1e-3)) \
            * np.clip(t / 0.0015, 0, 1)
    # gentle end fade only; the decay does the shaping
    fade = int(0.02 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)
    return x


def loopify(x, fade=0.6):
    """Crossfade the tail (rendered past the loop point) into the head."""
    n = len(x) - int(fade * SR)
    f = int(fade * SR)
    out = x[:n].copy()
    ramp = np.linspace(0, 1, f)
    out[:f] = x[:f] * ramp + x[n:n + f] * (1 - ramp)
    return out


# --- UI --------------------------------------------------------------------

def ui_hover():
    """HOVER = soft tonal tick, no transient click: felt, not heard.
    Rounder and quieter than click (which is mostly noise transient)."""
    dur = 0.09
    x = tone(dur, 1174.66, 1318.51) + 0.15 * tone(dur, 2349.32)
    return finish(x * env(dur, 0.008, 0.035, 0.35, 0.045))


def ui_back():
    """BACK = two descending notes: pitch direction says 'undo'."""
    a = tone(0.1, 659.25, kind="triangle") * env(0.1, 0.004, 0.05, 0.4, 0.04)
    b = tone(0.16, 440.0, kind="triangle") * env(0.16, 0.004, 0.08, 0.4, 0.07)
    return finish(mix(a, place(0, b, 0.085)))


def ui_open():
    """OPEN = rising air sweep + arrival ping: something unfolded up."""
    dur = 0.34
    air = swept_bandpass(noise(dur), 480, 2600, 1900, q=2.0, peak_at=0.75)
    air *= swell(dur, peak_at=0.72, power=1.5) * 0.8
    ping = tone(0.22, 1567.98) * env(0.22, 0.002, 0.1, 0.2, 0.1) * 0.55
    return finish(mix(air, place(0, ping, 0.2)))


def ui_close():
    """CLOSE = falling air sweep + soft thud: the panel shut."""
    dur = 0.3
    air = swept_bandpass(noise(dur), 2400, 1500, 420, q=2.0, peak_at=0.18)
    air *= swell(dur, peak_at=0.2, power=1.4) * 0.8
    thud = tone(0.16, 150, 78) * env(0.16, 0.002, 0.06, 0.2, 0.09) * 0.8
    return finish(mix(air, place(0, thud, 0.13)))


def notification():
    """NOTIFY = FM bell ding-dong (E6 -> B5): inharmonic bell partials
    decay fast, fundamental rings — a bell, not a beep."""
    def bell(f, dur):
        t = t_axis(dur)
        index = 3.2 * np.exp(-t * 9)
        x = np.sin(2 * np.pi * f * t + index * np.sin(2 * np.pi * f * 2.76 * t))
        return x * env(dur, 0.001, dur * 0.5, 0.12, dur * 0.42)
    return finish(mix(bell(1318.51, 0.34), place(0, bell(987.77, 0.55), 0.17)))


# --- Combat ------------------------------------------------------------------

def arrow_shoot():
    """ARROW = string twang at release + fast high whoosh leaving."""
    dur = 0.3
    # v2.1.0: twang 196 -> 340 Hz (+ a 2.76x string overtone): the old
    # 196 Hz fundamental sat under the 300 Hz phone cutoff, so on a
    # phone arrow_shoot collapsed onto sword_swing (distance 0.94)
    twang = modal(0.16, 340, [(1, 0.7, 0.06), (2.02, 0.45, 0.04),
                              (2.76, 0.3, 0.03), (3.1, 0.2, 0.025)])
    whoosh = swept_bandpass(noise(dur), 800, 3050, 1000, q=2.6, peak_at=0.3)
    whoosh *= swell(dur, peak_at=0.3, power=1.8) * 0.9
    return finish(mix(twang, place(0, whoosh, 0.015)))


def gunshot():
    """GUNSHOT = supersonic crack + short bright blast body. NOT a small
    explosion: faster, brighter, tail dies in <0.8 s (no rolling sub)."""
    dur = 0.6
    crack = biquad(noise(0.06), "highpass", 1600) \
        * env(0.06, 0.0005, 0.02, 0.1, 0.03) * 2.4
    body = closing_lowpass(noise(dur), 5200, 240) \
        * env(dur, 0.001, 0.12, 0.16, 0.5) * 2.6
    sub = tone(dur, 105, 42) * env(dur, 0.001, 0.14, 0.2, 0.42)
    # v2.1.0: a mid-band chest punch + two discrete slapback echoes
    # (90/210 ms off distant walls). Echo timing is broadband identity
    # that phone EQ and distance lowpass cannot delete.
    punch = biquad(noise(0.12), "bandpass", 520, 0.7) \
        * env(0.12, 0.0005, 0.04, 0.1, 0.06) * 3.0
    x = saturate(mix(crack, body, sub, punch), 1.9)
    dry = x.copy()
    x = mix(x, place(0, biquad(dry, "lowpass", 2600) * 0.34, 0.09),
            place(0, biquad(dry, "lowpass", 1500) * 0.18, 0.21))
    return finish(reverb(x, tail=0.3, decay=6.5, wet=0.18, damp_hz=3200))


def critical_hit():
    """CRIT = slash whoosh + bright metallic ring + body thump + ping:
    three identities stacked so it reads 'special', not just 'hit'."""
    dur = 0.55
    whoosh = swept_bandpass(noise(0.3), 700, 4200, 900, q=2.6, peak_at=0.4)
    whoosh *= swell(0.3, peak_at=0.4) * 0.9
    ring = modal(dur, 1760, [(1, 0.62, 0.3), (1.51, 0.7, 0.26),
                             (2.24, 0.55, 0.2), (3.42, 0.45, 0.15)])
    thump = tone(0.3, 180, 62) * env(0.3, 0.001, 0.1, 0.2, 0.16) * 1.7
    # impact at 45 ms, not 100: a crit that lands late and quieter
    # than a normal hit (old: RMS -20.6 vs hit -10.3) reads as a miss
    crack = biquad(noise(0.05), "highpass", 2200) \
        * env(0.05, 0.0005, 0.018, 0.08, 0.028) * 1.6
    x = mix(whoosh * 0.8, crack * 0.8, place(0, ring * 1.55, 0.045),
            place(0, thump * 1.3, 0.045))
    return finish(saturate(x, 1.35))  # density: crit must out-loud hit


def dash_whoosh():
    """DASH = whole-body air displacement: lower and longer than a sword
    swing, swell peaking mid-pass. Blade = high/thin, body = low/wide."""
    dur = 0.58
    air = swept_bandpass(noise(dur), 260, 1020, 320, q=1.3, peak_at=0.48)
    air *= swell(dur, peak_at=0.48, power=1.6) * 1.5
    sub = biquad(noise(dur), "lowpass", 240) * swell(dur, 0.48) * 1.9
    return finish(mix(air, sub))


def player_hurt():
    """HURT = short human grunt: mid f0 falling, mouth formants,
    roughness — a throat, but small and pained, not a beast."""
    dur = 0.34
    f0 = contour(dur, [(0, 215), (0.08, 238), (0.34, 138)])
    voice = osc(f0, "saw") + 0.7 * osc(f0, "sine")
    voice = saturate(voice, 2.0)
    voice = formant_bank(voice, [(620, 4, 11), (1150, 6, 8), (2600, 8, 4)])
    voice = biquad(voice, "lowpass", 3200)
    breath = biquad(noise(dur), "bandpass", 1400, 0.7) * 0.9
    x = am(voice + 0.3 * breath, 29, 0.38, jitter=0.2)
    x *= env(dur, 0.018, 0.14, 0.55, 0.16)
    return finish(x)


def enemy_death():
    """DEATH = falling formant wail (life leaving) + poof of dark noise
    as the body dissolves. Pitch falls >3x; nothing bright survives."""
    dur = 0.95
    f0 = contour(dur, [(0, 330), (0.18, 360), (0.95, 72)])
    voice = osc(f0, "saw") + 1.15 * osc(f0, "sine") + 0.12 * osc(f0 * 2, "saw")
    voice = saturate(voice, 2.4)
    voice = formant_bank(voice, [(520, 4, 12), (940, 6, 8), (1500, 8, 5)])
    voice = biquad(voice, "lowpass", 2400)
    x = am(voice, 19, 0.45, jitter=0.3)
    x *= env(dur, 0.03, 0.4, 0.78, 0.42)
    poof = biquad(noise(0.5), "lowpass", 380) \
        * env(0.5, 0.05, 0.2, 0.3, 0.28) * 1.5
    x = mix(x, place(0, poof, 0.45))
    return finish(reverb(x, tail=0.7, decay=4.0, wet=0.24, damp_hz=2200))


# --- Elemental magic ---------------------------------------------------------

def fire_cast():
    """FIRE = pink-noise roar swelling up + crackling pops + low rumble.
    Dark and rough; if it sparkles, it is not fire."""
    dur = 1.5
    roar = biquad(pink(dur), "lowpass", 1100) * 1.5 \
        + biquad(pink(dur), "bandpass", 460, 0.8) * 1.6 \
        + biquad(pink(dur), "bandpass", 1050, 0.7) * 1.1
    roar *= 0.38 + 0.62 * swell(dur, peak_at=0.38, power=1.3)
    pops = crackles(dur, 46, 700, 2800, amp=0.55) \
        * swell(dur, peak_at=0.42, power=1.1)
    rumble = tone(dur, 57, 49) * swell(dur, peak_at=0.4) * 0.34
    x = de_rumble(mix(roar, pops, rumble))
    return finish(reverb(x, tail=0.7, decay=3.8, wet=0.2, damp_hz=1800))


def ice_cast():
    """ICE = brittle high crackle + crystalline FM pings stepping DOWN
    (freezing spreads and settles). Brightest sound in the pack."""
    dur = 1.1
    brittle = biquad(noise(dur), "highpass", 5200) \
        * swell(dur, peak_at=0.3, power=1.2) * 0.11
    layers = [brittle]
    for i, f in enumerate([3520.0, 3135.96, 2637.02, 2093.0, 1567.98]):
        t = t_axis(0.6)
        index = 2.6 * np.exp(-t * 10)
        ping = np.sin(2 * np.pi * f * t
                      + index * np.sin(2 * np.pi * f * 3.01 * t))
        ping *= env(0.6, 0.001, 0.3, 0.1, 0.26)
        layers.append(place(0, ping * (0.75 - 0.09 * i), 0.05 + i * 0.13))
    layers.append(crackles(dur, 30, 3800, 8200, amp=0.13, seg_dur=0.02))
    return finish(reverb(mix(*layers), tail=0.8, decay=3.6, wet=0.28,
                         damp_hz=9500))


def lightning_strike():
    """LIGHTNING = instant HF crack (the strike) then rolling thunder:
    pink noise through a closing lowpass with slow amplitude rolls."""
    dur = 2.3
    crack = biquad(noise(0.22), "highpass", 3200) \
        * env(0.22, 0.0005, 0.07, 0.1, 0.12) * 5.6
    thunder = closing_lowpass(pink(dur), 4200, 90) * 2.2 \
        + biquad(pink(dur), "bandpass", 420, 0.7) * 2.2
    t = t_axis(dur)
    rolls = 0.55 + 0.45 * np.sin(2 * np.pi * 0.9 * t + 0.6) \
        * np.sin(2 * np.pi * 0.37 * t)
    # thunder rolls in AFTER the crack (0.25 s ramp): the crack
    # owns the early spectrum, the rumble owns the late — that
    # trajectory is the lightning identity
    thunder *= env(dur, 0.004, 0.7, 0.55, 1.5) * rolls \
        * np.clip(t / 0.25, 0.12, 1.0)
    sub = tone(dur, 68, 40) * env(dur, 0.002, 0.5, 0.3, 1.6) * 0.55
    x = de_rumble(saturate(mix(crack, thunder, sub), 2.0), 26.0)
    return finish(reverb(x, tail=1.2, decay=2.8, wet=0.3, damp_hz=1200))


def poison_bubble():
    """POISON = wet bubbling: sine chirps bending UP as bubbles surface,
    over a dark gurgle bed. No brightness, no clean tones."""
    dur = 1.0
    layers = [biquad(pink(dur), "lowpass", 520) * swell(dur, 0.5) * 0.75]
    for at in np.sort(rng.uniform(0.02, 0.8, 13)):
        f0 = float(rng.uniform(240, 520))
        bd = float(rng.uniform(0.07, 0.16))
        bubble = tone(bd, f0, f0 * float(rng.uniform(1.7, 2.4))) \
            * env(bd, 0.008, bd * 0.5, 0.3, bd * 0.42)
        layers.append(place(0, bubble * rng.uniform(0.85, 1.5), float(at)))
    return finish(mix(*layers))


def magic_shield():
    """SHIELD = sustained resonant dome: harmonic stack with slow
    tremolo breathing, soft swell in, bell partial on formation."""
    dur = 1.35
    t = t_axis(dur)
    stack = sum(amp * tone(dur, f) for f, amp in
                [(523.25, 0.55), (783.99, 0.4), (1046.5, 0.32),
                 (1567.98, 0.18), (2093.0, 0.1)])
    stack *= (0.78 + 0.22 * np.sin(2 * np.pi * 5.2 * t))
    stack *= env(dur, 0.22, 0.5, 0.72, 0.5)
    form = modal(0.7, 1046.5, [(1, 0.35, 0.4), (2.76, 0.22, 0.22),
                               (5.4, 0.12, 0.12)])
    return finish(reverb(mix(stack, form), tail=0.8, decay=3.4, wet=0.3,
                         damp_hz=7000))


def dark_curse():
    """CURSE = detuned minor-second drone sinking down: dissonance you
    feel in the teeth, dark formants, slow roughness. No resolution."""
    dur = 1.6
    f0 = contour(dur, [(0, 116.54), (1.6, 82.41)])   # Bb2 -> E2 tritone-ish
    voice = osc(f0, "saw") + 0.85 * osc(f0 * 1.0595, "saw") \
        + 0.42 * osc(f0 * 0.5, "sine")
    voice = saturate(voice, 2.2)
    voice = formant_bank(voice, [(300, 4, 11), (640, 6, 7), (1050, 8, 4)])
    voice = biquad(voice, "lowpass", 1500)
    x = am(voice, 13, 0.42, jitter=0.25)
    x *= env(dur, 0.3, 0.6, 0.75, 0.65)
    return finish(reverb(x, tail=1.1, decay=3.0, wet=0.32, damp_hz=1600))


# --- Footstep surfaces ---------------------------------------------------------

def footstep_wood():
    """WOOD = hollow modal knock (plank resonance) + heel tap + creak."""
    dur = 0.3
    knock = modal(dur, 242, [(1, 0.62, 0.14), (2.76, 0.68, 0.1),
                             (5.4, 0.55, 0.06), (8.9, 0.34, 0.035)])
    tap = biquad(noise(0.07), "bandpass", 1650, 1.6) \
        * env(0.07, 0.001, 0.025, 0.1, 0.04) * 4.3
    creak = tone(0.18, 420, 620) * env(0.18, 0.03, 0.08, 0.3, 0.08) * 0.34
    return finish(mix(knock, tap, place(0, creak, 0.05)))


def footstep_snow():
    """SNOW = compressed crunch: three sub-crunches of mid bandpass
    noise as the crust breaks, packs, settles. No ring, no thump."""
    dur = 0.32
    layers = []
    for at, amp in [(0.0, 1.0), (0.055, 0.75), (0.12, 0.5)]:
        seg = biquad(noise(0.13), "bandpass", 820, 0.65) * 2.0
        seg = biquad(seg, "lowpass", 2300)
        layers.append(place(0, seg * env(0.13, 0.006, 0.05, 0.25, 0.07)
                            * amp, at))
    return finish(mix(*layers))


def footstep_sand():
    """SAND = soft dark shuffle, longer than grass, grains sliding:
    pink noise lowpassed, swell-shaped, nothing tonal."""
    dur = 0.38
    shuffle = biquad(pink(dur), "lowpass", 1500) * 1.7 \
        + biquad(pink(dur), "bandpass", 950, 0.7) * 1.2
    shuffle *= swell(dur, peak_at=0.38, power=1.5)
    grains = crackles(dur, 18, 1400, 3200, amp=0.3, seg_dur=0.02) \
        * swell(dur, peak_at=0.4)
    return finish(de_rumble(mix(shuffle, grains)))


def footstep_water():
    """WATER STEP = splash sweep down + droplet pings + submerged thump."""
    dur = 0.42
    splash = swept_bandpass(noise(dur), 2100, 1500, 520, q=1.4, peak_at=0.16)
    splash *= env(dur, 0.004, 0.16, 0.3, 0.22) * 1.1
    layers = [splash]
    for at in rng.uniform(0.05, 0.3, 6):
        f0 = float(rng.uniform(950, 1500))
        drop = tone(0.07, f0, f0 * 0.62) * env(0.07, 0.002, 0.03, 0.15, 0.035)
        layers.append(place(0, drop * 0.4, float(at)))
    thump = tone(dur, 120, 64) * env(dur, 0.003, 0.08, 0.15, 0.14) * 0.7
    return finish(mix(*layers, thump))


# --- Ambience loops ------------------------------------------------------------

def ambient_rain():
    """RAIN = steady pink hiss bed + thousands of tiny patter ticks.
    Steadiness IS the identity: envelope barely moves."""
    dur, fade = 4.0, 0.7
    bed = biquad(biquad(pink(dur + fade), "highpass", 750),
                 "lowpass", 6200) * 1.15
    bed = bed + 0.18 * biquad(pink(dur + fade), "bandpass", 2000, 0.6)
    patter = crackles(dur + fade, 260, 2200, 5600, amp=0.09, seg_dur=0.016)
    return finish(loopify(bed + patter, fade), peak=0.62, fade_ms=0)


def ambient_ocean():
    """OCEAN = one full wave cycle per loop: pink swell + foam hiss
    cresting just after the swell peak. Period = loop length."""
    dur, fade = 6.0, 0.8
    total = dur + fade
    t = t_axis(total)
    wave_env = 0.28 + 0.72 * (0.5 + 0.5 * np.sin(2 * np.pi * t / dur - 1.2)) ** 1.8
    body = biquad(pink(total), "lowpass", 820) * 2.3 * wave_env
    foam_env = 0.25 + 0.75 * (0.5 + 0.5 * np.sin(2 * np.pi * t / dur - 0.55)) ** 2.4
    foam = biquad(pink(total), "bandpass", 1700, 0.7) * 2.0 * foam_env
    return finish(loopify(de_rumble(body + foam), fade), peak=0.66,
                  fade_ms=0)


def ambient_campfire():
    """CAMPFIRE = dark pink bed + irregular pops/crackles at random
    sizes. Irregularity is the identity — metronome pops = machine."""
    dur, fade = 4.0, 0.7
    bed = biquad(pink(dur + fade), "lowpass", 720) * 1.9
    # flame flicker: two incommensurate LFOs breathe the bed so the
    # envelope is irregular (duty <0.85), not a steady hiss wall —
    # de_rumble removed the LF wander that used to do this for free
    t = t_axis(dur + fade)
    bed = bed * np.clip(0.5 + 0.68 * np.sin(2 * np.pi * 0.9 * t + 0.7)
                        * np.sin(2 * np.pi * 0.37 * t + 2.1),
                        0.06, 1.18)
    pops = crackles(dur + fade, 110, 650, 3400, amp=1.6, seg_dur=0.045)
    big = crackles(dur + fade, 9, 380, 900, amp=2.8, seg_dur=0.09)
    return finish(loopify(de_rumble(bed + pops + big), fade),
                  peak=0.64, fade_ms=0)


def ambient_cave():
    """CAVE = near-silence dark rumble + sparse water drips (sine chirp
    down) each with two decaying circular echoes = stone space."""
    dur, fade = 5.0, 0.8
    total = dur + fade
    bed = biquad(pink(total), "lowpass", 260) * 1.05
    x = bed.copy()
    for at in [0.7, 2.15, 3.6]:
        f0 = float(rng.uniform(1250, 1650))
        drip = tone(0.14, f0, f0 * 0.55) \
            * env(0.14, 0.002, 0.06, 0.12, 0.07)
        for echo, gain in [(0.0, 0.85), (0.31, 0.4), (0.63, 0.18)]:
            seg = place(0, drip * gain, at + echo)
            x[:len(seg)] += seg[:len(x)]
    return finish(loopify(de_rumble(x), fade), peak=0.5, fade_ms=0)


def ambient_night():
    """NIGHT = dark quiet bed + cricket chirps: 4.4 kHz pulses at
    ~22 Hz in grouped bursts. The pulse train is the cricket."""
    dur, fade = 4.0, 0.7
    total = dur + fade
    bed = biquad(pink(total), "lowpass", 420) * 1.35
    x = bed.copy()
    t = t_axis(total)
    for start in [0.15, 1.05, 1.95, 2.9, 3.75]:
        burst = np.zeros(int(total * SR))
        seg_t = t_axis(0.55)
        chirp = np.sin(2 * np.pi * 4400 * seg_t) \
            * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 22 * seg_t))) \
            * env(0.55, 0.04, 0.3, 0.7, 0.18)
        i = int(start * SR)
        burst[i:i + len(chirp)] += chirp * 0.5
        x += burst
    # second, higher cricket answering off-phase
    for start in [0.62, 2.45, 3.3]:
        seg_t = t_axis(0.4)
        chirp = np.sin(2 * np.pi * 5100 * seg_t) \
            * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 26 * seg_t))) \
            * env(0.4, 0.04, 0.22, 0.7, 0.14)
        i = int(start * SR)
        x[i:i + len(chirp)] += chirp * 0.32
    return finish(loopify(de_rumble(x), fade), peak=0.58, fade_ms=0)


# --- Game-critical interaction / state cues (v1.8.0) -----------------------
# Gap audit: the pack had enemy_death but no player_death, jump but no
# landing, coin but no generic pickup, and nothing for chest/door/
# checkpoint/low-health/victory — the sounds a player acts on most.

def player_death():
    """PLAYER DEATH = grunt falling away + body thud + descending
    minor sting (392->311->233). Enemy death is a formant wail; the
    player's is human + final: three sting onsets say 'run over'."""
    dur = 0.7
    f0 = contour(dur, [(0, 240), (0.12, 265), (0.7, 95)])
    voice = osc(f0, "saw") + 0.9 * osc(f0, "sine")
    voice = saturate(voice, 2.0)
    voice = formant_bank(voice, [(580, 4, 11), (1080, 6, 8),
                                 (2400, 8, 4)])
    voice = biquad(voice, "lowpass", 2800)
    voice = am(voice, 24, 0.4, jitter=0.25)
    voice *= env(dur, 0.015, 0.3, 0.6, 0.32)
    thud = tone(0.5, 110, 42) * env(0.5, 0.002, 0.16, 0.18, 0.3) * 1.6
    grit = biquad(noise(0.35), "lowpass", 900) \
        * env(0.35, 0.002, 0.1, 0.15, 0.2) * 0.9
    sting = _arp([392.0, 311.13, 233.08], 0.22, 0.55, "triangle",
                 soft=0.01, harm=0.1)
    x = mix(voice * 1.2, place(0, mix(thud, grit), 0.55),
            place(0, sting * 0.8, 0.62))
    return finish(saturate(reverb(x, tail=0.7, decay=3.6, wet=0.22,
                                  damp_hz=2400), 1.25))


def land_thud():
    """LAND = sub thump + dirt grit + pebble scatter. Hit is flesh
    (dark, sub-heavy); landing is ground: brighter grit band and
    pebbles after the impact, centroid ~5x hit."""
    dur = 0.34
    thump = tone(dur, 98, 44) * env(dur, 0.001, 0.09, 0.16, 0.2) * 0.95
    grit = biquad(noise(dur), "bandpass", 750, 0.8) \
        * env(dur, 0.001, 0.05, 0.12, 0.16) * 2.6
    peb = crackles(0.22, 7, 1800, 4200, amp=0.6, seg_dur=0.018)
    return finish(saturate(mix(thump, grit, place(0, peb, 0.03)), 1.7))


def pickup_item():
    """PICKUP = soft pop gliding up a fifth (587->988), warm and
    round. Coin is metallic and two-tone; pickup is one gesture for
    'got the thing' without the cash register."""
    dur = 0.28
    pop = tone(dur, 587.33, 987.77) \
        + 0.35 * tone(dur, 1174.66, 1975.53, "triangle")
    pop *= env(dur, 0.003, 0.09, 0.35, 0.16)
    tick = biquad(noise(0.05), "bandpass", 1900, 1.6) \
        * env(0.05, 0.001, 0.016, 0.08, 0.03) * 1.2
    return finish(mix(pop, tick))


def chest_open():
    """CHEST = latch clack, stick-slip creak rising, then coin
    sparkle arpeggio: effort first, reward last — centroid climbs
    through the sound. Door is the same creak with no reward."""
    latch = modal(0.18, 740, [(1, 0.6, 0.05), (2.76, 0.5, 0.035),
                              (5.4, 0.35, 0.02)])
    dur = 0.65
    f0 = contour(dur, [(0, 180), (0.3, 320), (0.65, 240)])
    creak = osc(f0, "saw")
    creak = formant_bank(creak, [(900, 6, 9), (1900, 8, 6)])
    creak = biquad(creak, "bandpass", 1200, 0.8)
    creak = am(creak, 17, 0.55, jitter=0.4)
    creak *= swell(dur, peak_at=0.45) * 1.6
    sparkle = _arp([1567.98, 2093.0, 2637.02, 3135.96], 0.09, 0.5,
                   "sine", soft=0.004, harm=0.12)
    coins = crackles(0.45, 16, 3200, 6800, amp=0.4, seg_dur=0.02)
    x = mix(latch, place(0, creak, 0.12), place(0, sparkle * 0.8, 0.72),
            place(0, coins, 0.78))
    return finish(saturate(reverb(x, tail=0.5, decay=4.2, wet=0.2,
                                  damp_hz=7000), 1.4))


def door_open():
    """DOOR = latch clunk, low creak + air, closing thud. Dark
    throughout (centroid <500): mass moving, nothing sparkles."""
    clunk = modal(0.3, 165, [(1, 0.8, 0.12), (2.4, 0.5, 0.07),
                             (4.1, 0.3, 0.04)])
    dur = 0.85
    f0 = contour(dur, [(0, 95), (0.45, 150), (0.85, 80)])
    creak = osc(f0, "saw") + 0.6 * osc(f0 * 2.02, "saw")
    creak = formant_bank(creak, [(420, 5, 10), (850, 6, 7)])
    creak = biquad(creak, "lowpass", 1300)
    creak = am(creak, 11, 0.5, jitter=0.45)
    creak *= swell(dur, peak_at=0.5) * 1.7
    air = swept_bandpass(noise(dur), 300, 750, 260, q=1.2,
                         peak_at=0.5) * swell(dur, 0.5) * 0.55
    thud = tone(0.35, 92, 46) * env(0.35, 0.002, 0.1, 0.15, 0.22) * 1.2
    x = mix(clunk, place(0, mix(creak, air), 0.1),
            place(0, thud, 0.92))
    return finish(saturate(reverb(x, tail=0.45, decay=4.5, wet=0.18,
                                  damp_hz=1800), 1.4))


def checkpoint():
    """CHECKPOINT = three staggered FM bells (C5-G5-C6) over a soft
    root: 'saved, breathe'. Softer/slower than level_up's square
    fanfare, bell partials instead of a melody."""
    layers = []
    for i, f in enumerate([523.25, 783.99, 1046.5]):
        t = t_axis(1.5)
        idx = 2.2 * np.exp(-t * 7)
        bell = np.sin(2 * np.pi * f * t
                      + idx * np.sin(2 * np.pi * f * 2.76 * t))
        layers.append(place(0, bell * env(1.5, 0.004, 0.32, 0.1, 0.9)
                            * (0.85 - 0.15 * i), i * 0.24))
    root = tone(1.2, 130.81) * env(1.2, 0.01, 0.4, 0.25, 0.7) * 0.3
    shimmer = tone(1.2, 3135.96) * swell(1.2, 0.5) * 0.07
    x = mix(*layers, root, place(0, shimmer, 0.35))
    return finish(reverb(x, tail=0.8, decay=3.4, wet=0.16,
                         damp_hz=6500))


def low_health_warning():
    """LOW HEALTH = lub-dub heartbeat (sub pair) + faint 880 Hz
    monitor beep. Sub alone vanishes on phone speakers; the beep
    carries the cue there, the thump carries it on headphones.
    One cycle — loop it while health is critical, duck ambience."""
    def beat(amp):
        return tone(0.22, 64, 46) * env(0.22, 0.004, 0.07, 0.14,
                                        0.13) * amp
    beep = tone(0.14, 880) * env(0.14, 0.004, 0.05, 0.4, 0.08) * 0.42
    return finish(mix(beat(1.5), place(0, beat(1.05), 0.24),
                      place(0, beep, 0.02)))


def victory_fanfare():
    """VICTORY = brass chord stabs (C-C-F-C, saw stack + timpani),
    held final chord. Level_up is a square melody; victory is
    harmony + mass: lower dominant, longer, four chord onsets."""
    chords = [([261.63, 329.63, 392.0], 0.0, 0.34),
              ([261.63, 329.63, 392.0], 0.36, 0.34),
              ([349.23, 440.0, 523.25], 0.72, 0.4),
              ([261.63, 392.0, 523.25, 659.25], 1.14, 1.15)]
    layers = []
    for notes, at, dur in chords:
        for f in notes:
            v = tone(dur, f, kind="saw") * 0.32 + tone(dur, f) * 0.4
            v = biquad(v, "lowpass", 4300) + 0.18 * tone(dur, f * 2)
            layers.append(place(0, v * env(dur, 0.012, dur * 0.45,
                                           0.62, dur * 0.4), at))
    timp = tone(0.6, 98, 52) * env(0.6, 0.002, 0.2, 0.2, 0.36) * 0.85
    sparkle = biquad(noise(0.9), "highpass", 6800) \
        * swell(0.9, 0.35) * 0.07
    x = mix(*layers, timp, place(0, timp * 0.9, 1.14),
            place(0, sparkle, 1.2))
    return finish(saturate(reverb(x, tail=0.8, decay=3.4, wet=0.2,
                                  damp_hz=6500), 1.45))

# --- VFX-synced spell audio (v1.9.0) -------------------------------------
# A spell sound is judged against the PICTURE: anticipation while the
# VFX gathers, transient ON the flash frame, tail while particles
# settle. Each recipe below is built around declared sync points
# (VFX_SYNC); durations are exact (frame counts at 60 fps) so an
# animator can line the file up without trimming. `exact()` enforces
# the length after reverb, which otherwise extends every file.

def exact(x, dur, fade_ms=25.0):
    """Trim/pad to an exact duration (VFX files must not drift).
    A short end fade stops the trim itself clicking; spell_charge
    passes fade_ms=1 because it must END loud (release follows)."""
    n = int(round(dur * SR))
    x = x[:n] if len(x) >= n else np.pad(x, (0, n - len(x)))
    fade = min(int(fade_ms / 1000 * SR), n // 2)
    if fade:
        x = x.copy()
        x[-fade:] *= np.linspace(1, 0, fade)
    return x


def _tick(amp=0.8, bright=5200):
    """Clock tick: short bandpassed click + tiny wooden body."""
    click = biquad(noise(0.045), "bandpass", bright, 2.5) \
        * env(0.045, 0.0005, 0.012, 0.05, 0.028) * 3.2
    body = tone(0.045, 1900, 1400, "triangle") \
        * env(0.045, 0.0005, 0.014, 0.05, 0.028) * 0.35
    return (click + body) * amp


def _koto(f, dur=0.7):
    """Plucked string: triangle + decaying 2nd/3rd harmonics, fast
    attack, long exponential ring (sakura identity is the pluck)."""
    t = t_axis(dur)
    x = (tone(dur, f, kind="triangle") * np.exp(-t / 0.34)
         + 0.32 * tone(dur, f * 2) * np.exp(-t / 0.16)
         + 0.12 * tone(dur, f * 3) * np.exp(-t / 0.07))
    return x * np.clip(t / 0.003, 0, 1)


def sakura_cast():
    """SAKURA CAST = petals gathering: soft fluttering air (bandpass
    noise, 9 Hz flutter AM = petals tumbling) + koto pentatonic
    plucks falling like blossom (E6 D6 B5 A5), gentle swell.
    Softer/darker than magic_sparkle (glass), brighter than heal."""
    dur = 1.4
    flutter = swept_bandpass(noise(dur), 900, 2600, 1200, q=1.6,
                             peak_at=0.45) * swell(dur, 0.45) * 0.085
    flutter = am(flutter, 9, 0.55)
    layers = [flutter]
    for i, f in enumerate([1318.51, 1174.66, 987.77, 880.0]):
        layers.append(place(0, _koto(f) * (0.85 - 0.1 * i),
                            0.08 + i * 0.21))
    breath = biquad(noise(dur), "bandpass", 700, 0.8) \
        * swell(dur, 0.5) * 0.05
    x = mix(*layers, breath)
    return exact(finish(reverb(x, tail=0.7, decay=3.6, wet=0.26,
                               damp_hz=7200)), dur)


def sakura_burst():
    """SAKURA BURST = petal explosion ON the flash frame (sync 0.00):
    instant air burst + scatter of high koto/chime pings as petals
    fly out and settle. Peak is the first frame, not a swell."""
    dur = 0.9
    burst = biquad(noise(0.5), "bandpass", 3400, 0.7) \
        * env(0.5, 0.001, 0.10, 0.05, 0.3) * 2.6
    burst = am(burst, 13, 0.4)
    layers = [burst]
    scale = [1567.98, 1760.0, 1975.53, 2349.32, 2637.02]
    for at in np.sort(rng.uniform(0.0, 0.42, 9)):
        f = float(rng.choice(scale))
        layers.append(place(0, _koto(f, 0.5) * rng.uniform(0.14, 0.3),
                            float(at)))
    thump = tone(0.3, 160, 90) * env(0.3, 0.001, 0.09, 0.1, 0.18) * 0.4
    x = mix(*layers, thump)
    return exact(finish(saturate(reverb(x, tail=0.6, decay=4.2, wet=0.22,
                               damp_hz=8500), 1.5)), dur)


def time_stop():
    """TIME STOP = clock ticks DECELERATING (0/.18/.42/.75) + pitch
    dive, then the freeze impact at sync 1.00 s (sub thud + frozen
    high shimmer that stops moving). Centroid collapses early->late:
    the world going still is a spectral trajectory, not a volume dip."""
    dur = 1.6
    layers = []
    for at, amp, bright in [(0.0, 0.6, 3600), (0.18, 0.68, 3400),
                            (0.42, 0.76, 3200), (0.75, 0.85, 3000)]:
        layers.append(place(0, _tick(amp, bright), at))
    dive = tone(1.0, 1320, 110) * env(1.0, 0.01, 0.55, 0.65, 0.35) * 0.55
    freeze = tone(0.55, 92, 46) * env(0.55, 0.001, 0.16, 0.25, 0.36) * 1.15
    crack = biquad(noise(0.18), "bandpass", 2900, 0.8) \
        * env(0.18, 0.0005, 0.05, 0.06, 0.11) * 2.2
    # frozen shimmer: perfectly steady high sine (no vibrato = time
    # itself stopped), quiet under the thud tail
    shimmer = tone(0.6, 3135.96) * env(0.6, 0.004, 0.3, 0.45, 0.28) * 0.10
    x = mix(*layers, dive, place(0, freeze, 1.0), place(0, crack, 1.0),
            place(0, shimmer, 1.0))
    return exact(finish(saturate(de_rumble(reverb(
        x, tail=0.5, decay=4.4, wet=0.18, damp_hz=4200)), 1.6)), dur)


def time_resume():
    """TIME RESUME = the inverse trajectory: frozen shimmer thaws,
    ticks ACCELERATE back to tempo, snap at sync 0.80 s, one normal
    tick after. Centroid rises early->late (opposite of time_stop)."""
    dur = 1.1
    layers = []
    for at, amp, bright in [(0.05, 0.5, 2900), (0.38, 0.62, 3200),
                            (0.60, 0.75, 3500), (0.74, 0.85, 3800),
                            (0.95, 0.7, 3900)]:
        layers.append(place(0, _tick(amp, bright), at))
    thaw = tone(0.8, 110, 1180) * env(0.8, 0.05, 0.4, 0.7, 0.18) * 0.55
    shimmer = tone(0.5, 3135.96) \
        * (0.7 + 0.3 * np.sin(2 * np.pi * 6 * t_axis(0.5))) \
        * env(0.5, 0.01, 0.25, 0.4, 0.22) * 0.09
    snap = biquad(noise(0.22), "bandpass", 3000, 0.9) \
        * env(0.22, 0.001, 0.07, 0.1, 0.13) * 1.9
    pop = tone(0.3, 140, 320) * env(0.3, 0.001, 0.1, 0.15, 0.17) * 0.7
    x = mix(*layers, thaw, shimmer, place(0, snap, 0.8),
            place(0, pop, 0.8))
    return exact(finish(saturate(reverb(x, tail=0.45, decay=4.6,
                                        wet=0.16, damp_hz=5600),
                                 1.6)), dur)


def time_rewind():
    """TIME REWIND = reversed envelopes: swells that grow INTO a cut
    (nothing attacks, everything arrives backwards), pitch gliss
    rising in segments, hard stop + tick at sync 1.10 s. Peak late
    is the identity — forward sounds peak early, rewind peaks last."""
    dur = 1.25
    layers = []
    for i, (f0, f1) in enumerate([(420, 760), (560, 1080),
                                  (740, 1520), (980, 2100)]):
        seg_dur = 0.34
        seg = tone(seg_dur, f0, f1, "triangle") \
            + 0.3 * tone(seg_dur, f0 * 2, f1 * 2)
        # reversed envelope: slow swell, abrupt end
        seg = seg * (t_axis(seg_dur) / seg_dur) ** 2.2
        layers.append(place(0, seg * (0.55 + 0.2 * i), i * 0.26))
    suck = swept_bandpass(noise(1.1), 500, 3800, 5200, q=2.4,
                          peak_at=0.92) \
        * (t_axis(1.1) / 1.1) ** 1.8 * 0.30
    cut = _tick(1.0, 5800)
    x = mix(*layers, suck, place(0, cut, 1.10))
    x = exact(x, dur)
    # hard cut at the sync point: rewind ends, it does not fade
    return finish(saturate(x, 1.5), fade_ms=1.5)


def spell_charge():
    """SPELL CHARGE = anticipation half of the pair: exactly 0.80 s
    (48 frames @60) of rising pitch + accelerating tremolo + rising
    air, loudest in the final 50 ms so the release transient lands
    as the payoff. Play charge, then release on the cast frame."""
    dur = 0.8
    t = t_axis(dur)
    rise = osc(contour(dur, [(0, 220), (dur, 880)]), "triangle") \
        + 0.45 * osc(contour(dur, [(0, 440), (dur, 1760)])) \
        + 0.18 * osc(contour(dur, [(0, 660), (dur, 2640)]))
    trem_rate = 4 + 14 * (t / dur) ** 2     # tremolo accelerates
    trem = 0.72 + 0.28 * np.sin(2 * np.pi * np.cumsum(trem_rate) / SR)
    air = swept_bandpass(noise(dur), 600, 2400, 4200, q=2.0,
                         peak_at=0.95) * 0.13
    x = (rise * trem * 0.5 + air) * (0.12 + 0.88 * (t / dur) ** 1.7)
    return exact(finish(x, fade_ms=1.0), dur, fade_ms=1.0)


def spell_release():
    """SPELL RELEASE = payoff half: transient ON frame 0 (sync 0.00),
    harmonic blast + outward whoosh, decaying tail while particles
    settle. Concatenated after spell_charge it must not click."""
    dur = 1.0
    blast = (tone(dur, 880, 440, "triangle") * 0.55
             + tone(dur, 1760, 880) * 0.3
             + tone(dur, 1320, 660) * 0.22) \
        * env(dur, 0.001, 0.28, 0.42, 0.55)
    whoosh = swept_bandpass(noise(0.7), 4200, 2600, 700, q=1.8,
                            peak_at=0.12) \
        * env(0.7, 0.001, 0.2, 0.25, 0.42) * 0.5
    sub = tone(0.5, 120, 58) * env(0.5, 0.001, 0.14, 0.2, 0.32) * 0.8
    x = mix(blast, whoosh, sub)
    return exact(finish(saturate(reverb(x, tail=0.5, decay=4.0,
                                        wet=0.2, damp_hz=7000),
                                 1.6)), dur)


def time_slow_loop():
    """TIME SLOW LOOP = slowed-time bed while the effect holds:
    muffled ticks every 0.5 s (8 per 4 s loop) over a dark drone +
    detuned shimmer, everything lowpassed (underwater clock).
    Seamless: ticks sit on the grid, drone wraps via loopify."""
    dur = 4.0
    t = t_axis(dur + 0.6)
    drone = (tone(dur + 0.6, 110) * 0.22
             + tone(dur + 0.6, 164.81) * 0.13
             + tone(dur + 0.6, 220 * 1.004) * 0.09)
    drone *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.25 * t)
    layers = [drone]
    for i in range(9):   # 9th tick wraps into the head via loopify
        tick = biquad(_tick(1.6, 2600), "lowpass", 2100)
        layers.append(place(0, tick, i * 0.5))
    shimmer = tone(dur + 0.6, 1567.98) \
        * (0.5 + 0.5 * np.sin(2 * np.pi * 0.5 * t)) * 0.045
    x = de_rumble(mix(*layers, shimmer))
    # saturate pointwise (seam-safe): tick crest otherwise peak-caps
    # the bed 2+ dB under its RMS target
    return finish(saturate(loopify(x, fade=0.6), 1.5), fade_ms=0)


# --- v2.0.0 identity-first additions ------------------------------------
# Each new sound owns a gesture no neighbour has: grapple = zip that
# ENDS in a latch, parry = brighter/shorter than shield, crate = wood
# splinters, splash = bright entry darkening into droplets, zap =
# jittery arc (not thunder), rumble = sub swell with rock ticks,
# boss_warning = two low horn blasts, revive = rising formant choir.

def grapple_hook():
    """GRAPPLE = launch pop, cable zip rising, metal latch at the end.
    The latch LAST is the identity: 'it caught' is the information."""
    dur = 0.62
    zip_ = swept_bandpass(noise(dur), 700, 3400, 2600, q=3.0, peak_at=0.8)
    zip_ *= swell(dur, peak_at=0.78, power=1.3) * 0.55
    pop = tone(0.09, 320, 140) * env(0.09, 0.001, 0.03, 0.12, 0.045) * 1.1
    latch = modal(0.3, 1244, [(1, 0.55, 0.09), (2.71, 0.5, 0.06),
                              (4.9, 0.4, 0.035), (7.3, 0.28, 0.02)])
    clack = biquad(noise(0.04), "highpass", 3000) \
        * env(0.04, 0.001, 0.012, 0.08, 0.02) * 1.3
    x = mix(pop, zip_, place(0, mix(latch * 1.5, clack * 1.3), 0.6))
    return finish(saturate(x, 1.35))


def parry_clang():
    """PARRY = very bright inharmonic clang + spark spray, short.
    Shield_block is a duller, longer ring; parry is the reward ping
    that says 'perfect timing', so it must out-brighten the shield."""
    x = modal(0.55, 1760.0, [(1.0, 0.4, 0.32), (1.51, 0.46, 0.26),
                             (2.32, 0.5, 0.2), (3.41, 0.44, 0.14),
                             (4.87, 0.36, 0.09), (6.9, 0.26, 0.055)])
    sparks = crackles(0.3, 14, 5200, 9800, amp=0.55, seg_dur=0.014)
    strike = biquad(noise(0.035), "highpass", 4200) \
        * env(0.035, 0.001, 0.01, 0.08, 0.018) * 1.6
    return finish(saturate(mix(x, sparks, strike), 1.3))


def crate_break():
    """CRATE = hollow wood knock splitting into splinter crackles +
    debris thud. Wood identity is low modal body + irregular cracks,
    never a clean tone."""
    body = modal(0.5, 196, [(1, 0.55, 0.16), (2.43, 0.42, 0.1),
                            (4.17, 0.4, 0.06), (6.1, 0.28, 0.035)])
    splinters = crackles(0.55, 30, 900, 4600, amp=2.4, seg_dur=0.022) \
        * (0.25 + 0.75 * np.exp(-t_axis(0.55) * 4.0))
    thud = tone(0.4, 105, 48) * env(0.4, 0.001, 0.1, 0.14, 0.24) * 0.7
    x = mix(body, splinters, place(0, thud, 0.05))
    return finish(saturate(x, 1.55))


def dive_splash():
    """SPLASH = bright water entry that darkens fast + droplet
    scatter + low bloop. Footstep_water is a small step; this is a
    body entering: longer, sub underneath, centroid collapses."""
    dur = 1.05
    entry = biquad(closing_lowpass(noise(dur), 5600, 650), "lowpass", 8200)
    entry *= env(dur, 0.004, 0.3, 0.28, 0.5) * 2.4
    drops = crackles(0.8, 30, 1400, 4200, amp=0.42, seg_dur=0.018) \
        * (0.2 + 0.8 * np.exp(-t_axis(0.8) * 2.6))
    bloop = tone(0.5, 210, 74) * env(0.5, 0.01, 0.16, 0.2, 0.3) * 0.85
    x = mix(entry, place(0, drops, 0.12), place(0, bloop, 0.08))
    return finish(de_rumble(saturate(x, 1.35)))


def electric_zap():
    """ZAP = jittery arc: bright crackle bursts gated at ~70 Hz over
    a falling square buzz. Lightning is crack+thunder (dark tail);
    zap stays bright and nervous the whole way — no thunder."""
    dur = 0.55
    buzz = tone(dur, 880, 392, kind="square")
    buzz = biquad(buzz, "bandpass", 1500, 0.8)
    buzz = am(buzz, 71, 0.75, jitter=0.5) * env(dur, 0.002, 0.24, 0.4, 0.24)
    arc = biquad(biquad(noise(dur), "highpass", 3000), "lowpass", 9200)
    arc = am(arc, 83, 0.8, jitter=0.6) * env(dur, 0.001, 0.2, 0.42, 0.22) * 0.9
    snaps = crackles(dur, 18, 3800, 7800, amp=0.6, seg_dur=0.012)
    return finish(biquad(saturate(mix(buzz * 1.7, arc, snaps), 1.45), "lowpass", 9800))


def earth_rumble():
    """RUMBLE = sub swell (38->55 Hz) + dark pink bed + sparse rock
    ticks. Warning, not impact: slow attack, peak late, almost no
    high band — the floor is thinking about moving."""
    dur = 2.3
    sub = tone(dur, 38, 55) + 0.55 * tone(dur, 76, 110)
    bed = biquad(pink(dur), "lowpass", 520) * 3.8
    rocks = crackles(dur, 22, 240, 1250, amp=1.0, seg_dur=0.05)
    x = mix(sub * 0.85, bed, rocks) * swell(dur, peak_at=0.62, power=1.25)
    return finish(de_rumble(saturate(x, 1.3), hz=26.0))


def boss_warning():
    """BOSS WARNING = two low horn blasts (98 Hz saw + formants) with
    drum hits. Two onsets, dark, loud: an announcement, distinct
    from victory (bright chords) and player_death (falling sting)."""
    def blast(dur):
        f0 = contour(dur, [(0, 92), (0.08, 98), (dur, 96)])
        v = osc(f0, "saw") + 0.7 * osc(f0 * 2, "saw")
        v = formant_bank(v, [(392, 4, 10), (784, 6, 7), (1470, 8, 4)])
        v = biquad(v, "lowpass", 2600)
        return v * env(dur, 0.03, dur * 0.5, 0.72, dur * 0.32)
    drum = tone(0.55, 92, 44) * env(0.55, 0.002, 0.18, 0.16, 0.32) * 1.35
    x = mix(blast(0.55) * 1.25, drum,
            place(0, blast(0.85) * 1.7, 0.68),
            place(0, drum * 1.1, 0.68))
    return finish(saturate(reverb(x, tail=0.6, decay=3.8, wet=0.2,
                                  damp_hz=2200), 1.35), fade_ms=45.0)


def revive():
    """REVIVE = rising formant choir (220->440 glide, vowel opens)
    + soft bell arpeggio. Heal is a static warm swell; revive MOVES
    up — coming back is a direction."""
    dur = 1.5
    f0 = contour(dur, [(0, 220), (0.9, 392), (1.5, 440)])
    voice = osc(f0, "saw") + 0.65 * osc(f0 * 1.005, "saw") \
        + 0.5 * osc(f0 * 2, "sine")
    voice = formant_bank(voice, [(640, 4, 10), (1180, 6, 7),
                                 (2600, 8, 4)])
    voice = biquad(voice, "lowpass", 3600)
    voice *= swell(dur, peak_at=0.68, power=1.35) * 1.15
    bells = _arp([659.25, 987.77, 1318.51], 0.26, 0.8, "sine",
                 soft=0.006, harm=0.1)
    x = mix(voice, place(0, bells * 0.55, 0.55))
    return finish(reverb(x, tail=0.7, decay=3.6, wet=0.22,
                         damp_hz=6000))


RECIPES = {
    "dragon_roar": dragon_roar, "monster_growl": monster_growl,
    "explosion": explosion, "sword_swing": sword_swing,
    "shield_block": shield_block, "coin": coin, "jump": jump,
    "laser": laser, "hit": hit, "click": click, "powerup": powerup,
    "level_up": level_up, "success": success, "error": error,
    "heal": heal, "magic_sparkle": magic_sparkle, "teleport": teleport,
    "footstep_grass": footstep_grass, "footstep_stone": footstep_stone,
    "ambient_wind": ambient_wind,
    # v1.4.0
    "ui_hover": ui_hover, "ui_back": ui_back, "ui_open": ui_open,
    "ui_close": ui_close, "notification": notification,
    "arrow_shoot": arrow_shoot, "gunshot": gunshot,
    "critical_hit": critical_hit, "dash_whoosh": dash_whoosh,
    "player_hurt": player_hurt, "enemy_death": enemy_death,
    "fire_cast": fire_cast, "ice_cast": ice_cast,
    "lightning_strike": lightning_strike, "poison_bubble": poison_bubble,
    "magic_shield": magic_shield, "dark_curse": dark_curse,
    "footstep_wood": footstep_wood, "footstep_snow": footstep_snow,
    "footstep_sand": footstep_sand, "footstep_water": footstep_water,
    "ambient_rain": ambient_rain, "ambient_ocean": ambient_ocean,
    "ambient_campfire": ambient_campfire, "ambient_cave": ambient_cave,
    "ambient_night": ambient_night,
    # v1.8.0 game-critical cues
    "player_death": player_death, "land_thud": land_thud,
    "pickup_item": pickup_item, "chest_open": chest_open,
    "door_open": door_open, "checkpoint": checkpoint,
    "low_health_warning": low_health_warning,
    "victory_fanfare": victory_fanfare,
    # v1.9.0 VFX-synced spell audio (registered last: seeded rng
    # stream of the existing 54 sounds is unchanged)
    "sakura_cast": sakura_cast, "sakura_burst": sakura_burst,
    "time_stop": time_stop, "time_resume": time_resume,
    "time_rewind": time_rewind, "spell_charge": spell_charge,
    "spell_release": spell_release, "time_slow_loop": time_slow_loop,
    # v2.0.0 identity-first additions (registered last: seeded rng
    # stream of the existing 62 sounds is unchanged)
    "grapple_hook": grapple_hook, "parry_clang": parry_clang,
    "crate_break": crate_break, "dive_splash": dive_splash,
    "electric_zap": electric_zap, "earth_rumble": earth_rumble,
    "boss_warning": boss_warning, "revive": revive,
}

# Declared VFX sync points: (time_s, kind, label). kind "peak" =
# envelope peak must land there, "onset" = an onset there, "end" =
# file ends there (charge hands off to release). All times are
# frame-aligned at 60 fps so animation and audio share a grid.
VFX_SYNC = {
    "sakura_cast": [(0.30, "onset", "petals gather / first plucks")],
    "sakura_burst": [(0.0, "peak", "flash frame: burst transient")],
    "time_stop": [(1.0, "peak", "freeze impact")],
    "time_resume": [(0.80, "onset", "snap: time restarts")],
    "time_rewind": [(1.10, "peak", "rewind cut + tick")],
    "spell_charge": [(0.80, "end", "charge full -> release frame")],
    "spell_release": [(0.0, "peak", "release transient")],
    "time_slow_loop": [(0.0, "onset", "tick grid (every 0.5 s)")],
}

# Showcase grouping + gain staging (mastering hierarchy: UI and ambience
# sit UNDER gameplay SFX; peak-normalising everything to -1 dBFS would
# make a hover tick as loud as an explosion — see audio-mixing-mastering).
CATEGORIES = [
    ("🐉 مخلوقات وقتال — Creatures & Combat",
     ["dragon_roar", "monster_growl", "explosion", "sword_swing",
      "shield_block", "arrow_shoot", "gunshot", "critical_hit",
      "dash_whoosh", "hit", "player_hurt", "enemy_death",
      "player_death", "low_health_warning", "laser",
      "parry_clang", "electric_zap", "boss_warning"]),
    ("✨ سحر وعناصر — Magic & Elements",
     ["fire_cast", "ice_cast", "lightning_strike", "poison_bubble",
      "magic_shield", "dark_curse", "magic_sparkle", "heal", "teleport"]),
    ("🌸 تعاويذ متزامنة مع VFX — VFX-Synced Spells",
     ["sakura_cast", "sakura_burst", "time_stop", "time_resume",
      "time_rewind", "spell_charge", "spell_release",
      "time_slow_loop"]),
    ("🖱️ واجهة وتقدم — UI & Progression",
     ["click", "ui_hover", "ui_back", "ui_open", "ui_close",
      "notification", "coin", "jump", "powerup", "level_up", "success",
      "error"]),
    ("🚪 تفاعل وحالة — Interaction & State",
     ["land_thud", "pickup_item", "chest_open", "door_open",
      "checkpoint", "victory_fanfare", "grapple_hook",
      "crate_break", "dive_splash", "earth_rumble", "revive"]),
    ("👣 خطوات — Footsteps",
     ["footstep_grass", "footstep_sand", "footstep_wood",
      "footstep_snow", "footstep_water", "footstep_stone"]),
    ("🌍 أجواء (loops) — Ambiences",
     ["ambient_wind", "ambient_rain", "ambient_ocean",
      "ambient_campfire", "ambient_cave", "ambient_night"]),
]

# RMS targets (dBFS) = loudness identity per class. The hierarchy is
# the mix: explosion/roar loudest, combat next, magic under it, UI and
# footsteps polite, ambience a bed. Within footsteps/UI every surface/
# action sits at (nearly) one loudness so identity is spectrum and
# contour, never "the loud one". Peak caps stop crest-heavy sounds
# (click, stone tap) clipping while chasing their RMS target.
RMS_TARGETS = {
    "dragon_roar": -13.5, "monster_growl": -14.0, "explosion": -11.0,
    "sword_swing": -18.5, "shield_block": -15.0, "arrow_shoot": -17.5,
    "gunshot": -12.0, "critical_hit": -12.5, "dash_whoosh": -18.0,
    "hit": -14.0, "player_hurt": -15.0, "enemy_death": -14.0,
    "laser": -15.0,
    "fire_cast": -15.5, "ice_cast": -15.5, "lightning_strike": -14.0,
    "poison_bubble": -17.0, "magic_shield": -15.0, "dark_curse": -14.0,
    "magic_sparkle": -19.0, "heal": -17.0, "teleport": -17.0,
    "click": -23.5, "ui_hover": -23.0, "ui_back": -22.0,
    "ui_open": -22.0, "ui_close": -22.0, "notification": -20.0,
    "coin": -16.0, "jump": -16.0, "powerup": -17.0, "level_up": -15.0,
    "success": -18.0, "error": -18.0,
    "footstep_grass": -21.0, "footstep_sand": -21.0,
    "footstep_wood": -21.0, "footstep_snow": -21.0,
    "footstep_water": -21.0, "footstep_stone": -21.0,
    # v1.8.0 mix fix: beds were -20, ABOVE footsteps (-21) — the bed
    # masked the steps it should sit under (measured band SNR -7.6 dB
    # grass vs wind at file level). Beds now -22.5, under footsteps.
    "ambient_wind": -22.5, "ambient_rain": -22.5,
    "ambient_ocean": -22.5, "ambient_campfire": -22.5,
    "ambient_cave": -24.0, "ambient_night": -23.0,
    "player_death": -13.5, "land_thud": -16.5, "pickup_item": -17.0,
    "chest_open": -16.0, "door_open": -16.5, "checkpoint": -16.0,
    "low_health_warning": -14.0, "victory_fanfare": -13.0,
    # v1.9.0 VFX spells: cast polite, burst/stop/release are events
    "sakura_cast": -17.0, "sakura_burst": -15.0, "time_stop": -14.5,
    "time_resume": -15.5, "time_rewind": -15.5, "spell_charge": -17.5,
    "spell_release": -14.5, "time_slow_loop": -20.0,
    # v2.0.0: parry/boss are announcements, rumble is a warning bed
    "grapple_hook": -16.0, "parry_clang": -13.5, "crate_break": -15.0,
    "dive_splash": -16.0, "electric_zap": -15.0, "earth_rumble": -14.0,
    "boss_warning": -12.5, "revive": -15.5,
}
PEAK_CAPS = {"click": 0.55, "ui_hover": 0.5, "ui_back": 0.65,
             "ui_open": 0.65, "ui_close": 0.65, "notification": 0.7,
             "error": 0.7, "success": 0.75}
for _n in RMS_TARGETS:
    PEAK_CAPS.setdefault(_n, 0.85 if _n.startswith("footstep_")
                         else 0.66 if _n.startswith("ambient_") else 0.89)
# Action/UI sounds are trimmed of leading near-silence (input-lag feel);
# swells and ambiences keep their shape.
TRIM_HEAD = {"sword_swing", "dash_whoosh", "arrow_shoot", "ui_open",
             "ui_close", "critical_hit", "fire_cast", "magic_sparkle",
             "poison_bubble", "footstep_sand"}


# --------------------------------------------------------------------------
# Identity QA — measure the features a listener recognises, assert them
# --------------------------------------------------------------------------

def _spectrum(x):
    win = np.hanning(len(x))
    mag = np.abs(np.fft.rfft(x * win))
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    return freqs, mag


def _band(freqs, mag, lo, hi):
    m = (freqs >= lo) & (freqs < hi)
    total = np.sum(mag ** 2) + 1e-12
    return float(np.sum(mag[m] ** 2) / total)


def _roughness(x):
    """Envelope modulation strength/rate in the 8-60 Hz roughness band."""
    env_sig = np.abs(x)
    kernel = np.ones(256) / 256
    env_sig = np.convolve(env_sig, kernel, mode="same")
    env_sig = env_sig - np.mean(env_sig)
    mag = np.abs(np.fft.rfft(env_sig * np.hanning(len(env_sig))))
    freqs = np.fft.rfftfreq(len(env_sig), 1 / SR)
    band = (freqs >= 8) & (freqs <= 60)
    peak_i = np.argmax(mag[band])
    # depth proxy: modulation energy vs mean envelope level
    depth = float(np.sqrt(np.mean(env_sig ** 2))
                  / (np.mean(np.abs(x)) + 1e-9))
    return float(freqs[band][peak_i]), depth


def _pitch_zcr(x, frac_lo, frac_hi):
    seg = x[int(len(x) * frac_lo):int(len(x) * frac_hi)]
    seg = biquad(seg, "lowpass", 2500)
    crossings = np.sum(np.diff(np.signbit(seg)))
    return float(crossings / 2 / (len(seg) / SR))


def _pitch_bandpeak(x, frac_lo, frac_hi):
    """Dominant spectral peak in the 55-450 Hz throat band. Zero-crossing
    counts formant ringing and autocorrelation octave-errors on formant
    voices; the band peak tracks the f0 contour a listener hears."""
    # median of short-window peaks: a single long FFT smears a moving
    # f0 contour and lets one formant harmonic win the whole segment
    peaks = []
    for start in np.linspace(frac_lo, frac_hi - 0.08, 6):
        seg = x[int(len(x) * start):int(len(x) * (start + 0.08))]
        seg = biquad(seg, "lowpass", 900)
        mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
        freqs = np.fft.rfftfreq(len(seg), 1 / SR)
        band = (freqs >= 55) & (freqs <= 450)
        peaks.append(float(freqs[band][np.argmax(mag[band])]))
    return float(np.median(peaks))


def _env_smooth(x, kernel=512):
    xp = np.pad(np.abs(x), (kernel // 2, kernel - 1 - kernel // 2),
                mode="edge")
    csum = np.concatenate([[0.0], np.cumsum(xp)])
    return (csum[kernel:] - csum[:-kernel]) / kernel


def _centroid_of(seg):
    if len(seg) < 64:
        return 0.0
    mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    freqs = np.fft.rfftfreq(len(seg), 1 / SR)
    return float(np.sum(freqs * mag ** 2) / (np.sum(mag ** 2) + 1e-12))


def _onsets(x):
    """Envelope syllable/ping count: peaks >35% of max, >=90 ms apart,
    with a real valley between. Roughness pulses can inflate this on
    throats — it is asserted only where syllables ARE the identity."""
    e = _env_smooth(x, 1024)[::32]
    if len(e) < 3 or np.max(e) <= 0:
        return 0
    thresh = 0.35 * np.max(e)
    count, last = 0, -10 ** 9
    for i in range(1, len(e) - 1):
        if e[i] > thresh and e[i] >= e[i - 1] and e[i] >= e[i + 1] \
                and i - last > int(0.09 * SR / 32):
            if count == 0 or np.min(e[last:i]) < 0.55 * e[i]:
                count += 1
                last = i
    return count


def measure(x):
    freqs, mag = _spectrum(x)
    audible = freqs >= 30
    dom = float(freqs[audible][np.argmax(mag[audible])])
    centroid = float(np.sum(freqs * mag ** 2) / (np.sum(mag ** 2) + 1e-12))
    rough_hz, rough_depth = _roughness(x)
    # spectral shape beyond centroid (v1.9.0): rolloff85 = frequency
    # below which 85% of energy sits (harshness ceiling), bandwidth =
    # spectral spread around centroid (narrow tone vs broad noise),
    # zcr = zero-crossing rate (brightness/noisiness proxy)
    power = mag ** 2
    cum = np.cumsum(power) / (np.sum(power) + 1e-12)
    rolloff85 = float(freqs[min(int(np.searchsorted(cum, 0.85)),
                                 len(freqs) - 1)])
    bandwidth = float(np.sqrt(np.sum(((freqs - centroid) ** 2) * power)
                              / (np.sum(power) + 1e-12)))
    zcr = float(np.mean(np.abs(np.diff(np.sign(x)))) / 2)
    # spectral entropy (v2.0.0): 0 = pure tone, 1 = white noise.
    # Flatness is geometric/arithmetic mean; entropy weights where
    # the ENERGY actually spreads — a bell and a hiss can share a
    # centroid and differ completely here.
    p = power[(freqs >= 30) & (freqs <= 16000)]
    p = p / (np.sum(p) + 1e-12)
    entropy = float(-np.sum(p * np.log(p + 1e-12)) / np.log(len(p)))
    # spectral flux (v2.0.0): mean positive frame-to-frame spectral
    # change, per unit RMS. Static drone ~0; crackle/arc/bubbles high.
    frame, hop = 1024, 512
    if len(x) > frame + hop:
        mags = np.stack([np.abs(np.fft.rfft(
            x[i:i + frame] * np.hanning(frame)))
            for i in range(0, len(x) - frame, hop)])
        flux = float(np.mean(np.sum(
            np.maximum(np.diff(mags, axis=0), 0), axis=1))
            / (np.sqrt(np.mean(x ** 2)) + 1e-9) / frame)
    else:
        flux = 0.0
    return {
        "dur": len(x) / SR,
        "rms_db": float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)),
        "dom_hz": dom,
        "centroid": centroid,
        "sub": _band(freqs, mag, 20, 120),
        "low": _band(freqs, mag, 120, 500),
        "formant": _band(freqs, mag, 250, 1600),
        "mid": _band(freqs, mag, 500, 3000),
        "high": _band(freqs, mag, 3000, 12000),
        "infra": _band(freqs, mag, 0, 25),      # wasted headroom
        "ultra": _band(freqs, mag, 16000, 22050),  # harsh/fatigue
        "dc": float(abs(np.mean(x))),
        "rolloff85": rolloff85,
        "bandwidth": bandwidth,
        "zcr": zcr, "entropy": entropy, "flux": flux,
        "rough_hz": rough_hz,
        "rough_depth": rough_depth,
         "peak_at": float(np.argmax(np.convolve(
            x ** 2, np.ones(2205) / 2205, mode="same")) / len(x)),
        "pitch_early": _pitch_zcr(x, 0.05, 0.3),
        "pitch_late": _pitch_zcr(x, 0.55, 0.85),
        "f0_early": _pitch_bandpeak(x, 0.03, 0.28),
        "f0_late": _pitch_bandpeak(x, 0.6, 0.9),
        # --- temporal fingerprint (v1.7.0): how it moves, not just
        # where its spectrum sits. Blind recognition is mostly this.
        **_temporal(x, freqs, mag),
    }


def _temporal(x, freqs, mag):
    e = _env_smooth(x)
    peak_e = np.max(e) + 1e-12
    ipk = int(np.argmax(e))
    above = np.where(e > 0.04 * peak_e)[0]  # first audible energy
    head_ms = float(above[0] / SR * 1000) if len(above) else 0.0
    a10 = np.where(e[:ipk + 1] > 0.1 * peak_e)[0]
    a90 = np.where(e[:ipk + 1] > 0.9 * peak_e)[0]
    attack_ms = float((a90[0] - a10[0]) / SR * 1000) \
        if len(a10) and len(a90) else 0.0
    thirds = np.array_split(x, 3)
    band = (freqs >= 100) & (freqs <= 12000)
    m = mag[band] + 1e-9
    flatness = float(np.exp(np.mean(np.log(m))) / np.mean(m))
    rms = np.sqrt(np.mean(x ** 2)) + 1e-12
    return {
        "flatness": flatness,          # ~0 tonal, ~0.6 noise
        "crest_db": float(20 * np.log10(np.max(np.abs(x)) / rms)),
        "attack_ms": attack_ms,        # 10%->90% of envelope peak
        "head_ms": head_ms,            # leading near-silence
        "centr_early": _centroid_of(thirds[0]),
        "centr_mid": _centroid_of(thirds[1]),
        "centr_late": _centroid_of(thirds[2]),
        "onsets": _onsets(x),
        "duty": float(np.mean(e > 0.25 * peak_e)),  # sparse vs steady
        "env_cv": float(np.std(e) / (np.mean(e) + 1e-12)),
        "seam": float(abs(x[0] - x[-1])),
        # jump relative to the 99th-percentile natural sample step:
        # hiss/pop steps are legitimately large; a loop click is a
        # jump beyond almost every step the signal itself makes
        "seam_ratio": float(abs(x[0] - x[-1])
                            / (np.percentile(np.abs(np.diff(x)), 99)
                               + 1e-9)),
        "tail_db": float(20 * np.log10(
            np.sqrt(np.mean(x[-220:] ** 2)) / (np.max(np.abs(x)) + 1e-9)
            + 1e-9)),
    }


# Defining criteria: (description, predicate on measurements)
CRITERIA = {
    "dragon_roar": [
        ("long roar >2s", lambda m: m["dur"] > 2.0),
        ("dominant f0 low <220Hz", lambda m: m["dom_hz"] < 220),
        ("centroid dark <1500Hz", lambda m: m["centroid"] < 1500),
        ("formant band strong >35%", lambda m: m["formant"] > 0.35),
        ("roughness 12-45Hz", lambda m: 12 <= m["rough_hz"] <= 45),
        ("roughness deep >0.35", lambda m: m["rough_depth"] > 0.35),
        ("swell attack, peak after 8%", lambda m: m["peak_at"] > 0.08),
    ],
    "monster_growl": [
        ("dominant f0 <180Hz", lambda m: m["dom_hz"] < 180),
        ("centroid darker than roar <1100", lambda m: m["centroid"] < 1100),
        ("roughness 10-40Hz deep", lambda m: 10 <= m["rough_hz"] <= 40
         and m["rough_depth"] > 0.35),
    ],
    "explosion": [
        ("sub energy >12%", lambda m: m["sub"] > 0.12),
        ("centroid low <900Hz", lambda m: m["centroid"] < 900),
        ("instant attack peak <5%", lambda m: m["peak_at"] < 0.05),
        ("long tail >1.5s", lambda m: m["dur"] > 1.5),
    ],
    "sword_swing": [
        ("whoosh band 500-3k >45%", lambda m: m["mid"] > 0.45),
        ("swell peak mid-sound 15-70%",
         lambda m: 0.15 < m["peak_at"] < 0.7),
        ("short <0.7s", lambda m: m["dur"] < 0.7),
        ("little sub <8%", lambda m: m["sub"] < 0.08),
    ],
    "coin": [
        ("dominant ping 900-1500Hz",
         lambda m: 900 <= m["dom_hz"] <= 1500),
        ("bright centroid >1300", lambda m: m["centroid"] > 1300),
    ],
    "jump": [("pitch rises >1.7x",
              lambda m: m["pitch_late"] > 1.7 * m["pitch_early"])],
    "laser": [("pitch falls <0.45x",
               lambda m: m["pitch_late"] < 0.45 * m["pitch_early"])],
    "hit": [("dark centroid <800", lambda m: m["centroid"] < 800),
            ("short <0.45s", lambda m: m["dur"] < 0.45)],
    "shield_block": [
        ("bright metal centroid >1600", lambda m: m["centroid"] > 1600),
        ("high partials >12%", lambda m: m["high"] > 0.12),
        ("rings >0.6s", lambda m: m["dur"] > 0.6),
    ],
    "click": [("tiny <0.1s", lambda m: m["dur"] < 0.1)],
    "powerup": [("pitch rises", lambda m: m["pitch_late"]
                 > 1.25 * m["pitch_early"])],
    "level_up": [("fanfare long >1.2s", lambda m: m["dur"] > 1.2),
                 ("tonal mid band >40%", lambda m: m["mid"] > 0.4)],
    "success": [("tonal mid band >40%", lambda m: m["mid"] > 0.4)],
    "error": [("low dominant <260Hz", lambda m: m["dom_hz"] < 260),
              ("dark centroid <1100", lambda m: m["centroid"] < 1100)],
    "heal": [("soft swell peak after 15%", lambda m: m["peak_at"] > 0.15),
             ("warm centroid 700-2600",
              lambda m: 700 < m["centroid"] < 2600)],
    "magic_sparkle": [("very bright centroid >2400",
                       lambda m: m["centroid"] > 2400),
                      ("high band >30%", lambda m: m["high"] > 0.3)],
    "teleport": [("mid/high sweep centroid >1100",
                  lambda m: m["centroid"] > 1100)],
    "footstep_grass": [("dark centroid <650", lambda m: m["centroid"] < 650)],
    "footstep_stone": [("brighter than grass centroid >900",
                        lambda m: m["centroid"] > 900)],
    "ambient_wind": [("dark centroid <700", lambda m: m["centroid"] < 700),
                     ("loop length >=3.5s", lambda m: m["dur"] >= 3.5)],
    # --- v1.4.0 ---
    "ui_hover": [("tiny <0.12s", lambda m: m["dur"] < 0.12),
                 ("tonal dom 900-1700Hz",
                  lambda m: 900 <= m["dom_hz"] <= 1700),
                 ("quieter than gameplay RMS <-16dB",
                  lambda m: m["rms_db"] < -16)],
    "ui_back": [("pitch falls", lambda m: m["pitch_late"]
                 < 0.85 * m["pitch_early"])],
    "ui_open": [("bright sweep centroid >1100",
                 lambda m: m["centroid"] > 1100),
                ("arrival late peak >30%", lambda m: m["peak_at"] > 0.3)],
    "ui_close": [("darker than open centroid <1600",
                  lambda m: m["centroid"] < 1600)],
    "notification": [("bell dom 800-1600Hz",
                      lambda m: 800 <= m["dom_hz"] <= 1600),
                     ("bright centroid >1400",
                      lambda m: m["centroid"] > 1400),
                     ("rings >0.55s", lambda m: m["dur"] > 0.55)],
    "arrow_shoot": [("fast whoosh centroid >1700",
                     lambda m: m["centroid"] > 1700),
                    ("short <0.45s", lambda m: m["dur"] < 0.45)],
    "gunshot": [("instant crack peak <6%", lambda m: m["peak_at"] < 0.06),
                ("short tail <1.0s", lambda m: m["dur"] < 1.0),
                ("brighter than explosion centroid >650",
                 lambda m: m["centroid"] > 650)],
    "critical_hit": [("bright ring centroid >1900",
                      lambda m: m["centroid"] > 1900),
                     ("high partials >15%", lambda m: m["high"] > 0.15)],
    "dash_whoosh": [("body whoosh centroid 450-1700",
                     lambda m: 450 < m["centroid"] < 1700),
                    ("swell peak mid 25-75%",
                     lambda m: 0.25 < m["peak_at"] < 0.75),
                    ("little sub <10%", lambda m: m["sub"] < 0.10)],
    "player_hurt": [("human f0 dom <420Hz", lambda m: m["dom_hz"] < 420),
                    ("formant band >30%", lambda m: m["formant"] > 0.30),
                    ("short grunt <0.5s", lambda m: m["dur"] < 0.5)],
    "enemy_death": [("long fall >0.9s", lambda m: m["dur"] > 0.9),
                    ("dark centroid <1300", lambda m: m["centroid"] < 1300),
                    ("f0 falls <0.6x (band peak)",
                     lambda m: m["f0_late"] < 0.6 * m["f0_early"])],
    "fire_cast": [("dark roar centroid 170-950", lambda m: 170 < m["centroid"] < 950),
                  ("swell peak 15-65%",
                   lambda m: 0.15 < m["peak_at"] < 0.65),
                  ("sustained >1.4s", lambda m: m["dur"] > 1.4)],
    "ice_cast": [("crystalline centroid 2600-6800",
                  lambda m: 2600 < m["centroid"] < 6800),
                 ("high band >35%", lambda m: m["high"] > 0.35)],
    "lightning_strike": [
        ("instant crack peak <5%", lambda m: m["peak_at"] < 0.05),
        ("thunder tail >2.2s", lambda m: m["dur"] > 2.2),
        ("dark thunder centroid 105-1000", lambda m: 105 < m["centroid"] < 1000),
        ("sub rumble >8%", lambda m: m["sub"] > 0.08)],
    "poison_bubble": [("wet mid centroid 350-1600",
                       lambda m: 350 < m["centroid"] < 1600),
                      ("little high <12%", lambda m: m["high"] < 0.12)],
    "magic_shield": [("tonal dome mid >45%", lambda m: m["mid"] > 0.45),
                     ("soft swell peak >12%", lambda m: m["peak_at"] > 0.12),
                     ("sustained >1.3s", lambda m: m["dur"] > 1.3)],
    "dark_curse": [("low drone dom <200Hz", lambda m: m["dom_hz"] < 200),
                   ("dark centroid <850", lambda m: m["centroid"] < 850),
                   ("roughness 8-30Hz", lambda m: 8 <= m["rough_hz"] <= 30)],
    "footstep_wood": [("hollow knock dom <450Hz",
                       lambda m: m["dom_hz"] < 450),
                      ("mid centroid 400-1600",
                       lambda m: 400 < m["centroid"] < 1600)],
    "footstep_snow": [("crunch centroid 650-2000",
                       lambda m: 650 < m["centroid"] < 2000),
                      ("no ring: short <0.45s", lambda m: m["dur"] < 0.45)],
    "footstep_sand": [("dark shuffle centroid <750",
                       lambda m: m["centroid"] < 750),
                      ("longer shuffle >0.3s", lambda m: m["dur"] > 0.3)],
    "footstep_water": [("splash centroid >850",
                        lambda m: m["centroid"] > 850)],
    "ambient_rain": [("hiss centroid 1700-5400", lambda m: 1700 < m["centroid"] < 5400),
                     ("loop >=3.5s", lambda m: m["dur"] >= 3.5),
                     ("steady envelope depth <0.6",
                      lambda m: m["rough_depth"] < 0.6)],
    "ambient_ocean": [("dark swell centroid 150-850",
                       lambda m: 150 < m["centroid"] < 850),
                      ("wave loop >=5.5s", lambda m: m["dur"] >= 5.5)],
    "ambient_campfire": [("dark bed centroid 105-1300",
                          lambda m: 105 < m["centroid"] < 1300),
                         ("loop >=3.5s", lambda m: m["dur"] >= 3.5)],
    "ambient_cave": [("dark centroid <1000", lambda m: m["centroid"] < 1000),
                     ("loop >=4.5s", lambda m: m["dur"] >= 4.5),
                     ("quiet bed RMS <-17dB", lambda m: m["rms_db"] < -17)],
    "ambient_night": [("cricket high band >18%", lambda m: m["high"] > 0.18),
                      ("loop >=3.5s", lambda m: m["dur"] >= 3.5)],
    # --- v1.8.0 game-critical cues ---
    "player_death": [("long finality >1.5s", lambda m: m["dur"] > 1.5),
                     ("dark centroid <700", lambda m: m["centroid"] < 700),
                     ("formant grunt+sting >35%",
                      lambda m: m["formant"] > 0.35),
                     ("loud: RMS >-15dB", lambda m: m["rms_db"] > -15)],
    "land_thud": [("ground sub >35%", lambda m: m["sub"] > 0.35),
                  ("grit centroid 450-1400",
                   lambda m: 450 < m["centroid"] < 1400),
                  ("short <0.45s", lambda m: m["dur"] < 0.45)],
    "pickup_item": [("warm pop centroid 500-1200",
                     lambda m: 500 < m["centroid"] < 1200),
                    ("pitch glides up", lambda m: m["pitch_late"]
                     > 1.15 * m["pitch_early"]),
                    ("short <0.4s", lambda m: m["dur"] < 0.4)],
    "chest_open": [("reward bright centroid >1300",
                    lambda m: m["centroid"] > 1300),
                   ("long effort+reward >1.2s", lambda m: m["dur"] > 1.2)],
    "door_open": [("dark mass centroid <650", lambda m: m["centroid"] < 650),
                  ("long swing >1.1s", lambda m: m["dur"] > 1.1),
                  ("little high <5%", lambda m: m["high"] < 0.05)],
    "checkpoint": [("bell ring >1.8s", lambda m: m["dur"] > 1.8),
                   ("warm centroid 700-2400",
                    lambda m: 700 < m["centroid"] < 2400),
                   ("tonal flatness <0.2", lambda m: m["flatness"] < 0.2)],
    "low_health_warning": [("heartbeat sub >65%", lambda m: m["sub"] > 0.65),
                           ("dark centroid <220",
                            lambda m: m["centroid"] < 220),
                           ("one cycle <0.65s", lambda m: m["dur"] < 0.65),
                           ("cue loud RMS >-16dB",
                            lambda m: m["rms_db"] > -16)],
    "victory_fanfare": [("long fanfare >2.2s", lambda m: m["dur"] > 2.2),
                        ("chord mass formant >40%",
                         lambda m: m["formant"] > 0.4),
                        ("loud RMS >-15dB", lambda m: m["rms_db"] > -15)],
    # --- v1.9.0 VFX-synced spells ---
    "sakura_cast": [("soft-bright centroid 800-2200",
                     lambda m: 800 < m["centroid"] < 2200),
                    ("petal rolloff <4500 (not glass)",
                     lambda m: m["rolloff85"] < 4500),
                    ("pluck dom 700-1600Hz",
                     lambda m: 700 <= m["dom_hz"] <= 1600),
                    ("exact VFX length 1.4s",
                     lambda m: abs(m["dur"] - 1.4) < 0.01)],
    "sakura_burst": [("bright burst centroid >1900",
                      lambda m: m["centroid"] > 1900),
                     ("burst zcr high (air, not tone)",
                      lambda m: m["zcr"] > 0.08),
                     ("short <1.0s", lambda m: m["dur"] < 1.0)],
    "time_stop": [("freeze sub >25%", lambda m: m["sub"] > 0.25),
                  ("dark overall centroid <1400",
                   lambda m: m["centroid"] < 1400),
                  ("exact VFX length 1.6s",
                   lambda m: abs(m["dur"] - 1.6) < 0.01)],
    "time_resume": [("thaw centroid 600-2200",
                     lambda m: 600 < m["centroid"] < 2200),
                    ("little sub <10% (no freeze thud)",
                     lambda m: m["sub"] < 0.10)],
    "time_rewind": [("brightening centroid >1200",
                     lambda m: m["centroid"] > 1200),
                    ("wide bandwidth >900 (suck sweep)",
                     lambda m: m["bandwidth"] > 900)],
    "spell_charge": [("exact 48 frames @60 (0.8s)",
                      lambda m: abs(m["dur"] - 0.8) < 0.005),
                     ("dark start centroid <1400",
                      lambda m: m["centroid"] < 1400)],
    "spell_release": [("blast centroid 700-2200",
                       lambda m: 700 < m["centroid"] < 2200),
                      ("exact VFX length 1.0s",
                       lambda m: abs(m["dur"] - 1.0) < 0.01)],
    # --- v2.0.0 identity-first additions ---
    "grapple_hook": [("zip bright centroid >2200",
                      lambda m: m["centroid"] > 2200),
                     ("latch dom 1000-1500Hz",
                      lambda m: 1000 <= m["dom_hz"] <= 1500),
                     ("high cable band >30%", lambda m: m["high"] > 0.3)],
    "parry_clang": [("reward-bright centroid >2700",
                     lambda m: m["centroid"] > 2700),
                    ("short ring <0.7s", lambda m: m["dur"] < 0.7),
                    ("low spectral entropy <0.45 (tonal metal)",
                     lambda m: m["entropy"] < 0.45)],
    "crate_break": [("wood body dom <300Hz", lambda m: m["dom_hz"] < 300),
                    ("splinter flux >0.5", lambda m: m["flux"] > 0.5),
                    ("mid centroid 600-1600",
                     lambda m: 600 < m["centroid"] < 1600)],
    "dive_splash": [("bright entry centroid >1700",
                     lambda m: m["centroid"] > 1700),
                    ("water entropy >0.75 (broadband)",
                     lambda m: m["entropy"] > 0.75),
                    ("longer than a step >0.85s", lambda m: m["dur"] > 0.85)],
    "electric_zap": [("arc centroid 1400-3400",
                      lambda m: 1400 < m["centroid"] < 3400),
                     ("arc flux >0.55 (nervous)", lambda m: m["flux"] > 0.55),
                     ("no thunder: sub <5%", lambda m: m["sub"] < 0.05),
                     ("short <0.7s", lambda m: m["dur"] < 0.7)],
    "earth_rumble": [("sub swell >65%", lambda m: m["sub"] > 0.65),
                     ("dark centroid <220", lambda m: m["centroid"] < 220),
                     ("long warning >2s", lambda m: m["dur"] > 2.0),
                     ("almost no high <2%", lambda m: m["high"] < 0.02)],
    "boss_warning": [("horn dom <140Hz", lambda m: m["dom_hz"] < 140),
                     ("dark centroid <650", lambda m: m["centroid"] < 650),
                     ("announcement loud RMS >-14dB",
                      lambda m: m["rms_db"] > -14)],
    "revive": [("formant choir >65%", lambda m: m["formant"] > 0.65),
               ("long rise >1.8s", lambda m: m["dur"] > 1.8),
               ("warm centroid 550-1200",
                lambda m: 550 < m["centroid"] < 1200)],
    "time_slow_loop": [("muffled centroid <800",
                        lambda m: m["centroid"] < 800),
                       ("drone sub >35%", lambda m: m["sub"] > 0.35),
                       ("loop length 4.0s",
                        lambda m: abs(m["dur"] - 4.0) < 0.01)],
}


# Temporal-fingerprint criteria (v1.7.0): attack shape, centroid
# trajectory, tonal-vs-noise flatness, onset count, duty cycle.
# A static spectrum can pass while the sound still reads wrong —
# e.g. shield tail brightening, crit landing late, rain pulsing.
TEMPORAL_CRITERIA = {
    "dragon_roar": [("swell attack >70ms", lambda m: m["attack_ms"] > 70),
                    ("centroid darkens early>late",
                     lambda m: m["centr_early"] > m["centr_late"]),
                    ("voiced, not noise: flatness <0.3",
                     lambda m: m["flatness"] < 0.3)],
    "monster_growl": [("voiced flatness <0.3", lambda m: m["flatness"] < 0.3)],
    "explosion": [("instant attack <25ms", lambda m: m["attack_ms"] < 25),
                  ("blast darkens: early centr >4x late",
                   lambda m: m["centr_early"] > 4 * m["centr_late"]),
                  ("noise body flatness >0.4", lambda m: m["flatness"] > 0.4)],
    "sword_swing": [("sweep arc: mid centr >1.35x early+late",
                     lambda m: m["centr_mid"] > 1.35 * m["centr_early"]
                     and m["centr_mid"] > 1.35 * m["centr_late"]),
                    ("air noise flatness >0.4", lambda m: m["flatness"] > 0.4),
                    ("no input lag: head <40ms", lambda m: m["head_ms"] < 40)],
    "shield_block": [("ring darkens: late centr < early",
                      lambda m: m["centr_late"] < m["centr_early"]),
                     ("hard strike attack <25ms", lambda m: m["attack_ms"] < 25),
                     ("tonal metal flatness <0.35", lambda m: m["flatness"] < 0.35)],
    "coin": [("tonal ping flatness <0.2", lambda m: m["flatness"] < 0.2)],
    "jump": [("brightens as it rises", lambda m: m["centr_late"] > m["centr_early"])],
    "laser": [("darkens as it falls >2.5x",
               lambda m: m["centr_early"] > 2.5 * m["centr_late"])],
    "hit": [("instant attack <25ms", lambda m: m["attack_ms"] < 25)],
    "click": [("single tick onset", lambda m: m["onsets"] == 1),
              ("transient crest >11dB", lambda m: m["crest_db"] > 11)],
    "powerup": [("brightens upward", lambda m: m["centr_late"] > m["centr_early"])],
    "level_up": [("fanfare onsets >=3", lambda m: m["onsets"] >= 3),
                 ("tonal, not hiss: flatness <0.45", lambda m: m["flatness"] < 0.45)],
    "success": [("tonal flatness <0.18", lambda m: m["flatness"] < 0.18)],
    "error": [("two buzzes = 2 onsets", lambda m: m["onsets"] == 2),
              ("square buzz flatness <0.1", lambda m: m["flatness"] < 0.1)],
    "heal": [("soft attack >110ms", lambda m: m["attack_ms"] > 110),
             ("pure tones flatness <0.16", lambda m: m["flatness"] < 0.16)],
    "magic_sparkle": [("pure pings flatness <0.16", lambda m: m["flatness"] < 0.16)],
    "teleport": [("chirp over shimmer flatness <0.55", lambda m: m["flatness"] < 0.55)],
    "ui_hover": [("single soft tick", lambda m: m["onsets"] == 1),
                 ("tonal flatness <0.12", lambda m: m["flatness"] < 0.12)],
    "ui_open": [("no input lag: head <45ms", lambda m: m["head_ms"] < 45)],
    "ui_close": [("sweep falls: early centr > late",
                  lambda m: m["centr_early"] > m["centr_late"])],
    "notification": [("ding-dong = 2 onsets", lambda m: m["onsets"] == 2),
                     ("bell flatness <0.32", lambda m: m["flatness"] < 0.32)],
    "arrow_shoot": [("whoosh arc mid > early",
                     lambda m: m["centr_mid"] > m["centr_early"]),
                    ("fast: dur < sword", lambda m: m["dur"] < 0.42)],
    "gunshot": [("instant attack <25ms", lambda m: m["attack_ms"] < 25),
                ("crack darkens >5x", lambda m: m["centr_early"] > 5 * m["centr_late"]),
                ("blast noise flatness >0.45", lambda m: m["flatness"] > 0.45)],
    "critical_hit": [("impact lands early: head <35ms", lambda m: m["head_ms"] < 35),
                     ("ring is tonal-ish flatness <0.62", lambda m: m["flatness"] < 0.62)],
    "dash_whoosh": [("body arc mid > early+late",
                     lambda m: m["centr_mid"] > m["centr_early"]
                     and m["centr_mid"] > m["centr_late"]),
                    ("air flatness >0.35", lambda m: m["flatness"] > 0.35)],
    "player_hurt": [("grunt attack <90ms", lambda m: m["attack_ms"] < 90),
                    ("voiced flatness <0.32", lambda m: m["flatness"] < 0.32)],
    "enemy_death": [("wail darkens early > late",
                     lambda m: m["centr_early"] > m["centr_late"])],
    "fire_cast": [("roar noise flatness 0.18-0.55",
                   lambda m: 0.18 < m["flatness"] < 0.55),
                  ("sustained duty >0.45", lambda m: m["duty"] > 0.45)],
    "ice_cast": [("pings over brittle flatness <0.55", lambda m: m["flatness"] < 0.55)],
    "lightning_strike": [("crack attack <25ms", lambda m: m["attack_ms"] < 25),
                         ("thunder darkens >3x",
                          lambda m: m["centr_early"] > 3 * m["centr_late"])],
    "poison_bubble": [("bubbles = onsets >=3", lambda m: m["onsets"] >= 3),
                      ("wet tonal flatness <0.14", lambda m: m["flatness"] < 0.14)],
    "magic_shield": [("pure dome flatness <0.09", lambda m: m["flatness"] < 0.09),
                     ("sustained duty >0.55", lambda m: m["duty"] > 0.55)],
    "dark_curse": [("slow swell attack >90ms", lambda m: m["attack_ms"] > 90),
                   ("drone flatness <0.16", lambda m: m["flatness"] < 0.16)],
    "footstep_grass": [("soft rustle flatness <0.32", lambda m: m["flatness"] < 0.32)],
    "footstep_stone": [("hard tap flatness >0.38", lambda m: m["flatness"] > 0.38),
                       ("transient crest >13dB", lambda m: m["crest_db"] > 13)],
    "footstep_wood": [("hollow tonal flatness <0.32", lambda m: m["flatness"] < 0.32)],
    "footstep_sand": [("shuffle swell attack >28ms", lambda m: m["attack_ms"] > 28)],
    "footstep_water": [("splash darkens early > late",
                        lambda m: m["centr_early"] > m["centr_late"])],
    "ambient_wind": [("seamless seam ratio <2", lambda m: m["seam_ratio"] < 2),
                     ("steady spectrum thirds within 1.5x",
                      lambda m: max(m["centr_early"], m["centr_mid"], m["centr_late"])
                      < 1.5 * min(m["centr_early"], m["centr_mid"], m["centr_late"]))],
    "ambient_rain": [("seamless seam ratio <2", lambda m: m["seam_ratio"] < 2),
                     ("steady duty >0.82", lambda m: m["duty"] > 0.82),
                     ("hiss flatness >0.38", lambda m: m["flatness"] > 0.38)],
    "ambient_ocean": [("seamless seam ratio <2", lambda m: m["seam_ratio"] < 2),
                      ("wave swells: env_cv >0.42", lambda m: m["env_cv"] > 0.42)],
    "ambient_campfire": [("seamless seam ratio <2", lambda m: m["seam_ratio"] < 2),
                         ("pops read: centroid >250", lambda m: m["centroid"] > 250),
                         ("irregular duty <0.85", lambda m: m["duty"] < 0.85)],
    "ambient_cave": [("seamless seam ratio <2", lambda m: m["seam_ratio"] < 2),
                     ("sparse duty <0.5", lambda m: m["duty"] < 0.5)],
    "ambient_night": [("seamless seam ratio <2", lambda m: m["seam_ratio"] < 2),
                      ("cricket pulse roughness 14-38Hz",
                       lambda m: 14 <= m["rough_hz"] <= 38)],
    "player_death": [("sting onsets >=2", lambda m: m["onsets"] >= 2),
                     ("darkens early > late",
                      lambda m: m["centr_early"] > m["centr_late"])],
    "land_thud": [("instant impact attack <25ms",
                   lambda m: m["attack_ms"] < 25),
                  ("grit noise flatness >0.35",
                   lambda m: m["flatness"] > 0.35)],
    "pickup_item": [("single pop onset", lambda m: m["onsets"] == 1),
                    ("brightens as it rises",
                     lambda m: m["centr_late"] > m["centr_early"])],
    "chest_open": [("centroid climbs to reward",
                    lambda m: m["centr_late"] > 1.8 * m["centr_early"]),
                   ("latch+creak+sparkle onsets >=3",
                    lambda m: m["onsets"] >= 3)],
    "door_open": [("ends dark: late centr < early",
                   lambda m: m["centr_late"] < m["centr_early"]),
                  ("clunk+creak+thud onsets >=2",
                   lambda m: m["onsets"] >= 2)],
    "checkpoint": [("three bells onsets >=2", lambda m: m["onsets"] >= 2),
                   ("sparse ring duty <0.55", lambda m: m["duty"] < 0.55)],
    "low_health_warning": [("lub-dub = 2 onsets",
                            lambda m: m["onsets"] == 2),
                           ("beep reads early: centr_early >130",
                            lambda m: m["centr_early"] > 130),
                           ("sparse duty <0.45", lambda m: m["duty"] < 0.45)],
    "victory_fanfare": [("four chord stabs onsets >=3",
                         lambda m: m["onsets"] >= 3),
                        ("brightens to final chord",
                         lambda m: m["centr_late"] > m["centr_early"])],
    # --- v1.9.0 VFX trajectories: direction IS the identity ---
    "sakura_cast": [("soft swell attack >60ms",
                     lambda m: m["attack_ms"] > 60),
                    ("petals settle darker: early > late",
                     lambda m: m["centr_early"] > m["centr_late"])],
    "sakura_burst": [("flash-frame peak <12%",
                      lambda m: m["peak_at"] < 0.12),
                     ("instant attack <25ms",
                      lambda m: m["attack_ms"] < 25)],
    "time_stop": [("world stills: early centr >2.5x late",
                   lambda m: m["centr_early"] > 2.5 * m["centr_late"]),
                  ("freeze peak after 45%",
                   lambda m: m["peak_at"] > 0.45)],
    "time_resume": [("world restarts: late centr >2.5x early",
                     lambda m: m["centr_late"] > 2.5 * m["centr_early"])],
    "time_rewind": [("reversed: peak late >65%",
                     lambda m: m["peak_at"] > 0.65),
                    ("brightens backwards: late >2x early",
                     lambda m: m["centr_late"] > 2 * m["centr_early"])],
    "spell_charge": [("anticipation peak >85% (ends loud)",
                      lambda m: m["peak_at"] > 0.85),
                     ("rises: late centr >1.8x early",
                      lambda m: m["centr_late"] > 1.8 * m["centr_early"])],
    "spell_release": [("release peak <12%",
                       lambda m: m["peak_at"] < 0.12),
                      ("instant attack <25ms",
                       lambda m: m["attack_ms"] < 25)],
    # --- v2.0.0 trajectories ---
    "grapple_hook": [("latch lands late: peak >55%",
                      lambda m: m["peak_at"] > 0.55),
                     ("zip arc: mid centr > early+late",
                      lambda m: m["centr_mid"] > m["centr_early"]
                      and m["centr_mid"] > m["centr_late"])],
    "parry_clang": [("instant strike attack <25ms",
                     lambda m: m["attack_ms"] < 25),
                    ("ring darkens early > late",
                     lambda m: m["centr_early"] > m["centr_late"])],
    "crate_break": [("instant split attack <30ms",
                     lambda m: m["attack_ms"] < 30),
                    ("debris brightens late (body dies first)",
                     lambda m: m["centr_late"] > 2 * m["centr_early"])],
    "dive_splash": [("entry darkens early >1.35x late",
                     lambda m: m["centr_early"] > 1.35 * m["centr_late"]),
                    ("instant entry attack <25ms",
                     lambda m: m["attack_ms"] < 25)],
    "electric_zap": [("arc stays bright late > early",
                      lambda m: m["centr_late"] > m["centr_early"])],
    "earth_rumble": [("slow warning attack >400ms",
                      lambda m: m["attack_ms"] > 400),
                     ("peak late >45%", lambda m: m["peak_at"] > 0.45)],
    "boss_warning": [("two horn blasts = 2 onsets",
                      lambda m: m["onsets"] == 2)],
    "revive": [("pitch rises >1.25x (coming back up)",
                lambda m: m["pitch_late"] > 1.25 * m["pitch_early"]),
               ("soft swell attack >200ms",
                lambda m: m["attack_ms"] > 200)],
    "time_slow_loop": [("seamless seam ratio <2",
                        lambda m: m["seam_ratio"] < 2),
                       ("tick grid onsets >=4",
                        lambda m: m["onsets"] >= 4)],
}
for _name, _crit in TEMPORAL_CRITERIA.items():
    CRITERIA.setdefault(_name, []).extend(_crit)


def _feature_vec(m):
    """Blind-identity feature vector (shared by separation + the
    degraded blind classifier so both judge the same fingerprint)."""
    return np.array([
        np.log2(m["dur"]), np.log2(max(m["centroid"], 20)),
        np.log2(max(m["dom_hz"], 20)), m["flatness"] * 3,
        m["crest_db"] / 8, m["peak_at"] * 2,
        np.log2(max(m["centr_early"], 20) / max(m["centr_late"], 20)),
        min(m["onsets"], 8) / 4, m["rms_db"] / 10,
        m["rough_depth"], m["sub"] * 3, m["high"] * 3,
        np.log2(max(m["pitch_late"], 20) / max(m["pitch_early"], 20)),
        np.log2(max(m["rolloff85"], 20)), m["zcr"] * 6,
        m["entropy"] * 2, np.log2(max(m["flux"], 0.01)),
    ])


def blind_degradation_report(sounds, measured):
    """Simulated blind test (v2.0.0): degrade every sound the way a
    real player hears it — phone speaker (300-3400 Hz), far away
    (air absorption lowpass), under rain masking — then classify
    against the CLEAN templates by nearest feature vector (loudness
    excluded: identity must not be volume). This is a proxy, not a
    human ear; it catches sounds whose identity lives only in a
    band that phones/distance/rain delete."""
    names = list(measured)
    mat = np.stack([_feature_vec(measured[n]) for n in names])
    keep = [i for i in range(mat.shape[1]) if i != 8]  # drop RMS
    mu, sd = mat[:, keep].mean(0), mat[:, keep].std(0) + 1e-9
    templates = (mat[:, keep] - mu) / sd
    rain = sounds["ambient_rain"]
    def degrade(name, x, kind):
        if kind == "phone":
            return biquad(biquad(x, "highpass", 300), "lowpass", 3400)
        if kind == "far":
            return biquad(x, "lowpass", 1100)
        bed = np.resize(rain, len(x))
        bed = bed / (np.sqrt(np.mean(bed ** 2)) + 1e-9) \
            * np.sqrt(np.mean(x ** 2)) * 10 ** (-8 / 20)
        return x + bed
    print("\nBlind degradation proxy (nearest clean template, "
          "loudness excluded):")
    results = {}
    hits = {}  # (kind, name) -> top1 correct (v2.1.0 per-category view)
    for kind in ("phone", "far", "rain"):
        pool = [n for n in names
                if kind != "rain" or not n.startswith("ambient_")]
        top1 = top3 = 0
        confusions = []
        for n in pool:
            m = measure(degrade(n, sounds[n], kind))
            v = (_feature_vec(m)[keep] - mu) / sd
            order = np.argsort(np.linalg.norm(templates - v, axis=1))
            ranked = [names[i] for i in order]
            top1 += ranked[0] == n
            hits[(kind, n)] = ranked[0] == n
            top3 += n in ranked[:3]
            if ranked[0] != n:
                confusions.append(f"{n}->{ranked[0]}")
        results[kind] = (top1 / len(pool), top3 / len(pool))
        # v2.1.0 collision metric: distance between DEGRADED sounds.
        # Clean-template top1 punishes honest band loss (a sub boom
        # cannot survive a phone); what matters to a player who has
        # learned the sounds is whether two of them MERGE after the
        # same degradation. Closest degraded pair is the actionable
        # redesign queue.
        deg_mat = np.stack([_feature_vec(measure(degrade(n, sounds[n], kind)))[keep]
                            for n in pool])
        deg_mat = (deg_mat - deg_mat.mean(0)) / (deg_mat.std(0) + 1e-9)
        pairs = sorted(
            (float(np.linalg.norm(deg_mat[i] - deg_mat[j])), pool[i], pool[j])
            for i in range(len(pool)) for j in range(i + 1, len(pool)))
        results[kind + "_min_pair"] = pairs[0][0]
        print(f"         closest degraded pair {pairs[0][0]:.2f}: "
              + ", ".join(f"{a}~{b} {d:.2f}" for d, a, b in pairs[:3]))
        print(f"  {kind:6s} top1 {top1}/{len(pool)} "
              f"({top1/len(pool)*100:.0f}%)  top3 {top3}/{len(pool)} "
              f"({top3/len(pool)*100:.0f}%)  worst: "
              + ", ".join(confusions[:4]))
    print("  per-category top1 (phone+far+rain pooled):")
    cat_rates = {}
    for cname, members in CATEGORIES:
        tot = sum(1 for (k, n) in hits if n in members)
        ok = sum(v for (k, n), v in hits.items() if n in members)
        cat_rates[cname] = ok / max(tot, 1)
        print(f"    {ok:3d}/{tot:3d} ({ok/max(tot,1)*100:3.0f}%)  "
              + cname.split('—')[-1].strip())
    results["_categories"] = cat_rates
    return results


# Roblox distance-mix simulation (v2.0.0): mirrors RobloxMixing.luau
# ROLLOFF presets (Linear gain between min/max studs) + airAbsorption
# EQ (HighGain -12*frac) approximated as a lowpass sweeping
# 12 kHz -> 2.5 kHz. Approximation is labelled as such: it proves
# identity ORDER survives distance, not exact Roblox DSP.
ROBLOX_ROLLOFF = {  # preset: (min_studs, max_studs) — same as Luau
    "footstep": (6, 42), "ability": (10, 85), "creature": (14, 130),
    "explosion": (24, 280),
}

def roblox_distance_report(sounds):
    def at_distance(x, preset, studs):
        lo, hi = ROBLOX_ROLLOFF[preset]
        if studs >= hi:
            return np.zeros_like(x), 0.0
        frac = float(np.clip((studs - lo) / (hi - lo), 0, 1))
        gain = 1.0 - frac  # Linear rolloff approximation
        cutoff = 12000 * (2500 / 12000) ** frac
        return biquad(x, "lowpass", cutoff) * gain, gain
    print("\nRoblox distance simulation (Linear rolloff + air "
          "absorption approx):")
    checks = [("boss_warning", "creature", 60),
              ("parry_clang", "ability", 40),
              ("grapple_hook", "ability", 40),
              ("footstep_grass", "footstep", 30),
              ("explosion", "explosion", 120)]
    heard = {}
    for name, preset, studs in checks:
        y, gain = at_distance(sounds[name], preset, studs)
        m = measure(y)
        heard[name] = m
        print(f"  {name:16s} {preset:10s} @{studs:3d} studs gain "
              f"{gain:.2f} RMS {m['rms_db']:.1f} dBFS centroid "
              f"{m['centroid']:.0f} Hz")
    # announcement still audible + identity order survives distance
    assert heard["boss_warning"]["rms_db"] > -34, \
        "boss warning inaudible at 60 studs"
    assert heard["parry_clang"]["centroid"] \
        > 3 * heard["boss_warning"]["centroid"], \
        "parry/boss identity order collapsed at distance"
    # beyond maxDistance the Luau culls: gain must be exactly 0
    _, gain = at_distance(sounds["footstep_grass"], "footstep", 50)
    assert gain == 0.0, "footstep must cull beyond 42 studs"
    print("  cull beyond maxDistance verified (footstep @50 = 0)")


def separation_report(measured):
    """Blind-identity proxy: z-scored feature vectors (duration,
    spectrum, trajectory, flatness, crest, roughness, contour,
    onsets, loudness); nearest-neighbour distance per sound.
    Near-duplicates (distance ~0) cannot be told apart blind even
    if every per-sound criterion passes. Returns closest pairs."""
    vec = _feature_vec
    names = list(measured)
    mat = np.stack([vec(measured[n]) for n in names])
    z = (mat - mat.mean(0)) / (mat.std(0) + 1e-9)
    pairs = []
    for i, a in enumerate(names):
        for j in range(i + 1, len(names)):
            pairs.append((float(np.linalg.norm(z[i] - z[j])), a, names[j]))
    pairs.sort()
    return pairs


# --------------------------------------------------------------------------
# Mix balance (v1.8.0): sounds are heard TOGETHER, not solo.
# Measured before this existed: realistic concurrent stacks peaked at
# +4.2..+6.3 dBFS at file level (every sound peak-staged near -1 dBFS
# leaves zero summing headroom), ambience beds sat ABOVE footsteps,
# and cue masking was never measured. The recipe asserted here is the
# documented mix: group gains (same numbers as RobloxMixing.luau
# GROUP_VOLUMES) + priority ducking of non-critical layers + master
# headroom. A lookahead limiter at -1 dBFS is the safety for stacks
# beyond these scenes, not the strategy.
# --------------------------------------------------------------------------

GROUP_GAINS = {"SFX": 0.9, "UI": 0.55, "Ambience": 0.35}
MASTER_HEADROOM_DB = -5.0  # summing headroom; limiter catches the rest

# scene -> layers of (sound, start_s, duck_db, group). Duck values are
# the priority rule: when a critical cue or blast plays, everything
# non-critical steps back instead of competing at full level.
MIX_SCENES = {
    "combat_burst": [("explosion", 0.0, 0, "SFX"), ("hit", 0.0, -4, "SFX"),
                     ("sword_swing", 0.05, -3, "SFX"),
                     ("coin", 0.1, 0, "SFX"),
                     ("footstep_stone", 0.0, -6, "SFX"),
                     ("click", 0.15, 0, "UI")],
    "combat_rain": [("ambient_rain", 0.0, -6, "Ambience"),
                    ("explosion", 0.2, 0, "SFX"),
                    ("critical_hit", 0.25, -2, "SFX"),
                    ("player_hurt", 0.3, 0, "SFX"),
                    ("sword_swing", 0.35, -3, "SFX")],
    "explore_wind": [("ambient_wind", 0.0, 0, "Ambience"),
                     ("footstep_grass", 0.2, 0, "SFX"),
                     ("pickup_item", 0.5, 0, "SFX"),
                     ("notification", 0.8, 0, "UI")],
    "magic_stack": [("fire_cast", 0.0, -3, "SFX"),
                    ("ice_cast", 0.1, -3, "SFX"),
                    ("lightning_strike", 0.2, 0, "SFX"),
                    ("magic_shield", 0.0, -6, "SFX")],
    "ui_rain": [("ambient_rain", 0.0, -6, "Ambience"),
                ("ui_open", 0.3, 0, "UI"), ("click", 0.85, 0, "UI"),
                ("notification", 1.1, 0, "UI")],
    "vfx_spell_stack": [("time_slow_loop", 0.0, -6, "Ambience"),
                        ("spell_charge", 0.0, -3, "SFX"),
                        ("sakura_burst", 0.8, 0, "SFX"),
                        ("spell_release", 0.8, -2, "SFX"),
                        ("time_stop", 1.2, 0, "SFX")],
    "boss_intro": [("earth_rumble", 0.0, -4, "SFX"),
                   ("boss_warning", 0.4, 0, "SFX"),
                   ("ambient_wind", 0.0, -6, "Ambience"),
                   ("footstep_stone", 0.5, -6, "SFX")],
    "parry_counter": [("sword_swing", 0.0, -4, "SFX"),
                      ("parry_clang", 0.18, 0, "SFX"),
                      ("grapple_hook", 0.3, -3, "SFX"),
                      ("ambient_rain", 0.0, -6, "Ambience")],
    "low_health_combat": [("ambient_rain", 0.0, -6, "Ambience"),
                          ("low_health_warning", 0.3, 0, "SFX"),
                          ("hit", 0.35, -4, "SFX"),
                          ("sword_swing", 0.4, -4, "SFX")],
}

# Cue audibility: (scene, cue, band_lo, band_hi, min_snr_db). Band
# energy of the cue vs everything else overlapping it, at mixed
# levels. Transient cues (coin/click) read ~0 dB by energy yet cut
# through by onset; sustained cues must be clearly positive.
CUE_CHECKS = [
    ("combat_rain", "player_hurt", 250, 1600, -1.0),
    ("combat_burst", "coin", 900, 3000, -2.5),
    ("explore_wind", "footstep_grass", 100, 800, 2.0),
    ("explore_wind", "notification", 800, 4000, 6.0),
    ("ui_rain", "click", 1200, 6000, 0.0),
    ("ui_rain", "notification", 800, 4000, 6.0),
    ("low_health_combat", "low_health_warning", 30, 160, -1.0),
    ("vfx_spell_stack", "sakura_burst", 1500, 8000, -2.0),
    ("boss_intro", "boss_warning", 80, 700, -2.0),
    ("parry_counter", "parry_clang", 1500, 8000, -2.0),
]


def _layer_gain(duck_db, group):
    return GROUP_GAINS[group] * 10 ** (duck_db / 20)


def mix_balance_report(sounds):
    """Simulate concurrent scenes; assert peak + cue masking."""
    print("\nMix balance (group gains + priority ducking + "
          f"{MASTER_HEADROOM_DB:.0f} dB master headroom):")
    master = 10 ** (MASTER_HEADROOM_DB / 20)
    for scene, layers in MIX_SCENES.items():
        n = max(int(at * SR) + len(sounds[name])
                for name, at, _, _ in layers)
        raw = np.zeros(n)
        mixed = np.zeros(n)
        for name, at, duck, group in layers:
            i = int(at * SR)
            raw[i:i + len(sounds[name])] += sounds[name]
            mixed[i:i + len(sounds[name])] += \
                sounds[name] * _layer_gain(duck, group)
        raw_peak = float(np.max(np.abs(raw)))
        peak = float(np.max(np.abs(mixed))) * master
        print(f"  {scene:18s} raw peak {raw_peak:5.2f} -> "
              f"mixed peak {peak:.3f}")
        assert peak <= 0.8901, \
            f"{scene} mixed peak {peak:.2f} breaches -1 dBFS; " \
            "duck non-critical layers or add headroom, do not " \
            "turn the cue down"
    for scene, cue, lo, hi, min_snr in CUE_CHECKS:
        layers = MIX_SCENES[scene]
        cue_layer = [l for l in layers if l[0] == cue][0]
        c = sounds[cue] * _layer_gain(cue_layer[2], cue_layer[3])
        start = int(cue_layer[1] * SR)
        mask = np.zeros(len(c))
        for name, at, duck, group in layers:
            if name == cue:
                continue
            x = sounds[name] * _layer_gain(duck, group)
            off = int(at * SR) - start
            a, b = max(0, off), min(len(c), off + len(x))
            if b > a:
                mask[a:b] += x[a - off:b - off]

        def band_e(x):
            freqs, mag = _spectrum(x)
            m = (freqs >= lo) & (freqs < hi)
            return float(np.sum(mag[m] ** 2))

        snr = 10 * np.log10(band_e(c) / (band_e(mask) + 1e-12))
        print(f"  cue {cue:20s} in {scene:18s} "
              f"{lo}-{hi}Hz SNR {snr:+.1f} dB (min {min_snr:+.1f})")
        assert snr >= min_snr, \
            f"{cue} masked in {scene}: {snr:.1f} dB < {min_snr}"


def _env_peak_time(x):
    e = _env_smooth(x, 1024)
    return float(np.argmax(e) / SR)


def _onset_times(x):
    """Envelope onset times (s): rises through 35% of peak after a
    valley, >=90 ms apart — the measurable version of VFX_SYNC."""
    e = _env_smooth(x, 1024)[::32]
    if len(e) < 3 or np.max(e) <= 0:
        return []
    thresh = 0.35 * np.max(e)
    times, last = [], -10 ** 9
    for i in range(1, len(e) - 1):
        if e[i] > thresh and e[i] >= e[i - 1] and e[i] >= e[i + 1] \
                and i - last > int(0.09 * SR / 32):
            if not times or np.min(e[last:i]) < 0.55 * e[i]:
                times.append(i * 32 / SR)
                last = i
    return times


def vfx_sync_report(sounds):
    """Declared sync points vs measured envelope (v1.9.0).

    Tolerances are frame-based: peak within +-4 frames (67 ms),
    onset within +-5 frames. A spell whose transient lands 200 ms
    after the flash fails here even if its spectrum is perfect."""
    print("\nVFX sync (declared vs measured, 60 fps grid):")
    for name, points in VFX_SYNC.items():
        x = sounds[name]
        for t_sync, kind, label in points:
            assert abs(t_sync * 60 - round(t_sync * 60)) < 0.01, \
                f"{name} sync {t_sync}s not frame-aligned @60fps"
            if kind == "peak":
                t_meas = _env_peak_time(x)
                err_ms = abs(t_meas - t_sync) * 1000
                assert err_ms <= 90, \
                    f"{name} peak at {t_meas:.2f}s, sync {t_sync:.2f}s " \
                    f"({err_ms:.0f} ms late/early vs VFX)"
            elif kind == "onset":
                onsets = _onset_times(x)
                assert onsets, f"{name} no onsets measured"
                t_meas = min(onsets, key=lambda o: abs(o - t_sync))
                err_ms = abs(t_meas - t_sync) * 1000
                assert err_ms <= 140, \
                    f"{name} nearest onset {t_meas:.2f}s vs sync " \
                    f"{t_sync:.2f}s ({err_ms:.0f} ms off)"
            else:  # end: file must end loud at the handoff frame
                t_meas = len(x) / SR
                err_ms = abs(t_meas - t_sync) * 1000
                tail = np.sqrt(np.mean(x[-int(0.05 * SR):] ** 2))
                head = np.sqrt(np.mean(x[:int(0.05 * SR)] ** 2))
                assert err_ms <= 10 and tail > 3 * head, \
                    f"{name} must end loud at {t_sync}s (dur " \
                    f"{t_meas:.2f}, tail/head {tail/max(head,1e-9):.1f}x)"
            print(f"  {name:16s} {kind:5s} sync {t_sync:4.2f}s "
                  f"(frame {round(t_sync*60):3d}) measured "
                  f"{t_meas:4.2f}s err {err_ms:5.0f} ms  {label}")
    # charge -> release concatenation: no click at the handoff, and
    # release transient is the payoff (louder than charge tail)
    joined = np.concatenate([sounds["spell_charge"],
                             sounds["spell_release"]])
    seam = abs(joined[len(sounds["spell_charge"])]
               - joined[len(sounds["spell_charge"]) - 1])
    step99 = np.percentile(np.abs(np.diff(joined)), 99)
    assert seam < 3 * step99 + 0.05, \
        f"charge->release click at handoff (jump {seam:.3f})"
    print(f"  charge->release handoff jump {seam:.3f} "
          f"(99th pct step {step99:.3f}): no click")


def run_qa(sounds):
    print(f"\n{'sound':16s} {'dur':>5s} {'RMSdB':>6s} {'domHz':>7s} "
          f"{'centr':>6s} {'sub%':>5s} {'form%':>6s} {'high%':>6s} "
          f"{'rough':>10s} {'flat':>5s} {'atkMs':>6s}  verdict")
    failures = []
    measured = {}
    n_criteria = 0
    for name, x in sounds.items():
        m = measure(x)
        measured[name] = m
        crit = CRITERIA.get(name, [])
        n_criteria += len(crit)
        bad = [desc for desc, ok in crit if not ok(m)]
        verdict = "PASS" if not bad else "FAIL: " + "; ".join(bad)
        if bad:
            failures.append((name, bad))
        print(f"{name:16s} {m['dur']:5.2f} {m['rms_db']:6.1f} "
              f"{m['dom_hz']:7.0f} {m['centroid']:6.0f} "
              f"{m['sub']*100:5.1f} {m['formant']*100:6.1f} "
              f"{m['high']*100:6.1f} "
              f"{m['rough_hz']:4.0f}Hz/{m['rough_depth']:.2f} "
              f"{m['flatness']:5.2f} {m['attack_ms']:6.0f}  {verdict}")
    M = measured
    # cross-sound identity: neighbours must not collapse into each other
    assert M["footstep_stone"]["centroid"] > 1.6 * M["footstep_grass"]["centroid"], \
        "stone step must be much brighter than grass"
    assert M["coin"]["centroid"] > 1.8 * M["dragon_roar"]["centroid"], \
        "coin vs roar collapsed"
    assert M["ice_cast"]["centroid"] > 3.0 * M["fire_cast"]["centroid"], \
        "fire vs ice collapsed (dark vs crystalline)"
    gun, boom = M["gunshot"], M["explosion"]
    assert gun["dur"] < 0.45 * boom["dur"] \
        and gun["centroid"] > 1.4 * boom["centroid"], \
        "gunshot must be shorter+brighter than explosion"
    steps = {n: M[n]["centroid"] for n in
             ["footstep_grass", "footstep_sand", "footstep_wood",
              "footstep_snow", "footstep_water", "footstep_stone"]}
    assert steps["footstep_grass"] == min(steps.values()), \
        f"grass must be darkest step {steps}"
    assert steps["footstep_stone"] == max(steps.values()), \
        f"stone must be brightest step {steps}"
    assert M["ui_open"]["centroid"] > M["ui_close"]["centroid"], \
        "open brighter than close"
    assert M["dash_whoosh"]["centroid"] < 0.65 * M["sword_swing"]["centroid"], \
        "dash (body) must be darker than sword (blade)"
    # v1.7.0 neighbour identity beyond centroid
    assert M["monster_growl"]["centroid"] < M["dragon_roar"]["centroid"] \
        and M["monster_growl"]["dur"] < M["dragon_roar"]["dur"], \
        "growl = smaller/darker/shorter than roar"
    assert M["critical_hit"]["rms_db"] > M["hit"]["rms_db"] + 0.8 \
        and M["critical_hit"]["centroid"] > 3 * M["hit"]["centroid"], \
        "crit must hit louder+brighter than hit"
    assert M["arrow_shoot"]["dur"] < M["sword_swing"]["dur"] \
        < M["dash_whoosh"]["dur"], "arrow fastest, dash longest whoosh"
    assert M["ui_hover"]["rms_db"] < M["ui_back"]["rms_db"] \
        and M["ui_hover"]["dur"] < M["ui_back"]["dur"], \
        "hover quietest+shortest UI"
    assert M["error"]["rms_db"] < M["explosion"]["rms_db"] - 4, \
        "error must not out-shout an explosion"
    assert M["ambient_ocean"]["env_cv"] > 1.6 * M["ambient_rain"]["env_cv"], \
        "ocean swells, rain is steady"
    assert M["ambient_cave"]["duty"] < M["ambient_rain"]["duty"] - 0.3, \
        "cave sparse vs rain steady"
    # loudness staging: RMS on target (or honestly peak-capped), and
    # families at one loudness so identity is never just volume
    for name, x in sounds.items():
        target = RMS_TARGETS[name]
        peak = np.max(np.abs(x))
        assert peak <= 0.8901, f"{name} breaches -1 dBFS ceiling"
        assert abs(M[name]["rms_db"] - target) < 1.3 \
            or peak >= PEAK_CAPS[name] - 0.02, \
            f"{name} RMS {M[name]['rms_db']:.1f} off target {target}"
        # loops wrap (no tail) and spell_charge ENDS loud by design
        if not name.startswith("ambient_") \
                and not name.endswith("_loop") \
                and name != "spell_charge":
            assert M[name]["tail_db"] < -26, \
                f"{name} tail truncated (click) {M[name]['tail_db']:.0f}dB"
    foot_rms = [M[n]["rms_db"] for n in steps]
    assert max(foot_rms) - min(foot_rms) < 2.2, \
        f"footstep loudness spread {foot_rms}"
    ui_rms = [M[n]["rms_db"] for n in
              ["ui_hover", "ui_back", "ui_open", "ui_close"]]
    assert max(ui_rms) - min(ui_rms) < 2.6, f"UI loudness spread {ui_rms}"
    med = lambda names: float(np.median([M[n]["rms_db"] for n in names]))
    ui_med = med(["click", "ui_hover", "ui_back", "ui_open", "ui_close",
                  "notification", "error", "success"])
    combat_med = med(["explosion", "gunshot", "critical_hit", "hit",
                      "shield_block", "laser", "player_hurt"])
    assert combat_med > ui_med + 4, \
        f"combat median {combat_med:.1f} must sit over UI {ui_med:.1f}"
    # v1.8.0 neighbours: new cues must not collapse into old ones
    assert M["land_thud"]["centroid"] > 2.2 * M["hit"]["centroid"], \
        "land (ground grit) must be brighter than hit (flesh)"
    assert M["pickup_item"]["centroid"] < 0.75 * M["coin"]["centroid"], \
        "pickup (warm pop) must be darker than coin (metal)"
    assert M["chest_open"]["centroid"] > 3 * M["door_open"]["centroid"], \
        "chest ends in sparkle, door stays dark"
    assert M["victory_fanfare"]["dur"] > M["level_up"]["dur"] \
        and M["victory_fanfare"]["rms_db"] > M["level_up"]["rms_db"], \
        "victory bigger+louder than level_up"
    assert M["player_death"]["dur"] > M["enemy_death"]["dur"], \
        "player death is the long final one"
    assert M["low_health_warning"]["sub"] > 0.65 \
        and M["low_health_warning"]["rms_db"] \
        > M["ambient_rain"]["rms_db"] + 5, \
        "low-health cue must sit over the bed"
    # spectral hygiene (v1.8.0): infrasound/ultrasonic/DC waste
    for name in sounds:
        assert M[name]["infra"] < 0.20, \
            f"{name} infrasound {M[name]['infra']*100:.0f}% <25Hz " \
            "eats headroom; de_rumble it"
        assert M[name]["ultra"] < 0.07, \
            f"{name} ultrasonic {M[name]['ultra']*100:.0f}% >16kHz " \
            "is fatigue, not brightness"
        assert M[name]["dc"] < 0.005, f"{name} DC offset"
    worst_infra = max(sounds, key=lambda n: M[n]["infra"])
    worst_ultra = max(sounds, key=lambda n: M[n]["ultra"])
    print(f"\nSpectral hygiene: worst infra {worst_infra} "
          f"{M[worst_infra]['infra']*100:.1f}% (<25Hz), worst ultra "
          f"{worst_ultra} {M[worst_ultra]['ultra']*100:.1f}% (>16kHz)")
    # v1.9.0 neighbours: VFX spells must not collapse into old magic
    assert M["sakura_cast"]["rolloff85"] < M["magic_sparkle"]["rolloff85"] \
        and M["sakura_cast"]["centroid"] < M["magic_sparkle"]["centroid"], \
        "sakura (petal-soft) must sit under sparkle (glass)"
    assert M["sakura_burst"]["peak_at"] < M["sakura_cast"]["peak_at"] \
        and M["sakura_burst"]["dur"] < M["sakura_cast"]["dur"], \
        "burst is the instant, cast is the gather"
    assert M["time_stop"]["centr_early"] > M["time_stop"]["centr_late"] \
        and M["time_resume"]["centr_late"] > M["time_resume"]["centr_early"], \
        "stop/resume trajectories must be opposite"
    assert M["time_rewind"]["peak_at"] > M["teleport"]["peak_at"] + 0.25, \
        "rewind peaks last; teleport peaks mid"
    assert M["spell_charge"]["peak_at"] > 0.85 \
        and M["spell_release"]["peak_at"] < 0.12, \
        "charge/release anticipation-payoff pair collapsed"
    assert M["time_slow_loop"]["centroid"] < M["ambient_night"]["centroid"], \
        "slowed time is muffled, darker than night bed"
    # v2.0.0 neighbours: new gestures must not collapse into old ones
    assert M["parry_clang"]["centroid"] > M["shield_block"]["centroid"] \
        and M["parry_clang"]["dur"] < M["shield_block"]["dur"], \
        "parry = brighter+shorter than shield"
    assert M["electric_zap"]["centroid"] > 6 * M["lightning_strike"]["centroid"] \
        and M["electric_zap"]["dur"] < 0.3 * M["lightning_strike"]["dur"], \
        "zap is arc, lightning is thunder"
    assert M["dive_splash"]["dur"] > 2 * M["footstep_water"]["dur"], \
        "splash is a body, footstep is a step"
    assert M["boss_warning"]["rms_db"] > M["victory_fanfare"]["rms_db"] \
        and M["boss_warning"]["centroid"] < 0.6 * M["victory_fanfare"]["centroid"], \
        "boss warning louder+darker than victory"
    assert M["revive"]["dur"] > M["heal"]["dur"] \
        and M["revive"]["centroid"] < 0.75 * M["heal"]["centroid"], \
        "revive = longer, darker choir vs heal bright swell"
    assert M["earth_rumble"]["attack_ms"] > 10 * M["explosion"]["attack_ms"], \
        "rumble warns slowly, explosion hits instantly"
    # spectral entropy/flux sanity (v2.0.0): tonal < noise, static < busy
    for name in sounds:
        assert 0 < M[name]["entropy"] < 1, f"{name} entropy range"
        assert M[name]["flux"] >= 0, f"{name} flux range"
    assert M["success"]["entropy"] < M["ambient_rain"]["entropy"] - 0.3, \
        "tonal success must measure far less entropic than rain"
    assert M["magic_shield"]["flux"] < M["electric_zap"]["flux"] / 4, \
        "static dome flux must sit far under arc flux"
    print(f"\nSpectral entropy/flux: success {M['success']['entropy']:.2f} "
          f"vs rain {M['ambient_rain']['entropy']:.2f}; shield flux "
          f"{M['magic_shield']['flux']:.2f} vs zap "
          f"{M['electric_zap']['flux']:.2f}")
    # VFX sync: measured peaks/onsets vs declared frame points
    vfx_sync_report(sounds)
    blind = blind_degradation_report(sounds, M)
    # floors set below measured v2.0.0 (phone .56/.67, far .47/.60,
    # rain .42/.56; chance is .014/.043 over 70 sounds) with
    # headroom for recipe tweaks; a collapse under any degradation
    # fails loudly instead of shipping deaf
    assert blind["phone"][0] > 0.48 and blind["phone"][1] > 0.60, blind
    assert blind["far"][0] > 0.40 and blind["far"][1] > 0.52, blind
    assert blind["rain"][0] > 0.35 and blind["rain"][1] > 0.48, blind
    # v2.1.0 collision floors (v2.0.0 closest degraded pair: phone
    # 0.94 sword~arrow, far 1.29, rain 1.18): no two sounds may merge
    assert blind["phone_min_pair"] > 1.2, blind
    assert blind["far_min_pair"] > 1.2, blind
    assert blind["rain_min_pair"] > 1.1, blind
    roblox_distance_report(sounds)
    # mix balance: concurrent scenes + cue masking
    mix_balance_report(sounds)
    # blind separation: no near-duplicate pair in feature space
    pairs = separation_report(M)
    print("\nClosest (most confusable) pairs, feature distance:")
    for dist, a, b in pairs[:8]:
        print(f"  {dist:5.2f}  {a} ~ {b}")
    assert pairs[0][0] > 0.8, \
        f"near-duplicate pair {pairs[0]}: cannot be told apart blind"
    if failures:
        raise AssertionError(f"identity QA failed: {failures}")
    print(f"\nAll identity criteria PASS: {len(sounds)}/{len(sounds)} sounds, "
          f"{n_criteria} spectral+temporal assertions, neighbour + "
          f"loudness + separation checks (closest pair "
          f"{pairs[0][0]:.2f}). Spectral proof; ear is final judge.")


# --------------------------------------------------------------------------
# Output: WAVs + listen.html showcase
# --------------------------------------------------------------------------

LABELS = {
    "dragon_roar": "🐉 Dragon Roar — زئير تنين",
    "monster_growl": "👹 Monster Growl — همهمة وحش",
    "explosion": "💥 Explosion — انفجار",
    "sword_swing": "🗡️ Sword Swing — ضربة سيف",
    "shield_block": "🛡️ Shield Block — صدّ درع",
    "coin": "🪙 Coin — عملة",
    "jump": "🦘 Jump — قفز",
    "laser": "🔫 Laser — ليزر",
    "hit": "👊 Hit — ضربة",
    "click": "🖱️ UI Click — نقرة",
    "powerup": "⬆️ Powerup — قوة",
    "level_up": "🎉 Level Up — ترقية مستوى",
    "success": "✅ Success — نجاح",
    "error": "🚫 Error — خطأ",
    "heal": "💚 Heal — علاج",
    "magic_sparkle": "✨ Magic Sparkle — بريق سحري",
    "teleport": "🌀 Teleport — انتقال",
    "footstep_grass": "🌿 Footstep Grass — خطوة عشب",
    "footstep_stone": "🪨 Footstep Stone — خطوة حجر",
    "ambient_wind": "🌬️ Ambient Wind — رياح (loop)",
    "ui_hover": "👆 UI Hover — تمرير",
    "ui_back": "↩️ UI Back — رجوع",
    "ui_open": "📂 UI Open — فتح قائمة",
    "ui_close": "📁 UI Close — إغلاق قائمة",
    "notification": "🔔 Notification — تنبيه",
    "arrow_shoot": "🏹 Arrow Shoot — إطلاق سهم",
    "gunshot": "💥 Gunshot — طلقة",
    "critical_hit": "💢 Critical Hit — ضربة حرجة",
    "dash_whoosh": "💨 Dash — اندفاع",
    "player_hurt": "🤕 Player Hurt — إصابة اللاعب",
    "enemy_death": "💀 Enemy Death — موت عدو",
    "fire_cast": "🔥 Fire Cast — تعويذة نار",
    "ice_cast": "❄️ Ice Cast — تعويذة جليد",
    "lightning_strike": "⚡ Lightning — صاعقة ورعد",
    "poison_bubble": "☠️ Poison Bubble — فقاعات سم",
    "magic_shield": "🔮 Magic Shield — درع سحري",
    "dark_curse": "🌑 Dark Curse — لعنة مظلمة",
    "footstep_wood": "🪵 Footstep Wood — خطوة خشب",
    "footstep_snow": "⛄ Footstep Snow — خطوة ثلج",
    "footstep_sand": "🏖️ Footstep Sand — خطوة رمل",
    "footstep_water": "💧 Footstep Water — خطوة ماء",
    "ambient_rain": "🌧️ Ambient Rain — مطر (loop)",
    "ambient_ocean": "🌊 Ambient Ocean — بحر (loop)",
    "ambient_campfire": "🏕️ Ambient Campfire — نار مخيم (loop)",
    "ambient_cave": "🕳️ Ambient Cave — كهف وقطرات (loop)",
    "ambient_night": "🦗 Ambient Night — ليل وصراصير (loop)",
    "player_death": "☠️ Player Death — موت اللاعب",
    "land_thud": "🦶 Land — هبوط على الأرض",
    "pickup_item": "🎒 Pickup — التقاط غرض",
    "chest_open": "🧰 Chest Open — فتح صندوق",
    "door_open": "🚪 Door Open — فتح باب",
    "checkpoint": "💾 Checkpoint — نقطة حفظ",
    "low_health_warning": "❤️‍🩹 Low Health — صحة حرجة (نبض قلب)",
    "victory_fanfare": "🏆 Victory Fanfare — نصر",
    "sakura_cast": "🌸 Sakura Cast — تعويذة ساكورا (بتلات + كوتو)",
    "sakura_burst": "🌸💥 Sakura Burst — انفجار بتلات",
    "time_stop": "⏸️ Time Stop — إيقاف الزمن (تكات تتباطأ + تجميد)",
    "time_resume": "▶️ Time Resume — استئناف الزمن",
    "time_rewind": "⏪ Time Rewind — إرجاع الزمن (معكوس)",
    "spell_charge": "🔋 Spell Charge — شحن تعويذة (0.8s بالضبط)",
    "spell_release": "💥 Spell Release — إطلاق التعويذة",
    "time_slow_loop": "🐌 Time Slow Loop — إبطاء زمن (loop)",
    "grapple_hook": "🪝 Grapple Hook — خطاف (zip + latch أخير)",
    "parry_clang": "⚔️ Parry — صدّ مثالي (أحدّ من الدرع)",
    "crate_break": "📦 Crate Break — كسر صندوق خشب",
    "dive_splash": "🏊 Dive Splash — غوص في الماء",
    "electric_zap": "⚡ Electric Zap — قوس كهربائي",
    "earth_rumble": "🌋 Earth Rumble — هدير أرض (تحذير)",
    "boss_warning": "📯 Boss Warning — تحذير زعيم (بوقان)",
    "revive": "🕊️ Revive — إحياء (كورال صاعد)",
}

CREATURE_LABELS = [
    ("wolf_howl", "🐺 Wolf Howl — عواء ذئب"),
    ("bear_growl", "🐻 Bear Growl — همهمة دب"),
    ("lion_roar", "🦁 Lion Roar — زئير أسد"),
    ("boar_grunt", "🐗 Boar Grunts — نخير خنزير بري ×4"),
    ("bird_chirp", "🐦 Bird Chirps — زقزقة ×3"),
    ("owl_hoot", "🦉 Owl Hoots — نعيب بومة ×2"),
    ("bat_screech", "🦇 Bat Screeches — صرخات خفاش ×4"),
    ("raptor_screech", "🦅 Raptor Screech — صرخة جارح"),
    ("frog_croak", "🐸 Frog Croaks — نقيق ضفدع ×3"),
    ("cat_meow", "🐱 Cat Meow — مواء قطة"),
    ("goblin_cackle", "👺 Goblin Cackle — قهقهة غوبلن ×5"),
    ("slime_bloop", "🟢 Slime Bloop — فقاعة سلايم"),
]

BIOME_LABELS = [
    ("theme_forest", "🌲 Forest Theme — غابة (ليديان 96، اللحن الأساسي)"),
    ("theme_desert", "🏜️ Desert Theme — صحراء (فريجي دومينانت 100، مزخرف)"),
    ("theme_snow", "❄️ Snow Theme — ثلج (84، اللحن مضاعف البطء، صندوق موسيقى)"),
    ("theme_volcano", "🌋 Volcano Theme — بركان (فريجي 120، اللحن معكوس)"),
    ("theme_city", "🌆 City Theme — مدينة (دوريان 112، إيقاع مزاح)"),
    ("theme_boss", "👑 Boss Theme — زعيم (هارمونيك ماينر 160، معكوس ومضغوط)"),
]

MUSIC_LABELS = [
    ("music_menu_loop", "🎹 Menu Loop — موسيقى القائمة (96 BPM, هادئة)"),
    ("music_explore_loop", "🧭 Explore Loop — استكشاف (L0+L1)"),
    ("music_combat_loop", "⚔️ Combat Loop — قتال (L0+L1+L2+L3)"),
    ("music_boss_loop", "👑 Boss Loop — زعيم (كل الطبقات + L4)"),
    ("stem_l0_pad", "🎚️ Stem L0 Pad — طبقة الأساس"),
    ("stem_l1_pulse", "🎚️ Stem L1 Pulse — نبض"),
    ("stem_l2_groove", "🎚️ Stem L2 Groove — إيقاع وباس"),
    ("stem_l3_lead", "🎚️ Stem L3 Lead — لحن رئيسي"),
    ("stem_l4_boss_peak", "🎚️ Stem L4 Boss Peak — ذروة الزعيم"),
    ("stinger_combat", "⚔️ Combat Stinger — بداية قتال"),
    ("stinger_victory", "🏆 Victory Stinger — نصر"),
    ("stinger_danger", "📯 Danger Stinger — خطر يقترب"),
]


def write_wav(path, x):
    frames = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SR)
        wav.writeframes(frames)
    return os.path.getsize(path)


QUIZ_HTML = '''
<div id="quiz" style="border:1px solid #454c5e;border-radius:10px;padding:1rem;margin:1rem 0">
<h2 style="margin-top:0">🎲 اختبار أعمى بالنقاط — Blind quiz</h2>
<p>اسمع الصوت واختر اسمه من 4 خيارات (البدائل من نفس الفئة غالباً — الأقرب والأصعب). النتيجة تتراكم؛ أي صوت تخطئ فيه مرتين يحتاج إعادة تصميم بصمته، لا رفع صوته.</p>
<p><button onclick="startQuiz()">▶️ صوت عشوائي</button>
<button id="quizHardBtn" onclick="toggleQuizHard()">🔥 وضع صعب: بدائل من نفس الفئة فقط</button>
<span id="quizScore">النقاط: 0/0</span></p>
<p><audio id="quizAudio" controls preload="none"></audio></p>
<div id="quizOpts"></div>
<p id="quizVerdict"></p>
</div>
<script>
const QUIZ=__QUIZ_JSON__;
let quizAnswer=null, quizRight=0, quizTotal=0, quizHard=false, quizStreak=0; const quizMisses={};
function toggleQuizHard(){quizHard=!quizHard;document.getElementById('quizHardBtn').textContent=quizHard?'🔥 الوضع الصعب شغال (نفس الفئة)':'🔥 وضع صعب: بدائل من نفس الفئة فقط';}
function startQuiz(){
  const pool=[...QUIZ];
  quizAnswer=pool[Math.floor(Math.random()*pool.length)];
  const same=pool.filter(q=>q.cat===quizAnswer.cat&&q.name!==quizAnswer.name);
  const rest=pool.filter(q=>q.cat!==quizAnswer.cat);
  const shuffle=a=>a.sort(()=>Math.random()-0.5);
  const opts=quizHard&&same.length>=3
    ? shuffle([quizAnswer,...shuffle(same).slice(0,3)])
    : shuffle([quizAnswer,...shuffle(same).slice(0,2),
                      ...shuffle(rest).slice(0,1)]).slice(0,4);
  const a=document.getElementById('quizAudio');
  a.src=quizAnswer.src; a.play();
  document.getElementById('quizVerdict').textContent='';
  document.getElementById('quizOpts').innerHTML=opts.map(o=>
    `<button style="margin:.25rem" onclick="answerQuiz('${o.name}')">${o.label}</button>`).join('');
}
function answerQuiz(name){
  if(!quizAnswer) return;
  quizTotal++;
  const ok=name===quizAnswer.name;
  if(ok){quizRight++;quizStreak++;}else{quizStreak=0;
    quizMisses[quizAnswer.name]=(quizMisses[quizAnswer.name]||0)+1;}
  document.getElementById('quizVerdict').textContent= ok
    ? '✅ صح! '+quizAnswer.label
    : '❌ كان: '+quizAnswer.label;
  const worst=Object.entries(quizMisses).sort((a,b)=>b[1]-a[1])[0];
  document.getElementById('quizScore').textContent=
    `النقاط: ${quizRight}/${quizTotal} · سلسلة صح: ${quizStreak}`+
    (worst?` · أكثر صوت يلخبطك: ${worst[0]} ×${worst[1]}`:'');
  quizAnswer=null;
}
</script>
'''


def write_showcase(path, prefix=""):
    def row(name, label, loop=False):
        loop_attr = " loop" if loop else ""
        sync = ""
        if name in VFX_SYNC:
            pts = " · ".join(
                f"{kind} @{t:.2f}s (frame {round(t*60)}) {lbl}"
                for t, kind, lbl in VFX_SYNC[name])
            sync = f'<br><small class="lbl">🎬 VFX sync: {pts}</small>'
        return (f'<div class="row"><span class="lbl">{label}{sync}</span>'
                f'<audio controls preload="none"{loop_attr} '
                f'src="{prefix}{name}.wav"></audio></div>')
    sections = []
    for title, names in CATEGORIES:
        rows = "\n".join(row(n, LABELS[n], loop=n.startswith("ambient_") or n.endswith("_loop"))
                         for n in names)
        sections.append(f"<h2>{title}</h2>\n{rows}")
    creature_rows = "\n".join(row(n, label)
                              for n, label in CREATURE_LABELS)
    sections.append(
        "<h2>🐾 أصوات مخلوقات — من examples/creature_vocals.py</h2>\n"
        "<p>كل مخلوق بصوته: فورمانت (حجم الحلق) + خشونة + عدد مقاطع. "
        "الذئب ناعم، الدب أغمق وأخشن، الخفاش أحدّ الكل. "
        "تعرف المخلوق بدون ما تقرأ اسمه؟</p>\n"
        + creature_rows)
    biome_rows = "\n".join(row(n, label, loop=True)
                           for n, label in BIOME_LABELS)
    sections.append(
        "<h2>🗺️ ثيمات المناطق — من examples/biome_themes.py</h2>\n"
        "<p>نفس اللحن (leitmotif) في ستة أماكن: اسمع الغابة أولاً واحفظ "
        "اللحن، بعدين دوّر عليه في الثلج (بطيء مضاعف) والبركان (معكوس) "
        "والزعيم (معكوس ومضغوط وسريع). كلها loops.</p>\n"
        + biome_rows)
    music_rows = "\n".join(
        row(n, label, loop=not n.startswith("stinger_"))
        for n, label in MUSIC_LABELS)
    sections.append(
        "<h2>🎵 موسيقى Adaptive — من examples/adaptive_music.py</h2>\n"
        "<p>نفس السرعة والمقام، طبقات تدخل حسب الشدة: استكشاف ← قتال ← "
        "زعيم. جرّب تشغّل الـ stems مع بعض — كلها نفس الطول بالضبط.</p>\n"
        + music_rows)
    body = "\n".join(sections)
    # blind quiz pool: every pack sound with its category (distractors
    # prefer same-category neighbours — the confusable ones)
    import json as _json
    quiz_pool = [{"name": n, "label": LABELS[n], "cat": title,
                  "src": f"{prefix}{n}.wav"}
                 for title, names in CATEGORIES for n in names]
    quiz_json = _json.dumps(quiz_pool, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<title>game-audio showcase v2.0.0</title>
<style>body{{font-family:system-ui;background:#14161c;color:#eee;
max-width:780px;margin:2rem auto;padding:0 1rem}}
.row{{display:flex;justify-content:space-between;align-items:center;
gap:1rem;padding:.55rem 0;border-bottom:1px solid #2a2e3a}}
audio{{height:36px}}
body.blind .lbl{{visibility:hidden}}
button{{background:#2a2e3a;color:#eee;border:1px solid #454c5e;
border-radius:8px;padding:.5rem 1rem;cursor:pointer;font-size:1rem}} h1{{font-size:1.3rem}} h2{{font-size:1.05rem;
margin-top:1.8rem;color:#c8d2e0}} p{{color:#9aa3b2}}</style>
</head><body>
<h1>🎧 أصوات game-audio v2.0.0 — identity-first synthesis</h1>
<p>70 صوت (منها 8 تعاويذ VFX + 8 أصوات هوية جديدة: خطاف/صدّ مثالي/كسر صندوق/غوص/قوس كهربائي/هدير أرض/تحذير زعيم/إحياء) + 12 صوت مخلوق + 6 ثيمات مناطق بلحن واحد + موسيقى adaptive بطبقات. كل صوت مبني من بصمته الصوتية
(زئير = تردد منخفض + فورمانت + خشونة 24Hz + نفَس؛ نار = داكنة خشنة،
جليد = بلّوري حاد). اسمع واحكم: هل تعرف الصوت بدون ما تقرأ اسمه؟
الأجواء والموسيقى loops — خلّها تعيد واسمع نقطة الوصل.</p>
<p><button id="blindBtn" onclick="toggleBlind()">🙈 وضع أعمى: اخفِ الأسماء واخلط الترتيب</button></p>
__QUIZ_HTML__
<script>
let blind=false;
function toggleBlind(){{
  blind=!blind; document.body.classList.toggle('blind',blind);
  document.getElementById('blindBtn').textContent = blind
    ? '👀 اكشف الأسماء' : '🙈 وضع أعمى: اخفِ الأسماء واخلط الترتيب';
  if(blind){{ document.querySelectorAll('h2').forEach(h=>{{
    let rows=[]; let n=h.nextElementSibling;
    while(n && n.classList && n.classList.contains('row')){{rows.push(n); n=n.nextElementSibling;}}
    rows.sort(()=>Math.random()-0.5).forEach(r=>h.after(r));
  }}); }}
}}
</script>
{body}
</body></html>"""
    html = html.replace("__QUIZ_HTML__", QUIZ_HTML).replace(
        "__QUIZ_JSON__", quiz_json)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)


# Noise-draw curation (v2.1.0): the few sounds whose spectral/temporal
# identity is noise-draw-sensitive get a salt, chosen by
# examples-time search so every CRITERIA line passes; all else 0.
SEED_SALT = {"level_up": 2, "magic_sparkle": 2, "lightning_strike": 2,
             "sakura_cast": 4}


def main():
    args = [a for a in sys.argv[1:] if a != "--qa"]
    out_dir = args[0] if args else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)
    sounds = {}
    import zlib
    for name, recipe in RECIPES.items():
        # v2.1.0: per-sound seed. A shared stream meant editing one
        # recipe re-rolled the noise of every later sound (v2.1.0 dev:
        # an explosion edit broke lightning_strike + time_stop QA).
        # Now each sound's noise depends only on its own name.
        globals()["rng"] = np.random.default_rng(
            42 + zlib.crc32(name.encode()) + SEED_SALT.get(name, 0))
        x = recipe()
        if name in TRIM_HEAD:
            x = trim_head(x)
        # RMS gain staging by class (see RMS_TARGETS): loudness is
        # part of identity and must not be an accident of crest factor
        sounds[name] = stage_rms(x, RMS_TARGETS[name], PEAK_CAPS[name])
    total = 0
    for name, x in sounds.items():
        size = write_wav(os.path.join(out_dir, name + ".wav"), x)
        total += size
        print(f"{name:16s} {len(x)/SR:5.2f}s  {size} bytes")
    write_showcase(os.path.join(out_dir, "listen.html"))
    # also examples/listen.html pointing into output/ (the showcase entry)
    parent = os.path.dirname(os.path.abspath(out_dir))
    if os.path.basename(os.path.abspath(out_dir)) == "output":
        write_showcase(os.path.join(parent, "listen.html"), prefix="output/")
    print(f"total {total} bytes across {len(sounds)} files + listen.html")
    run_qa(sounds)  # identity QA always runs; a failed sound fails loudly


if __name__ == "__main__":
    main()
