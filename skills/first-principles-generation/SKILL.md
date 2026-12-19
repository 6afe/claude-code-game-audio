---
name: first-principles-generation
description: Generate game audio from first principles instead of sample packs or stock loops — decompose any described sound or track into synthesis primitives and exposed parameters (oscillator type, pitch envelope, filter cutoff/resonance, noise, ADSR, harmony/rhythm structure), translate vague direction like "heavier", "brighter", "more epic" or "cuter" into concrete parameter changes, and refine iteratively. Use when a user describes a sound or track in words and wants it built procedurally, when avoiding asset-library dependence, or when a generated sound needs directed tuning rather than a new random take.
---

# First-Principles Audio Generation

## Execution contract (medium-effort proof) — mandatory, read first

This workflow is built to survive **medium effort**: effort changes how
deep each step goes, never which steps exist. A shorter answer that
skips a step is a failed answer, not an efficient one. Generators and
QA assertions **must actually run and pass** — writing the script is
not running it, and describing expected output is not evidence.

### Default parameters (fill before starting; user values override)

| Parameter | Default |
|---|---|
| Sample rate / format | 44100 Hz, 16-bit WAV master; OGG ship copy for loops/ambience, never MP3 loops |
| Peak ceiling | -1 dBFS (0.89) every file; no clipping, no DC (|mean| < 0.001) |
| Loudness by class | UI -24..-18 LUFS (quietest), pickup/hit peaks -6..-3 dBFS, explosion/level-up loudest peaks -3..-1 dBFS, ambience -24..-20 LUFS; RMS reported per file, pack outliers >3 dB from class band fixed |
| Durations | UI 0.05-0.25 s, pickup 0.15-0.4 s, hit/footstep 0.1-0.35 s, jump/laser 0.2-0.5 s, explosion 1.0-2.5 s, creature 0.6-2.5 s, ambience loop 4-8 s seamless |
| Identity targets | 3-5 defining features per sound written before code (f0/contour, formants or partial ratios, centroid band, roughness Hz, attack shape); neighbours separated (e.g. stone centroid >1.6x grass, ice >3x fire) |
| Decomposition | parameter sheet (source, pitch envelope, ADSR, filter, layers, structure, variation) written before code; unknowns get named defaults, never hidden magic numbers |
| Direction words | one word = one named parameter delta (heavier/brighter/cuter table); one axis per refinement round, seed held |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Decompose description into the parameter sheet
2. [ ] Write generator with parameters as arguments + defaults encoding the interpretation
3. [ ] RUN generator with recorded seed
4. [ ] RUN structural+spectral QA: duration, peak <=0.89, RMS band, DC~0, tail decay, loop continuity, centroid/brightness proxy vs identity target
5. [ ] Report file/duration/peak/RMS/parameters; offer A/B only when direction is ambiguous
6. [ ] Lock final parameters + seed in script header/manifest

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Loop-continuity row only for one-shots, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** No parameter sheet, generator/QA not run, or 'more epic' with no numbers = FAIL/INCOMPLETE.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

## The mindset

Do not reach for a sample pack, stock loop, or preset library first.
A described sound is a *specification*, and synthesis primitives are
how you implement it. If you understand what a sound is made of —
oscillators, noise, envelopes, filters, delays, harmony, rhythm —
you can build any sound the user can describe, expose the knobs that
matter, and tune it in code review instead of hunting through assets.

This is the default approach for this plugin. Reach for recorded
material only when the sound's identity *is* a recording (a real
voice, a real orchestra, foley realism) — and say so plainly then,
per the honest-scope notes in `game-sfx-synthesis`.

## Step 1: Decompose the description

Before writing code, translate the description into a parameter sheet.
Every sound, however exotic, decomposes into the same questions:

| Question | Primitive | Typical choices |
|---|---|---|
| Pitched or noisy? | oscillator vs noise source | sine/square/saw/triangle, white/pink noise, FM pair, KS string |
| What pitch, moving how? | pitch envelope | start/end Hz, exponential glide, vibrato rate/depth, arpeggio steps |
| How does loudness evolve? | ADSR / decay tau | attack ms, decay, sustain level, release; percussive vs swelling |
| Bright or dark, changing? | filter | lowpass/highpass/bandpass, cutoff Hz + sweep, resonance Q |
| One layer or several? | layering | transient + body + tail, sub + top, dry + reverb send |
| Where/when in the game? | structure | duration, loop point, tempo, key/mode, chord progression, rhythm grid |
| Same every time? | variation | seed, pitch/volume jitter ranges, variant count |

Worked decomposition — "a heavy stone door grinding open, ominous":

- Source: noise (grinding = broadband friction), no clear pitch
- Filter: lowpass 400 Hz, slow sweep to 900 Hz as it opens; a narrow
  bandpass resonance wandering 300–700 Hz for the squeal of stone
- Envelope: 0.4 s attack (mass takes time), sustain 3 s with slow
  amplitude LFO (uneven grinding), 0.8 s release, final low thud:
  sine 70→40 Hz, 0.3 s, at the end
- Space: heavy reverb send (cavern), stereo width low (mono mass)
- Variation: seed per trigger, ±5% duration, so it never repeats

If a row of the sheet is unknown, pick a defensible default and
expose it as a parameter — do not stall asking, and do not hide the
choice inside magic numbers.

## Step 2: Generate with exposed parameters

Write a generator function whose arguments *are* the parameter sheet.
Defaults encode your interpretation; the user tunes by name.

```python
def stone_door(duration=3.5, cutoff_start=400, cutoff_end=900,
               squeal_hz=500, thud_hz=70, seed=1, reverb_wet=0.4):
    rng = random.Random(seed)
    n = int(duration * SR)
    filt = Biquad()                       # see dsp-from-scratch skill
    out = []
    for i in range(n):
        t = i / n
        if i % 32 == 0:
            filt.set_lowpass(cutoff_start * (cutoff_end / cutoff_start) ** t,
                             q=1.2)
        grind = filt.process(rng.uniform(-1, 1))
        env = min(1.0, i / (0.4 * SR)) * min(1.0, (n - i) / (0.8 * SR))
        wobble = 0.8 + 0.2 * math.sin(2 * math.pi * 0.7 * i / SR)
        out.append(grind * env * wobble)
    thud = tone(0.3, thud_hz, thud_hz * 0.57)   # pitch drop = mass
    mix_at(out, thud, start=n - int(0.3 * SR))
    return schroeder_reverb(out, wet=reverb_wet)
```

Rules that keep generation honest and tunable:

- **Seeded, always.** `random.Random(seed)` per sound, seed recorded
  in the script/output name. Same seed + same parameters = same file,
  byte for byte. Variation is a parameter change, not luck.
- **One function per sound, parameters at the top.** No global state
  leaking between recipes (reset filter state, fresh RNG).
- **Name parameters in perceptual units** where possible: Hz, ms,
  dB, BPM, semitones — not raw coefficients. Convert inside.
- **Normalize last, once.** Build at whatever level, peak-normalize
  to −1 dBFS (0.89) at write time, and check RMS so quiet-but-peaky
  sounds don't vanish in the mix.

For music the same sheet applies at track level: tempo, key/mode,
chord progression, melody contour, bass pattern, drum grid, layer
plan. Compose those as data (note lists, step grids) and render with
synthesized voices or MIDI — see `game-music-composition`. A track
described as "sad piano-ish loop for a rainy village" is: 72 BPM,
A minor, Am–F–C–G with added 9ths, sparse melody with rests,
triangle/FM-pluck voice with long release, soft noise rain bed
underneath, 4-bar seamless loop. Every adjective landed on a number.

## Step 3: Translate vague direction into parameter deltas

Users direct in adjectives; you respond in parameters. Keep this
translation table loaded and apply the *smallest* set of changes that
matches the word — then state what you changed, in numbers.

| Direction | Parameter changes (pick 2–3, don't apply all) |
|---|---|
| heavier / bigger | pitch ↓ (×0.7), lowpass cutoff ↓, decay/release ↑, add sub sine layer, slower attack, more reverb |
| brighter | cutoff ↑, resonance ↑, saw/square instead of sine/triangle, FM index ↑, harmonics ↑, attack sharper |
| darker / muffled | cutoff ↓ (halve it), remove top layer, slower attack, less reverb (or darker reverb) |
| punchier | attack ↓ to 1–3 ms, decay ↓, add transient click layer, pitch drop faster, slight waveshape drive |
| softer / gentler | attack ↑ (20–80 ms), sine/triangle, cutoff ↓, velocity ↓, longer release |
| cuter | pitch ↑ (×1.3–1.5), short duration, sine + octave sparkle, pitch glide up at end, major pentatonic notes |
| more epic (music) | tempo steady but drums halftime→driving, minor→dorian lift, add choir-ish detuned saws, wider intervals, brass-like FM stabs, longer reverb, key change up a step for final loop |
| sadder | major→minor (or aeolian), tempo ↓ 10–20%, sparser melody, more rests, lower register, softer attack |
| tenser | add semitone/tritone color, pulsing ostinato, rising filter, tempo ↑ slightly, dissonant high shimmer, heartbeat kick |
| retro / chiptune | square/pulse waves, arpeggios instead of chords, noise drums, no reverb, quantized pitch steps |
| more magical | FM bell/pluck voices, pentatonic/lydian, upward arpeggio gliss, long shimmering release, delay echoes |
| scarier | inharmonic FM ratios, detuned clusters, reverse-feeling slow attacks, sub rumble, irregular timing, silence gaps |
| cleaner / less muddy | highpass non-bass layers at 100–200 Hz, fewer simultaneous layers, shorter reverb, less drive |

Two failure modes to avoid: changing everything at once (the user
can't tell what helped) and changing nothing measurable ("made it
more epic" with no numbers). One direction word = one small,
named, reversible delta.

## Step 4: The refinement loop

Generation is iterative. Structure each round so feedback converges:

1. **Generate** from the parameter sheet; report file, duration,
   peak/RMS, and the parameter values used.
2. **Listen criteria** — you cannot audition, so define checkable
   proxies and verify them structurally: duration in range, peak
   ≤ 0.89, RMS within the pack's band, no DC offset, tail decays
   (quarter-by-quarter RMS falling), loop point continuous
   (first/last samples near-equal), and spectral identity measured
   against the written target (centroid/band/contour — mandatory,
   asserted in code, not eyeballed).
   Say explicitly that audio was verified structurally, not heard.
3. **Ask for direction in the user's words**, then map it through
   the table above to a parameter delta. Offer A/B variants when
   the direction is ambiguous ("heavier: lower pitch, or longer
   tail? — here are both").
4. **Tune one axis per round.** Keep the seed fixed while tuning
   timbre so changes are attributable; vary the seed only when
   exploring variation itself.
5. **Lock and record.** Final parameters + seed go in the script
   header or a manifest next to the WAVs, so the pack is
   reproducible and future tweaks start from the approved point.

## When libraries and formats ARE appropriate

First-principles does not mean reinventing containers or engines:

- **File formats**: write WAV/MIDI to spec with stdlib (`wave`,
  hand-rolled SMF) or the engine's importer. Never hand-roll a
  codec (MP3/Opus encoding is a solved, licensed problem — use the
  engine/toolchain encoder).
- **Engine audio APIs**: Web Audio nodes, Roblox `Sound`/`SoundEffect`
  instances, Unity `AudioSource` — use them for playback, spatial
  audio, mixing graphs, and realtime parameter control. Generate
  the *content* procedurally; let the engine do playback.
- **DSP libraries**: fine for production rendering when they exist
  (numpy/scipy for offline renders), but know the algorithm well
  enough to implement the stdlib version — see `dsp-from-scratch`.
  If you can't explain what the library call does to the signal,
  you can't tune it.
- **Recorded samples**: voices, real instruments, foley realism.
  Generate everything around them procedurally (layers, variations,
  processing) and be explicit about the boundary.

The test: could you rebuild this sound on a machine with only a
Python standard library and the user's description? If yes, you own
it. If it depends on an asset you can't regenerate or license-check,
flag that dependency.

## Pitfalls

- **Preset cosplay**: naming a function `epic_boss_theme()` with 40
  unexplained constants. If a number isn't derived from the
  description or a stated default, it's a bug waiting for feedback.
- **Unseeded randomness**: irreproducible packs; the approved take
  can never be regenerated. Seed everything.
- **Linear pitch glides**: pitch perception is logarithmic — glide
  exponentially (`f0 * (f1/f0)**t`) or it sounds drunk.
- **Clicks**: non-zero start/end amplitude, filter coefficient jumps
  without state continuity, loop points that don't match. Fade
  2–5 ms at boundaries; update coefficients in small blocks.
- **DC offset** from feedback structures (KS loops, combs, waveshape
  asymmetry): run a DC blocker, check mean ≈ 0.
- **Clipping by accumulation**: layers sum. Normalize at the end and
  verify peak; soft-clip (tanh) only as a deliberate timbre choice.
- **Solo approval**: a sound tuned alone will be wrong in the mix.
  Check RMS against the pack; UI quiet, explosions loudest.
- **Over-generating**: 100 variants nobody auditioned. Generate the
  small palette, get direction, then expand.

## Checklist

- [ ] Description decomposed into a parameter sheet before code
- [ ] Generator function exposes those parameters with sane defaults
- [ ] Seeded RNG; same seed + params reproduces the file
- [ ] No sample-pack/stock-loop dependence (or dependency flagged)
- [ ] Peak ≤ 0.89, RMS in pack band, DC ≈ 0, no boundary clicks
- [ ] Loop sounds: loop point verified continuous
- [ ] Direction words answered with named parameter deltas
- [ ] One tuning axis per refinement round; seed held while tuning
- [ ] Final parameters + seed recorded with the output
- [ ] Structural verification reported honestly (not auditioned)
