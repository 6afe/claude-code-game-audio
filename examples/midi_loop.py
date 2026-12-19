#!/usr/bin/env python3
"""Seamless 4-bar heroic OST loop as a .mid file — no dependencies.

Writes Standard MIDI File bytes by hand (format 1, 4 tracks: chords,
melody, bass, drums) so it runs anywhere Python does:

    python3 examples/midi_loop.py [output.mid]

Progression: Am – F – C – G (i–VI–III–VII in A minor), 140 BPM.
Import into any DAW, assign instruments, loop it — bar 4 resolves back
to bar 1, so the loop point is seamless. Change KEY_ROOT / TEMPO /
PROGRESSION to re-skin the same structure for another mood.
"""
import os
import struct
import sys

PPQ = 480                 # ticks per quarter note
TEMPO_BPM = 140
BAR = PPQ * 4             # 4/4

# Chord roots as MIDI note numbers (A2=45). Each entry: (root, [intervals]).
PROGRESSION = [
    (45, [0, 3, 7]),      # Am
    (41, [0, 4, 7]),      # F
    (48, [0, 4, 7]),      # C
    (43, [0, 4, 7]),      # G
]
# Melody: (bar, beat, midi_note, length_in_beats). A natural minor,
# motif repeats with variation, ends on E so it pulls back to Am.
MELODY = [
    (0, 0.0, 76, 0.5), (0, 0.5, 79, 0.5), (0, 1.0, 81, 1.0),
    (0, 2.0, 79, 0.5), (0, 2.5, 76, 0.5), (0, 3.0, 74, 1.0),
    (1, 0.0, 72, 0.5), (1, 0.5, 76, 0.5), (1, 1.0, 77, 1.0),
    (1, 2.0, 76, 0.5), (1, 2.5, 72, 0.5), (1, 3.0, 69, 1.0),
    (2, 0.0, 72, 0.5), (2, 0.5, 76, 0.5), (2, 1.0, 79, 1.0),
    (2, 2.0, 81, 0.5), (2, 2.5, 79, 0.5), (2, 3.0, 76, 1.0),
    (3, 0.0, 74, 0.5), (3, 0.5, 79, 0.5), (3, 1.0, 83, 1.0),
    (3, 2.0, 81, 0.5), (3, 2.5, 79, 0.5), (3, 3.0, 76, 1.0),
]


def vlq(value):
    """MIDI variable-length quantity encoding."""
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append(0x80 | (value & 0x7F))
        value >>= 7
    return bytes(reversed(out))


def track(events):
    """events: list of (tick, bytes) -> MTrk chunk with delta times."""
    events.sort(key=lambda e: e[0])
    data, last = b"", 0
    for tick, payload in events:
        data += vlq(tick - last) + payload
        last = tick
    data += vlq(0) + b"\xff\x2f\x00"  # end of track
    return b"MTrk" + struct.pack(">I", len(data)) + data


def note_on(channel, note, velocity=96):
    return bytes([0x90 | channel, note, velocity])


def note_off(channel, note):
    return bytes([0x80 | channel, note, 0])


def add_note(events, channel, start_tick, note, length_ticks, velocity=96):
    events.append((start_tick, note_on(channel, note, velocity)))
    events.append((start_tick + length_ticks, note_off(channel, note)))


def conductor_track():
    micros_per_beat = int(60_000_000 / TEMPO_BPM)
    events = [
        (0, b"\xff\x03\x0bHeroic Loop"),                       # track name
        (0, b"\xff\x51\x03" + micros_per_beat.to_bytes(3, "big")),  # tempo
        (0, b"\xff\x58\x04\x04\x02\x18\x08"),                  # 4/4 time sig
    ]
    return track(events)


def chord_track():
    events = [(0, bytes([0xC0, 48]))]  # channel 0: strings ensemble
    for bar, (root, intervals) in enumerate(PROGRESSION):
        for interval in intervals:
            add_note(events, 0, bar * BAR, root + 24 + interval, BAR, 64)
    return track(events)


def melody_track():
    events = [(0, bytes([0xC1, 80]))]  # channel 1: square lead (chiptune)
    for bar, beat, note, beats in MELODY:
        add_note(events, 1, bar * BAR + int(beat * PPQ), note,
                 int(beats * PPQ * 0.9), 100)
    return track(events)


def bass_track():
    events = [(0, bytes([0xC2, 38]))]  # channel 2: synth bass
    for bar, (root, _intervals) in enumerate(PROGRESSION):
        for eighth in range(8):        # driving eighth-note root pulse
            add_note(events, 2, bar * BAR + eighth * PPQ // 2, root,
                     PPQ // 2 - 20, 92 if eighth % 2 == 0 else 76)
    return track(events)


def drum_track():
    events = []  # channel 9 = GM drums: kick 36, snare 38, closed hat 42
    for bar in range(len(PROGRESSION)):
        base = bar * BAR
        for beat in (0, 2):
            add_note(events, 9, base + beat * PPQ, 36, 60, 110)
        for beat in (1, 3):
            add_note(events, 9, base + beat * PPQ, 38, 60, 100)
        for eighth in range(8):
            add_note(events, 9, base + eighth * PPQ // 2, 42, 40,
                     70 if eighth % 2 == 0 else 45)
    return track(events)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "output", "heroic_loop.mid")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    tracks = [conductor_track(), chord_track(), melody_track(),
              bass_track(), drum_track()]
    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPQ)
    with open(out, "wb") as f:
        f.write(header + b"".join(tracks))
    print(f"{out}  {os.path.getsize(out)} bytes  "
          f"({len(PROGRESSION)} bars, {TEMPO_BPM} BPM, Am-F-C-G)")


if __name__ == "__main__":
    main()
