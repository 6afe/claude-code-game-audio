---
name: sfx-identity
description: Design a synthesized sound so a listener recognises its function blind — start from the defining acoustic features of the real event (roar = low f0 + formants + 15-40 Hz roughness + breath; metal = inharmonic partials; whoosh = sweeping bandpass), layer transient+body+tail, and verify with spectral QA assertions before shipping. Use whenever generating or fixing game SFX, especially creature vocals, impacts, weapons and UI sounds that "don't sound like the thing".
---

# SFX Identity — a sound must be recognisable blind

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
| Variants / seed | 3 seeded variants per repeatable sound (pitch ±3%), 1 per unique; seeds recorded in script |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Name 3-5 defining acoustic features per sound (research acoustics if unknown — never guess)
2. [ ] Layer transient + body + tail with the right primitive per feature
3. [ ] RUN generator
4. [ ] RUN spectral identity assertions per sound (centroid band, contour direction/ratio, roughness, band energy, attack/peak time) — fix recipe, re-run until PASS
5. [ ] Assert neighbour separation (confusable pairs measured far apart)
6. [ ] Duration/RMS/attack match event class; peak <=-1 dBFS
7. [ ] listen.html showcase + blind-name test request; label spectrally-verified/ear-pending

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: None — every generated sound gets identity features + assertions. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** A pitch-bent beep/filtered noise with a label, assertions skipped or failing, or neighbours collapsed = FAIL.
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

A pack where every sound is a pitch-bent beep or filtered noise with a
different label. The user test that created this skill: "the sounds
literally have nothing to do with their function — even Dragon Roar."
A roar made from a sawtooth glide is not a roar, whatever the filename
says. **Identity comes from the acoustic features of the real event,
not from the label.**

## Method

1. **Name the defining features first.** Before any code, write the
   3-5 features a listener uses to recognise the event (table below).
   If you cannot name them, research the acoustics — do not guess.
2. **Layer transient + body + tail.** Almost every real sound has an
   attack event (crack, click, breath-in), a body (the resonance that
   carries identity) and a tail (decay + space). One oscillator with
   one envelope has none of these and reads as a beep.
3. **Build each feature with the right primitive** (formant bank for
   throats, inharmonic partials for metal, swept bandpass for air,
   AM at 15-40 Hz for roughness/growl, closing lowpass for blasts).
4. **Verify objectively, then listen.** Measure dominant frequency,
   power-weighted spectral centroid, band energies, envelope roughness
   rate/depth, pitch contour and envelope peak time; assert the
   defining criteria. Spectral QA proves the features are present;
   the human ear is the final judge — ship a `listen.html` showcase
   and ask for the blind test: *can you name it without the label?*

## Defining features by sound

| Sound | Identity features (all required) |
|---|---|
| Dragon roar | f0 60-130 Hz with rise-then-fall contour + jitter; vowel formants ~320/760/1180/2450 Hz; AM roughness 20-30 Hz deep; breath noise band ~950 Hz; saturation; long reverb tail; swell attack |
| Monster growl | like roar but lower (50-75 Hz), slower roughness ~17 Hz, closed-mouth formants 240/580/950, darker, less breath |
| Explosion | instant crack transient; sub sine 115->27 Hz; noise body through lowpass closing 6.5 kHz->110 Hz; debris crackle impulses; long dark tail |
| Sword swing | noise through bandpass sweeping 420->2900->650 Hz; asymmetric swell peaking ~40% in; faint metallic edge partial. The sweep IS the whoosh |
| Shield/metal clang | inharmonic partials (ratios 1, 1.48, 2.09, 2.94, 4.20, 5.43, 7.91) with higher partials decaying faster; hard HF transient; short bright plate tail |
| Coin | two-tone ping B5->E6, bright, fast decay, tiny metallic harmonic |
| Jump / laser | pitch contour direction is the identity: jump rises >1.7x, laser falls <0.45x |
| Hit/impact | low sine knock 165->58 Hz + dark noise slap; short, dark centroid |
| Heal | soft-attack (crescendo) major arpeggio + high shimmer tremolo + wet reverb; peak late, never a hard transient |
| Magic sparkle | random high pentatonic pings 2-4.7 kHz + tremolo + very wet tail |
| Teleport | chirp up then chirp down + bandpass shimmer sweeping with them |
| Level up | harmonised rising fanfare, held tonic, sparkle, space — bigger/longer than a plain success jingle |
| Error | two low saturated square buzzes, second lower |
| Footstep grass vs stone | same gesture, opposite spectra: grass = dark rustle + earth thump (centroid ~250 Hz); stone = bright tap + knock (centroid >1500 Hz). Neighbours must measure far apart |
| Ambient wind | dark noise, slow gust LFO, wandering resonance, seamless loop crossfade |
| Fire cast | pink-noise roar (dark, centroid <950 Hz) swelling + irregular crackle pops + low rumble; never sparkles |
| Ice cast | brittle HF crackle + crystalline FM pings stepping DOWN; brightest in pack (centroid >2600, high band >35%) but capped <6800 so it is not pure hiss |
| Lightning | instant HF crack first, THEN rolling thunder: pink noise, closing lowpass, slow amplitude rolls, sub rumble, >2.2 s |
| Poison | wet bubbles: sine chirps bending UP as they surface over a dark gurgle bed; no brightness |
| Magic shield | sustained harmonic dome + slow tremolo breathing + soft swell; formation bell partial |
| Dark curse | detuned minor-second drone sinking, dark formants, ~13 Hz roughness, no resolution |
| Gunshot vs explosion | gunshot = crack + short bright body, tail <1 s; explosion = sub drop + closing lowpass + debris, >2.5 s. Neighbours asserted apart in duration AND centroid |
| Dash vs sword | dash = whole-body air, low/wide sweep (centroid <0.65x sword); sword = thin high blade sweep |
| Player hurt / enemy death | hurt = short mid-f0 formant grunt; death = f0 wail falling >2x (measure f0 by band-limited spectral peak — zero-crossing counts formant ringing, autocorrelation octave-errors) + dark poof |
| UI family | hover = soft tonal tick (no transient, quietest), back = pitch falls, open = rising sweep + arrival ping (brighter), close = falling sweep + thud (darker), notification = FM bell ding-dong |
| Footstep surfaces | same gesture, ordered spectra: grass darkest < sand shuffle < wood hollow modal knock < snow crunch < water splash < stone brightest; extremes asserted |
| Ambience loops | rain = steady pink hiss (envelope depth low); ocean = one wave cycle per loop, foam crests after swell; campfire = dark bed + irregular pops; cave = near-silence + drip chirps with decaying echoes; night = 4.4 kHz cricket pulse trains over dark bed. Pink noise beds, never white; loopify crossfade tail into head |

Creature voices (roar/growl/howl/grunt/chirp/hoot/screech/croak/
meow/cackle) are this skill's hardest case — formants, roughness
rate, syllable count and contour per creature, with formant-peak
QA: see the `creature-vocalizations` skill and
`examples/creature_vocals.py` (12 voices).

## Anti-patterns

- **Generic beep for everything** — one oscillator, pitch glide, done.
  If swapping two filenames would not be noticed, both sounds failed.
- **Pitch-bend creature vocals** — throats need formants + roughness +
  breath; a glide sounds like a synth, never an animal.
- **Harmonic metal** — bells/shields/swords ring inharmonically;
  integer harmonics read as organ/chiptune.
- **Static-filter noise** — air sounds (swing, wind, breath) are defined
  by moving filters; fixed lowpass noise is just hiss/rumble.
- **No tail / no space** — dry, abruptly ending sounds read as UI
  blips even when the body is right. Reverb tail length is identity:
  roar/explosion long and dark, click none, sparkle long and bright.
- **Instant attack on soft sounds** (heal, wind, roar swell) and
  **slow attack on hard sounds** (explosion, hit, click) — envelope
  shape is recognised before pitch.
- **Everything normalised to the same loudness/duration** — a click
  and an explosion must differ in duration and RMS, not just spectrum.

## Parameter dials (vague word -> concrete change)

- "scarier/bigger beast": f0 -20%, roughness rate -5 Hz and depth +0.15,
  formants -15%, saturation +0.6, tail +40%
- "cuter": f0 +30%, roughness depth -0.3, formants +20%, attack softer
- "heavier impact": sub level +6 dB, pitch drop deeper, lowpass closes
  lower, tail longer/darker
- "sharper/brighter": centroid up via partial amps above 3 kHz, faster
  high-partial decay, shorter tail
- "more magical": ping density up, scale higher, reverb wet +0.1,
  tremolo rate 6-9 Hz

## QA checklist (assert, don't eyeball)

- [ ] Defining criteria written per sound and asserted in code
      (see `examples/sfx_pack.py` CRITERIA + `run_qa`)
- [ ] Neighbouring sounds measured far apart (grass vs stone,
      coin vs roar, success vs level_up)
- [ ] Duration/RMS/attack shape match the event class
- [ ] `listen.html` showcase generated; blind-name test requested
- [ ] Honest label: spectrally verified, ear not yet — never claim
      "sounds great" from measurements alone

## Reference workflow

Given a reference recording: measure its f0 contour, formant peaks
(spectral peaks that stay fixed while f0 moves), roughness rate
(envelope spectrum 8-60 Hz), centroid trajectory and decay time;
rebuild those numbers with the primitives above; A/B blind.

## Temporal fingerprint + blind separation (v1.7.0)

A static spectrum can pass while the sound still reads wrong.
Measure how it MOVES (`measure()` in `examples/sfx_pack.py`):

- **Attack/head**: 10%->90% envelope attack and leading
  near-silence. Hard events <25 ms; soft swells (heal, roar,
  curse) >90 ms; action/UI head silence <45 ms or it feels like
  input lag — trim pre-roll, keep the swell shape.
- **Centroid trajectory** (early/mid/late thirds): blasts and
  thunder darken (early >4x late), whooshes arc (mid highest),
  metal rings darken (late < early — a sustain floor on partials
  makes tails brighten, which is unphysical; use true exponential
  modal decay), jump/powerup brighten, laser darkens.
- **Spectral flatness**: ~0 tonal (coin, heal, shield dome),
  ~0.6 noise (explosion, sword air). Pure-vs-harsh separates
  bat (pure chirp) from raptor (harsh throat) at similar pitch.
- **Onsets + duty**: syllable/ping count where repetition IS the
  identity (error = 2 buzzes, notification = ding-dong, poison
  bubbles >=3); duty cycle separates steady rain (>0.82) from
  sparse cave (<0.5) and swelling ocean (env_cv).
- **Loop seam**: sample jump at the wrap AND no head/tail fade —
  a fade on a loop is an amplitude notch every cycle.

**Loudness is identity**: stage by RMS target per class with a
peak cap (`stage_rms`), never peak-normalise everything. Peak
staging made `error` (crest 3.7 dB) the loudest sound in the
pack, critical_hit 10 dB under hit, and stone footsteps 7 dB
under grass. Families (footsteps, UI) sit at one loudness so
identity is spectrum/contour, not volume; hierarchy combat >
magic > footsteps/UI > ambience bed is asserted by medians.

**Blind separation matrix**: z-score feature vectors (duration,
centroid, dominant, flatness, crest, peak position, centroid
trajectory, onsets, RMS, roughness, sub/high bands, pitch
contour) and assert the closest pair in the pack is still far
apart (>0.8); print the 8 most confusable pairs as a watchlist
(dragon~monster, sword~arrow are family resemblances to keep
separated by duration/contour, not accidents). Per-sound PASS
with a near-duplicate neighbour is a blind-test FAIL.

**Blind listening**: `listen.html` has a blind mode (labels
hidden, rows shuffled). Name each sound before revealing; any
sound named wrong twice gets its defining features reworked,
not its volume raised.

## Game-critical cues + mix identity (v1.8.0)

Gap-audit every pack against the cues a player acts on, not just
the fun ones: player_death (grunt fall + body thud + descending
minor sting; enemy_death is a wail, the player's is final),
land_thud (ground grit + pebbles, centroid >2.2x flesh hit),
pickup_item (warm pop up a fifth, darker than metallic coin),
chest_open (latch + creak + sparkle reward, centroid climbs),
door_open (same creak, stays dark, closing thud), checkpoint
(staggered FM bells, softer than level_up), low_health_warning
(lub-dub sub heartbeat + 880 Hz beep so it reads on phone
speakers; loop one cycle, duck ambience), victory_fanfare
(brass chord stabs + timpani; harmony+mass vs level_up's melody).

**Identity is heard in a mix, not solo.** Simulate concurrent
scenes (`MIX_SCENES`/`mix_balance_report` in sfx_pack): group
gains (SFX 0.9 / UI 0.55 / Ambience 0.35, same as RobloxMixing)
+ priority ducking (non-critical layers -3..-6 dB under a blast
or cue, ambience -6 under combat/menu) + -5 dB master headroom.
Raw file-level stacks peaked +4.2..+6.3 dBFS — peak-staging every
file near -1 dBFS leaves zero summing headroom, so headroom and
ducking are part of the design, with a -1 dBFS lookahead limiter
as safety only. Assert cue masking: band-energy SNR of the cue
vs everything overlapping it (player_hurt over explosion tail,
footstep over wind bed, click/notification over ducked rain,
low-health over combat). Beds must sit UNDER footsteps
(ambience RMS -22.5 vs footsteps -21; at -20 the bed masked
grass steps by -7.6 dB in-band).

**Spectral hygiene**: assert infrasound (<25 Hz) <20% and
ultrasonic (>16 kHz) <7% energy and |DC| <0.005 per sound.
Pink-noise beds measured 40-55% infrasound — inaudible, but it
eats limiter headroom; `de_rumble` (30 Hz high-pass) cut the
pack worst to 3.1%. Removing it exposes beds that were only
"dark" because of inaudible energy: re-balance audible bed gain
and envelope irregularity (campfire flame-flicker LFO, ocean
wave depth) until centroid/duty criteria pass again honestly.

## VFX-synced spell audio (v1.9.0)

A spell sound is judged against the PICTURE, not solo: anticipation
while the VFX gathers, transient ON the flash frame, tail while
particles settle. Declare sync points before synthesis and assert
the measured envelope against them (`VFX_SYNC` + `vfx_sync_report`
in `examples/sfx_pack.py`): peak within ~90 ms, onset within
~140 ms, all sync times frame-aligned at 60 fps, file durations
exact (`exact()` trims reverb tails that would drift the length).
A transient 200 ms after the flash reads as broken however good
the spectrum is.

- **Sakura**: petal flutter = bandpass air with ~9 Hz flutter AM
  (petals tumbling) + koto pentatonic plucks (triangle + decaying
  harmonics) falling like blossom. Identity is softness: centroid
  and rolloff85 UNDER magic_sparkle (glass). Burst = same palette,
  peak on frame 0, shorter/brighter — gather vs explode.
- **Time**: ticks are the clock; their SPACING is the effect.
  time_stop = ticks decelerating + pitch dive + freeze thud at the
  sync point + perfectly steady shimmer (no vibrato = stopped);
  centroid collapses early->late. time_resume = exact inverse
  trajectory (ticks accelerate, centroid rises). time_rewind =
  reversed envelopes (swells grow INTO a cut, peak last) — forward
  sounds peak early, rewind peaks at the cut. time_slow_loop =
  muffled tick grid (0.5 s) over dark drone, lowpassed underwater.
- **Charge/release pair**: spell_charge is exactly 0.80 s (48
  frames) rising in pitch/tremolo/air, loudest in the final 50 ms,
  ending loud; spell_release transients on frame 0. Assert the
  pair (charge peak >85%, release peak <12%) and the concatenation
  seam (no click at handoff). Never ship a charge that fades out —
  the release must feel like the payoff of stored energy.
- **Spectral shape QA**: centroid alone hides harshness. Assert
  rolloff85 (85% energy frequency), bandwidth (spectral spread),
  and zcr alongside centroid/flatness; they also feed the blind
  separation vector.
- **Blind quiz**: `listen.html` quiz mode plays a random sound
  with 4 options, distractors preferring same-category neighbours,
  score tracked. A sound missed twice gets its defining features
  reworked, not its volume raised.

## Degraded blind test + spectral entropy/flux (v2.0.0)

Identity that only exists on studio headphones is not identity.
`blind_degradation_report` degrades every sound three ways a player
actually hears it — phone speaker (300-3400 Hz band), far away
(air-absorption lowpass 1.1 kHz), under rain masking (-8 dB bed) —
and classifies each against the clean templates by nearest feature
vector, loudness excluded. Measured v2.0.0 over 70 sounds (chance
top1 1.4% / top3 4.3%): phone 56%/67%, far 47%/60%, rain 42%/56%
top1/top3. Floors are asserted below measured; the confusion list
(worst: dragon_roar->poison_bubble on phone, explosion->dark_curse
far) is the redesign queue — fix the fingerprint, never the volume.
This is a proxy classifier, not a human ear; the scored quiz in
listen.html (now with hard mode: all distractors same-category,
streak + most-missed tracking) is the human half.

Spectral QA depth: `measure()` also reports spectral entropy
(0 pure tone, 1 white noise; success 0.29 vs rain 0.88) and
spectral flux (frame-to-frame spectral change per RMS; static
magic_shield far under electric_zap arc). Both feed the separation
vector. New identity-first sounds (70 total): grapple_hook (zip
ending in latch), parry_clang (brighter/shorter than shield),
crate_break (wood modal + splinter flux), dive_splash (bright
entry darkening), electric_zap (jittery arc, no thunder),
earth_rumble (slow sub warning), boss_warning (two horn blasts),
revive (rising formant choir) — each with spectral + temporal
criteria and neighbour asserts vs the sound it could collapse into.
