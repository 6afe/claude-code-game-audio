---
description: Compose a looping game soundtrack track — mood, tempo, key and layers to a MIDI file plus arrangement and render notes
argument-hint: <mood/scene, tempo, key, layers, e.g. "boss fight, 160 BPM, D minor, drums+strings+choir">
---

Read skills/phoenix-soundlab/SKILL.md from this plugin first. Its 2.2.0 contract governs when older examples conflict. 

Cue sheet must be established before implementation. Finish with the evidence table and actual file paths. Run python examples/audition.py RUN. STOP on missing results.

A spectral pass cannot certify the sound design. Report unheard assets explicitly.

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
| Adaptive | layers mandatory when the scene has intensity states (explore/combat/boss); single-state scene states that explicitly |
| Variation | Loop B mandatory for main/boss themes (what changes named); intro/outro/stinger in key |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Parse brief; fill every gap from mood defaults and state choices
2. [ ] Write 4-chord harmony resolving bar N into bar 1
3. [ ] Write motif melody (>=25% rests), bass, chords/arp, humanized drums; adaptive layers as equal-length tracks when states exist
4. [ ] RUN the MIDI generator; parse the .mid back (tempo, tracks, no stuck notes, exact bar length)
5. [ ] RUN loop QA: exact sample/bar length, seam jump, peak <=-1 dBFS, RMS/LUFS in band (render WAV or state why MIDI-only)
6. [ ] Render path + loop export (OGG, tail wrapped) + loudness target
7. [ ] Loop B / intro / outro / stinger plan in key

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Adaptive layers only for a genuinely single-state scene, stated; WAV render only when no synth/DAW path exists in the environment, stated as Unverified. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** MIDI generator not run or .mid not parsed back, seam/loudness unmeasured on a rendered loop, or melody with <25% rests = FAIL/INCOMPLETE.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

# Compose OST Loop

Compose a looping soundtrack track for: $ARGUMENTS

Apply the `game-music-composition` skill (and `audio-mixing-mastering`
for loop rendering). For multiple areas/biomes or a hero/villain
theme that must follow the character, apply `leitmotif-biome-themes`:
one motif as scale degrees, transformed per biome (reference:
`examples/biome_themes.py`).

## Process

1. **Parse the brief**: mood/scene, tempo, key/mode, instrumentation,
   loop length (default 8 bars; 4 for stingers/menu), adaptive layers
   if the scene has intensity states. Fill gaps from the mood table in
   the skill; state your choices.
2. **Harmony**: pick a 4-chord progression for the mood; one chord per
   bar; last bar resolves into bar 1 for a seamless loop.
3. **Write the parts**:
   - Melody: motif-based, chord tones on beats, rests ≥25% of the loop,
     phrase ends pulling back to bar 1.
   - Bass: pattern matching mood (pulse / root-fifth / whole notes).
   - Chords/pads or arp: smooth voice leading, register above bass,
     below melody.
   - Drums: grid from the skill, velocity-humanized, ghost notes.
   - Adaptive layers as separate tracks — mandatory when the scene
     has intensity states (base / danger / combat), identical length
     and tempo; single-state scenes state that explicitly.
4. **Generate the MIDI** with a dependency-free Python script (manual
   SMF writing, format 1, 480 PPQ, GM programs, channel 9 drums —
   template: plugin `examples/midi_loop.py`). Dependency-free is the
   default — do not install packages for this. Run the script, parse
   the .mid back (tempo/tracks/no stuck notes), and report the
   actual file: size, bars, tempo, key, track list.
5. **Render path**: how to hear it (DAW import + instrument assignment,
   FluidSynth + soundfont, or chiptune oscillator render), loop-seam
   instructions (render tail into head, OGG not MP3), and loudness
   target for the loop.
6. **Variation plan**: what Loop B changes, where the intro/outro or
   sting sits, and stinger notes tuned to the key.

## Output

- The MIDI generator script + generated `.mid` with verified stats
- Track sheet: progression, melody motif, drum grid, layer map
- Arrangement notes for chiptune vs orchestral dressing of the same notes
- Honest scope note: composition scaffold; final production quality
  depends on instruments/samples used to render it
