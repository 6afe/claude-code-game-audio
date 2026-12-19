#!/usr/bin/env python3
"""Chiptune loop renderer — Python standard library only.

Renders a seamless 4-bar chiptune WAV loop (Am–F–C–G, 140 BPM) with
four classic channels synthesized sample by sample:

  - square-wave lead melody (with duty-cycle pulse)
  - triangle-wave bass
  - square-wave arpeggio (chord tones, 16ths)
  - noise drums (kick = pitch-dropped sine, snare/hat = filtered noise)

    python3 examples/chiptune_loop.py [output_dir]

Edit MELODY / CHORDS / BPM below to compose your own loop. The render
is exactly 4 bars long and every envelope decays inside its step, so
the file loops seamlessly in any engine (use WAV/OGG, not MP3).
"""
import math
import os
import random
import struct
import sys
import wave

SAMPLE_RATE = 22050
BPM = 140
BARS = 4
STEPS_PER_BAR = 16                      # 16th notes
STEP = 60.0 / BPM / 4                   # seconds per 16th
TOTAL_STEPS = BARS * STEPS_PER_BAR
random.seed(7)

# Note name -> MIDI number helpers -------------------------------------------
_SEMITONES = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6,
              "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}


def midi(name):
    """'A4' -> 69, 'C#5' -> 73."""
    if name[1] == "#":
        pitch, octave = name[:2], int(name[2:])
    else:
        pitch, octave = name[0], int(name[1:])
    return 12 * (octave + 1) + _SEMITONES[pitch]


def freq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


# Composition -----------------------------------------------------------------
# One chord per bar: (bass root, arp chord tones)
CHORDS = [
    ("A2", ["A3", "C4", "E4"]),   # Am
    ("F2", ["F3", "A3", "C4"]),   # F
    ("C3", ["C4", "E4", "G4"]),   # C
    ("G2", ["G3", "B3", "D4"]),   # G
]
# Lead: (start_step, length_steps, note). Motif repeats with variation;
# last note leads back into bar 1.
MELODY = [
    (0, 3, "E5"), (4, 2, "C5"), (6, 2, "D5"), (8, 4, "E5"), (12, 4, "A4"),
    (16, 3, "F5"), (20, 2, "E5"), (22, 2, "D5"), (24, 4, "C5"), (28, 4, "A4"),
    (32, 3, "G5"), (36, 2, "E5"), (38, 2, "D5"), (40, 4, "E5"), (44, 4, "C5"),
    (48, 3, "D5"), (52, 2, "B4"), (54, 2, "D5"), (56, 6, "G4"), (62, 2, "B4"),
]


# Channel synths --------------------------------------------------------------
def render_note(buffer, start_step, length_steps, freq_hz, wave_type,
                gain, duty=0.5):
    start = int(start_step * STEP * SAMPLE_RATE)
    n = int(length_steps * STEP * SAMPLE_RATE)
    phase = 0.0
    for i in range(n):
        idx = start + i
        if idx >= len(buffer):
            break
        phase += freq_hz / SAMPLE_RATE
        frac = phase % 1.0
        if wave_type == "square":
            v = 1.0 if frac < duty else -1.0
        elif wave_type == "triangle":
            v = 2.0 * abs(2.0 * frac - 1.0) - 1.0
        else:  # sine
            v = math.sin(2 * math.pi * frac)
        # Short attack, exponential decay — classic chip envelope.
        t = i / n
        env = min(1.0, i / (0.004 * SAMPLE_RATE)) * (1.0 - 0.55 * t)
        buffer[idx] += v * gain * env


def render_drum(buffer, step, kind):
    start = int(step * STEP * SAMPLE_RATE)
    if kind == "kick":
        n, phase = int(0.12 * SAMPLE_RATE), 0.0
        for i in range(n):
            if start + i >= len(buffer):
                break
            f = 150 * (45 / 150) ** (i / n)     # pitch drop 150 -> 45 Hz
            phase += 2 * math.pi * f / SAMPLE_RATE
            buffer[start + i] += math.sin(phase) * 0.9 * (1 - i / n)
    else:  # snare / hat: filtered noise burst
        dur = 0.09 if kind == "snare" else 0.03
        n = int(dur * SAMPLE_RATE)
        last, smooth = 0.0, 0.45 if kind == "snare" else 0.05
        for i in range(n):
            if start + i >= len(buffer):
                break
            white = random.uniform(-1.0, 1.0)
            last = smooth * last + (1 - smooth) * white
            buffer[start + i] += last * (0.55 if kind == "snare" else 0.28) * (1 - i / n)


def render():
    total = int(TOTAL_STEPS * STEP * SAMPLE_RATE)
    buffer = [0.0] * total

    for bar, (root, tones) in enumerate(CHORDS):
        base = bar * STEPS_PER_BAR
        # Bass: root on 8ths, octave hop on the last 8th.
        for s in range(0, STEPS_PER_BAR, 2):
            note = midi(root) + (12 if s == 14 else 0)
            render_note(buffer, base + s, 2, freq(note), "triangle", 0.55)
        # Arpeggio: chord tones cycling on 16ths, thin pulse.
        for s in range(STEPS_PER_BAR):
            tone = tones[s % len(tones)]
            render_note(buffer, base + s, 1, freq(midi(tone) + 12),
                        "square", 0.13, duty=0.25)

    for start, length, note in MELODY:
        render_note(buffer, start, length, freq(midi(note)),
                    "square", 0.30, duty=0.5)

    for bar in range(BARS):
        base = bar * STEPS_PER_BAR
        for beat in range(4):
            render_drum(buffer, base + beat * 4, "kick")
            if beat in (1, 3):
                render_drum(buffer, base + beat * 4, "snare")
        for s in range(2, STEPS_PER_BAR, 4):    # offbeat hats
            render_drum(buffer, base + s, "hat")

    # Soft-clip + normalize to -1 dBFS.
    buffer = [math.tanh(v) for v in buffer]
    peak = max(abs(v) for v in buffer) or 1.0
    return [v / peak * 0.89 for v in buffer]


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(out_dir, exist_ok=True)
    samples = render()
    path = os.path.join(out_dir, "chiptune_loop.wav")
    frames = b"".join(
        struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)) for v in samples)
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(frames)
    secs = len(samples) / SAMPLE_RATE
    print(f"chiptune_loop {path}  {os.path.getsize(path)} bytes  "
          f"{secs:.2f}s  {BARS} bars @ {BPM} BPM  Am-F-C-G")


if __name__ == "__main__":
    main()
