---
name: creature-vocalizations
description: Synthesize creature voices identity-first — roar, growl, howl, grunt, chirp, hoot, screech, croak, meow, cackle — from glottal source + formant bank + roughness + syllable pattern, with formant-peak and syllable-count QA. Use when a game needs monster/animal vocals, a boss roar, ambient wildlife, or when a synthesized creature "sounds like a synth, not an animal".
---

Read skills/phoenix-soundlab/SKILL.md from this plugin first. Its 2.2.0 contract governs when older examples conflict. A spectral pass cannot certify the sound design. Report unheard assets explicitly.

# Creature Vocalizations — throats, not beeps

## Execution contract (medium-effort proof) — mandatory, read first

This workflow is built to survive **medium effort**: effort changes how
deep each step goes, never which steps exist. A shorter answer that
skips a step is a failed answer, not an efficient one. Generators and
QA assertions **must actually run and pass** — writing the script is
not running it, and describing expected output is not evidence.

### Default parameters (fill before starting; user values override)

| Parameter | Default |
|---|---|
| Recipe | glottal source -> saturation -> fixed formant bank -> breath noise -> AM roughness 13-34 Hz -> envelope -> habitat reverb; birds/bats = pure whistle, no formants/roughness |
| Identity | f0 contour + formants (fixed while pitch moves) + roughness rate/depth + syllable count written per creature before code; bigger = lower f0 AND lower formants |
| Durations/loudness | hoot/chirp 0.4-1.0 s, grunt/cackle bursts counted exactly, roar/howl 1.2-2.5 s; peak <=-1 dBFS, RMS differs by class (never all equal) |
| Variants | 3 per repeatable vocal (seed, f0 ±4%, formants ±3%), 1 hero boss roar; Roblox PlaybackSpeed jitter ±3% max |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Table f0/formants/roughness/syllables per creature
2. [ ] Build from the one shared recipe, parameters only
3. [ ] RUN generator
4. [ ] RUN formant QA: >=2 designed formants with smoothed-spectrum peak within ±28% (voiced creatures)
5. [ ] RUN syllable count (envelope maxima >35% peak, >=90 ms apart, valley between) — exact count
6. [ ] RUN f0 (band-limited peak), roughness rate/depth both ways, neighbour separation (bear darkest, bat brightest, owl <0.35x bird)
7. [ ] listen.html + blind-name test; label spectrally verified, ear pending

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Formant row only for syrinx/whistle voices (bird/bat/slime), stated — purity asserted instead. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Pitch-bend with no formants, formants tracking f0, syllable count wrong, or QA skipped = FAIL; never claim 'sounds like a real wolf' from measurements.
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

A "dragon roar" that is a sawtooth pitch glide. Listeners recognise
a creature by its **vocal tract** (formants: resonances that stay
fixed while pitch moves), its **roughness** (15–40 Hz amplitude
modulation from irregular vocal-fold vibration), its **syllable
pattern** and its **pitch contour** — in that order. Get those
right and even a simple source reads as a throat; miss them and no
label saves it. This is the creature specialisation of
`sfx-identity`; reference implementation
`examples/creature_vocals.py` (12 voices, formant/syllable QA).

Honest scope: spectral QA proves formants, roughness, syllables
and contours are present and neighbours are separated. Whether the
wolf *howls* or merely whistles is the user's ear — ship the
showcase, ask for the blind test.

## The one recipe every throat shares

```
glottal source (saw + sine + sub-octave, f0 contour + jitter)
  -> saturation (throat distortion)
  -> formant bank (parallel peaking resonators = vocal tract)
  -> breath noise (bandpassed, mixed low)
  -> AM roughness 13-34 Hz (depth by aggression)
  -> envelope (attack shape is identity: swell vs bark)
  -> reverb tail (habitat: cave long/dark, field short)
```

Creatures differ **only in parameter values**. That is the point:
identity is parameters, and QA measures them back. Birds/bats are
the exception — a syrinx/whistle source with *no* formants and *no*
roughness; purity is their identity, and adding throat grit to a
chirp makes it a broken alarm.

## Parameter table (the twelve reference voices)

| Voice | f0 contour | Formants (Hz) | Roughness | Syllables | Identity note |
|---|---|---|---|---|---|
| wolf_howl | 360→640→430, vibrato | 520/980/2400 | none | 1 long | smooth + lonely; swell attack |
| bear_growl | 54→78→48 | 220/520/860 | 13 Hz, deep | 1 | lowest + darkest; closed mouth |
| lion_roar | 88→150→70 | 300/720/1150/2300 | 21 Hz | 1 | chest + breath blast |
| boar_grunt | ~140 bursts | 500/1100/1900 | 26 Hz | 4 | repetition IS the grunt |
| bird_chirp | 3.4→4.6 kHz FM sweeps | — (syrinx) | none | 3 | pure tone, harmonic kiss |
| owl_hoot | ~330, soft | 380/760 | none | 2 | sine-heavy anti-chirp |
| bat_screech | 6.8→4.2 kHz descents | — (whistle) | none | 4 | brightest; kept audible |
| raptor_screech | 1900→840 | 1400/2600/3800 | 34 Hz | 1 | a *throat* screech, harsh |
| frog_croak | ~175 pulsed | 850/1700 | 27 Hz, very deep | 3 | balloon pulse train |
| cat_meow | 560→880→470 | glide 620→1100→620 | none | 1 | vowel morph "miaow" |
| goblin_cackle | 730→430 stepping down | 650/1450/2600 | 30 Hz | 5 | laughter rhythm + gaps |
| slime_bloop | 290→720 bend up | — (jelly) | none | 1 + pops | wet sine, no throat |

Rules of thumb: bigger creature → lower f0 **and** lower formants
(formant spacing ≈ tract length; lowering only f0 makes a small
animal with a deep voice — chipmunk-in-reverse). Aggression →
roughness depth up, breath up, attack faster. Cute → f0 +30%,
formants +20%, roughness depth −0.3, attack softer. Distance in
game: lowpass + reverb wet up, never just volume down.

## Formant identity QA (measure the throat back)

- **Smoothed spectrum peaks**: blur the magnitude spectrum in
  log-frequency (harmonics disappear, tract envelope remains) over
  the loudest segment, find local peaks by *prominence over their
  neighbourhood* (a global threshold deletes quiet upper formants),
  assert ≥2 designed formants have a peak within ±28%. A voice whose formants don't measure
  is a beep with good intentions.
- **Syllable count**: envelope maxima >35% of peak, ≥90 ms apart,
  with a real valley between — grunts/cackles/chirps must count
  exactly. Repetition creatures live or die by this number.
- **f0 by band-limited spectral peak**, median of short windows.
  Zero-crossing counts formant ringing; autocorrelation
  octave-errors on formant voices. (Learned the hard way, v1.4.)
- **Roughness**: envelope spectrum peak in 8–60 Hz + depth.
  Growl/croak deep, howl/hoot/chirp shallow — assert both ways.
- **Neighbour separation**: bear darkest, bat brightest, owl
  centroid <0.35× bird, wolf >1.5× bear, frog rougher than owl.
  A set that collapses into one voice has failed even if each
  sound passes alone.

## Variation + integration

- 3 variants per repeatable vocal (grunt, chirp, cackle): seed
  change + f0 ±4% + formants ±3%. One hero take per boss roar.
- In Roblox: route vocals through the Voice SoundGroup, rolloff
  preset `creature` (linear, 14→130 studs), voice cap 2–3 per
  creature type, priority high for boss (see roblox-audio mixing
  section + `examples/RobloxMixing.luau`). Pitch jitter via
  PlaybackSpeed ±3% only — more and the formants move with it,
  changing the creature's size.
- Tune stingers/cries to the current music key when they are
  tonal (howl, hoot); noise-based roars don't need it.

## Pitfalls

- Pitch-bend vocals (no formants) — synth, never animal.
- Formants that track f0 exactly (a filter following the note):
  real tracts stay put; fixed formants + moving f0 is the cue.
  The meow is the deliberate exception — the morph is its identity.
- Roughness as tremolo at 5 Hz (sounds like vibrato) or 60+ Hz
  (sounds like distortion). Throat roughness lives at 13–34 Hz.
- Every creature same duration/loudness. A hoot and a roar differ
  in length and RMS as much as in spectrum.
- Claiming "sounds like a real wolf" from measurements. Spectral
  proof + blind listening test; the ear is the final judge.

## Size loudness + pure-vs-harsh (v1.7.0)

- **Loudness = body size**: RMS-stage voices (lion -12.5 dB
  loudest, wolf/bear -13..-13.5, small/bright bird/bat/slime
  -16). Peak-normalising made slime and cat the loudest
  creatures in the set — size identity inverted. Bright voices
  read loud already; stage them polite.
- **Pure vs harsh**: spectral flatness separates neighbours at
  similar pitch — bat pure chirp (flatness <0.14) vs raptor
  harsh throat (>0.22), bird syrinx pure vs goblin nasal.
  Assert the pair, not just each range.
- **Swell vs snap**: lion/wolf attack >150-200 ms (chest/lonely
  swell), bat snap <40 ms. Attack shape is recognised before
  pitch.
- **Blind separation** across the 12 voices (same feature-vector
  matrix as sfx-identity): closest pair >0.8, watchlist printed.
  Formant hits are counted (found/designed), not just >=2 each.
