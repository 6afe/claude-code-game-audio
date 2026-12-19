---
name: leitmotif-biome-themes
description: Compose biome/level themes around one leitmotif — store the motif as scale degrees + rhythm, then re-dress it per biome (forest/desert/snow/volcano/city/boss) by changing scale/mode, tempo, transform (inversion, augmentation, diminution, ornament, rhythmic displacement) and instrumentation, generating matching MIDI + WAV loops with structure QA. Use when a game needs a soundtrack that feels like one world across many areas, a hero/villain theme that follows the character, or area music that must not sound like unrelated tracks.
---

# Leitmotif + Biome Themes — one hero, many places

## Execution contract (medium-effort proof) — mandatory, read first

This workflow is built to survive **medium effort**: effort changes how
deep each step goes, never which steps exist. A shorter answer that
skips a step is a failed answer, not an efficient one. Generators and
QA assertions **must actually run and pass** — writing the script is
not running it, and describing expected output is not evidence.

### Default parameters (fill before starting; user values override)

| Parameter | Default |
|---|---|
| Motif | 4-7 notes, 1 bar, stored as scale degrees + rhythm, ends leaning home (degree 1/2, never resolved 0) |
| Per biome | change >=3 of scale/tempo/transform/instrumentation (all 4 for boss); forest lydian 90-100 plain, desert phrygian-dom 95-105 ornament, snow lydian 80-88 augmentation x2 no drums, volcano phrygian 115-125 inversion, city dorian 108-118 displacement +0.5, boss harmonic minor 150-170 inversion+diminution x0.5 |
| Loop/loudness | 4 bars/theme default, exact sample length, peak <=-1 dBFS, boss loudest/densest, snow quietest/sparsest; RMS targets -18..-13.5 by biome |
| Single source | one event list generates both WAV and MIDI |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Write motif as degrees+rhythm; state contour
2. [ ] Table per biome: scale/tempo/transform/dressing (>=3 knobs changed)
3. [ ] RUN generator: WAV + MIDI from the same events
4. [ ] RUN structure QA: motif degree/rhythm identity per transform, in-scale pitches, >=60% chord-tone melody weight, exact lengths, seam, MIDI parsed back (tempo/ticks/no stuck notes)
5. [ ] Assert ordering: boss loudest/densest/fastest, snow quietest/sparsest/slowest, centroid separation
6. [ ] listen.html showcase + blind hum-the-motif test

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: None when >=2 biomes/areas exist; single-area request routes to game-music-composition, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Unrelated loops per biome, one-knob 'transform', QA not run/failing = FAIL/INCOMPLETE.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

## The failure this prevents

A soundtrack where forest, desert and boss are three unrelated loops
that happen to ship in the same game. Players bond with a **motif**,
not with a chord progression. Write one short motif, then let each
biome transform it — the player feels "same world, new place"
without being able to say why.

Reference implementation: `examples/biome_themes.py` (one motif,
six themes, MIDI + WAV from the same note events, structure QA
asserted). Honest scope: this proves the motif is *present and
transformed as designed*; whether it feels like the same hero is
an ear judgement, in scene, at loop ×10.

## Store the motif as degrees, not pitches

```
MOTIF = [(degree, start_beat, dur_beats), ...]
hero call: 0 .5 | 2 .5 | 4 1 | 3 .5 | 2 .5 | 1 1
           rise, rise, peak, step down, step down, lean home
```

- 4–7 notes, one bar, distinctive rhythm. If it needs two bars to
  be recognisable it is a melody, not a motif.
- Degrees map through each biome's scale, so intervals themselves
  change colour (degree 1 is a whole step in lydian, a semitone
  pull in phrygian) while the contour — what memory keeps — stays.
- End on degree 1 or 2 ("lean home"), never resolved on 0: the
  loop restart then feels like continuation, and the motif can
  hand over to an answer phrase.

## The biome recipe: scale + tempo + transform + instrumentation

Change at least three of the four per biome; change all four for
the boss. One knob alone (same track, faster) reads as a remix.

| Biome | Scale/mode | Tempo | Motif transform | Dressing |
|---|---|---|---|---|
| Forest | lydian (bright #4) | 90–100 | plain statement | pluck melody, pad, soft shaker, arp |
| Desert | phrygian dominant (b2 + major 3rd) | 95–105 | ornamented (grace note into the peak) | bright short pluck, quiet drone pad, frame-drum dum/tek |
| Snow | lydian, high register | 80–88 | **augmentation ×2** (statement spans 2 bars) | music box octave up, soft pad, no drums, most air |
| Volcano | phrygian (dark b2) | 115–125 | **inversion** (contour mirrored) | string ostinato, taiko, dark choir |
| City | dorian (minor with raised 6th) | 108–118 | **rhythmic displacement** +0.5 beat, staccato | e-piano, syncopated bass groove, offbeat chord stabs, funk kit |
| Boss | harmonic minor (leading tone) | 150–170 | **inversion + diminution ×0.5**, stated twice a bar | lead+choir unison, 16th ostinato, full kit, dominant final bar |

Mode cheat sheet (semitones from tonic): lydian 0 2 4 6 7 9 11,
dorian 0 2 3 5 7 9 10, phrygian 0 1 3 5 7 8 10, phrygian
dominant 0 1 4 5 7 8 10, harmonic minor 0 2 3 5 7 8 11.

## Transforms, precisely

- **Inversion**: degree → −degree (mirror around tonic), then
  +7 degrees to stay in register. Contour flips; rhythm identical.
  The classic villain move: same identity, wrong side.
- **Augmentation / diminution**: all starts and durations ×2 / ×0.5.
  Snow slows the hero down; the boss hurries him.
- **Ornament**: grace note / mordent added, core notes untouched —
  QA checks the core motif is still a subsequence.
- **Displacement**: starts shifted (+0.5 beat), durations shortened.
  Same notes, new seat in the groove — city/funk identity.
- **Mode change alone** (same degrees, new scale) is already a
  transform; combine it with one of the above per biome.

Answer phrases (bars 2–4) are written in the same degree language,
sequence the motif (same shape, new starting degree), and end
leaning home so bar 4 pulls into bar 1. Melody rests ≥ ~15% of the
loop except boss; fatigue control still applies (see
game-music-composition).

## Harmony under a travelling motif

- One chord per bar, 4 bars, last bar dominant-leaning so the loop
  resolves. Voicings include extensions (9ths) so motif notes land
  as chord colour, not clashes.
- Assert: every pitched note's pitch class is in the theme scale;
  ≥60% of melody duration is chord tones of the current bar. If a
  biome's scale fights the motif, change the chord, not the motif.
- Bass style is biome identity too: whole notes (forest/snow),
  whole+fifth (desert), 8th pulse (volcano/boss), syncopated
  root/fifth/octave groove (city).

## Generate MIDI and WAV from one event list

Build events first — `track -> [(start_beat, dur, midi, velocity)]`
for melody/chords/bass/arp/drums — then render audio AND write the
SMF from the same list. Parse the MIDI back and cross-check
(tempo meta, motif pitches at expected ticks, no stuck notes,
nothing past the loop point). Two generators drift; one event list
cannot. GM programs per biome so a DAW import already sounds close:
harp 46 forest, nylon guitar 24 desert, music box 10 snow,
strings 48 + choir 52 volcano/boss, e-piano 4 city, trumpet 56
boss lead, drums on channel 9.

Loop rendering: exact bar sample length (choose BPMs where the bar
is a whole number of samples at 44.1 kHz: 84/96/100/112/120/160
all work), note tails wrap circularly into the head, master the
loop twice and keep pass 2 so the seam state matches; a 256-sample
de-click ramp removes any residual step from an attack landing
exactly on the loop point. Loudness by
biome: snow quietest (−18 RMS), boss loudest (−13.5), explore
themes in between — assert the ordering, don't eyeball it.

## Structure QA checklist (assert, don't eyeball)

- [ ] Motif degree sequence present per theme (exactly inverted
      where specified; core subsequence when ornamented)
- [ ] Rhythm ratios preserved under augmentation/diminution/
      displacement (starts checked numerically)
- [ ] All pitched notes in-scale; chord-tone weight ≥60%;
      final melody degree leans home (1 or 2)
- [ ] MIDI parse-back == event list; tempo, PPQ, no stuck notes
- [ ] WAV exact 4-bar length, peak ≤ −1 dBFS, seam quiet, stereo
- [ ] Cross-theme separation: boss loudest + densest, snow
      quietest + sparsest + brighter than volcano
- [ ] `listen.html` showcase; blind test — hum the motif after
      the forest, then check you still hear it in the snow

## Pitfalls

- Motif too long/generic (scale run) — nothing to recognise.
- Every biome in the same key "for cohesion": cohesion is the
  motif's job; keys/scales are free to travel.
- Transforming everything at once in a normal biome (inverted +
  diminished + displaced) — recognisability dies; save stacking
  for the boss.
- Answer phrases that outshine the statement; bars 2–4 support,
  bar 1 is the identity.
- Claiming it "feels unified" from assertions. Structure is
  proven; feeling is the user's ear, in scene.
