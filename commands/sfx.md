---
description: Generate a procedural SFX pack from a description — Python stdlib synthesis scripts plus WAV output, with variants
argument-hint: <sounds needed, style/genre, e.g. "platformer: jump coin hurt powerup, retro square">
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
| Sample rate / format | 44100 Hz, 16-bit WAV master; OGG ship copy for loops/ambience, never MP3 loops |
| Peak ceiling | -1 dBFS (0.89) every file; no clipping, no DC (|mean| < 0.001) |
| Loudness by class | UI -24..-18 LUFS (quietest), pickup/hit peaks -6..-3 dBFS, explosion/level-up loudest peaks -3..-1 dBFS, ambience -24..-20 LUFS; RMS reported per file, pack outliers >3 dB from class band fixed |
| Durations | UI 0.05-0.25 s, pickup 0.15-0.4 s, hit/footstep 0.1-0.35 s, jump/laser 0.2-0.5 s, explosion 1.0-2.5 s, creature 0.6-2.5 s, ambience loop 4-8 s seamless |
| Identity targets | 3-5 defining features per sound written before code (f0/contour, formants or partial ratios, centroid band, roughness Hz, attack shape); neighbours separated (e.g. stone centroid >1.6x grass, ice >3x fire) |
| Variants / seed | 3 seeded variants per repeatable sound (pitch ±3%), 1 per unique; seeds recorded in script |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] List the full sound set (expand genre to its standard set; gap-audit game-critical cues: player death, landing, pickup, chest/door/interact, checkpoint, low-health warning, victory/defeat) + identity features per sound
2. [ ] Write one seeded generator script, one recipe per sound, parameters named at top of each recipe
3. [ ] Generate 3 variants per repeatable sound, 1 per unique
4. [ ] RUN the generator; report every file with duration/size/peak/RMS from the actual output
5. [ ] RUN spectral + temporal-fingerprint identity assertions (centroid/contour/roughness/band + attack/head-silence/centroid-trajectory/flatness/onsets/duty/seam + RMS loudness staging per class + neighbour separation + blind separation matrix closest-pair + peak ceiling + spectral hygiene infra<20%/ultra<7%/DC + concurrent mix-balance scenes with cue-masking SNR) and fix failures, re-run until PASS
6. [ ] Loudness pass across the pack vs class bands; fix outliers
7. [ ] Integration notes: trigger jitter, voice caps, combo pitch ladder for repeatable pickups (mandatory when pickups repeat)
8. [ ] Generate listen.html showcase with blind mode (labels hidden, rows shuffled) and request the blind-name test

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Combo ladder only when no repeatable pickup exists, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Generator or identity QA not run, any assertion failing, peak >-1 dBFS, or a sound with no written identity features = FAIL/INCOMPLETE; never claim it 'sounds like X' from measurements — spectrally verified, ear pending.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

# Generate SFX Pack

Generate game sound effects for: $ARGUMENTS

Apply the `first-principles-generation` skill to decompose the request
into synthesis parameters, then `game-sfx-synthesis` (and
`dsp-from-scratch` for FM/filter/physical-model voices) to build it.
Creature/monster vocals route through `creature-vocalizations` +
`sfx-identity` (formants + roughness + syllables, reference:
`examples/creature_vocals.py`).

## Process

1. **List the sounds** implied by the request (expand a genre into its
   standard set: platformer = jump, land, coin, hurt, powerup, death,
   checkpoint, UI click/confirm/error). Confirm nothing critical is
   missing, but don't stall — generate, then iterate.
2. **Write one Python script** (stdlib only: `wave`, `math`, `random`,
   `struct`) following the structure of the plugin's
   `examples/sfx_pack.py`: ADSR, phase-integrated oscillators with
   exponential pitch glides, filtered noise, tanh soft-clip mix,
   peak-normalize to −1 dBFS, with spectral identity assertions per
   sound (centroid/contour/neighbour separation) that must run and
   pass. One recipe function per sound, parameters
   at the top of each recipe.
3. **Variants**: 3 per repeatable sound (footsteps, hits, pickups) with
   different seeds and ±3% pitch; 1 per unique sound (level-up, death).
   Record seeds in the script so the pack is reproducible.
4. **Run the script** and report actual output: every file, duration,
   size. Verify WAV headers (sample rate, channels) programmatically.
5. **Loudness pass**: check peaks/RMS across the pack; flag outliers
   per the `audio-mixing-mastering` skill. UI sounds quiet, explosions
   loudest, nothing clipping.
6. **Integration notes**: how to trigger with variation in the target
   engine (Roblox `PlaybackSpeed` jitter, Web Audio `playbackRate`,
   Unity `AudioSource.pitch`), voice caps for spammy sounds, and the
   combo pitch ladder — mandatory for repeatable pickups; state N/A
   only when no pickup repeats.

## Output

- The generator script (committed, re-runnable)
- The WAV pack with a table: file, duration, size, recipe summary
- Tuning knobs: which numbers to change for brighter/darker/bigger
- Honest notes on any sound that procedural synthesis does poorly and
  what sample/layer would fix it

## VFX-synced spells (v1.9.0)

When the request involves spell/ability audio tied to visuals
(sakura, time, charge/release, any cast animation): declare sync
points first (anticipation / flash-frame transient / settle tail,
frame-aligned at the game's fps), render exact durations, and
assert measured envelope peak/onset against the declared points
(`VFX_SYNC`/`vfx_sync_report` pattern in `examples/sfx_pack.py`).
Charge sounds end loud at the release frame; release transients
land on frame 0. Report sync errors in ms in the evidence table.

## Degraded blind evidence (v2.0.0)

Report blind-degradation top1/top3 (phone/far/rain vs clean
templates, loudness excluded) and the worst confusions in the
evidence table, plus spectral entropy/flux for tonal-vs-noise
claims. A sound whose identity dies on a phone speaker gets its
fingerprint redesigned, not its volume raised.
