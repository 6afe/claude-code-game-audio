#!/usr/bin/env python3
"""Biome themes + leitmotif system — game-audio v1.5.0 (numpy only).

One hero motif, six places. The motif is stored as SCALE DEGREES +
rhythm, never as fixed pitches, so the same musical identity can be
re-dressed per biome by changing scale, tempo, transform and
instrumentation — the player recognises the hero everywhere, and each
place still sounds like itself:

  MOTIF (degrees, beats): 0 .5 | 2 .5 | 4 1 | 3 .5 | 2 .5 | 1 1
  (rise, rise, peak, step down, step down, lean-home)

  theme_forest   D lydian,          96 BPM, motif plain, pluck+pad
  theme_desert   A phrygian-dominant,100 BPM, motif ornamented
                 (grace note), bright pluck + frame-drum pattern
  theme_snow     Eb lydian,          84 BPM, motif AUGMENTED x2,
                 music box an octave up, no drums, most air
  theme_volcano  D phrygian,        120 BPM, motif INVERTED,
                 string ostinato + taiko, dark choir
  theme_city     F dorian,          112 BPM, motif rhythmically
                 DISPLACED +0.5 beat (syncopation), funk groove
  theme_boss     D harmonic minor,  160 BPM, motif inverted +
                 DIMINISHED x0.5, stated twice a bar, full kit

Single source of truth: each theme is first built as note events
(track -> [(start_beat, dur_beats, midi, velocity)]). The WAV render
and the .mid file are both generated FROM those events, and QA
parses the MIDI back and cross-checks it against the events — so
what you hear, what a DAW imports, and what the assertions prove
cannot drift apart.

Structure QA (asserted every run):
  - motif identity: degree sequence preserved (or exactly inverted
    where specified), rhythm ratios preserved under augmentation /
    diminution / displacement; ornamented statement contains the
    core motif as a subsequence
  - every pitched note belongs to the theme's scale; >=60% of
    melody duration lands on chord tones; final melody note leans
    home (degree 1 or 2) so bar 4 pulls into bar 1
  - MIDI parse-back: format 1, 480 PPQ, tempo meta == theme BPM,
    motif pitches present at the expected ticks, no stuck notes,
    nothing past the 4-bar loop point
  - WAV: exact 4-bar sample length, peak <= -1 dBFS, loop seam
    quiet, stereo width; boss loudest, snow quietest + brightest
    vs volcano; snow sparsest note density, boss densest

    python3 examples/biome_themes.py [output_dir]

Structural/spectral proof only — whether the motif FEELS like the
same hero in the snow and in the boss arena is Mohammed's ear.
"""
import os
import struct
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from adaptive_music import (bass_note, choir_note, env_adsr,  # noqa: E402
                            hat, kick, lead_note, mf, osc, pad_note, pan,
                            pluck, snare, string_stab, taiko)
from mastering import biquad, master, rms_db  # noqa: E402

SR = 44100
PPQ = 480
BARS = 4
rng = np.random.default_rng(7)

# ---------------------------------------------------------------------------
# The leitmotif: degrees + rhythm. Everything else is dressing.
# ---------------------------------------------------------------------------

MOTIF = [  # (scale_degree, start_beat, dur_beats) — one bar statement
    (0, 0.0, 0.5), (2, 0.5, 0.5), (4, 1.0, 1.0),
    (3, 2.0, 0.5), (2, 2.5, 0.5), (1, 3.0, 1.0),
]
MOTIF_DEGREES = [d for d, _, _ in MOTIF]


def transform(kind):
    """Motif statement under a named transform -> [(deg, beat, dur)].

    Beats are absolute from loop start. Inversion mirrors degrees
    around the tonic then lifts an octave so it sits in the same
    register: contour flips, recognisability survives."""
    if kind == "plain":
        return list(MOTIF)
    if kind == "ornament":  # grace note into the peak; core untouched
        return [(0, 0.0, 0.5), (2, 0.5, 0.375), (3, 0.875, 0.125),
                (4, 1.0, 1.0), (3, 2.0, 0.5), (2, 2.5, 0.5),
                (1, 3.0, 1.0)]
    if kind == "augment":  # x2 rhythm: statement spans bars 1-2
        return [(d, b * 2, dur * 2) for d, b, dur in MOTIF]
    if kind == "invert":
        return [(7 - d, b, dur) for d, b, dur in MOTIF]
    if kind == "displace":  # +0.5 beat, staccato: same notes, funk seat
        return [(d, b + 0.5, dur * 0.6) for d, b, dur in MOTIF]
    if kind == "invert_diminish":  # boss: inverted, x0.5, twice in bar 1
        once = [(7 - d, b * 0.5, dur * 0.5) for d, b, dur in MOTIF]
        return once + [(d, b + 2.0, dur) for d, b, dur in once]
    raise ValueError(kind)


# Expected degree sequence of the FIRST statement per transform (QA).
EXPECTED_DEGREES = {
    "plain": MOTIF_DEGREES,
    "ornament": MOTIF_DEGREES,          # core subsequence
    "augment": MOTIF_DEGREES,
    "invert": [7 - d for d in MOTIF_DEGREES],
    "displace": MOTIF_DEGREES,
    "invert_diminish": [7 - d for d in MOTIF_DEGREES],
}

SCALES = {
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "phrygian_dominant": [0, 1, 4, 5, 7, 8, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
}


def deg_to_midi(root, scale, degree):
    octave, idx = divmod(degree, 7)
    return root + 12 * octave + scale[idx]


# ---------------------------------------------------------------------------
# Theme definitions. Answers are degree phrases per bar (bar, deg, beat, dur)
# written in the same degree language, so they transpose with the scale.
# Chords: (bass_midi, [chord_midis]) per bar. All pitch classes must be
# in-scale (QA asserts) — extensions included in voicings on purpose.
# ---------------------------------------------------------------------------

THEMES = {
    "theme_forest": dict(
        label="Forest", bpm=96, root=62, scale="lydian",  # D lydian
        transform="plain", melody="pluck", chords_style="pad",
        bass_style="whole", arp_style="arp8", drums="shaker",
        target_rms=-17.0, gm=dict(melody=46, chords=48, bass=32, arp=46),
        prog=[(38, [50, 54, 57, 64]),    # Dmaj9
              (40, [52, 56, 59, 62]),    # E7 (lydian II)
              (47, [59, 62, 66, 69]),    # Bm7
              (45, [57, 59, 61, 64])],   # Aadd9
        answer=[(1, 4, 0.0, 1.0), (1, 3, 1.0, 0.5), (1, 2, 1.5, 0.5),
                (1, 1, 2.0, 1.0),
                (2, 2, 0.0, 0.5), (2, 4, 0.5, 0.5), (2, 6, 1.0, 1.0),
                (2, 4, 2.0, 0.5), (2, 3, 2.5, 0.5), (2, 2, 3.0, 1.0),
                (3, 1, 0.0, 1.0), (3, 2, 1.0, 1.0), (3, 1, 2.0, 0.5)],
    ),
    "theme_desert": dict(
        label="Desert", bpm=100, root=57, scale="phrygian_dominant",
        transform="ornament", melody="oud", chords_style="drone",
        bass_style="whole_fifth", arp_style="none", drums="frame",
        target_rms=-16.5, gm=dict(melody=24, chords=48, bass=32, arp=24),
        prog=[(45, [57, 61, 62, 64, 67]),  # A7add11 (I of phryg. dom.)
              (43, [55, 58, 62, 64]),      # Gm13 (iv colour)
              (45, [57, 61, 62, 64, 67]),  # A7add11
              (50, [62, 64, 65, 67, 69])],  # Dm9/11
        answer=[(1, 4, 0.0, 1.0), (1, 5, 1.0, 0.5), (1, 4, 1.5, 0.5),
                (1, 1, 2.0, 1.0),
                (2, 0, 0.0, 0.5), (2, 2, 0.5, 0.375), (2, 3, 0.875, 0.125),
                (2, 4, 1.0, 1.0), (2, 3, 2.0, 0.5), (2, 2, 2.5, 0.5),
                (2, 1, 3.0, 1.0),
                (3, 0, 0.0, 1.0), (3, 2, 1.0, 0.5), (3, 1, 1.5, 0.5)],
    ),
    "theme_snow": dict(
        label="Snow", bpm=84, root=75, scale="lydian",  # Eb lydian, high
        transform="augment", melody="musicbox", chords_style="pad_soft",
        bass_style="whole", arp_style="sparkle", drums="none",
        target_rms=-18.0, gm=dict(melody=10, chords=48, bass=32, arp=10),
        prog=[(39, [51, 55, 58, 62]),    # Ebmaj7
              (36, [48, 51, 55, 58]),    # Cm7
              (43, [55, 58, 62, 65]),    # Gm7
              (46, [58, 62, 65, 69])],   # Bbmaj7
        answer=[(2, 4, 0.0, 2.0), (2, 3, 2.0, 1.0),
                (3, 2, 0.0, 1.0), (3, 1, 1.0, 2.0)],
    ),
    "theme_volcano": dict(
        label="Volcano", bpm=120, root=62, scale="phrygian",  # D phrygian
        transform="invert", melody="lead_dark", chords_style="choir",
        bass_style="pulse8", arp_style="ostinato8", drums="taiko",
        target_rms=-15.0, gm=dict(melody=48, chords=52, bass=38, arp=48),
        prog=[(38, [50, 57, 60, 65, 67]),  # Dm11
              (39, [51, 55, 57, 58, 62]),  # Ebmaj7#11 (bII)
              (38, [50, 57, 60, 65, 67]),  # Dm11
              (46, [58, 62, 65, 67, 69])],  # Bbmaj13 (bVI)
        answer=[(1, 5, 0.0, 1.0), (1, 3, 1.0, 0.5), (1, 2, 1.5, 0.5),
                (1, 1, 2.0, 2.0),
                (2, 6, 0.0, 0.5), (2, 4, 0.5, 0.5), (2, 2, 1.0, 1.0),
                (2, 3, 2.0, 0.5), (2, 4, 2.5, 0.5), (2, 5, 3.0, 1.0),
                (3, 3, 0.0, 1.0), (3, 2, 1.0, 1.0), (3, 1, 2.0, 1.0)],
    ),
    "theme_city": dict(
        label="City", bpm=112, root=65, scale="dorian",  # F dorian
        transform="displace", melody="epiano", chords_style="stab",
        bass_style="groove", arp_style="none", drums="funk",
        target_rms=-15.5, gm=dict(melody=4, chords=4, bass=33, arp=4),
        prog=[(41, [53, 56, 60, 62, 63, 67]),  # Fm13
              (46, [58, 60, 62, 65, 67, 68]),  # Bb13 (dorian IV)
              (39, [51, 55, 58, 60, 62, 65]),  # Ebmaj13
              (36, [48, 51, 55, 58, 62, 65])],  # Cm11
        answer=[(1, 6, 0.5, 0.5), (1, 4, 1.5, 0.5), (1, 3, 2.5, 0.5),
                (1, 2, 3.5, 0.5),
                (2, 0, 0.5, 0.3), (2, 2, 1.0, 0.3), (2, 4, 1.5, 0.6),
                (2, 3, 2.5, 0.3), (2, 2, 3.0, 0.3), (2, 1, 3.5, 0.6),
                (3, 1, 0.5, 0.5), (3, 2, 1.5, 0.5), (3, 3, 2.5, 0.5),
                (3, 2, 3.5, 0.5)],
    ),
    "theme_boss": dict(
        label="Boss", bpm=160, root=62, scale="harmonic_minor",
        transform="invert_diminish", melody="lead_choir",
        chords_style="choir", bass_style="pulse8",
        arp_style="ostinato16", drums="boss",
        target_rms=-13.5, gm=dict(melody=56, chords=52, bass=38, arp=48),
        prog=[(38, [50, 53, 57, 64, 67]),  # Dm11
              (38, [50, 53, 57, 64, 67]),  # Dm11 (pedal menace)
              (43, [55, 62, 64, 69, 70]),  # Gm13 (iv)
              (45, [57, 61, 62, 64, 67])],  # A7add11: dominant, pulls home
        answer=[(1, 7, 0.0, 0.5), (1, 7, 0.5, 0.5), (1, 6, 1.0, 0.5),
                (1, 5, 1.5, 0.5), (1, 4, 2.0, 1.0), (1, 3, 3.0, 1.0),
                (2, 14, 0.0, 0.25), (2, 12, 0.25, 0.25), (2, 10, 0.5, 0.5),
                (2, 11, 1.0, 0.25), (2, 12, 1.25, 0.25), (2, 13, 1.5, 0.5),
                (2, 14, 2.0, 0.25), (2, 12, 2.25, 0.25), (2, 10, 2.5, 0.5),
                (2, 11, 3.0, 0.25), (2, 12, 3.25, 0.25), (2, 13, 3.5, 0.5),
                (3, 6, 0.0, 1.0), (3, 5, 1.0, 0.5), (3, 4, 1.5, 0.5),
                (3, 1, 2.0, 1.5)],
    ),
}

DRUM_PATTERNS = {  # per bar: (beat, gm_drum, velocity); 41 = low tom/taiko
    "none": [],
    "shaker": [(b / 2, 42, 34 if b % 2 else 46) for b in range(8)],
    "frame": [(0.0, 41, 96), (1.5, 42, 70), (2.0, 41, 80),
              (3.0, 42, 62), (3.5, 42, 78)],          # dum .. tek dum tek tek
    "taiko": [(0.0, 41, 112), (2.0, 41, 100), (3.5, 41, 84)],
    "funk": [(0.0, 36, 108), (0.75, 36, 84), (1.0, 38, 104),
             (2.0, 36, 100), (2.5, 36, 80), (3.0, 38, 108)]
            + [(b / 4, 42, 66 if b % 2 == 0 else 44) for b in range(16)],
    "boss": [(0.0, 41, 116), (0.0, 36, 104), (1.0, 38, 108),
             (2.0, 41, 108), (2.0, 36, 100), (3.0, 38, 112),
             (3.5, 41, 92)]
            + [(b / 4, 42, 58) for b in range(16)],
}


def build_events(cfg):
    """Theme config -> {track: [(start_beat, dur, midi, vel)]} + degrees.

    Melody degrees are kept alongside so QA can prove motif identity
    in degree space, not just pitch space."""
    scale = SCALES[cfg["scale"]]
    root = cfg["root"]
    events = {"melody": [], "chords": [], "bass": [], "arp": [],
              "drums": []}
    degrees = []  # (start_beat, degree) for melody, in order

    statement = transform(cfg["transform"])
    melody = [(beat, dur, deg) for deg, beat, dur in statement]
    melody += [(bar * 4 + beat, dur, deg)
               for bar, deg, beat, dur in cfg["answer"]]
    articulation = {"augment": 0.95, "displace": 1.0,
                    "invert_diminish": 0.78}.get(cfg["transform"], 0.85)
    for beat, dur, deg in sorted(melody):
        vel = 104 if beat < 4 else 96
        events["melody"].append(
            (beat, dur * articulation, deg_to_midi(root, scale, deg), vel))
        degrees.append((beat, deg))

    for bar, (bass_root, chord) in enumerate(cfg["prog"]):
        base = bar * 4.0
        if cfg["chords_style"] == "stab":  # city: offbeat chord stabs
            for at in (1.5, 3.5):
                for m in chord:
                    events["chords"].append((base + at, 0.45, m, 82))
        elif cfg["chords_style"] == "drone":  # desert: full chord, quiet
            for m in chord:
                events["chords"].append((base, 4.0, m, 52))
        else:
            for m in chord:
                events["chords"].append((base, 4.0, m, 62))

        style = cfg["bass_style"]
        if style == "whole":
            events["bass"].append((base, 4.0, bass_root, 84))
        elif style == "whole_fifth":
            events["bass"].append((base, 2.0, bass_root, 88))
            events["bass"].append((base + 2.0, 2.0, bass_root + 7, 76))
        elif style == "pulse8":
            for s in range(8):
                m = bass_root + (12 if s == 7 else 0)
                events["bass"].append((base + s * 0.5, 0.45, m,
                                       96 if s % 2 == 0 else 78))
        elif style == "groove":  # city syncopation: root/fifth/octave
            scale_pcs = {(root + s) % 12 for s in scale}
            for at, off, vel in [(0.0, 0, 104), (0.75, 0, 82),
                                 (1.5, 7, 90), (2.5, 0, 96),
                                 (3.25, 12, 86), (3.75, 10, 78)]:
                note = bass_root + off
                while note % 12 not in scale_pcs:  # approach, in scale
                    note -= 1
                events["bass"].append((base + at, 0.4, note, vel))

        arp = cfg["arp_style"]
        if arp == "arp8":
            for s in range(8):
                m = chord[s % len(chord)] + 12
                events["arp"].append((base + s * 0.5, 0.5, m, 52))
        elif arp == "sparkle":  # snow: one high ping per bar, lots of air
            events["arp"].append((base + 2.0, 1.0, chord[-1] + 24, 44))
        elif arp in ("ostinato8", "ostinato16"):
            steps = 8 if arp == "ostinato8" else 16
            for s in range(steps):
                m = bass_root + 24 + (7 if s % 4 == 2 else 0)
                accent = 92 if s % 4 == 0 else 64
                events["arp"].append((base + s * 4.0 / steps,
                                      4.0 / steps, m, accent))

        for beat, drum, vel in DRUM_PATTERNS[cfg["drums"]]:
            events["drums"].append((base + beat, 0.25, drum, vel))
    for track in events.values():  # clamp at the loop point (MIDI-safe)
        for i, (beat, dur, midi, vel) in enumerate(track):
            track[i] = (beat, min(dur, BARS * 4 - beat), midi, vel)
    return events, degrees


# ---------------------------------------------------------------------------
# Extra instruments (the rest are reused from adaptive_music)
# ---------------------------------------------------------------------------

def musicbox(midi, n):
    """FM-ish music box: sine + inharmonic 3.01x partial, fast decay."""
    f = mf(midi)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 3.2) \
        + 0.35 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 9.0) \
        + 0.12 * np.sin(2 * np.pi * f * 5.43 * t) * np.exp(-t * 16.0)
    return x * env_adsr(n, 0.002, 0.4, 0.3, 0.1)


def epiano(midi, n):
    """Electric piano: decaying harmonic stack + soft tremolo."""
    f = mf(midi)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 2.4) \
        + 0.4 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 4.5) \
        + 0.16 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t * 8.0)
    trem = 0.88 + 0.12 * np.sin(2 * np.pi * 4.8 * t)
    return x * trem * env_adsr(n, 0.004, 0.35, 0.35, 0.07)


def add_wrap(buf, seg, start):
    """Circular add by slices (tails wrap into the head)."""
    n = len(buf)
    start %= n
    first = min(len(seg), n - start)
    buf[start:start + first] += seg[:first]
    rest = len(seg) - first
    if rest:
        buf[:rest] += seg[first:first + rest]


def render(cfg, events):
    bar_samples = int(round(4 * 60 / cfg["bpm"] * SR))
    total = bar_samples * BARS
    beat_samples = bar_samples / 4.0
    buf = np.zeros((total, 2))
    cache = {}

    def cached(key, make):
        if key not in cache:
            cache[key] = make()
        return cache[key]

    def at(beat):
        return int(round(beat * beat_samples))

    def length(dur_beats, tail=0.25):
        return int(dur_beats * beat_samples) + int(tail * SR)

    for beat, dur, midi, vel in events["melody"]:
        n = length(dur, 0.5)
        kind = cfg["melody"]
        if kind == "pluck":
            seg = pan(cached((kind, midi, n),
                             lambda: pluck(midi, n, bright=1.05)) * 0.62,
                      -0.05)
        elif kind == "oud":  # brighter, shorter pluck + pick noise edge
            seg = pan(cached((kind, midi, n),
                             lambda: pluck(midi, n, bright=1.7)) * 0.66,
                      -0.05)
        elif kind == "musicbox":
            note = cached((kind, midi, n), lambda: musicbox(midi, n))
            shimmer = cached((kind, midi + 12, n),
                             lambda: musicbox(midi + 12, n))
            seg = pan(note * 0.85 + shimmer * 0.2, -0.08) \
                + pan(note * 0.26, 0.42)
        elif kind == "epiano":
            seg = pan(cached((kind, midi, n),
                             lambda: epiano(midi, n)) * 0.66, -0.04)
        elif kind == "lead_dark":
            seg = pan(cached((kind, midi, n),
                             lambda: biquad(lead_note(midi, n),
                                            "lowpass", 1450)) * 0.56,
                      -0.05)
        elif kind == "lead_choir":
            seg = pan(cached(("lead", midi, n),
                             lambda: lead_note(midi, n)) * 0.42, -0.08) \
                + pan(cached(("choir", midi, n),
                             lambda: choir_note(midi, n)) * 0.2, 0.1)
        else:
            raise ValueError(kind)
        add_wrap(buf, seg * (vel / 100.0), at(beat))
        if kind != "musicbox":  # quiet swapped-channel echo: width+space
            add_wrap(buf, seg[:, ::-1] * (vel / 100.0) * 0.26,
                     at(beat) + int(0.19 * SR))

    for beat, dur, midi, vel in events["chords"]:
        style = cfg["chords_style"]
        if style == "stab":
            seg = pan(cached(("stab", midi, length(dur, 0.05)),
                             lambda: string_stab(
                                 midi, length(dur, 0.05))) * 0.2,
                      0.3 if midi % 2 else -0.3)
        elif style == "choir":
            seg = pan(cached(("choir", midi + 12, length(dur, 0.4)),
                             lambda: choir_note(
                                 midi + 12, length(dur, 0.4))) * 0.085,
                      0.28 if midi % 2 else -0.28)
        elif style == "drone":
            seg = cached(("pad", midi, length(dur, 0.4)),
                         lambda: pad_note(midi, length(dur, 0.4))) * 0.085
        elif style == "pad_soft":
            seg = cached(("padsoft", midi, length(dur, 0.6)),
                         lambda: biquad(pad_note(midi, length(dur, 0.6)),
                                        "lowpass", 950)) * 0.045
        else:
            seg = cached(("pad", midi, length(dur, 0.5)),
                         lambda: pad_note(midi, length(dur, 0.5))) * 0.1
        add_wrap(buf, seg * (vel / 100.0), at(beat))

    for beat, dur, midi, vel in events["bass"]:
        if cfg["bass_style"] in ("whole", "whole_fifth"):
            n = length(dur, 0.2)
            gain = 0.17 if cfg["melody"] == "musicbox" else 0.3
            seg = pan(osc(mf(midi + (12 if gain < 0.3 else 0)), n, "sine")
                      * env_adsr(n, 0.06, 0.7, 0.7, 0.3) * gain, 0)
        else:
            seg = pan(cached(("bass", midi, length(dur, 0.05)),
                             lambda: bass_note(
                                 midi, length(dur, 0.05))) * 0.48, 0)
        add_wrap(buf, seg * (vel / 100.0), at(beat))

    for beat, dur, midi, vel in events["arp"]:
        if cfg["arp_style"] in ("ostinato8", "ostinato16"):
            seg = pan(cached(("stab", midi, length(dur, 0.02)),
                             lambda: string_stab(
                                 midi, length(dur, 0.02))) * 0.2,
                      -0.45 if int(beat * 4) % 2 == 0 else 0.45)
        elif cfg["arp_style"] == "sparkle":
            seg = pan(cached(("musicbox", midi, length(dur, 0.8)),
                             lambda: musicbox(
                                 midi, length(dur, 0.8))) * 0.5, 0.35)
        else:
            seg = pan(cached(("arppluck", midi, length(dur, 0.3)),
                             lambda: pluck(midi, length(dur, 0.3),
                                           bright=0.85)) * 0.16,
                      -0.35 if int(beat * 2) % 2 == 0 else 0.35)
        add_wrap(buf, seg * (vel / 100.0), at(beat))

    drum_voices = {36: kick, 38: snare, 42: hat, 41: taiko}
    drum_gain = {"shaker": 0.3, "frame": 0.7, "taiko": 0.8,
                 "funk": 0.75, "boss": 0.8}.get(cfg["drums"], 0.75)
    drum_count = {}
    for beat, dur, drum, vel in events["drums"]:
        variant = drum_count.get(drum, 0) % 4  # 4 takes, round-robin
        drum_count[drum] = drum_count.get(drum, 0) + 1
        hit = cached(("drum", drum, variant), drum_voices[drum])
        pan_pos = 0.34 if drum == 42 else (-0.14 if drum == 38 else 0.0)
        seg = pan(hit * drum_gain * (vel / 100.0), pan_pos)
        add_wrap(buf, seg, at(beat))

    # Master twice, keep pass 2: seam state == end state (adaptive_music
    # trick), tails wrap circularly via add_wrap.
    doubled = np.vstack([buf, buf])
    y, info = master(doubled, target_rms_db=cfg["target_rms"],
                     hp_hz=30, mud_db=-1.5, presence_db=-2.0, air_db=1.0)
    y = y[total:]
    # Seam de-click: a kick/bass attack exactly on the loop point can
    # still step against the last sample. Subtract the step as a
    # 256-sample decaying ramp — continuity exact, transient intact.
    step = y[0] - y[-1]
    ramp = (1.0 - np.arange(256) / 256)[:, None]
    y[:256] -= step[None, :] * ramp
    peak = np.max(np.abs(y))
    if peak > 0.89:  # de-click added energy at the head: trim, don't clip
        y = y * (0.89 / peak)
    return y, info


# ---------------------------------------------------------------------------
# MIDI write + parse-back (dependency-free SMF, format 1)
# ---------------------------------------------------------------------------

def _vlq(value):
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append(0x80 | (value & 0x7F))
        value >>= 7
    return bytes(reversed(out))


def _track(events):
    events = sorted(events, key=lambda e: (e[0], e[1]))
    data, last = b"", 0
    for tick, _order, payload in events:
        data += _vlq(tick - last) + payload
        last = tick
    data += _vlq(0) + b"\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(data)) + data


def write_midi(path, cfg, events):
    micros = int(60_000_000 / cfg["bpm"])
    name = cfg["label"].encode()
    conductor = _track([
        (0, 0, b"\xff\x03" + bytes([len(name)]) + name),
        (0, 1, b"\xff\x51\x03" + micros.to_bytes(3, "big")),
        (0, 2, b"\xff\x58\x04\x04\x02\x18\x08"),
    ])
    tracks = [conductor]
    channels = {"melody": 0, "chords": 1, "bass": 2, "arp": 3, "drums": 9}
    for track_name in ("melody", "chords", "bass", "arp", "drums"):
        ch = channels[track_name]
        ev = []
        label = track_name.encode()
        ev.append((0, 0, b"\xff\x03" + bytes([len(label)]) + label))
        if track_name != "drums":
            ev.append((0, 1, bytes([0xC0 | ch, cfg["gm"][track_name]])))
        for beat, dur, midi, vel in events[track_name]:
            start = int(round(beat * PPQ))
            end = int(round((beat + dur * 0.92) * PPQ))
            ev.append((start, 2, bytes([0x90 | ch, midi, vel])))
            ev.append((end, 1, bytes([0x80 | ch, midi, 0])))  # offs first
        tracks.append(_track(ev))
    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ)
    with open(path, "wb") as fh:
        fh.write(header + b"".join(tracks))
    return os.path.getsize(path)


def parse_midi(path):
    """Parse back: {format, ppq, tempo_bpm, tracks:{name:[(tick,midi)]},
    stuck, max_tick}. Enough SMF to prove the file says what we meant."""
    data = open(path, "rb").read()
    assert data[:4] == b"MThd", "not a MIDI file"
    _, fmt, n_tracks, ppq = struct.unpack(">IHHH", data[4:14])
    pos, tempo, tracks, stuck, max_tick = 14, None, {}, 0, 0
    for _ in range(n_tracks):
        assert data[pos:pos + 4] == b"MTrk", "bad track chunk"
        size = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        chunk, pos = data[pos + 8:pos + 8 + size], pos + 8 + size
        tick, i, running, name, notes, open_notes = 0, 0, None, "?", [], {}
        while i < len(chunk):
            delta = 0
            while True:
                byte = chunk[i]
                i += 1
                delta = (delta << 7) | (byte & 0x7F)
                if not byte & 0x80:
                    break
            tick += delta
            max_tick = max(max_tick, tick)
            status = chunk[i]
            if status & 0x80:
                i += 1
                if status < 0xF0:
                    running = status
            else:
                status = running
            if status == 0xFF:
                meta, length = chunk[i], chunk[i + 1]
                payload = chunk[i + 2:i + 2 + length]
                i += 2 + length
                if meta == 0x51:
                    tempo = 60_000_000 / int.from_bytes(payload, "big")
                elif meta == 0x03:
                    name = payload.decode()
            elif status in (0xF0, 0xF7):
                length = chunk[i]
                i += 1 + length
            else:
                kind = status & 0xF0
                n_bytes = 1 if kind in (0xC0, 0xD0) else 2
                d1 = chunk[i]
                d2 = chunk[i + 1] if n_bytes == 2 else 0
                i += n_bytes
                if kind == 0x90 and d2 > 0:
                    notes.append((tick, d1))
                    open_notes[d1] = open_notes.get(d1, 0) + 1
                elif kind == 0x80 or (kind == 0x90 and d2 == 0):
                    open_notes[d1] = open_notes.get(d1, 0) - 1
        stuck += sum(v for v in open_notes.values() if v > 0)
        tracks[name] = notes
    return dict(format=fmt, ppq=ppq, tempo_bpm=tempo, tracks=tracks,
                stuck=stuck, max_tick=max_tick)


# ---------------------------------------------------------------------------
# QA
# ---------------------------------------------------------------------------

def centroid(x):
    mono = np.mean(x, axis=1)
    mag = np.abs(np.fft.rfft(mono * np.hanning(len(mono))))
    freqs = np.fft.rfftfreq(len(mono), 1 / SR)
    return float(np.sum(freqs * mag ** 2) / (np.sum(mag ** 2) + 1e-12))


def check_theme(name, cfg, events, degrees, audio, midi_path):
    scale = SCALES[cfg["scale"]]
    scale_pcs = {(cfg["root"] + s) % 12 for s in scale}
    problems = []

    # motif identity in degree space
    statement_beats = 8.0 if cfg["transform"] == "augment" else 4.0
    heard = [d for beat, d in degrees if beat < statement_beats]
    expected = EXPECTED_DEGREES[cfg["transform"]]
    if cfg["transform"] == "ornament":
        it = iter(heard)
        if not all(any(d == want for d in it) for want in expected):
            problems.append(f"ornamented motif lost core {heard}")
    elif cfg["transform"] == "invert_diminish":
        if heard[:6] != expected or heard[6:12] != expected:
            problems.append(f"boss motif not inverted twice {heard[:12]}")
    elif heard[:len(expected)] != expected:
        problems.append(f"motif degrees {heard[:6]} != {expected}")

    # rhythm ratios under transform (first statement, core notes)
    core = [(b, d) for b, d in degrees if b < statement_beats]
    if cfg["transform"] == "augment":
        starts = [b for b, _ in core[:6]]
        if starts != [b * 2 for _, b, _ in MOTIF]:
            problems.append(f"augment starts {starts}")
    if cfg["transform"] == "displace":
        starts = [b for b, _ in core[:6]]
        if starts != [b + 0.5 for _, b, _ in MOTIF]:
            problems.append(f"displace starts {starts}")

    # scale membership + chord-tone weight + lean-home ending
    for track in ("melody", "chords", "bass", "arp"):
        for beat, dur, midi, vel in events[track]:
            if midi % 12 not in scale_pcs:
                problems.append(f"{track} note {midi} outside scale")
    chord_pcs = [{m % 12 for m in chord} | {bass % 12}
                 for bass, chord in cfg["prog"]]
    total_dur = sum(d for _, d, _, _ in events["melody"])
    chord_dur = sum(d for beat, d, midi, _ in events["melody"]
                    if midi % 12 in chord_pcs[int(beat // 4) % BARS])
    if chord_dur / total_dur < 0.60:
        problems.append(f"chord-tone weight {chord_dur/total_dur:.2f} < .60")
    if degrees[-1][1] not in (1, 2):
        problems.append(f"final degree {degrees[-1][1]} does not lean home")
    rest_frac = 1.0 - total_dur / (BARS * 4)
    if rest_frac < 0.08:
        problems.append(f"melody never rests ({rest_frac:.2f})")

    # MIDI parse-back cross-check
    parsed = parse_midi(midi_path)
    if parsed["format"] != 1 or parsed["ppq"] != PPQ:
        problems.append("MIDI header wrong")
    if abs(parsed["tempo_bpm"] - cfg["bpm"]) > 0.6:
        problems.append(f"MIDI tempo {parsed['tempo_bpm']} != {cfg['bpm']}")
    if parsed["stuck"] != 0:
        problems.append(f"{parsed['stuck']} stuck notes in MIDI")
    if parsed["max_tick"] > BARS * 4 * PPQ:
        problems.append("MIDI runs past the loop point")
    midi_melody = parsed["tracks"].get("melody", [])
    want = [(int(round(b * PPQ)), m) for b, _, m, _ in events["melody"]]
    if midi_melody != want:
        problems.append("MIDI melody != event melody")

    # WAV structure
    bar_samples = int(round(4 * 60 / cfg["bpm"] * SR))
    if len(audio) != bar_samples * BARS:
        problems.append(f"WAV length {len(audio)} != {bar_samples*BARS}")
    if np.max(np.abs(audio)) > 0.8901:
        problems.append("peak breaches -1 dBFS")
    seam = float(np.max(np.abs(audio[0] - audio[-1])))
    if seam > 0.06:
        problems.append(f"loop seam jump {seam:.3f}")
    corr = np.corrcoef(audio[:, 0], audio[:, 1])[0, 1]
    if corr > 0.995:
        problems.append("no stereo width")

    density = sum(len(v) for v in events.values())
    stats = dict(rms=rms_db(audio), centroid=centroid(audio), seam=seam,
                 density=density, chord_weight=chord_dur / total_dur,
                 rest=rest_frac, notes=len(events["melody"]))
    return problems, stats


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
    print(f"{'theme':15s} {'bpm':>4s} {'scale':18s} {'transform':16s} "
          f"{'RMSdB':>6s} {'centr':>6s} {'notes':>5s} {'dens':>5s} verdict")
    all_stats, failures = {}, []
    for name, cfg in THEMES.items():
        events, degrees = build_events(cfg)
        audio, _info = render(cfg, events)
        wav_path = os.path.join(out_dir, name + ".wav")
        mid_path = os.path.join(out_dir, name + ".mid")
        write_wav(wav_path, audio)
        write_midi(mid_path, cfg, events)
        problems, stats = check_theme(name, cfg, events, degrees,
                                      audio, mid_path)
        all_stats[name] = stats
        if problems:
            failures.append((name, problems))
        print(f"{name:15s} {cfg['bpm']:4d} {cfg['scale']:18s} "
              f"{cfg['transform']:16s} {stats['rms']:6.1f} "
              f"{stats['centroid']:6.0f} {stats['notes']:5d} "
              f"{stats['density']:5d} "
              f"{'PASS' if not problems else 'FAIL ' + '; '.join(problems)}")

    # cross-theme identity: same hero, measurably different places
    s = all_stats
    assert s["theme_boss"]["rms"] == max(v["rms"] for v in s.values()), \
        "boss must be loudest"
    assert s["theme_snow"]["rms"] == min(v["rms"] for v in s.values()), \
        "snow must be quietest"
    assert s["theme_snow"]["centroid"] > s["theme_volcano"]["centroid"], \
        "snow (music box) must measure brighter than volcano"
    assert s["theme_snow"]["density"] == min(v["density"]
                                             for v in s.values()), \
        "snow must be sparsest"
    assert s["theme_boss"]["density"] == max(v["density"]
                                             for v in s.values()), \
        "boss must be densest"
    tempos = {n: c["bpm"] for n, c in THEMES.items()}
    assert tempos["theme_boss"] == max(tempos.values())
    assert tempos["theme_snow"] == min(tempos.values())
    if failures:
        raise AssertionError(f"biome theme QA failed: {failures}")
    print("\nBiome themes QA PASS: one motif, six transforms/scales, "
          "MIDI parse-back == events, exact 4-bar loops, seams quiet. "
          "Ear decides if it feels like the same hero.")


if __name__ == "__main__":
    main()
