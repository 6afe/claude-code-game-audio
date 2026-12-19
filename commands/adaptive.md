---
description: Design and implement an adaptive music system — intensity-driven vertical layers, bar-quantized horizontal transitions, stingers and boss phases — in Luau (Roblox) or Web Audio
argument-hint: <scene + states + platform, e.g. "Roblox boss arena: explore/danger/combat + 2 boss phases, 140 BPM D minor">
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
| States/thresholds | intensity 0..1; enter combat >=0.65, leave <=0.45 (hysteresis), min 4 s/state; layers L1>=0.25 L2>=0.5 L3>=0.75 L4>=0.9 boss-only |
| Stems | one BPM/key, identical exact sample length, each stem peak ~-8 dBFS so any subset sums <=-1 dBFS, bass in L0/L2 only |
| Transitions | layer fades 1 bar, melody/section changes on 2/4-bar phrase boundary, never mid-bar except emergency stinger |
| Stingers | in scene key, duck music 3-6 dB, polyphony cap stated (default 2) |
| Sync | Web: one scheduled t0; Roblox: same-frame start + drift correction; OGG/WAV stems, never MP3 |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Draw state graph: states, intensity source, thresholds+hysteresis, min state time
2. [ ] Stem table: content/threshold/volume per layer, one BPM/key/loop length stated
3. [ ] Sync strategy + stem export spec with exact sample lengths
4. [ ] Implement complete runnable module (hysteresis, bar/phrase-quantized transitions, equal-power 1-bar fades, stem intensity layers, stinger ducking+cap, boss/victory/death paths); intensity QA by RMS+centroid+spectral flux, all stem subsets clip-checked
5. [ ] Stinger list: trigger, notes/key, quantize-or-immediate, duck dB
6. [ ] RUN stem QA: equal lengths, every subset sum peak <=-1 dBFS, seam jump, RMS ordering by intensity; fix and re-run
7. [ ] Test plan executed where runnable: solo subsets, 5-min drift check, flapping test; un-runnable parts listed Unverified

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Boss paths only when the scene has no boss, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Stems unequal length, subset sum clipping, mid-bar transitions, or QA not run = FAIL/INCOMPLETE; code-only delivery with no stem QA is INCOMPLETE, not done.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

# Adaptive Music System

Build an adaptive music system for: $ARGUMENTS

Apply the `adaptive-music-system` skill (plus `game-music-composition`
for the layer content and `roblox-audio` on Roblox).

## Process

1. **State graph**: list states (menu/explore/danger/combat/boss
   phases/victory), what gameplay signal drives intensity (0..1),
   thresholds with hysteresis, minimum time per state. Draw the graph
   in text before writing code.
2. **Stem plan**: table of layers (base/pulse/groove/lead/peak) with
   content, intensity threshold, and target volume. One BPM, one key,
   one loop length for the scene; state them. Note which layers are
   horizontal segments instead (boss phase, area change).
3. **Sync strategy** for the platform: single scheduled start time
   (Web Audio) or same-frame start + drift correction (Roblox);
   stem export spec (exact sample length, OGG/WAV, tail handling).
4. **Implement** the system code: intensity setter with hysteresis,
   bar/phrase-quantized transitions, 1-bar layer fades, stinger
   player with ducking and polyphony cap, boss-phase/victory/death
   paths. Complete runnable module, not pseudocode.
5. **Stinger list**: each stinger's trigger, key/notes, quantize or
   immediate, duck amount.
6. **Test plan**: how to verify sync (solo subsets, 5-minute drift
   check), transition timing, flapping resistance, and sum headroom;
   what to listen for at each state change.

## Output

State graph, stem table, the implementation file(s) with placement
instructions (LocalScript / module path), stinger list, and the test
plan. Flag any asset requirements (stem lengths, formats) the user
must export from their DAW, with exact numbers.

## Transition stability (v1.9.0)

Any intensity-driven layer system must ship with a transition
simulation: noisy threshold-hugging intensity through hysteresis
(0.08) + minimum dwell (2 bars) + bar-quantized changes, asserting
no flapping vs a naive threshold switch, all changes on bar lines,
dwell respected (`transition_sim_report` in
`examples/adaptive_music.py`). Report changes/minute naive vs
shipped in the evidence table.

## Intensity smoothing (v2.0.0)

Intensity must be smoothed asymmetrically (attack tau 0.35 s,
release tau 2.8 s) before thresholds, with simulation evidence:
ambush reach time, calm-down time, jitter variance reduction,
max step (no zipper). Luau: SetIntensitySmoothed with 2-bar dwell.
