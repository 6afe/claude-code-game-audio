#!/usr/bin/env python3
"""Adaptive music renderer — stems, layers, boss variant, menu loop.

One scene, one tempo (140 BPM), one key (D minor), one progression
(Dm - Bb - F - C), five vertical layers that all start at sample 0
and loop at exactly the same length (4 bars = 302400 samples):

  stem_l0_pad       pad chords + soft sub root      (always on)
  stem_l1_pulse     16th arpeggio, ping-pong pan    (intensity >= .25)
  stem_l2_groove    kick/snare/hats + bassline      (intensity >= .5)
  stem_l3_lead      saw lead + dotted-8th delay     (intensity >= .75)
  stem_l4_boss_peak string ostinato, taiko, choir,  (boss only)
                    double-time hats, A-pedal tension in bar 4

Mixes are literal subsets of the stems, mastered through
examples/mastering.py (EQ carves -> bus comp -> loudness -> limiter):

  music_explore_loop  L0+L1          RMS target -16 dB
  music_combat_loop   L0+L1+L2+L3    RMS target -14.5 dB
  music_boss_loop     L0+L1+L2+L3+L4 RMS target -13.5 dB
  music_menu_loop     separate scene: 96 BPM, Am9-Fmaj7-Cmaj7-G6,
                      sparse pluck + pad, no drums, RMS -17 dB

Seamless loops: every note/delay tail wraps circularly into the head,
and mastering renders the loop twice and keeps the second pass, so
filter/compressor state at the seam matches the state at the end.

    python3 examples/adaptive_music.py [output_dir]

Stingers (v1.7.0): stinger_combat (taiko + string stab, lands in
<50 ms — the "fight started" punctuation) and stinger_victory
(major pluck arpeggio, brighter and softer — same system, opposite
valence). Adaptive identity is not only layers; transitions need
punctuation the player recognises blind.

Danger stinger + intensity smoothing (v2.0.0): stinger_danger
(low choir swell + taiko, slower/darker than combat — threat
approaching, not yet fighting) and asymmetric intensity smoothing
(fast attack tau 0.35 s, slow release tau 2.8 s) simulated against
step + noisy inputs: music must react fast, calm down slowly, and
never zipper.

Transition simulation (v1.9.0): intensity is a noisy gameplay signal
(enemy count hovering at a threshold). `transition_sim_report` feeds
60 s of threshold-hugging noise through hysteresis (0.08) + minimum
dwell (2 bars) + bar-quantized changes and asserts no flapping, vs a
naive single-threshold switch that toggles dozens of times.

QA asserts: exact bar lengths, equal stem lengths, ALL 32 stem
subsets sum safely, peak ceiling, seam discontinuity tiny, RMS +
centroid + spectral-flux (onset energy) ordering
menu < explore < combat < boss, equal-power crossfade dip smaller
than linear, stinger attack/valence separation, stereo width.
Spectral/structural proof only — the ear, in a real game scene,
is the final judge. numpy only.
"""
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mastering import biquad, master, rms_db  # noqa: E402

SR = 44100
rng = np.random.default_rng(11)


def mf(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def add_circ(buf, seg, start):
    """Add a stereo segment at `start`, wrapping overflow into the head."""
    n = len(buf)
    idx = (start + np.arange(len(seg))) % n
    np.add.at(buf, idx, seg)


def pan(mono, p):
    """Equal-power pan, p in [-1, 1]."""
    ang = (p + 1) * np.pi / 4
    return np.column_stack([mono * np.cos(ang), mono * np.sin(ang)])


def env_adsr(n, attack, decay, sustain, release):
    t = np.arange(n) / SR
    e = np.ones(n)
    a = t < attack
    e[a] = (t[a] / max(attack, 1e-6)) ** 0.8
    d = (t >= attack) & (t < attack + decay)
    e[d] = sustain + (1 - sustain) * np.exp(-2.5 * (t[d] - attack) / decay)
    e[t >= attack + decay] = sustain
    dur = n / SR
    r = t > dur - release
    e[r] *= np.clip((dur - t[r]) / max(release, 1e-6), 0, 1) ** 1.4
    return e


def osc(freq, n, kind="sine", vibrato_hz=0.0, vibrato_cents=0.0,
        vib_delay=0.12):
    t = np.arange(n) / SR
    f = np.full(n, float(freq))
    if vibrato_hz:
        depth = vibrato_cents / 1200
        ramp = np.clip((t - vib_delay) / 0.25, 0, 1)
        f = f * 2 ** (depth * ramp * np.sin(2 * np.pi * vibrato_hz * t))
    phase = 2 * np.pi * np.cumsum(f) / SR
    if kind == "sine":
        return np.sin(phase)
    if kind == "saw":
        return 2.0 * (phase / (2 * np.pi) % 1.0) - 1.0
    if kind == "square":
        return np.tanh(2.2 * np.sin(phase))
    if kind == "triangle":
        return 2.0 * np.abs(2.0 * (phase / (2 * np.pi) % 1.0) - 1.0) - 1.0
    raise ValueError(kind)


# --------------------------------------------------------------------------
# Instruments
# --------------------------------------------------------------------------

def pad_note(midi, n):
    """Detuned saw pair, one per ear: width without chorus mud."""
    f = mf(midi)
    left = osc(f * 2 ** (-6 / 1200), n, "saw")
    right = osc(f * 2 ** (6 / 1200), n, "saw")
    seg = np.column_stack([left, right])
    seg = biquad(seg, "lowpass", 1600)
    return seg * env_adsr(n, 0.45, 0.8, 0.75, 0.5)[:, None]


def pluck(midi, n, bright=1.0):
    """Decaying harmonic stack: higher partials die first (string physics)."""
    f = mf(midi)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k, amp in [(1, 1.0), (2, 0.45), (3, 0.22), (4, 0.1)]:
        out += amp * np.sin(2 * np.pi * f * k * t) \
            * np.exp(-t * (2.2 + 2.6 * k) / bright)
    return out * env_adsr(n, 0.003, 0.3, 0.25, 0.08)


def lead_note(midi, n):
    f = mf(midi)
    x = 0.75 * osc(f, n, "saw", vibrato_hz=5.4, vibrato_cents=28) \
        + 0.35 * osc(f / 2, n, "square", vibrato_hz=5.4, vibrato_cents=28)
    x = biquad(x, "lowpass", 3000)
    return x * env_adsr(n, 0.015, 0.18, 0.72, 0.09)


def bass_note(midi, n):
    f = mf(midi)
    x = osc(f, n, "sine") + 0.55 * osc(f, n, "triangle") \
        + 0.18 * osc(f * 2, n, "saw")
    x = biquad(x, "lowpass", 520)
    return x * env_adsr(n, 0.004, 0.14, 0.55, 0.05)


def kick(n=int(0.24 * SR)):
    t = np.arange(n) / SR
    f = 150 * (44 / 150) ** (t / (n / SR))
    phase = 2 * np.pi * np.cumsum(f) / SR
    click = biquad(rng.standard_normal(n), "highpass", 3000) \
        * np.exp(-t * 260) * 0.5
    return (np.sin(phase) * np.exp(-t * 13) + click)


def snare(n=int(0.19 * SR)):
    t = np.arange(n) / SR
    body = biquad(rng.standard_normal(n), "bandpass", 1900, 0.8) * 1.7
    tone_ = np.sin(2 * np.pi * 196 * t) * np.exp(-t * 42) * 0.7
    return (body * np.exp(-t * 24) + tone_) * 0.8


def hat(n=int(0.055 * SR), open_=False):
    if open_:
        n = int(0.22 * SR)
    t = np.arange(n) / SR
    x = biquad(rng.standard_normal(n), "highpass", 7800)
    return x * np.exp(-t * (26 if open_ else 95)) * 0.55


def taiko(n=int(0.55 * SR)):
    t = np.arange(n) / SR
    f = 96 * (47 / 96) ** (t / (n / SR))
    phase = 2 * np.pi * np.cumsum(f) / SR
    skin = biquad(rng.standard_normal(n), "lowpass", 900) \
        * np.exp(-t * 30) * 0.8
    return np.sin(phase) * np.exp(-t * 7.5) + skin


def choir_note(midi, n):
    """Saw stack through vowel formants (ah: 730/1090/2440) + slow tremolo."""
    f = mf(midi)
    x = osc(f, n, "saw") + 0.6 * osc(f * 2 ** (7 / 1200), n, "saw") \
        + 0.6 * osc(f * 2 ** (-7 / 1200), n, "saw")
    for hz, q, g in [(730, 4, 11), (1090, 6, 8), (2440, 9, 4)]:
        x = x + biquad(x, "peaking", hz, q, g)
    x = biquad(x, "lowpass", 3400)
    t = np.arange(n) / SR
    trem = 0.82 + 0.18 * np.sin(2 * np.pi * 4.6 * t)
    return x * trem * env_adsr(n, 0.35, 0.6, 0.8, 0.45)


def string_stab(midi, n):
    x = osc(mf(midi), n, "saw") + 0.5 * osc(mf(midi) * 2 ** (5 / 1200),
                                            n, "saw")
    x = biquad(x, "lowpass", 2100)
    return x * env_adsr(n, 0.006, 0.07, 0.3, 0.04)


# --------------------------------------------------------------------------
# Scene: 140 BPM D minor, Dm - Bb - F - C
# --------------------------------------------------------------------------

BPM, BARS = 140, 4
BAR = int(round(4 * 60 / BPM * SR))          # 75600 samples exactly
STEP = BAR // 16                              # 16th note
TOTAL = BAR * BARS
# (bass root midi, chord midis, arp midis)
PROG = [
    (38, [50, 53, 57, 60], [62, 65, 69, 65]),   # Dm7
    (34, [46, 50, 53, 57], [58, 62, 65, 62]),   # Bb maj7 colour
    (41, [53, 57, 60, 64], [65, 69, 72, 69]),   # Fmaj7
    (36, [48, 52, 55, 59], [60, 64, 67, 64]),   # Cmaj7
]
# Lead: (bar, step, length_steps, midi) — motif, answer, lift, lead-home
LEAD = [
    (0, 0, 3, 74), (0, 4, 2, 72), (0, 6, 2, 69), (0, 8, 6, 74),
    (1, 0, 3, 70), (1, 4, 2, 69), (1, 6, 2, 65), (1, 8, 6, 69),
    (2, 0, 3, 72), (2, 4, 2, 74), (2, 6, 2, 76), (2, 8, 6, 77),
    (3, 0, 3, 76), (3, 4, 2, 74), (3, 6, 2, 72), (3, 8, 4, 69),
    (3, 12, 3, 73),  # C# pickup: harmonic-minor pull back to Dm
]


def layer_pad():
    buf = np.zeros((TOTAL, 2))
    for bar, (root, chord, _) in enumerate(PROG):
        n = BAR + int(0.5 * SR)               # release overlaps next bar
        for midi in chord:
            add_circ(buf, pad_note(midi, n) * 0.16, bar * BAR)
        sub = osc(mf(root), BAR, "sine") \
            * env_adsr(BAR, 0.08, 0.6, 0.7, 0.3)
        add_circ(buf, pan(sub * 0.30, 0), bar * BAR)
    return buf


def layer_pulse():
    buf = np.zeros((TOTAL, 2))
    for bar, (_, _, arp) in enumerate(PROG):
        for s in range(16):
            midi = arp[s % 4] + (12 if s % 8 == 7 else 0)
            note = osc(mf(midi), STEP * 2, "square")
            note = biquad(note, "lowpass", 3400) \
                * env_adsr(STEP * 2, 0.003, 0.07, 0.22, 0.04)
            accent = 1.0 if s % 4 == 0 else 0.62
            add_circ(buf, pan(note * 0.20 * accent,
                              -0.45 if s % 2 == 0 else 0.45),
                     bar * BAR + s * STEP)
    return buf


def layer_groove():
    buf = np.zeros((TOTAL, 2))
    for bar, (root, _, _) in enumerate(PROG):
        base = bar * BAR
        for s in range(0, 16, 2):             # bass 8ths, octave hop end
            midi = root + (12 if s == 14 else 0)
            add_circ(buf, pan(bass_note(midi, STEP * 2) * 0.52, 0),
                     base + s * STEP)
        for beat in range(4):
            add_circ(buf, pan(kick() * 0.95, 0), base + beat * 4 * STEP)
            if beat in (1, 3):
                add_circ(buf, pan(snare() * 0.62, -0.08),
                         base + beat * 4 * STEP)
        for s in range(16):                   # hats: offbeat open, ghost 16ths
            if s % 4 == 2:
                add_circ(buf, pan(hat(open_=True) * 0.5, 0.25),
                         base + s * STEP)
            elif s % 2 == 1:
                add_circ(buf, pan(hat() * 0.34, 0.25), base + s * STEP)
        if bar == 3:                          # fill into the loop point
            for i, s in enumerate((12, 13, 14, 15)):
                add_circ(buf, pan(snare() * (0.3 + 0.16 * i), -0.08),
                         base + s * STEP)
    return buf


def layer_lead():
    buf = np.zeros((TOTAL, 2))
    delay = int(STEP * 3)                     # dotted 8th = 3 16ths
    for bar, step, length, midi in LEAD:
        n = length * STEP + int(0.1 * SR)
        note = lead_note(midi, n) * 0.34
        at = bar * BAR + step * STEP
        add_circ(buf, pan(note, -0.06), at)
        add_circ(buf, pan(note * 0.36, 0.38), at + delay)      # echo R
        add_circ(buf, pan(note * 0.18, -0.38), at + 2 * delay)  # echo L
    return buf


def layer_boss():
    buf = np.zeros((TOTAL, 2))
    for bar, (root, chord, _) in enumerate(PROG):
        base = bar * BAR
        # string ostinato: root/fifth 16ths, accent pattern 3-3-2 feel
        for s in range(16):
            midi = root + 24 + (7 if s % 4 == 2 else 0)
            accent = 1.0 if s in (0, 3, 6, 8, 11, 14) else 0.55
            add_circ(buf, pan(string_stab(midi, STEP) * 0.30 * accent,
                              -0.3 if s % 2 == 0 else 0.3),
                     base + s * STEP)
        for beat in (0, 2):                   # taiko half-time weight
            add_circ(buf, pan(taiko() * 0.85, 0), base + beat * 4 * STEP)
        add_circ(buf, pan(taiko() * 0.55, 0), base + 14 * STEP)
        for s in range(16):                   # double-time hats
            add_circ(buf, pan(hat() * 0.22, -0.25), base + s * STEP)
        # choir: chord top notes; bar 4 sings A-E pedal over Cmaj7
        # (Am7 colour = dominant tension pulling home to Dm)
        choir = [57, 64] if bar == 3 else [chord[2] + 12, chord[3] + 12]
        for midi in choir:
            seg = choir_note(midi, BAR + int(0.4 * SR)) * 0.13
            add_circ(buf, pan(seg, 0.12), base)
    return buf


# --------------------------------------------------------------------------
# Menu scene: 96 BPM, Am9 - Fmaj7 - Cmaj7 - G6, sparse and warm
# --------------------------------------------------------------------------

MENU_BPM = 96
MENU_BAR = int(round(4 * 60 / MENU_BPM * SR))  # 110250 exactly
MENU_TOTAL = MENU_BAR * 4
MENU_PROG = [
    (33, [57, 60, 64, 71]),   # Am9
    (29, [53, 57, 60, 64]),   # Fmaj7
    (36, [55, 59, 64, 71]),   # Cmaj7 (open voicing)
    (31, [55, 59, 62, 64]),   # G6
]
MENU_MELODY = [  # (bar, beat, midi) sparse pluck, lots of air
    (0, 0, 76), (0, 2, 72), (0, 3, 74),
    (1, 0, 72), (1, 2, 69),
    (2, 0, 71), (2, 1, 76), (2, 3, 74),
    (3, 0, 71), (3, 2, 67), (3, 3, 71),
]


def menu_loop():
    buf = np.zeros((MENU_TOTAL, 2))
    beat = MENU_BAR // 4
    for bar, (root, chord) in enumerate(MENU_PROG):
        n = MENU_BAR + int(0.6 * SR)
        for midi in chord:
            seg = pad_note(midi, n)
            seg = biquad(seg, "lowpass", 1100) * 0.15
            add_circ(buf, seg, bar * MENU_BAR)
        sub = osc(mf(root + 12), MENU_BAR, "sine") \
            * env_adsr(MENU_BAR, 0.1, 0.8, 0.65, 0.4)
        add_circ(buf, pan(sub * 0.34, 0), bar * MENU_BAR)
        # gentle 8th-note pluck arpeggio under the melody
        for s in range(8):
            midi = chord[s % len(chord)] + 12
            note = pluck(midi, beat, bright=0.8) * 0.16
            add_circ(buf, pan(note, -0.35 if s % 2 == 0 else 0.35),
                     bar * MENU_BAR + s * beat // 2)
    for bar, bt, midi in MENU_MELODY:
        note = pluck(midi, int(1.4 * SR), bright=1.1) * 0.42
        at = bar * MENU_BAR + bt * beat
        add_circ(buf, pan(note, -0.05), at)
        add_circ(buf, pan(note * 0.3, 0.4), at + int(0.375 * 60 / MENU_BPM
                                                    * SR * 2))
    return buf


# --------------------------------------------------------------------------
# Stingers: transition punctuation
# --------------------------------------------------------------------------

def _place_stereo(buf, seg, at):
    end = min(len(buf), at + len(seg))
    buf[at:end] += seg[:end - at]


def stinger_combat():
    """COMBAT START = taiko + kick + Dm string stab, then an A-pedal
    stab (dominant tension). Peak in the first 50 ms: punctuation,
    not a swell — the player must know the state changed NOW."""
    buf = np.zeros((int(1.6 * SR), 2))
    _place_stereo(buf, pan(taiko() * 1.0, 0), 0)
    _place_stereo(buf, pan(kick() * 0.9, 0), 0)
    for midi in (62, 65, 69):
        _place_stereo(buf, pan(string_stab(midi, int(0.5 * SR)) * 0.5,
                               -0.2), 0)
    beat = int(60 / BPM * SR)
    for midi in (57, 61, 64):  # A major-ish pedal stab
        _place_stereo(buf, pan(string_stab(midi, int(0.7 * SR)) * 0.45,
                               0.2), beat)
    riser = biquad(rng.standard_normal(beat), "bandpass", 1800, 1.2)
    riser *= np.linspace(0, 1, beat) ** 2 * 0.25
    _place_stereo(buf, pan(riser, 0), 0)
    return buf


def stinger_victory():
    """VICTORY = major pluck arpeggio up (D F# A D) over a warm pad:
    brighter, softer, resolving — opposite valence to combat."""
    buf = np.zeros((int(2.2 * SR), 2))
    step = int(0.16 * SR)
    for i, midi in enumerate((74, 78, 81, 86)):
        note = pluck(midi, int(1.2 * SR), bright=1.25) * 0.5
        _place_stereo(buf, pan(note, -0.3 + 0.2 * i), i * step)
    for midi in (62, 66, 69):
        seg = pad_note(midi, int(2.0 * SR)) * 0.14
        _place_stereo(buf, seg, 2 * step)
    return buf


def stinger_danger():
    """DANGER APPROACHING = low choir swell (D2+A2, minor second
    colour Eb2) + one taiko. Slower and darker than stinger_combat:
    combat is punctuation NOW, danger is a shadow growing."""
    buf = np.zeros((int(2.4 * SR), 2))
    for midi, panv, amp in [(38, -0.25, 0.5), (45, 0.25, 0.42),
                            (39, 0.0, 0.3)]:
        seg = choir_note(midi, int(2.2 * SR)) * amp
        _place_stereo(buf, pan(seg, panv), 0)
    _place_stereo(buf, pan(taiko() * 0.9, 0), int(0.55 * SR))
    return buf


def stage_stereo(x, target_db, peak_cap=0.89):
    rms = np.sqrt(np.mean(x ** 2)) + 1e-12
    gain = min(10 ** (target_db / 20) / rms,
               peak_cap / (np.max(np.abs(x)) + 1e-9))
    return x * gain


def flux_energy(x):
    """Spectral-flux onset energy: how much NEW sound starts per
    second. Intensity identity is event density, not just loudness —
    explore pulses, combat hits, boss hits more."""
    mono = np.mean(x, axis=1)
    frame, hop = 1024, 512
    mags = []
    for start in range(0, len(mono) - frame, hop):
        seg = mono[start:start + frame] * np.hanning(frame)
        mags.append(np.abs(np.fft.rfft(seg)))
    mags = np.array(mags)
    flux = np.sum(np.maximum(np.diff(mags, axis=0), 0), axis=1)
    # per unit loudness (RMS), not per mean magnitude: normalising by
    # mean magnitude penalises exactly the density boss adds
    rms = np.sqrt(np.mean(mono ** 2)) + 1e-9
    return float(np.mean(flux) / rms)


# --------------------------------------------------------------------------
# Transition logic simulation (v1.9.0) — the part players feel as
# "the music is nervous": layers flapping on/off at a threshold.
# --------------------------------------------------------------------------

LAYER_THRESHOLDS = [0.25, 0.5, 0.75]   # L1/L2/L3 on-intensity
HYSTERESIS = 0.08                      # off = on - 0.08 (same as Luau SetIntensity)
MIN_DWELL_BARS = 2                     # no layer change twice within 2 bars


def transition_sim_report(seconds=60.0, seed=5):
    """Noisy intensity -> layer states. Returns (changes, naive).

    Rules asserted: every change lands ON a bar line (quantized),
    no layer toggles twice within MIN_DWELL_BARS, and total changes
    stay musical while a naive threshold switch flaps."""
    sim_rng = np.random.default_rng(seed)
    dt = 0.1
    t = np.arange(0, seconds, dt)
    # gameplay intensity: slow arc + threshold-hugging noise (the
    # worst case: enemy count oscillating around the combat line)
    arc = 0.5 + 0.38 * np.sin(2 * np.pi * t / 47.0)
    noise = np.convolve(sim_rng.standard_normal(len(t)),
                        np.ones(5) / 5, mode="same") * 0.09
    intensity = np.clip(arc + noise, 0, 1)
    bar_s = BAR / SR
    state = [False] * len(LAYER_THRESHOLDS)
    last_change = [-1e9] * len(LAYER_THRESHOLDS)
    changes = []          # (time_s, layer, on)
    pending = {}          # layer -> desired state at next bar line
    for ti, inten in zip(t, intensity):
        for li, thr in enumerate(LAYER_THRESHOLDS):
            want = state[li]
            if not state[li] and inten >= thr:
                want = True
            elif state[li] and inten < thr - HYSTERESIS:
                want = False
            if want != state[li]:
                pending[li] = want
            elif li in pending and pending[li] == state[li]:
                del pending[li]   # signal came back: cancel quietly
        # apply pending only on a bar line, respecting dwell
        if abs(ti / bar_s - round(ti / bar_s)) < dt / bar_s / 2:
            for li in list(pending):
                if ti - last_change[li] >= MIN_DWELL_BARS * bar_s - 1e-9:
                    state[li] = pending.pop(li)
                    last_change[li] = ti
                    changes.append((float(ti), li, state[li]))
    # naive control: single threshold, immediate switching
    naive = 0
    prev = [False] * len(LAYER_THRESHOLDS)
    for inten in intensity:
        cur = [inten >= thr for thr in LAYER_THRESHOLDS]
        naive += sum(c != p for c, p in zip(cur, prev))
        prev = cur
    for ti, li, _on in changes:
        assert abs(ti / bar_s - round(ti / bar_s)) < 0.06, \
            f"layer change at {ti:.2f}s not on a bar line"
    for li in range(len(LAYER_THRESHOLDS)):
        times = [ti for ti, l, _ in changes if l == li]
        gaps = np.diff(times) if len(times) > 1 else [9e9]
        assert min(gaps) >= MIN_DWELL_BARS * bar_s - 0.11, \
            f"layer {li} flapped: dwell {min(gaps):.2f}s"
    assert len(changes) < naive / 3, \
        f"hysteresis+dwell must cut flapping: {len(changes)} vs naive {naive}"
    assert 2 <= len(changes) <= 24, \
        f"60s arc should breathe, not freeze or flap: {len(changes)}"
    print(f"transition sim: {len(changes)} layer changes/60s "
          f"(naive threshold: {naive}), all bar-quantized, "
          f"dwell >= {MIN_DWELL_BARS} bar, hysteresis {HYSTERESIS}")
    return changes, naive


# --------------------------------------------------------------------------
# Intensity smoothing (v2.0.0): raw gameplay intensity is spiky.
# Asymmetric EMA — attack fast (danger must register), release slow
# (music must not calm down the frame an enemy dies). Same constants
# as MusicCrossfade.luau SetIntensitySmoothed.
# --------------------------------------------------------------------------

ATTACK_TAU = 0.35    # seconds to ~63% of a rising step
RELEASE_TAU = 2.8    # seconds to ~63% of a falling step

def smooth_intensity(raw, dt=0.1):
    out, cur = [], 0.0
    for v in raw:
        tau = ATTACK_TAU if v > cur else RELEASE_TAU
        cur += (v - cur) * (1 - np.exp(-dt / tau))
        out.append(cur)
    return np.array(out)


def intensity_smoothing_report():
    dt = 1 / 30  # heartbeat-rate updates, as in the Luau caller
    # step up at t=1 (ambush), step down at t=6 (area clear)
    raw = np.concatenate([np.full(30, 0.1), np.full(150, 0.95),
                          np.full(240, 0.05)])
    sm = smooth_intensity(raw, dt)
    t = np.arange(len(raw)) * dt
    reach = t[np.argmax(sm > 0.75)] - 1.0
    calm = t[180 + np.argmax(sm[180:] < 0.25)] - 6.0
    assert reach < 1.2, f"ambush must register fast: {reach:.2f}s"
    assert calm > 3.0, f"music calmed too fast: {calm:.2f}s"
    # noisy hover: variance must collapse, no zipper steps
    rng_n = np.random.default_rng(7)
    noisy = np.clip(0.55 + np.convolve(
        rng_n.standard_normal(1800), np.ones(9) / 9, mode="same") * 0.22,
        0, 1)
    sm_n = smooth_intensity(noisy, dt)
    assert np.var(sm_n[150:]) < 0.3 * np.var(noisy[150:]), \
        "smoothing must kill intensity jitter"
    assert np.max(np.abs(np.diff(sm_n))) < 0.05, "zipper step in layers"
    print(f"intensity smoothing: ambush reaches 0.75 in {reach:.2f}s, "
          f"calms below 0.25 after {calm:.2f}s, jitter variance "
          f"{np.var(noisy[150:]):.3f}->{np.var(sm_n[150:]):.3f}, "
          f"max step {np.max(np.abs(np.diff(sm_n))):.3f}/frame@30Hz")
    return reach, calm


# --------------------------------------------------------------------------
# Render + master + QA
# --------------------------------------------------------------------------

def master_loop(x, target_rms_db):
    """Master the loop twice, keep pass 2: seam state == end state."""
    doubled = np.vstack([x, x])
    y, info = master(doubled, target_rms_db=target_rms_db,
                     hp_hz=30, mud_db=-1.5, presence_db=-2.0, air_db=1.0)
    return y[len(x):], info


def centroid(x):
    mono = np.mean(x, axis=1)
    mag = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
    freqs = np.fft.rfftfreq(len(mono), 1 / SR)
    return float(np.sum(freqs * mag ** 2) / (np.sum(mag ** 2) + 1e-12))


def seam_jump(x):
    return float(np.max(np.abs(x[0] - x[-1])))


def write_wav(path, x):
    frames = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(SR)
        wav.writeframes(frames)
    return os.path.getsize(path)


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)

    raw = {"stem_l0_pad": layer_pad(), "stem_l1_pulse": layer_pulse(),
           "stem_l2_groove": layer_groove(), "stem_l3_lead": layer_lead(),
           "stem_l4_boss_peak": layer_boss()}
    # Stems staged by RMS with a peak cap: peak-only staging left the
    # groove stem at -26.9 dB RMS (crest-heavy drums) vs pad -21.1,
    # so "adding groove" barely changed the mix. RMS targets make
    # each layer's intensity contribution real; cap keeps subsets safe.
    stem_rms = {"stem_l0_pad": -21.0, "stem_l1_pulse": -22.0,
                "stem_l2_groove": -21.5, "stem_l3_lead": -21.0,
                "stem_l4_boss_peak": -21.0}
    # crest-heavy drum stems get gentle saturation first, or RMS
    # staging is peak-capped into inaudibility (groove was -25.8)
    drive = {"stem_l2_groove": 2.0, "stem_l4_boss_peak": 1.5}
    stems = {}
    for k, v in raw.items():
        if k in drive:
            v = np.tanh(v * drive[k]) / np.tanh(drive[k]) \
                * np.max(np.abs(v))
        stems[k] = stage_stereo(v, stem_rms[k], peak_cap=0.5)

    mixes = {
        "music_explore_loop": (stems["stem_l0_pad"]
                               + 0.85 * stems["stem_l1_pulse"], -16.0),
        "music_combat_loop": (stems["stem_l0_pad"] + stems["stem_l1_pulse"]
                              + stems["stem_l2_groove"]
                              + stems["stem_l3_lead"], -14.5),
        "music_boss_loop": (stems["stem_l0_pad"] + stems["stem_l1_pulse"]
                            + stems["stem_l2_groove"]
                            + stems["stem_l3_lead"]
                            + stems["stem_l4_boss_peak"], -13.5),
        "music_menu_loop": (menu_loop(), -17.0),
    }
    rendered = {}
    print(f"{'file':22s} {'dur':>5s} {'RMSdB':>6s} {'peak':>5s} "
          f"{'centr':>6s} {'seam':>7s}  bytes")
    for name, x in stems.items():
        size = write_wav(os.path.join(out_dir, name + ".wav"), x)
        rendered[name] = x
        print(f"{name:22s} {len(x)/SR:5.2f} {rms_db(x):6.1f} "
              f"{np.max(np.abs(x)):5.2f} {centroid(x):6.0f} "
              f"{seam_jump(x):7.4f}  {size}")
    for name, (x, target) in mixes.items():
        y, info = master_loop(x, target)
        size = write_wav(os.path.join(out_dir, name + ".wav"), y)
        rendered[name] = y
        print(f"{name:22s} {len(y)/SR:5.2f} {rms_db(y):6.1f} "
              f"{np.max(np.abs(y)):5.2f} {centroid(y):6.0f} "
              f"{seam_jump(y):7.4f}  {size}  "
              f"(comp GR {info['comp_gr_db']} dB, "
              f"LUFS~{info['after']['lufs_approx']})")

    # saturate: sparse transient stingers are crest-capped far
    # below their loudness target without density (was -22.4 RMS)
    stingers = {
        "stinger_combat": stage_stereo(
            np.tanh(stinger_combat() * 2.4) / np.tanh(2.4), -14.0),
        "stinger_victory": stage_stereo(
            np.tanh(stinger_victory() * 1.7) / np.tanh(1.7), -15.5),
        "stinger_danger": stage_stereo(
            np.tanh(stinger_danger() * 1.6) / np.tanh(1.6), -15.0),
    }
    for name, x in stingers.items():
        size = write_wav(os.path.join(out_dir, name + ".wav"), x)
        rendered[name] = x
        print(f"{name:22s} {len(x)/SR:5.2f} {rms_db(x):6.1f} "
              f"{np.max(np.abs(x)):5.2f} {centroid(x):6.0f} "
              f"{'—':>7s}  {size}")

    # ---- QA assertions -------------------------------------------------
    assert BAR * SR // SR == BAR and TOTAL == 302400, "bar math"
    assert all(len(s) == TOTAL for s in stems.values()), "stem lengths"
    subset = stems["stem_l0_pad"] + stems["stem_l2_groove"]
    assert np.max(np.abs(subset)) < 1.0, "stem subset must sum safely"
    for name in mixes:
        y = rendered[name]
        assert np.max(np.abs(y)) <= 0.8901, f"{name} ceiling"
        assert seam_jump(y) < 0.06, f"{name} loop seam clicks"
        corr = np.corrcoef(y[:, 0], y[:, 1])[0, 1]
        assert corr < 0.995, f"{name} must have stereo width"
    r = {k: rms_db(rendered[k]) for k in mixes}
    assert r["music_menu_loop"] < r["music_explore_loop"] \
        < r["music_combat_loop"] < r["music_boss_loop"], \
        f"intensity RMS ordering {r}"
    assert centroid(rendered["music_boss_loop"]) \
        > centroid(rendered["music_explore_loop"]), \
        "boss must measure brighter/denser than explore"
    assert len(rendered["music_menu_loop"]) == MENU_TOTAL
    # every one of the 32 stem subsets must sum without clipping:
    # the engine may crossfade through any combination mid-transition
    stem_list = list(stems.values())
    worst = 0.0
    for mask in range(32):
        combo = sum(stem_list[i] for i in range(5) if mask >> i & 1) \
            if mask else np.zeros_like(stem_list[0])
        worst = max(worst, float(np.max(np.abs(combo))))
    assert worst < 0.99, f"stem subset peak {worst:.2f} clips"
    # intensity identity: centroid + onset energy rise with state
    cents = {k: centroid(rendered[k]) for k in mixes}
    assert cents["music_explore_loop"] < cents["music_combat_loop"] \
        < cents["music_boss_loop"], f"centroid ordering {cents}"
    flux = {k: flux_energy(rendered[k]) for k in mixes}
    assert flux["music_menu_loop"] < flux["music_explore_loop"] \
        < flux["music_combat_loop"] < flux["music_boss_loop"], \
        f"onset-energy ordering {flux}"
    print(f"flux menu/explore/combat/boss = "
          f"{flux['music_menu_loop']:.3f}/{flux['music_explore_loop']:.3f}/"
          f"{flux['music_combat_loop']:.3f}/{flux['music_boss_loop']:.3f}; "
          f"worst subset peak {worst:.2f}")
    # equal-power crossfade dips less than linear (uncorrelated stems):
    # simulate explore->boss over one bar, compare midpoint RMS
    a = rendered["music_explore_loop"][:BAR]
    b = rendered["music_boss_loop"][:BAR]
    t = np.linspace(0, 1, BAR)[:, None]
    lin = a * (1 - t) + b * t
    eqp = a * np.cos(t * np.pi / 2) + b * np.sin(t * np.pi / 2)
    mid = slice(BAR // 2 - 4096, BAR // 2 + 4096)
    assert rms_db(eqp[mid]) > rms_db(lin[mid]) + 0.5, \
        "equal-power crossfade must dip less than linear"
    # stinger identity: combat lands instantly + louder/darker,
    # victory brighter + softer
    sc, sv = rendered["stinger_combat"], rendered["stinger_victory"]
    env_c = np.max(np.abs(sc), axis=1)
    assert np.argmax(env_c) < 0.08 * len(sc), "combat stinger peak late"
    assert rms_db(sc) > rms_db(sv) + 0.8, "combat stinger louder"
    assert centroid(sv) > centroid(sc), "victory brighter than combat"
    assert len(sc) / SR < 2.0 and len(sv) / SR < 2.6, "stingers short"
    sd = rendered["stinger_danger"]
    # smoothed envelope: a single formant-filter spike is not the
    # swell the ear tracks
    env_d = np.convolve(np.max(np.abs(sd), axis=1),
                        np.ones(2205) / 2205, mode="same")
    assert centroid(sd) < centroid(sc), "danger darker than combat"
    assert np.argmax(env_d) > 0.12 * len(sd), \
        "danger swells in, combat lands instantly"
    assert len(sd) / SR < 2.8, "danger stinger bounded"
    transition_sim_report()
    intensity_smoothing_report()
    print("\nAdaptive music QA PASS: exact bars, equal stems, all 32 "
          "subsets safe, ceiling held, seams quiet, RMS+centroid+flux "
          "menu<explore<combat<boss, equal-power fade wins, stingers "
          "separated (+danger swell), transitions flap-free, intensity\n" "smoothing asymmetric. Ear in-scene is final judge.")


if __name__ == "__main__":
    main()
