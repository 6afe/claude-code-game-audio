---
name: game-music-composition
description: Compose looping game soundtracks (OST) — chord progressions per mood (heroic, chill, boss, menu, victory), scales and modes, melody and bassline writing, drum grids, seamless loop structure, adaptive music layers (vertical remixing, horizontal resequencing), and dependency-free MIDI generation in Python. Use when a game needs menu/level/boss music, when writing or arranging a loop, or when building an adaptive soundtrack system.
---

# Game Music Composition

## Execution contract (medium-effort proof) — mandatory, read first

This workflow is built to survive **medium effort**: effort changes how
deep each step goes, never which steps exist. A shorter answer that
skips a step is a failed answer, not an efficient one. Generators and
QA assertions **must actually run and pass** — writing the script is
not running it, and describing expected output is not evidence.

### Default parameters (fill before starting; user values override)

| Parameter | Default |
|---|---|
| Loop | 8 bars default (4 menu/stinger), one BPM/key per scene, bar N resolves into bar 1, tail wrapped into head |
| Mood defaults | boss 150-170 BPM minor/phrygian, heroic 130-150, menu 90-110 major, chill 80-100; 4-chord progression, 1 chord/bar |
| Melody | 3-5 note motif, rests >=25% of loop, chord tones on beats, velocity humanized (never flat grid) |
| Loudness | music -16..-14 LUFS integrated, peak <=-1 dBFS; RMS ordering menu -17 < explore -16 < combat -14.5 < boss -13.5 dB when layered |
| MIDI | dependency-free SMF format 1, 480 PPQ, GM programs, drums channel 9; generator actually run, .mid parsed back |
| Structure | intro 2-4 bars once -> Loop A -> Loop B (mandatory main/boss) -> outro/sting |
| Fatigue | 25-50% of bars lead-free on long loops; simplify anything annoying by loop 6 |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Fill brief from mood defaults; state BPM/key/bars
2. [ ] 4-chord harmony resolving into bar 1
3. [ ] Motif melody >=25% rests, bass, chords/arp, humanized drums
4. [ ] RUN MIDI generator; parse .mid back
5. [ ] RUN loop QA (seam, peak, loudness, rest ratio, layer length equality)
6. [ ] Loop B/intro/outro/stingers in key; file budget + OGG export
7. [ ] Low-volume-under-SFX check by hierarchy numbers

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Adaptive layer row only for single-state scenes; Loop B only for menu/stinger, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Generator/QA not run, seam click, flat velocity grid, or lead at 100% = FAIL/INCOMPLETE.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

## When to use

The game needs music: menu theme, level loop, boss track, victory sting.
This skill produces composition scaffolding you can hear and iterate on —
MIDI files for a DAW, chiptune renders, adaptive layer plans. Honest
scope: procedural composition gives strong loops and chiptune/synth OSTs.
A recorded orchestral score still needs samples, a DAW, and a composer;
this gets you the composition and arrangement those would start from.

## The loop is the unit

Game music is not a song with an ending; it is a loop that survives
20 minutes without annoying the player.

- **Length**: 4–8 bars core loop (8–30 s at typical tempos), 16 bars for
  main themes. Shorter loops need less melody, more texture.
- **Seamless**: last bar must harmonically resolve into bar 1. End on the
  dominant or a half-cadence so the ear wants the restart. Render tail
  reverb *into* the loop start or cut both at the same sample — a reverb
  tail chopped at the loop point is the classic amateur seam.
- **Structure**: Intro (2–4 bars, plays once) → Loop A → Loop B
  (variation; mandatory for main/boss themes, N/A only for
  menu/stinger, stated) → Outro/sting. In MIDI terms: separate markers/tracks; in
  audio terms: intro file + loop file, engine chains them.
- **Fatigue control**: melody rests. A lead playing 100% of the time at
  100% intensity wears out in two loops. Leave 25–50% of bars lead-free,
  drop to pads/arp, let the drums carry.

## Chord progressions per mood

Roman numerals in the key; transpose freely. Four chords, one per bar,
is the workhorse.

| Mood | Progression | Key/mode feel | Tempo |
|---|---|---|---|
| Heroic / adventure | i – VI – III – VII (Am F C G) | A minor, bright | 130–150 |
| Chill / village | I – vi – IV – V (C Am F G) | major, gentle | 80–100 |
| Menu / wonder | I – V – vi – IV | major, open | 90–110 |
| Boss | i – i – ♭II – V (phrygian menace) | minor, dissonant | 150–175 |
| Boss (epic) | i – VI – iv – V | harmonic minor | 140–160 |
| Sad / reflective | vi – IV – I – V | minor start | 70–90 |
| Victory sting | IV – V – I (2 bars, ritardando feel) | major | 120 |
| Stealth / tension | i – i – ♭VI – ♭VII, sparse | minor, hollow | 90–110 |
| Racing / energy | i – VII – VI – VII | minor, driving | 160–180 |
| Underwater / dream | Imaj7 – IVmaj7, slow arp | lydian shimmer | 70–85 |

Modes for flavor: dorian (minor but hopeful — exploration), phrygian
(dark, Spanish/metal), lydian (floating, magical), mixolydian (heroic
folk). One borrowed chord (e.g. major IV in minor) per loop is seasoning;
five is mud.

## Melody writing that loops

- **Motif first**: 3–5 notes with a distinctive rhythm, then repeat it
  sequenced (same shape, different pitch) over each chord. Players
  remember motifs, not scales.
- **Chord tones on beats**, passing tones between. Land on 1/3/5 of the
  current chord on beat 1 and beat 3.
- **Contour**: arch up then settle; end the phrase on the 5th or 3rd so
  the loop restart feels like continuation, not a full stop.
- **Call and response**: bars 1–2 ask (end rising), bars 3–4 answer
  (end falling).
- Range within an octave + a fourth for singability; save the highest
  note for one moment per loop.
- Pentatonic minor/major over the progression is the safe playground —
  almost nothing clashes; add the leading tone for drama at cadences.

## Basslines

- Root eighth-note pulse = drive (heroic/racing). Root–fifth alternation
  = bounce (chill/platformer). Whole-note roots = weight (boss/menu).
- Walk between chords: approach the next root chromatically or by fifth
  in the last eighth of the bar.
- Keep bass below MIDI 55 and out of the kick's way rhythmically: if the
  kick hits four-on-the-floor, bass offbeats pump (sidechain feel).
- Octave jumps on beat 3 add energy without new harmony.

## Arpeggios and pads

- Arp patterns: up, up-down, broken (1-5-3-5), Alberti (1-5-3-5 low).
  16ths at low velocity = shimmer; 8ths = motion.
- Pads: whole-note chord tones, slow attack, one inversion change per bar
  for smooth voice leading (move each voice the shortest distance).
- Chiptune: duty-cycle square arp + triangle bass + noise drums is the
  NES trio; add a second square for harmony at −6 dB.

## Drum grids

One bar of 16 steps. `X` hit, `x` ghost/soft, `.` rest.

```
Heroic (140 BPM):
kick   X . . . . . X . . . X . . . . .
snare  . . . . X . . . . . . . X . . .
hat    X . x . X . x . X . x . X . x x

Chill (90 BPM, swung 16ths):
kick   X . . . . . . . . . X . . . . .
snare  . . . . X . . . . . . . X . . x
hat    x . X . x . X . x . X . x . X .

Boss (160 BPM, double-kick feel):
kick   X . X . X . X . X . X . X . X .
snare  . . . . X . . . . . . . X . . .
hat    X X X X X X X X X X X X X X X X   (or ride bell accents)

Menu (no kit): soft shaker 8ths, or none — let harmony breathe.
```

Velocity variation (±15) and occasional ghost snares humanize grids;
perfectly flat velocity is the MIDI tell.

## Adaptive music

Two techniques, usually combined:

**Vertical remixing (layers)**: same loop, stems fade in/out with game
state. Base = pad + bass (exploration). +Drums = danger near.
+Lead/strings = combat. +Choir/brass = boss phase 2. All layers share
tempo/key/length and start sample-aligned; crossfade 1–2 bars, quantized
to the bar line so harmony never tears.

**Horizontal resequencing (sections)**: intro → explore loop → combat
loop → sting → back. Transitions quantized to beat/bar boundaries with
a 1-bar transition fill (drum fill, riser, cymbal) masking the cut.

Design rules:

- Intensity parameter 0–1 from gameplay (enemies near, health, timer);
  map to layer gains with hysteresis so music doesn't flutter at thresholds.
- Stingers (hit, pickup, level-up) are one-shots in the track's key —
  tune them to the current chord or use neutral perfect intervals.
- Silence is a layer: dropping music entirely before a boss reveal hits
  harder than any crescendo.

## MIDI generation in Python (no dependencies)

Check for `mido` first (`python3 -c "import mido"`); if absent, write SMF
bytes manually — it is ~80 lines and fully deterministic. The plugin's
`examples/midi_loop.py` is a working template: format 1, conductor track
(tempo + time signature), one track per instrument, GM program changes,
channel 9 for drums.

Key facts:

- Header `MThd`, format 1, division = ticks per quarter (480 standard).
- Delta times are variable-length quantities (7 bits/byte, MSB = continue).
- Tempo meta `FF 51 03` + microseconds per beat (60,000,000 / BPM).
- Note on `0x9n`, note off `0x8n` (or note-on velocity 0), program
  change `0xCn`, track end `FF 2F 00`.
- Sort all events by tick before delta-encoding; note-offs at the same
  tick as note-ons must come first to avoid stuck notes in some DAWs.
- GM programs: 48 strings, 80 square lead, 38 synth bass, 0 piano,
  56 trumpet, 52 choir, 46 harp. Drums: kick 36, snare 38, hat 42.

Render path: MIDI → DAW (assign real instruments) or → FluidSynth with a
soundfont for instant audio → OGG loop for the engine. Chiptune render:
square/triangle/noise oscillators per note (see game-sfx-synthesis
primitives) mixed offline.

## Arrangement: chiptune vs orchestral

| | Chiptune/synth | Orchestral-style |
|---|---|---|
| Lead | square 50% duty, vibrato | strings/violin section, legato |
| Harmony | second square, arp | violas/celli pads, harp arp |
| Bass | triangle, octave pulse | celli/basses, whole notes |
| Percussion | noise hat/snare, sine kick | timpani, taiko, cymbal swells |
| Space | dry + slapback echo | hall reverb, wide stereo |
| Loop seam | trivial (dry) | render tail into loop head |

Same composition, both arrangements — write notes first, dress them second.

## Biome themes + leitmotif

When several areas need music that feels like one world, don't write
unrelated loops: write ONE motif as scale degrees + rhythm and
re-dress it per biome (scale/mode, tempo, transform — inversion,
augmentation, diminution, ornament, displacement — and
instrumentation). Forest plain in lydian, snow augmented on music
box, volcano/boss inverted in phrygian/harmonic minor, city
displaced in dorian. Full method + table: `leitmotif-biome-themes`
skill; runnable reference: `examples/biome_themes.py` (6 themes,
MIDI + WAV from one event list, structure QA).

## Checklist

- [ ] Loop resolves bar N → bar 1 harmonically, seam inaudible
- [ ] Melody rests at least 25% of the loop
- [ ] Bass and kick don't fight; lead sits above pad in register
- [ ] Velocity humanized, no flat grids
- [ ] Adaptive layers (mandatory when intensity states exist) identical length/tempo, bar-quantized fades
- [ ] Stingers tuned to key
- [ ] Tested at low volume under gameplay SFX — music is the floor,
      SFX are the furniture; if SFX can't cut through, music is too loud
- [ ] File budget respected (see audio-mixing-mastering formats)

## Pitfalls

- Composing a great 8 bars that only work once: test loop ×10 before
  arranging. If bar 1 annoys by loop 6, simplify the lead.
- Every layer at full intensity from bar 1 — nowhere to build.
- Key changes mid-loop without a transition plan; players feel seasick.
- Melody doubling the bass rhythm exactly — mud. Offset by an eighth.
- Writing in C major/A minor forever because white keys are easy in code;
  transpose the finished loop to Eb/Bb minor for instant "epic" and to
  keep a soundtrack from sounding samey across tracks.
