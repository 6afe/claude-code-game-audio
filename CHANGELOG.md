## 2.3.0 · 2026-12-18

Procedural cue synthesis, moving vocal resonances, quantized stem transitions and tests on decoded PCM. A spectral pass cannot certify the sound design. Report unheard assets explicitly. See CHANGES.md for verification and limits.

# Changelog

## 2.3.0 — 2026-12-22

- **Fixed false gate failure:** docs claimed the shipped explosion
  had ~3.8% power at 250-4000 Hz (below the >=10% fixture gate);
  that was a band-index misread — decoded PCM measures 19.28%.
- **New `examples/band_gate.py`:** recomputes band power from the
  decoded WAV bytes (click/hit/explosion/roar gates + hygiene),
  with a low-passed negative control that must fail. All pass.
  Still **not auditioned**; spectral pass != sound-design pass.

- **New:** `scripts/selftest.mjs` — mutation self-test proving `validate.mjs` actually fails on version mismatch / missing skill description (with clean-tree positive control).

## 2.1.0 — 2026-12-18

PhoenixSuite (Astra) audio integration. Generator RUN and
measured locally; **not auditioned**, no Studio/runtime playback,
no representative-scene LUFS yet.

- **New skill `phoenix-soundlab`** (11 skills) with
  `references/AUDIO.md` (Astra method verbatim + path-mapping
  header): cue sheet first, core operations (integrated phase,
  burst envelopes, FFT-shaped seeded noise, quantize once),
  five recipes with exact numbers, 120 BPM adaptive stems +
  state gain table, measurement gates and failure routing.
- **`examples/soundlab.py`** (numpy+stdlib): deterministic mono
  48 kHz 16-bit roar/hit/click/explosion/magic + bed/pulse/
  motif/full stems. RUN here seed 37 ->
  `examples/phoenix_audio/` + audio.json (peaks -6..-19 dBFS,
  |DC| <= 0.00035, loop seam <= 0.0004).
- **Known gate failure, kept visible:** shipped explosion has
  ~3.8% power at 250-4000 Hz vs the reference's proposed >=10%
  fixture gate — rebalance mids before calling it phone-safe;
  the gate was not lowered to fit.
- Validator: new skill in expected list + marker/file/metrics
  checks (finite peaks, DC, seam, stem sample counts).

## 2.0.0 — 2026-12-17

Identity under real listening conditions (local only, still
private). Sounds were proven solo on headphones; players hear
phones, distance, and rain.

- 8 new identity-first sounds (62 -> 70): grapple_hook (cable zip
  ending in latch), parry_clang (brighter/shorter than shield),
  crate_break (wood modal + splinter flux), dive_splash (bright
  entry darkening), electric_zap (jittery arc, no thunder — first
  probe was 18% ultrasonic, darkened until hygiene passed),
  earth_rumble (slow sub warning), boss_warning (two horn blasts),
  revive (rising formant choir). 301 spectral+temporal assertions
  (was 261), closest pair 1.51
- Spectral QA depth: spectral entropy (success 0.29 vs rain 0.88)
  + spectral flux (static shield far under zap arc) in measure(),
  asserted and fed into the separation vector
- Degraded blind test (`blind_degradation_report`): phone band
  300-3400 Hz, far air-absorption lowpass, rain masking -8 dB;
  nearest-clean-template classification, loudness excluded.
  Measured top1/top3: phone 56%/67%, far 47%/60%, rain 42%/56%
  (chance 1.4%/4.3%); floors asserted, confusions printed as the
  redesign queue. Proxy classifier, not a human ear — listen.html
  quiz gains hard mode (all distractors same-category), streak
  and most-missed tracking for the human half
- Roblox mix: PlayCriticalCue (priority 10, cooldown 0, ducks
  music 0.4 + ambience 0.3), SetOcclusion (wall EQ -18/-8/-2 dB),
  and `roblox_distance_report` simulation mirroring Luau rolloff
  + air absorption (labelled approximation): boss_warning RMS
  -16.9 dBFS at 60 studs, parry/boss centroid order survives
  distance, footstep culls to 0 beyond maxDistance. New mix
  scenes boss_intro (cue SNR +7.4 dB) + parry_counter (+12.5 dB)
- Adaptive music: stinger_danger (low choir swell, darker/slower
  than combat) + asymmetric intensity smoothing (attack tau
  0.35 s / release tau 2.8 s): ambush crosses 0.75 in 0.50 s,
  calms below 0.25 after 4.20 s, jitter variance 0.006->0.001,
  max step 0.041/frame@30Hz. Luau SetIntensitySmoothed mirrors
  the taus + 2-bar dwell (boss jump bypass)
- Skills/commands/validator updated to enforce all of the above
  in code, Luau, skills, and commands

## 1.9.0 — 2026-12-17

VFX-synced audio + mastering/adaptive depth round (local only,
still private). A spell sound is judged against the picture, and
sample peak was lying about clipping.

- 8 new VFX-synced spell sounds (54 -> 62): sakura_cast (petal
  flutter AM + koto pentatonic plucks, rolloff under glass
  sparkle), sakura_burst (peak on flash frame 0), time_stop
  (ticks decelerate + pitch dive + freeze thud + steady shimmer,
  centroid collapses), time_resume (exact inverse trajectory),
  time_rewind (reversed envelopes, peak last at the cut),
  spell_charge (exactly 0.80 s/48 frames, ends loud) +
  spell_release (frame-0 transient) anticipation/payoff pair,
  time_slow_loop (muffled 0.5 s tick grid over dark drone)
- VFX sync QA (`VFX_SYNC` + `vfx_sync_report`): declared
  frame-aligned (60 fps) sync points asserted against measured
  envelope peak/onset/end; measured errors 0-43 ms; exact file
  durations (`exact()` trims reverb drift); charge->release
  concatenation click-checked. New mix scene vfx_spell_stack
  (mixed peak 0.54, sakura_burst cue SNR +9.0 dB in-band)
- Spectral-shape QA: rolloff85 + bandwidth + zcr in `measure()`,
  asserted for the new sounds (sakura softness, burst air,
  rewind sweep width) and added to the blind separation vector;
  261 identity assertions total (was 225), closest pair 1.32
  (was 1.27). First probe honestly failed: burst peaked at 38%
  (chimes over transient), time ticks were 10% ultrasonic and
  peak-capped 10 dB under RMS target — darkened ticks, densified
  bodies, saturated crest-heavy spells until identity measured
- Blind listen page: scored quiz mode (random sound, 4 options,
  same-category distractors, score tracked) + VFX sync markers
  per spell row; stingers no longer loop in the showcase
- Adaptive music transition simulation (`transition_sim_report`):
  60 s threshold-hugging intensity through hysteresis 0.08 +
  2-bar minimum dwell + bar-quantized changes = 9 layer
  changes/60 s vs 29 naive, all on bar lines, dwell asserted
- Mastering true peak: 4x FFT-oversampled inter-sample peak,
  `master()` trims to ceiling on true peak and reports the trim
  (proof: SR/4 sine reads -3.5 dB sample / -0.4 dB true; hot
  master needed 2.21 dB trim); loudness-range (LRA) in report
- Skills/commands: sfx-identity VFX-synced section (sakura/time/
  charge-release recipes + sync assertion), adaptive transition
  simulation, mastering true peak; sfx/adaptive commands require
  sync-error and flap-count evidence. Validator enforces all of
  it in code, skills, and commands. README duplicate adaptive
  bullet removed

## 1.8.0 — 2026-12-17

Sound identity + mix balance round (local only, still private).
Measured first: sounds were balanced solo but never together, and
the pack lacked the cues a player acts on most.

- 8 new game-critical sounds (46 -> 54): player_death (grunt fall +
  body thud + descending minor sting), land_thud (ground grit +
  pebbles, centroid >2.2x flesh hit), pickup_item (warm pop up a
  fifth, darker than coin), chest_open (latch + creak + sparkle
  reward, centroid climbs), door_open (dark creak + closing thud),
  checkpoint (staggered FM bells), low_health_warning (lub-dub
  sub heartbeat + 880 Hz beep for phone speakers), victory_fanfare
  (brass chord stabs + timpani, bigger/louder than level_up).
  Each with spectral + temporal criteria and neighbour asserts;
  225 identity assertions total (was 183), closest pair 1.27
- Concurrent mix-balance QA (`MIX_SCENES` + `mix_balance_report`):
  raw realistic stacks peaked 1.62-2.00 (+4.2..+6.3 dBFS) at file
  level. Asserted recipe: group gains (SFX 0.9/UI 0.55/Ambience
  0.35, same as RobloxMixing) + priority ducking (non-critical
  -3..-6 dB, ambience -6 under combat/menu) + -5 dB master
  headroom; 6 scenes peak 0.18-0.86 after mixing, limiter is
  safety only. Cue-masking SNR asserted in identity bands:
  notification +12.3/+12.6 dB over beds, low-health +6.7 dB,
  footstep +4.0 dB over wind, player_hurt +0.8 dB over explosion
  tail, coin -0.4 / click +0.6 dB (transients cut by onset)
- Mix fix: ambience beds RMS -20 -> -22.5 (night -23, cave -24):
  beds sat ABOVE footsteps (-21) and masked grass steps -7.6 dB
  in-band vs wind; click/hover raised (-23.5/-23) for rain menus
- Spectral hygiene QA: infrasound (<25 Hz) <20%, ultrasonic
  (>16 kHz) <7%, |DC| <0.005 asserted per sound. Pink beds were
  40-55% infrasound (cave 55.5%); `de_rumble` 30 Hz high-pass cut
  pack worst to 3.1%, then audible beds re-balanced honestly
  (campfire flame-flicker LFO for irregular duty, deeper ocean
  wave, lightning crack owns early spectrum before thunder ramp,
  night/ocean bed gain) until centroid/duty/env_cv passed again
- Skills: sfx-identity game-critical cue table + mix identity +
  hygiene; audio-mixing-mastering concurrent mix balance recipe
  (and stale `sfx_pack.PEAKS` reference fixed); sfx command
  gap-audit + mix/hygiene QA in checklist; RobloxMixing headroom
  note. Validator enforces the new systems in code and skills

## 1.7.0 — 2026-12-17

Sound-identity depth round (local only, still private). Medium-effort
execution contracts unchanged. Measured first, then fixed: peak-only
gain staging had inverted loudness identity across the pack.

- RMS loudness staging per class (`stage_rms` + peak caps) in
  sfx_pack (46 sounds) and creature_vocals (12 voices, loudness =
  body size): `error` was the loudest sound in the pack (-7 dB RMS),
  critical_hit 10 dB under hit, stone/wood footsteps 7 dB under
  grass, slime/cat loudest creatures over the lion. Families now sit
  at one loudness; hierarchy asserted by category medians
- Temporal-fingerprint QA: attack/head-silence, centroid trajectory
  (early/mid/late), spectral flatness (tonal vs noise), onset count,
  duty cycle, env_cv, crest, tail-truncation and loop-seam checks,
  asserted per sound (TEMPORAL_CRITERIA) on top of spectral criteria
- Blind separation matrix: z-scored feature vectors, closest-pair
  watchlist printed, near-duplicates (>0.8 floor) fail QA in both
  sfx_pack and creature_vocals
- Recipe fixes from measurements: critical impact lands at 45 ms
  with instant crack (was 100 ms late + quiet), shield/modal tails
  darken via true exponential decay (sustain floor brightened them),
  ice hiss swells under pings, teleport/level-up noise wash reduced,
  campfire pops read over bed (centroid 204 -> brighter), ambience
  loops lose the head/tail fade notch, leading near-silence trimmed
  on action/UI sounds (sword/dash/ui_open input-lag feel)
- listen.html blind mode: hide labels + shuffle rows, name each
  sound before revealing; showcase version fixed (was stale v1.5.0)
- Adaptive music: stems RMS-staged (groove was -26.9 dB RMS vs pad
  -21.1), combat/victory stingers, intensity QA by RMS + centroid +
  spectral-flux onset energy, all 32 stem subsets clip-checked,
  equal-power vs linear crossfade dip simulated and asserted
- Roblox mix identity protection: priority tiers (steal only from
  strictly lower priority; protected >=8 never stolen), ducking
  respects the player slider (was restoring to full base) with
  strongest-duck-wins, DuckAmbience, distance air-absorption EQ,
  30 ms steal fade; MusicCrossfade equal-power fades, bar-quantized
  swaps, stem LoadStems/SetIntensity with hysteresis, stingers,
  shared Music group reuse. Luau built + locally checked, NOT yet
  runtime-tested in Roblox Studio
- Skills: sfx-identity temporal fingerprint + separation + blind
  test, creature size loudness + pure-vs-harsh, adaptive intensity
  identity + stingers, roblox identity-preserving mix
- Validator enforces the new identity systems' presence in code
  and skills

## 1.6.0 — 2026-12-17

Medium-effort robustness pass (local only, still private). No new
sounds; every entry point now forces the quality steps that medium
effort used to be able to skip.

- Execution contract at the top of all 4 commands, 2 agents, and
  10 skills: filled default parameter tables (sound identity
  targets, loudness bands by class, duration bands, -1 dBFS peak
  ceiling, loop/stem/hysteresis numbers), numbered checklist,
  anti-skip rules with narrow stated N/A cases, and a hard GATE
- Mandatory QA run steps: generators must actually run and spectral
  identity assertions (centroid/contour/roughness/formant/syllable/
  neighbour separation), loudness, seam, and subset-sum checks must
  pass with measured numbers in an evidence table
  (`Step | PASS/FAIL/N-A | Evidence`) plus an `Unverified:` line
  (not auditioned — ear test pending)
- Optional language in quality paths made mandatory: combo ladder,
  adaptive layers, Loop B, asset measurement in audits, aliasing
  decision, seam/loudness measurement instead of assumed ear checks;
  composer no longer "tests mentally" as verification
- README effort guidance: medium = single sound/pack/loop/audit,
  high = full OST/boss themes/adaptive system/mix pass, max =
  launch-critical audio identity; escalate effort, never lower gates
- Validator enforces contract markers + contract position near the
  top of every command/agent/skill and README effort guidance

## 1.5.0 — 2026-12-17

Music identity + creature voices + Roblox mixing round. Still
private, still spectrally/structurally verified only — Mohammed's
ear judges whether the motif feels like one hero and the wolf
actually howls.

- New `examples/biome_themes.py`: leitmotif system. One hero motif
  stored as scale degrees + rhythm (0-2-4-3-2-1, lean-home ending),
  six 4-bar themes: forest (D lydian 96, plain, pluck+pad), desert
  (A phrygian-dominant 100, ornamented, frame drum), snow (Eb
  lydian 84, augmented x2, music box, no drums), volcano (D
  phrygian 120, inverted, ostinato+taiko), city (F dorian 112,
  displaced +0.5 beat, funk groove), boss (D harmonic minor 160,
  inverted+diminished x0.5 twice a bar). Note events are the single
  source of truth: WAV render and .mid both generated from them,
  QA parses MIDI back and cross-checks (tempo, motif ticks, no
  stuck notes), asserts motif degree/rhythm identity per transform,
  in-scale pitches, >=60% chord-tone melody weight, exact loop
  lengths, quiet seams, boss loudest/densest, snow quietest/
  sparsest/brighter than volcano
- New `examples/creature_vocals.py`: 12 creature voices from one
  glottal-source -> formant-bank -> roughness recipe (wolf howl,
  bear growl, lion roar, boar grunts x4, bird chirps x3, owl hoots
  x2, bat screeches x4, raptor screech, frog croaks x3, cat meow
  vowel morph, goblin cackle x5, slime bloop). Formant identity QA:
  smoothed-spectrum resonance peaks must land near >=2 designed
  formants per voiced creature; syllable counts measured from the
  envelope; f0 by band-limited peak; neighbours separated (bear
  darkest, bat brightest, owl << bird, frog rougher than owl)
- New `examples/RobloxMixing.luau`: SoundGroup mixer (Music/SFX/
  Voice/Ambience/UI at loudness-target group volumes), bus
  compressor on SFX, ambience EQ carve, rolloff presets per class
  (footstep/ability/creature/explosion/ambient emitter) with
  pre-spawn distance culling, per-key + global (24) voice caps
  with priority stealing and cooldowns, music ducking, settings
  slider scaling, preload. Built + locally checked, NOT yet
  runtime-tested in Roblox Studio
- New skills: `leitmotif-biome-themes` (degree motif, transform
  table per biome, event-list MIDI/WAV generation, structure QA)
  and `creature-vocalizations` (formant/roughness/syllable
  parameter table for the 12 voices, formant-peak QA, variation
  and Roblox integration)
- `roblox-audio` skill: mixing section — loudness targets per
  class (source RMS/peak + group volume), Volume-is-linear math,
  rolloff preset table + gain shapes, voice-cap budget and
  stealing rules; `game-music-composition`/`sfx-identity` point at
  the new skills; ost/sfx commands and composer/sound-designer
  agents route to them
- `listen.html` showcase: creature voices + biome themes sections
  (Arabic labels, blind-test prompts), v1.5.0
- Validator: 2 new skills, new examples required, RobloxMixing
  token checks (SoundGroup/compressor/rolloff/voice cap/ducking)

## 1.4.0 — 2026-12-17

Deep quality round: bigger library, real adaptive music, real
mastering chain. Still private, still spectrally verified only —
Mohammed's ear is the final judge.

- `examples/sfx_pack.py`: 20 -> 46 sounds. New: UI family
  (ui_hover/back/open/close, notification FM bell), combat
  (arrow_shoot, gunshot, critical_hit, dash_whoosh, player_hurt,
  enemy_death), elemental magic (fire_cast dark crackling roar,
  ice_cast crystalline FM pings, lightning_strike crack+thunder,
  poison_bubble, magic_shield dome, dark_curse detuned drone),
  footstep surfaces (wood/snow/sand/water joining grass/stone),
  ambience loops (rain/ocean/campfire/cave/night joining wind;
  pink-noise beds, loopify crossfade). Gain staging by category
  (UI/ambience/footsteps under gameplay SFX, -1 dBFS ceiling)
- Identity QA extended to all 46 + neighbour separation asserts
  (fire vs ice >3x centroid, gunshot shorter+brighter than
  explosion, dash darker than sword, ui_open brighter than
  ui_close, six footstep surfaces ordered grass-darkest to
  stone-brightest, ceiling on every file). f0 now also measured
  by band-limited spectral peak (zero-crossing/autocorrelation lie on formant voices)
- New `examples/adaptive_music.py`: 5 vertical stems (L0 pad,
  L1 pulse arp, L2 groove, L3 lead + dotted-8th delay, L4 boss
  peak: string ostinato/taiko/choir/double-time hats) — one
  tempo (140 BPM), one key (D minor), exactly 4 bars/302400
  samples each, stems peak -8 dBFS so any subset sums safely.
  Explore/combat/boss mixes are literal subsets; separate menu
  loop (96 BPM, Am9-Fmaj7-Cmaj7-G6, no drums). Circular tail
  wrap + double-render mastering keep loop seams quiet
- New `examples/mastering.py`: mixing/mastering chain from
  scratch — DC block, high-pass, EQ carves (mud/presence/air),
  stereo-linked bus compressor, loudness gain to RMS target,
  lookahead limiter (-1 dBFS), before/after peak/RMS/
  LUFS-approx/crest report. Loudness is an approximation, not
  certified BS.1770. Music QA asserts RMS ordering
  menu<explore<combat<boss, boss brighter, seams, ceiling
- `listen.html` showcase regenerated: grouped by category
  (creatures/combat, magic, UI, footsteps, ambiences) + music
  section with loops/stems, Arabic labels
- Skills updated: `sfx-identity` defining-features rows for all
  new families, `audio-mixing-mastering` implemented-chain
  section, `adaptive-music-system` reference-renderer section
- Validator: version sync across manifests/README/CHANGELOG,
  new examples required

## 1.3.0 — 2026-12-17

Test-driven fix: Mohammed listened to the showcase and the sounds did
not match their functions (Dragon Roar included). Root cause: generic
pitch-bent beeps / static-filtered noise with labels. Rebuilt
identity-first, no excuses:

- `examples/sfx_pack.py` rewritten (numpy, 44.1 kHz): every sound built
  from its defining acoustic features — dragon_roar (f0 78->132->62 Hz
  + jitter, formant bank 320/760/1180/2450 Hz, 24 Hz AM roughness,
  breath noise, saturation, long reverb), monster_growl, explosion
  (sub drop + closing-lowpass noise + crackle), sword_swing (swept
  bandpass whoosh), shield_block (inharmonic partials), coin, jump,
  laser, hit, click, powerup, level_up, success, error, heal,
  magic_sparkle, teleport, footstep_grass/stone, ambient_wind — 20 WAVs
- Spectral identity QA built in and asserted on every run: dominant
  frequency, power-weighted centroid, band energies, envelope
  roughness rate/depth, pitch contour, envelope peak time; neighbour
  sounds must measure far apart. A roar must measure low + rough +
  formant or the script fails loudly
- `examples/listen.html` showcase generated with labelled players
  (also `examples/output/listen.html`)
- New skill: `sfx-identity` — defining-features table, transient+
  body+tail layering, anti-patterns (generic beep, pitch-bend vocals,
  harmonic metal, static-filter noise), parameter dials, QA checklist,
  reference-matching workflow, blind-name listening test
- Honest status: spectrally verified locally; Mohammed's ear is the
  final judge — not claimed proven until he re-listens

## 1.2.0 — 2026-12-17

- New skill: `first-principles-generation` — decompose any described
  sound/track into synthesis primitives and exposed parameters
  (oscillator, pitch envelope, filter, noise, ADSR, harmony/rhythm),
  seeded variation, no sample-pack/stock-loop dependence, translating
  vague direction ("heavier", "brighter", "more epic", "cuter") into
  concrete parameter deltas, iterative refinement loop
- New skill: `dsp-from-scratch` — RBJ biquad design, FM synthesis
  with index envelopes, AM/ring modulation, Karplus-Strong physical
  modeling, Schroeder reverb (feedback combs + allpasses),
  waveshaping/distortion, granular basics, DC blocking
- New example: `examples/dsp_lab.py` — stdlib-only FM bell,
  Karplus-Strong pluck, resonant biquad noise sweep, and Schroeder
  reverb tail WAVs with built-in peak/RMS verification
- `sound-designer` agent and `sfx` command now route through the
  first-principles/DSP skills

## 1.1.0 — 2026-12-17

- New skill: `adaptive-music-system` — vertical layers by intensity,
  bar-quantized horizontal transitions, stingers, boss phases, with
  Luau + Web Audio implementations and sync/drift handling
- New command: `adaptive`
- `examples/sfx_pack.py`: 9 more sounds (sword_swing, shield_block,
  heal, teleport, error, success, footstep_grass, footstep_stone,
  ambient_wind seamless loop) — 16 WAVs total
- New example: `examples/chiptune_loop.py` — stdlib-only chiptune WAV
  loop (square lead, triangle bass, arpeggio, noise drums)

## 1.0.0 — 2026-12-17

Initial release (private testing).

- Skills: `game-sfx-synthesis`, `game-music-composition`,
  `roblox-audio`, `audio-mixing-mastering`
- Commands: `sfx`, `ost`, `audio-audit`
- Agents: `sound-designer`, `composer`
- Examples: stdlib-only Python SFX pack generator (7 WAVs), dependency-free
  MIDI loop generator (4-bar heroic loop), Roblox Luau music crossfade module
- `scripts/validate.mjs` structural validator
