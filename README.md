# game-audio v2.3.0

Procedural cue synthesis, moving vocal resonances, quantized stem transitions and tests on decoded PCM.

Read skills/phoenix-soundlab/SKILL.md from this plugin first. Its 2.3.0 contract governs when older examples conflict. See CHANGES.md for the tested scope.

## Execution contract · 2.3.0

1. Define source, energy, player action, attack time, length, pitch path and three frequency roles. Set a fresh seed and compose new envelopes. UI starts at 1 ms and decays in 84 ms. Combat adds a 1 ms crack over a 68 Hz body. Roar uses a 1.85 s contour with two moving formants. Redesign for the actual material, mass and distance.
2. Run python examples/audition.py NEW_FOLDER with NumPy. It builds the 48 kHz masters and a 24 s adaptive demonstration. Re-run on the folder to check modified source WAVs. Use the same playhead for all stems. Schedule intensity changes on the next bar, 125 ms raised-cosine fades. Update the two-second grid when BPM changes.
3. Check decoded.json against the cue sheet. The 1–4 kHz band must own over 50% for this click. Check the vocal body and high transient separately. Repeat after encoding. Audition in mono and headphones, solo then eight simultaneous voices against music. Reduce masking, listen through eight loop boundaries and verify the call remains recognizable at low volume.

Before handoff run `python scripts/evidence_gate.py --init run/evidence.json` in a fresh run directory. Replace the blanks with measured results, relative artifact filenames and SHA-256 digests. Set accepted only after the corresponding test and visual or listening review pass. Run `python scripts/evidence_gate.py run/evidence.json`. A missing row, pending value, changed file or failed review blocks release. This verifies evidence integrity only. Use examples/phoenix_audio/adaptive.wav for the transition test.

### Required evidence

| Check | Required result | Measured result | Artifact and run |
|---|---|---|---|
| Cue sheet | length, band intent and seed | pending | pending |
| Decoded WAV | 48 kHz, DC below .001 and peak ≤ −1 dBFS | pending | pending |
| Audition | headphones, mono, 8 voices, 8 loop boundaries | pending | pending |
| python examples/audition.py RUN | 4 adaptive states and 5 negative controls | pending | pending |

Replace every pending cell. Blank, guessed, stale or unavailable evidence = STOP. Report the last measured failure and next repair. Keep predecessor runs. No release on a weighted average.


# game-audio — Claude Code plugin

Game audio and OST composition for Claude Code: first-principles
procedural generation (decompose any described sound into synthesis
parameters — no sample-pack dependence), DSP from scratch (biquads,
FM, Karplus-Strong, Schroeder reverb), procedural SFX synthesis,
looping soundtrack composition with MIDI generation, adaptive music,
Roblox audio systems, and mixing/mastering for games.

> Status: v2.3.0 (band_gate.py on decoded PCM; not auditioned), public on GitHub (6afe/claude-code-game-audio).
> Not yet runtime-proven in Roblox Studio by Phoenix — install from a local checkout (below) and audition before shipping.

## Install

From a local checkout:

```
/plugin marketplace add /path/to/claude-code-game-audio
/plugin install game-audio
```

Once published to GitHub, the same flow works with
`/plugin marketplace add 6afe/claude-code-game-audio`.

## Effort guidance (medium is the design target)

Every command, skill, and agent in this plugin opens with a mandatory
**execution contract**: filled default parameters (identity targets,
loudness bands, durations, peak ceiling), a numbered checklist,
anti-skip rules, and a hard gate. That structure exists so **medium
effort cannot skip quality steps** — generators actually run, spectral
identity assertions actually pass, loudness/seam numbers are measured,
at every effort level. Effort changes depth, never which steps exist.

| Effort | Use for | Examples |
|---|---|---|
| **Medium** (default) | Single sound, one SFX pack, one loop, one audit | `/game-audio:sfx` platformer pack, one creature voice, one menu/explore loop, `/game-audio:audio-audit` on one project |
| **High** | Multi-area or multi-state work, mix passes | Full OST across biomes (leitmotif set), boss theme + adaptive layers, `/game-audio:adaptive` system, full pack loudness/mix pass |
| **Max** | Launch-critical or identity-defining audio | Final OST + boss phases + stingers as one system, shipping mix/master pass, replacing a whole game's audio identity |

Escalation rule: if a hard gate fails twice at medium (identity QA
keeps failing, neighbours keep collapsing), raise effort before
retrying — do not lower the gate or weaken an assertion to fit the
effort. Spectral QA proves features are present; the ear (blind-name
test via `listen.html`) is always the final judge, at every effort.

## Skills

| Skill | What it covers |
|---|---|
| `first-principles-generation` | Generation mindset: decompose any described sound/track into synthesis primitives + exposed parameters, seeded variation, translating "heavier/brighter/more epic/cuter" into concrete parameter deltas, iterative refinement loop |
| `sfx-identity` | Recognisable-blind sound design: defining acoustic features per event (roar formants+roughness+breath, inharmonic metal, swept-bandpass whoosh), transient+body+tail layering, anti-patterns, spectral QA assertions, VFX-synced spell audio (sakura/time/charge-release sync points), blind listening test + scored quiz |
| `dsp-from-scratch` | Algorithms with formulas: RBJ biquad design, FM synthesis (index envelopes for bells/metal), AM/ring modulation, Karplus-Strong physical modeling, Schroeder reverb (combs+allpasses), waveshaping/distortion, granular basics |
| `game-sfx-synthesis` | Procedural SFX (jump, coin, explosion, laser, powerup, UI, footsteps) via Web Audio or Python stdlib; ADSR, pitch glides, filtered noise, recipe table, variation systems |
| `game-music-composition` | OST loops: progressions per mood, melody/bass/drums, seamless loops, adaptive layers, dependency-free MIDI generation, chiptune vs orchestral arrangement |
| `roblox-audio` | SoundService/SoundGroups, 3D spatial audio, SoundEffects, music zones + crossfade, mixing (loudness targets per class, distance rolloff presets, voice caps + priority stealing), ducking, asset ownership/moderation, performance |
| `audio-mixing-mastering` | Gain staging, EQ, compression/limiting, loudness targets, true-peak (inter-sample) mastering + loudness range, formats and budgets, sample-accurate loop points |
| `leitmotif-biome-themes` | One hero motif (scale degrees + rhythm) re-dressed per biome — forest/desert/snow/volcano/city/boss via scale, tempo, transform (inversion/augmentation/diminution/ornament/displacement) and instrumentation; MIDI + WAV from one event list, structure QA |
| `creature-vocalizations` | Creature voices identity-first: glottal source + formant bank + roughness + syllable pattern (howl/growl/roar/grunt/chirp/hoot/screech/croak/meow/cackle), formant-peak + syllable-count QA |
| `adaptive-music-system` | Implementation-level adaptive music: vertical layers by intensity, bar-quantized horizontal transitions, hysteresis+dwell transition simulation (flap-free), stingers, boss phases — Luau + Web Audio code, sync/drift handling |
| `phoenix-soundlab` | **PhoenixSuite (Astra) soundlab:** cue sheet first, deterministic 48 kHz synthesis (`examples/soundlab.py`), roar/hit/click/explosion/magic recipes, 120 BPM adaptive bed/pulse/motif stems + state table, band-power/seam/LUFS gates. Not auditioned (v2.1.0) |

## Commands

| Command | Use |
|---|---|
| `/game-audio:sfx` | Generate an SFX pack from a description (script + WAVs + variants) |
| `/game-audio:ost` | Compose a looping track: mood/tempo/key/layers → MIDI + render notes |
| `/game-audio:audio-audit` | Severity-grouped audit of audio code, assets, mix, and loops |
| `/game-audio:adaptive` | Design + implement an adaptive music system (states, layers, stingers) for Roblox or Web Audio |

## Agents

- `sound-designer` — SFX palette design, synthesis, spatial audio, mix balance
- `composer` — OST loops, adaptive music design, arrangement

## Examples

Runnable examples (sfx_pack/adaptive_music/mastering need numpy;
the rest are stdlib-only):

```bash
python3 examples/adaptive_music.py  # 5 RMS-staged stems (L0 pad..L4 boss peak,
                                #   140 BPM Dm, exactly 4 bars) + explore/combat/
                                #   boss mixes + 96 BPM menu + combat/victory
                                #   stingers (+danger); seam/RMS/centroid/flux/subset QA
python3 examples/mastering.py   # mastering chain self-test (EQ/comp/limiter/loudness
                                #   + true-peak inter-sample guard + LRA)
python3 examples/biome_themes.py   # 6 biome themes (forest/desert/snow/
                                #   volcano/city/boss), one leitmotif
                                #   transformed per biome, WAV + MIDI
                                #   from one event list, structure QA
python3 examples/creature_vocals.py  # 12 creature voices (wolf/bear/lion/
                                #   boar/bird/owl/bat/raptor/frog/cat/
                                #   goblin/slime), formant + syllable QA
python3 examples/sfx_pack.py    # 70 WAVs (numpy, 44.1kHz): creatures/combat,
                                #   elemental magic, UI family, 6 footstep
                                #   surfaces, 6 ambience loops, game-critical
                                #   cues, VFX-synced spells (sakura cast/burst,
                                #   time stop/resume/rewind/slow-loop,
                                #   charge/release pair with declared sync
                                #   points); RMS staging + temporal/spectral
                                #   identity QA (rolloff85/bandwidth/zcr)
                                #   + blind separation + mix-balance scenes
                                #   + listen.html blind mode + scored quiz
python3 examples/chiptune_loop.py  # chiptune_loop.wav — 4-bar square/triangle/noise loop
python3 examples/midi_loop.py   # heroic_loop.mid — 4 bars, 140 BPM, Am–F–C–G
python3 examples/dsp_lab.py     # fm_bell, karplus_pluck, filtered_noise_sweep,
                                #   reverb_tail WAVs — DSP from scratch
```

- `examples/sfx_pack.py` — identity-first recipes (70 sounds) with
  spectral + temporal-fingerprint QA per sound (attack/head silence,
  centroid trajectory, flatness, onsets, duty, loop seam), RMS
  loudness staging by class, neighbour checks, a blind separation
  matrix (closest-pair watchlist), spectral hygiene (infrasound
  <25 Hz / ultrasonic >16 kHz / DC asserted per sound), and
  concurrent mix-balance scenes: group gains + priority ducking +
  -5 dB master headroom simulated over 6 realistic stacks with
  cue-masking SNR checks (raw stacks peaked +4..+6 dBFS before
  this); VFX-synced spells with declared frame-aligned sync points
  asserted against the measured envelope (errors 0-43 ms) and
  spectral-shape QA (rolloff85/bandwidth/zcr); `listen.html`
  showcase with blind mode (labels hidden, rows shuffled), a scored
  blind quiz (same-category distractors + hard mode, streak/miss
  tracking), and VFX sync markers per spell row, in
  `examples/output/`. v2.0.0: 8 new identity sounds (grapple/parry/
  crate/splash/zap/rumble/boss-warning/revive), spectral
  entropy+flux QA, degraded blind classification (phone 56%/67%,
  far 47%/60%, rain 42%/56% top1/top3 vs 1.4%/4.3% chance), and a
  Roblox distance-mix simulation (rolloff + air absorption).
- `examples/adaptive_music.py` — RMS-staged vertical-layer stems
  (pad/pulse/groove/lead/boss-peak) at one tempo/key/length;
  explore/combat/boss mixes are literal stem subsets (all 32 subsets
  asserted clip-safe), intensity QA by RMS+centroid+spectral flux,
  combat/victory stingers, separate menu loop, and a transition
  simulation (hysteresis 0.08 + 2-bar dwell + bar quantization:
  9 layer changes/60 s vs 29 for a naive threshold switch),
  danger stinger (slow dark swell), and asymmetric intensity
  smoothing (attack tau 0.35 s / release tau 2.8 s, simulated).
- `examples/mastering.py` — the mixing/mastering chain from scratch:
  DC block, high-pass, EQ carves, stereo-linked bus compressor,
  loudness gain, lookahead limiter, true-peak guard (4x oversampled
  inter-sample peak; trims and reports), loudness-range report.
- `examples/chiptune_loop.py` — direct WAV chiptune render: square lead,
  triangle bass, pulse arpeggio, noise drums; seamless 4-bar loop.
- `examples/midi_loop.py` — hand-written Standard MIDI File (format 1,
  chords/melody/bass/drums tracks); import into any DAW and loop it.
- `examples/dsp_lab.py` — DSP from scratch: FM bell (index envelope),
  Karplus-Strong plucked string, RBJ biquad resonant noise sweep,
  Schroeder reverb tail; self-verifying (peak/RMS assertions).
- `examples/biome_themes.py` — leitmotif system: motif stored as
  scale degrees, six biome themes (lydian forest, phrygian-dominant
  desert, augmented music-box snow, inverted volcano, displaced
  dorian city, inverted+diminished harmonic-minor boss); events are
  the single source for WAV render and MIDI, QA parses MIDI back.
- `examples/creature_vocals.py` — 12 creature voices from one
  glottal+formant+roughness recipe, RMS-staged by body size; QA
  finds formant peaks (counted found/designed), counts syllables,
  separates neighbours (pure bat vs harsh raptor) and runs the
  blind separation matrix.
- `examples/MusicCrossfade.luau` — Roblox adaptive music module:
  equal-power crossfades, bar-quantized track swaps, stem layers
  with intensity hysteresis + smoothed intensity (asymmetric EMA,
  2-bar dwell), stingers with ducking, spam-safe.
- `examples/RobloxMixing.luau` — Roblox mixer: SoundGroup tree with
  loudness-target group volumes, bus compressor + ambience EQ,
  rolloff presets per class, priority-tier voice caps (protected
  voices never stolen), distance culling + air-absorption EQ,
  slider-respecting ducking (music + ambience), preload,
  PlayCriticalCue (protected cue + music/ambience duck), and
  SetOcclusion (wall = highs die first).

Example prompts:

- "Generate a retro platformer SFX pack: jump, coin, hurt, powerup, death"
- "Compose a boss loop, 160 BPM, D minor, with explore/combat layers"
- "Add music zones to my Roblox game: menu, village, cave with reverb"
- "Audit my game's audio — the loop clicks and explosions clip"
- "A heavy stone door grinding open, ominous — generate it from scratch, no samples"
- "Make that pickup sound cuter, and the boss hit heavier"
- "One hero theme that follows me: forest, desert, snow, then the boss"
- "A wolf howl and a goblin cackle that don't sound like synths"

## Honest scope

This plugin makes Claude good at **procedural and chiptune-quality audio
and composition scaffolding**: synthesized SFX packs, looping MIDI
compositions, adaptive-music systems, and mix engineering. It is **not**
a replacement for a recorded orchestral OST, professional voice acting,
or foley recording — those need samples, performers, and a DAW. AI audio
generation services can complement it for textures/voices; anything you
ship must be audio you made or have rights to (Roblox moderates uploads
and enforces ownership).

## Validate

```bash
node scripts/validate.mjs
node scripts/selftest.mjs     # mutation self-test: validator must FAIL on broken contracts
```

## License

MIT © Mohammed Alshehri (6afe)
