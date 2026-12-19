#!/usr/bin/env python3
"""Creature vocalizations — game-audio v1.7.0 (numpy only).

Twelve voices built identity-first, same rule as sfx_pack.py: a
creature is recognised by its FORMANTS (vocal-tract resonances that
stay put while f0 moves), its roughness rate, its syllable pattern
and its pitch contour — not by a pitch-bent beep with a label.

  wolf_howl     f0 360->640->430, open vowel formants, slow vibrato,
                almost no roughness: a howl is smooth and lonely
  bear_growl    f0 52-80, closed formants 220/520/860, 13 Hz deep
                roughness, darkest voice in the set
  lion_roar     f0 85->150->70, formants 300/720/1150, 21 Hz
                roughness + breath: chest, not throat (cf. dragon)
  boar_grunt    4 short nasal grunts, f0 ~115 bursts, formant 500/
                1100, each grunt a separate envelope syllable
  bird_chirp    3 FM syllables sweeping 3.4->4.6 kHz, pure tone,
                no formants, no roughness: syrinx, not throat
  owl_hoot      2 low hoots f0 ~330, sine-heavy, formant 380/760,
                soft attack: the anti-chirp
  bat_screech   4 descending chirps 6.8->4.2 kHz, harsh edge,
                brightest voice in the set
  raptor_screech f0 1900->850 with formants 1400/2600/3800 and
                34 Hz roughness: a throat screech, not a whistle
  frog_croak    3 pulsed croaks, f0 ~175, 27 Hz pulse train inside
                each croak, formant 850: a balloon, not a voice
  cat_meow      f0 560->880->480 AND formants glide 700->1100->600
                (the "miaow" vowel morph is the identity)
  goblin_cackle 5 short formant bursts, pitch stepping down
                720->430: laughter rhythm, not a tone
  slime_bloop   wet sine chirp bending up 300->720 + bubble pops,
                no formants/roughness: jelly, not animal

Formant identity QA: for voiced creatures the smoothed spectrum
must show resonance peaks near the designed formants (peaks that
stay fixed while f0 moves are what a listener hears as "throat
size"); syllable counts are measured from the envelope; f0 is
tracked by band-limited spectral peak (zero-crossing lies on
formant voices — see sfx_pack). Neighbours asserted apart:
bear darker+rougher than wolf, bat brighter than bird, owl far
below bird, frog rougher than owl.

    python3 examples/creature_vocals.py [output_dir]

Spectral proof only. Mohammed's ear judges whether the wolf howls
or merely whistles.
"""
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfx_pack as sp  # noqa: E402  (primitives + measure + finish)

SR = sp.SR
rng = np.random.default_rng(23)
# sfx_pack primitives draw from its own seeded rng; reseed so this
# pack is deterministic regardless of import order.
sp.rng = np.random.default_rng(23)


def voice(dur, f0_points, formants, rough_hz=0, rough_depth=0.0,
          breath=0.0, breath_hz=900, drive=2.2, sub=0.3, lp=3200,
          attack=0.15, release=0.4, vibrato_hz=0.0, vibrato_depth=0.0):
    """Glottal source -> formant bank -> roughness/breath/envelope.

    The one recipe every throat in this file shares; creatures differ
    only in the parameter values, which is the point: identity is
    parameters, and the QA below measures them back."""
    f0 = sp.contour(dur, f0_points)
    t = sp.t_axis(dur)
    if vibrato_hz:
        ramp = np.clip((t - 0.25) / 0.5, 0, 1)
        f0 = f0 * (1 + vibrato_depth * ramp
                   * np.sin(2 * np.pi * vibrato_hz * t))
    f0 = f0 * (1 + 0.015 * np.convolve(
        rng.standard_normal(len(f0)), np.ones(1024) / 1024, mode="same"))
    src = (sp.osc(f0, "saw") + 0.85 * sp.osc(f0, "sine")
           + sub * sp.osc(f0 * 0.5, "sine")
           + 0.2 * sp.osc(f0 * 2.01, "saw"))
    src = sp.saturate(src, drive)
    x = sp.formant_bank(src, formants)
    x = sp.biquad(x, "lowpass", lp)
    if breath:
        air = sp.biquad(sp.noise(dur), "bandpass", breath_hz, 0.6) * 2.0
        x = x + breath * sp.biquad(air, "lowpass", lp)
    if rough_hz:
        x = sp.am(x, rough_hz, rough_depth, jitter=0.25)
    x *= sp.env(dur, attack=attack, decay=dur * 0.3, sustain=0.85,
                release=release)
    return x


def wolf_howl():
    """HOWL = smooth rising-falling f0, open vowel, vibrato, no grit."""
    x = voice(2.4, [(0, 360), (0.5, 560), (1.1, 640), (1.9, 520),
                    (2.4, 430)],
              [(520, 4, 11), (980, 6, 8), (2400, 8, 4)],
              breath=0.12, breath_hz=1400, drive=1.5, sub=0.1,
              lp=3600, attack=0.35, release=0.7,
              vibrato_hz=5.2, vibrato_depth=0.02)
    return sp.finish(sp.reverb(x, tail=1.4, decay=3.0, wet=0.3,
                               damp_hz=3000))


def bear_growl():
    """GROWL = lowest f0, closed mouth, slowest deepest roughness."""
    x = voice(1.9, [(0, 54), (0.4, 78), (1.3, 70), (1.9, 48)],
              [(220, 3.5, 13), (520, 5, 9), (860, 7, 5)],
              rough_hz=13, rough_depth=0.7, breath=0.18,
              breath_hz=520, drive=3.2, lp=1500, attack=0.14,
              release=0.6)
    return sp.finish(sp.reverb(x, tail=0.9, decay=3.6, wet=0.2,
                               damp_hz=1700))


def lion_roar():
    """ROAR = chest resonance, breath blast, roughness; smaller and
    breathier than the dragon (formants higher, tail shorter)."""
    x = voice(2.0, [(0, 88), (0.25, 138), (0.8, 150), (1.5, 108),
                    (2.0, 70)],
              [(300, 3.5, 13), (720, 5, 11), (1150, 7, 8),
               (2300, 9, 5)],
              rough_hz=21, rough_depth=0.55, breath=0.6,
              breath_hz=850, drive=2.7, lp=3000, attack=0.2,
              release=0.65)
    return sp.finish(sp.reverb(x, tail=1.2, decay=3.2, wet=0.28,
                               damp_hz=2500))


def boar_grunt():
    """GRUNT = repeated short nasal bursts; the repetition IS it."""
    layers = []
    for i, at in enumerate([0.0, 0.34, 0.66, 1.02]):
        dur = 0.24
        f0 = 144 - i * 8
        g = voice(dur, [(0, f0), (0.08, f0 * 1.12), (dur, f0 * 0.82)],
                  [(500, 4, 13), (1100, 6, 12), (1900, 8, 8)],
                  rough_hz=26, rough_depth=0.45, breath=0.45,
                  breath_hz=1250, drive=2.6, sub=0.08, lp=3400,
                  attack=0.02, release=0.09)
        layers.append(sp.place(0, g, at))
    return sp.finish(sp.mix(*layers))


def bird_chirp():
    """CHIRP = pure FM syllables from a syrinx: no formants, no grit,
    each syllable a fast upward sweep with a harmonic kiss."""
    layers = []
    for i, at in enumerate([0.0, 0.3, 0.62]):
        dur = 0.17
        base = 3350 + i * 260
        f = sp.contour(dur, [(0, base), (0.07, base * 1.38),
                             (dur, base * 1.12)])
        x = sp.osc(f, "sine") + 0.18 * sp.osc(f * 2, "sine")
        x *= sp.env(dur, attack=0.012, decay=0.07, sustain=0.55,
                    release=0.07)
        layers.append(sp.place(0, x, at))
    return sp.finish(sp.reverb(sp.mix(*layers), tail=0.5, decay=4.5,
                               wet=0.16, damp_hz=8000))


def owl_hoot():
    """HOOT = two soft low sine hoots; formant colour, no edge."""
    layers = []
    for at, f0 in [(0.0, 338), (0.72, 318)]:
        dur = 0.52
        x = voice(dur, [(0, f0 * 0.94), (0.16, f0), (dur, f0 * 0.9)],
                  [(380, 4, 10), (760, 6, 5)],
                  breath=0.05, breath_hz=900, drive=1.1, sub=0.05,
                  lp=1400, attack=0.09, release=0.24)
        layers.append(sp.place(0, x, at))
    return sp.finish(sp.reverb(sp.mix(*layers), tail=0.9, decay=3.4,
                               wet=0.26, damp_hz=1800))


def bat_screech():
    """SCREECH (bat) = descending near-ultrasonic chirps, harsh edge.
    Kept audible (6.8->4.2 kHz); real bats are above hearing."""
    layers = []
    for i, at in enumerate([0.0, 0.22, 0.44, 0.68]):
        dur = 0.15
        f = sp.contour(dur, [(0, 6800 - i * 300),
                             (dur, 4200 - i * 200)])
        x = sp.osc(f, "sine") + 0.3 * sp.osc(f, "square")
        x = sp.biquad(x, "highpass", 2600)
        x *= sp.env(dur, attack=0.006, decay=0.05, sustain=0.5,
                    release=0.06)
        layers.append(sp.place(0, x, at))
    return sp.finish(sp.mix(*layers))


def raptor_screech():
    """SCREECH (raptor) = a THROAT screech: high f0 falling, high
    formants, fast roughness — harsh where the bat is pure."""
    x = voice(1.15, [(0, 1850), (0.18, 1980), (0.7, 1250),
                     (1.15, 840)],
              [(1400, 4, 11), (2600, 6, 9), (3800, 8, 6)],
              rough_hz=34, rough_depth=0.5, breath=0.35,
              breath_hz=2400, drive=2.4, sub=0.05, lp=7200,
              attack=0.05, release=0.4)
    return sp.finish(sp.reverb(x, tail=0.8, decay=3.8, wet=0.24,
                               damp_hz=5200))


def frog_croak():
    """CROAK = pulsed balloon: each croak is a 27 Hz pulse train
    through one big formant; three croaks, spacing widens."""
    layers = []
    for at in [0.0, 0.48, 1.02]:
        dur = 0.34
        x = voice(dur, [(0, 168), (0.1, 186), (dur, 152)],
                  [(850, 3.5, 14), (1700, 6, 5)],
                  rough_hz=27, rough_depth=0.82, breath=0.06,
                  breath_hz=800, drive=2.0, lp=2200, attack=0.03,
                  release=0.12)
        layers.append(sp.place(0, x, at))
    return sp.finish(sp.mix(*layers))


def cat_meow():
    """MEOW = the vowel morph: formants glide with the f0 arc
    (mi-OW), built as two formant banks crossfaded."""
    dur = 0.95
    f0 = sp.contour(dur, [(0, 560), (0.3, 880), (0.62, 760),
                          (dur, 470)])
    src = sp.saturate(sp.osc(f0, "saw") + 0.8 * sp.osc(f0, "sine"), 1.7)
    bright = sp.formant_bank(src, [(1100, 4, 12), (2300, 6, 8),
                                   (3200, 8, 4)])
    dark = sp.formant_bank(src, [(620, 4, 12), (1050, 6, 7),
                                 (2500, 8, 3)])
    t = sp.t_axis(dur) / dur
    morph = np.clip(np.sin(np.pi * np.clip(t, 0, 1)) ** 1.2, 0, 1)
    x = dark * (1 - morph) + bright * morph
    x = sp.biquad(x, "lowpass", 4200)
    x *= sp.env(dur, attack=0.07, decay=0.3, sustain=0.85, release=0.3)
    return sp.finish(sp.reverb(x, tail=0.45, decay=4.2, wet=0.14,
                               damp_hz=4200))


def goblin_cackle():
    """CACKLE = laughter rhythm: 5 short nasal bursts stepping down
    in pitch, gaps as important as bursts."""
    layers = []
    for i in range(5):
        dur = 0.15
        f0 = 730 - i * 72
        g = voice(dur, [(0, f0), (0.05, f0 * 1.15), (dur, f0 * 0.8)],
                  [(650, 4, 12), (1450, 6, 9), (2600, 8, 5)],
                  rough_hz=30, rough_depth=0.35, breath=0.2,
                  breath_hz=1600, drive=2.3, sub=0.05, lp=4600,
                  attack=0.012, release=0.06)
        layers.append(sp.place(0, g, i * 0.21))
    return sp.finish(sp.reverb(sp.mix(*layers), tail=0.6, decay=4.0,
                               wet=0.2, damp_hz=4200))


def slime_bloop():
    """BLOOP = wet jelly: sine chirp bending UP (surface tension
    releasing) + two bubble pops. No throat anywhere."""
    dur = 0.7
    f = sp.contour(dur, [(0, 290), (0.32, 640), (0.5, 720),
                         (dur, 540)])
    x = sp.osc(f, "sine") + 0.22 * sp.osc(f * 2, "sine")
    x = sp.biquad(x, "lowpass", 1600)
    x *= sp.env(dur, attack=0.03, decay=0.3, sustain=0.5, release=0.28)
    layers = [x]
    for at, bf in [(0.42, 980), (0.58, 1240)]:
        pop = sp.tone(0.09, bf * 0.6, bf) \
            * sp.env(0.09, 0.004, 0.035, 0.2, 0.04)
        layers.append(sp.place(0, pop * 0.5, at))
    return sp.finish(sp.mix(*layers))


RECIPES = {
    "wolf_howl": wolf_howl, "bear_growl": bear_growl,
    "lion_roar": lion_roar, "boar_grunt": boar_grunt,
    "bird_chirp": bird_chirp, "owl_hoot": owl_hoot,
    "bat_screech": bat_screech, "raptor_screech": raptor_screech,
    "frog_croak": frog_croak, "cat_meow": cat_meow,
    "goblin_cackle": goblin_cackle, "slime_bloop": slime_bloop,
}

# Designed formants per voiced creature — QA must find resonance
# peaks near at least two of them in the smoothed spectrum.
FORMANTS = {
    "wolf_howl": [520, 980, 2400],
    "bear_growl": [220, 520, 860],
    "lion_roar": [300, 720, 1150],
    "boar_grunt": [500, 1100, 1900],
    "owl_hoot": [380, 760],
    "raptor_screech": [1400, 2600, 3800],
    "frog_croak": [850, 1700],
    "cat_meow": [650, 1100, 2300],  # morph range
    "goblin_cackle": [650, 1450, 2600],
}

SYLLABLES = {"boar_grunt": 4, "bird_chirp": 3, "owl_hoot": 2,
             "bat_screech": 4, "frog_croak": 3, "goblin_cackle": 5}

# Loudness = body size. Peak-normalising every voice made the slime
# (-9.6 dB RMS) and cat (-10.1) the loudest creatures in the set,
# over the lion. RMS staging: big throats loud, small/bright voices
# polite (brightness already reads loud to the ear).
RMS_TARGETS = {
    "wolf_howl": -13.5, "bear_growl": -13.0, "lion_roar": -12.5,
    "boar_grunt": -15.0, "bird_chirp": -16.0, "owl_hoot": -15.5,
    "bat_screech": -16.0, "raptor_screech": -14.5, "frog_croak": -15.5,
    "cat_meow": -15.0, "goblin_cackle": -14.5, "slime_bloop": -16.0,
}


# ---------------------------------------------------------------------------
# Formant / syllable / f0 measurement
# ---------------------------------------------------------------------------

def _moving_avg(x, kernel):
    """Box moving average via cumsum (np.convolve is O(n*k) here)."""
    xp = np.pad(x, (kernel // 2, kernel - 1 - kernel // 2), mode="edge")
    csum = np.concatenate([[0.0], np.cumsum(xp)])
    return (csum[kernel:] - csum[:-kernel]) / kernel


def _peak_segment(x, half_s=0.3):
    """Segment around the loudest moment: the steady-state voice,
    where formants/roughness are what a listener judges."""
    env = _moving_avg(np.abs(x), 2048)
    peak = int(np.argmax(env))
    half = int(half_s * SR)
    return x[max(0, peak - half):peak + half]


def formant_hits(x, designed, tol=0.28):
    """Designed formants with a resonance peak nearby in the
    log-smoothed spectrum of the loudest segment. Peaks are judged
    by PROMINENCE over their local neighbourhood, not global max:
    upper formants are real but quieter than F1, and a global
    threshold deletes exactly the peaks that prove a tract."""
    seg = _peak_segment(x)
    mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
    freqs = np.fft.rfftfreq(len(seg), 1 / SR)
    keep = freqs >= 60
    freqs, mag = freqs[keep], mag[keep]
    grid = np.linspace(np.log(freqs[0]), np.log(freqs[-1]), 900)
    interp = np.interp(grid, np.log(freqs), mag)
    smooth = _moving_avg(interp, 15)
    gf = np.exp(grid)
    peaks = []
    for i in range(2, len(smooth) - 2):
        if smooth[i] >= smooth[i - 1] and smooth[i] >= smooth[i + 1]:
            lo = np.searchsorted(gf, gf[i] / 1.5)
            hi = np.searchsorted(gf, gf[i] * 1.5)
            local_min = min(np.min(smooth[lo:i + 1]),
                            np.min(smooth[i:hi]))
            if smooth[i] >= 1.3 * local_min \
                    and smooth[i] >= 0.04 * np.max(smooth):
                peaks.append(float(gf[i]))
    return [f for f in designed
            if any(abs(p - f) / f <= tol for p in peaks)], peaks


def count_syllables(x):
    """Envelope maxima: 46 ms smoothing (kills intra-croak pulse
    ripple, keeps syllable gaps), peaks >40% of max, >=130 ms
    apart, with a real valley (<50% of peak) between syllables."""
    env = _moving_avg(np.abs(x), 2048)[::16]
    thresh = 0.4 * np.max(env)
    count, last = 0, -10 ** 9
    for i in range(1, len(env) - 1):
        if env[i] > thresh and env[i] >= env[i - 1] \
                and env[i] >= env[i + 1] \
                and i - last > int(0.13 * SR / 16):
            if count == 0 or np.min(env[last:i]) < 0.5 * env[i]:
                count += 1
                last = i
    return count


def mod_depth(x, lo=12, hi=45):
    """Roughness depth: 12-45 Hz envelope modulation inside the
    loudest segment, detrended. (Whole-file envelope depth lies:
    attack/decay shape and syllable gaps swamp throat roughness —
    a smooth howl measured 0.72, a chirp 1.17.)"""
    seg = _peak_segment(x, half_s=0.35)
    env = _moving_avg(np.abs(seg), 256)
    detrended = env - _moving_avg(env, 4096)
    mag = np.abs(np.fft.rfft(detrended * np.hanning(len(detrended))))
    freqs = np.fft.rfftfreq(len(detrended), 1 / SR)
    band = (freqs >= lo) & (freqs <= hi)
    depth = np.sqrt(np.sum(mag[band] ** 2)) \
        / (np.mean(env) * len(env) / 2) * np.sqrt(2)
    return float(depth)


def f0_track(x, lo, hi, frac_lo=0.15, frac_hi=0.75):
    """Median short-window spectral peak inside [lo, hi] Hz."""
    peaks = []
    for start in np.linspace(frac_lo, frac_hi - 0.1, 7):
        seg = x[int(len(x) * start):int(len(x) * (start + 0.1))]
        mag = np.abs(np.fft.rfft(seg * np.hanning(len(seg))))
        freqs = np.fft.rfftfreq(len(seg), 1 / SR)
        band = (freqs >= lo) & (freqs <= hi)
        peaks.append(float(freqs[band][np.argmax(mag[band])]))
    return float(np.median(peaks))


CRITERIA = {
    "wolf_howl": [
        ("long howl >2.2s", lambda m, x: m["dur"] > 2.2),
        ("smooth: modulation depth <0.15",
         lambda m, x: mod_depth(x) < 0.15),
        ("f0 in howl band 380-760",
         lambda m, x: 380 <= f0_track(x, 250, 900) <= 760),
        ("centroid mid 500-2200", lambda m, x: 500 < m["centroid"] < 2200),
    ],
    "bear_growl": [
        ("dominant f0 <170Hz", lambda m, x: m["dom_hz"] < 170),
        ("darkest centroid <850", lambda m, x: m["centroid"] < 850),
        ("slow roughness 8-22Hz deep",
         lambda m, x: 8 <= m["rough_hz"] <= 22 and mod_depth(x) > 0.35),
    ],
    "lion_roar": [
        ("f0 in roar band 70-190Hz (dom peak is F1 formant)",
         lambda m, x: 70 <= f0_track(x, 55, 230) <= 190
         and m["dom_hz"] < 460),
        ("formant band >32%", lambda m, x: m["formant"] > 0.32),
        ("roughness 14-34Hz", lambda m, x: 14 <= m["rough_hz"] <= 34),
        ("long >1.8s", lambda m, x: m["dur"] > 1.8),
    ],
    "boar_grunt": [
        ("4 grunt syllables", lambda m, x: count_syllables(x) == 4),
        ("nasal mid centroid 380-1900",
         lambda m, x: 380 < m["centroid"] < 1900),
    ],
    "bird_chirp": [
        ("3 chirp syllables", lambda m, x: count_syllables(x) == 3),
        ("bright centroid >3200", lambda m, x: m["centroid"] > 3200),
        ("pure: high band >55%", lambda m, x: m["high"] > 0.55),
        ("pure: modulation depth <0.2", lambda m, x: mod_depth(x) < 0.2),
    ],
    "owl_hoot": [
        ("2 hoot syllables", lambda m, x: count_syllables(x) == 2),
        ("low f0 260-440Hz", lambda m, x: 260 <= f0_track(x, 200, 520)
         <= 440),
        ("dark centroid <950", lambda m, x: m["centroid"] < 950),
    ],
    "bat_screech": [
        ("4 screech syllables", lambda m, x: count_syllables(x) == 4),
        ("brightest centroid >4200", lambda m, x: m["centroid"] > 4200),
        ("high band >70%", lambda m, x: m["high"] > 0.70),
    ],
    "raptor_screech": [
        ("harsh centroid 1400-4200",
         lambda m, x: 1400 < m["centroid"] < 4200),
        ("roughness 22-50Hz", lambda m, x: 22 <= m["rough_hz"] <= 50),
        ("f0 falls (early>late)",
         lambda m, x: f0_track(x, 700, 2600, 0.02, 0.3)
         > 1.25 * f0_track(x, 500, 2000, 0.6, 0.92)),
    ],
    "frog_croak": [
        ("3 croak syllables", lambda m, x: count_syllables(x) == 3),
        ("pulsed roughness 18-40Hz deep",
         lambda m, x: 18 <= m["rough_hz"] <= 40 and mod_depth(x) > 0.45),
        ("formant band >35%", lambda m, x: m["formant"] > 0.35),
    ],
    "cat_meow": [
        ("f0 arc rises then falls",
         lambda m, x: f0_track(x, 350, 1200, 0.2, 0.45)
         > 1.2 * f0_track(x, 300, 1000, 0.7, 0.95)),
        ("mid centroid 700-2600", lambda m, x: 700 < m["centroid"] < 2600),
        ("short <1.3s", lambda m, x: m["dur"] < 1.3),
    ],
    "goblin_cackle": [
        ("5 cackle syllables", lambda m, x: count_syllables(x) == 5),
        ("bright nasal centroid >1100", lambda m, x: m["centroid"] > 1100),
    ],
    "slime_bloop": [
        ("wet mid centroid 350-1500",
         lambda m, x: 350 < m["centroid"] < 1500),
        ("little high <14%", lambda m, x: m["high"] < 0.14),
        ("pitch bends up",
         lambda m, x: f0_track(x, 180, 1000, 0.35, 0.65)
         > 1.4 * f0_track(x, 150, 700, 0.0, 0.25)),
    ],
}


# Temporal/naturalness criteria (v1.7.0): pure vs harsh, swell vs
# snap, single vs syllabled — the cues that separate neighbours a
# static spectrum leaves confusable (bat vs raptor, owl vs cat).
TEMPORAL_CRITERIA = {
    "wolf_howl": [("lonely swell attack >150ms", lambda m, x: m["attack_ms"] > 150)],
    "lion_roar": [("chest swell attack >200ms", lambda m, x: m["attack_ms"] > 200),
                  ("centroid darkens early > late",
                   lambda m, x: m["centr_early"] > m["centr_late"])],
    "boar_grunt": [("gaps between grunts duty <0.8", lambda m, x: m["duty"] < 0.8)],
    "bird_chirp": [("pure syrinx flatness <0.16", lambda m, x: m["flatness"] < 0.16)],
    "owl_hoot": [("soft hoot flatness <0.2", lambda m, x: m["flatness"] < 0.2)],
    "bat_screech": [("pure chirps flatness <0.14", lambda m, x: m["flatness"] < 0.14),
                    ("snap attack <40ms", lambda m, x: m["attack_ms"] < 40)],
    "raptor_screech": [("harsh throat flatness >0.22", lambda m, x: m["flatness"] > 0.22),
                       ("screech darkens early > late",
                        lambda m, x: m["centr_early"] > m["centr_late"])],
    "cat_meow": [("single meow onset", lambda m, x: m["onsets"] == 1)],
    "goblin_cackle": [("fast cackle <1.5s for 5 bursts", lambda m, x: m["dur"] < 1.5)],
    "slime_bloop": [("wet pure flatness <0.09", lambda m, x: m["flatness"] < 0.09),
                    ("bloop brightens early < late",
                     lambda m, x: m["centr_early"] < m["centr_late"])],
}
for _name, _crit in TEMPORAL_CRITERIA.items():
    CRITERIA.setdefault(_name, []).extend(_crit)


def run_qa(sounds):
    print(f"\n{'creature':16s} {'dur':>5s} {'domHz':>7s} {'centr':>6s} "
          f"{'rough':>10s} {'formants':>9s} {'syll':>4s}  verdict")
    failures = []
    measured = {}
    n_criteria = 0
    formant_found = formant_designed = 0
    for name, x in sounds.items():
        m = sp.measure(x)
        measured[name] = m
        n_criteria += len(CRITERIA.get(name, []))
        bad = [desc for desc, ok in CRITERIA.get(name, []) if not ok(m, x)]
        hits, _ = formant_hits(x, FORMANTS[name]) if name in FORMANTS \
            else ([], [])
        formant_found += len(hits)
        formant_designed += len(FORMANTS.get(name, []))
        if name in FORMANTS and len(hits) < 2:
            bad.append(f"formant peaks found {hits}, designed "
                       f"{FORMANTS[name]}")
        syll = count_syllables(x) if name in SYLLABLES else "-"
        if bad:
            failures.append((name, bad))
        print(f"{name:16s} {m['dur']:5.2f} {m['dom_hz']:7.0f} "
              f"{m['centroid']:6.0f} {m['rough_hz']:4.0f}Hz/"
              f"{m['rough_depth']:.2f} {len(hits)}/{len(FORMANTS.get(name, [])):>7d} "
              f"{str(syll):>4s}  "
              f"{'PASS' if not bad else 'FAIL: ' + '; '.join(bad)}")
    # neighbour separation: the set must not collapse into one voice
    c = {n: measured[n]["centroid"] for n in sounds}
    assert c["bear_growl"] == min(c.values()), f"bear must be darkest {c}"
    assert c["bat_screech"] == max(c.values()), f"bat must be brightest {c}"
    assert c["owl_hoot"] < 0.35 * c["bird_chirp"], "owl vs bird collapsed"
    assert c["wolf_howl"] > 1.5 * c["bear_growl"], "wolf vs bear collapsed"
    assert mod_depth(sounds["frog_croak"]) \
        > 3 * mod_depth(sounds["owl_hoot"]), "frog must out-rough owl"
    assert mod_depth(sounds["bear_growl"]) \
        > 3 * mod_depth(sounds["wolf_howl"]), "bear rougher than wolf"
    assert measured["lion_roar"]["centroid"] \
        > measured["bear_growl"]["centroid"], "lion brighter than bear"
    # v1.7.0: pure-vs-harsh, size loudness, blind separation
    assert measured["bat_screech"]["flatness"] \
        < measured["raptor_screech"]["flatness"], \
        "bat pure chirp vs raptor harsh throat"
    assert mod_depth(sounds["wolf_howl"]) < mod_depth(sounds["lion_roar"]), \
        "wolf smoother than lion"
    assert measured["cat_meow"]["centroid"] > measured["owl_hoot"]["centroid"], \
        "cat brighter than owl"
    assert measured["slime_bloop"]["rms_db"] \
        < measured["lion_roar"]["rms_db"] - 2, "slime must not out-shout lion"
    assert measured["lion_roar"]["rms_db"] == max(
        m["rms_db"] for m in measured.values()), "lion loudest creature"
    for name, x in sounds.items():
        assert np.max(np.abs(x)) <= 0.8901, f"{name} breaches ceiling"
        assert abs(measured[name]["rms_db"] - RMS_TARGETS[name]) < 1.3, \
            f"{name} RMS off size target"
    pairs = sp.separation_report(measured)
    print("\nClosest (most confusable) creature pairs:")
    for dist, a, b in pairs[:5]:
        print(f"  {dist:5.2f}  {a} ~ {b}")
    assert pairs[0][0] > 0.8, f"near-duplicate creatures {pairs[0]}"
    if failures:
        raise AssertionError(f"creature vocal QA failed: {failures}")
    print(f"\nCreature vocal QA PASS: {len(sounds)}/{len(sounds)} voices, "
          f"{n_criteria} criteria, formant peaks {formant_found}/"
          f"{formant_designed} designed found, syllables counted, "
          f"neighbours + separation (closest {pairs[0][0]:.2f}). "
          "Ear is final judge.")


def write_wav(path, x):
    frames = (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SR)
        wav.writeframes(frames)
    return os.path.getsize(path)


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)
    sounds = {name: sp.stage_rms(recipe(), RMS_TARGETS[name], 0.89)
              for name, recipe in RECIPES.items()}
    total = 0
    for name, x in sounds.items():
        size = write_wav(os.path.join(out_dir, name + ".wav"), x)
        total += size
        print(f"{name:16s} {len(x)/SR:5.2f}s  {size} bytes")
    print(f"total {total} bytes across {len(sounds)} creature voices")
    run_qa(sounds)


if __name__ == "__main__":
    main()
