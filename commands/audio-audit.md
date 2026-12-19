---
description: Audit a game's audio — code, assets, mixing, loops, spatial setup and performance — with severity-grouped findings
argument-hint: <path to audio code/assets or description of the audio setup>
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
| Ceiling | master limiter -1 dBTP, final peaks <=-1 dBFS (0.89); limiter catches accidents only |
| Loudness | music -16..-14, voice -18..-16, ambience -24..-20, UI -24..-18 LUFS; prominent SFX peaks -3..-1 dBFS |
| Hierarchy | voice > gameplay-critical SFX > music > ambience > UI, checked at low volume / phone speaker |
| EQ | high-pass SFX 80-120 Hz, pads 60 Hz (kick/bass/sub exempt); music presence dip 2-3 dB at 2-5 kHz; harshness shelf -2 dB at 3-6 kHz |
| Loops/formats | sample-accurate loop, tail wrapped, OGG/WAV never MP3, seam jump measured; mono positional SFX, stereo music/ambience |
| Buses | SoundGroups Music 0.5 / SFX 0.9 / Ambience 0.4 / UI 0.7 (Voice per loudness table); every sound routed, sliders scale groups |
| Placement | music/UI client LocalScript in SoundService/PlayerGui; positional in Part/Attachment; server only for shared world events |
| Measurement | every asset measured programmatically (format, duration, peak, RMS, loop seam where looped) with stdlib/numpy — never eyeballed |
| Findings | severity-grouped (Breaks function / Quality / Polish), each with file:line or asset name + concrete fix values |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Inventory code + assets; read routing, spatial, voice-cap, preload code
2. [ ] Measure every asset: format/duration/peak/RMS/seam; table the outliers
3. [ ] Audit structure/routing, spatial/rolloff, caps/throttling, leaks, preload
4. [ ] Audit assets: MP3 loops, stereo positional, budgets, ownership/moderation, naming
5. [ ] Audit mix vs loudness/hierarchy defaults + music (fatigue, layer sync, stinger key)
6. [ ] Severity-group findings with concrete fixes; top 3 by impact/effort + re-test list

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Roblox rows only for non-Roblox projects, stated; an asset that cannot be parsed is a BLOCKED finding, never silently skipped. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Assets unmeasured, findings without locations/values, or 'looks fine' without numbers = FAIL/INCOMPLETE.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

# Audio Audit

Audit the game audio in $ARGUMENTS. If paths are given, read the code
and measure every asset file programmatically (format, duration, size,
peak, RMS, loop seam) with stdlib/numpy — measurement is mandatory,
never eyeballed; an unparseable asset is a BLOCKED finding. Apply the `roblox-audio` skill for Roblox projects, plus
`audio-mixing-mastering` and `game-sfx-synthesis` generally.

## Audit checklist

### Structure and routing
- Sounds routed through buses/groups (Music/SFX/Ambience/UI) or played
  ad-hoc with no mixer; player volume settings actually affect everything
- Music/UI client-side vs server-replicated waste (Roblox)
- Hard music cuts instead of crossfades; no ducking for dialogue

### Spatial and playback (Roblox/engine)
- Positional sounds with default max distance (audible map-wide)
- RollOffMode mismatched to purpose; listener handling
- No voice caps / retrigger throttling on spammy SFX; identical-sample
  repetition with no pitch jitter or variants
- One-shot instances leaked instead of destroyed/pooled
- Music/critical SFX not preloaded (first trigger silent)

### Assets
- Format choices: MP3 used for loops (seam gap), WAV shipped where OGG
  belongs, stereo positional SFX, oversized files vs budget
- Loop seams: click/gap risk, reverb tail chopped, non-integer bars
- Ownership/moderation risk (Roblox): assets not owned by experience
  owner, copyrighted audio
- Naming consistency; masters archived separately from shipped files

### Mix
- Peak levels, clipping risk, pack loudness outliers
- Hierarchy: voice/key SFX buried under music; UI startlingly loud
- No high-pass discipline; mud/harshness regions stacked
- Sub content that vanishes on phone speakers with no harmonic support

### Music
- Loop fatigue: lead never rests, loop too short for its intensity
- Adaptive layers mismatched in length/tempo; transitions not quantized
- Stingers out of key

## Output format

Group findings by severity — **Breaks immersion / Breaks function**
(silent sounds, clipping, seam clicks), **Quality** (mix, repetition,
fatigue), **Polish** (budgets, naming, variants). Each finding: where,
why it matters, concrete fix (code or parameter values, not vibes).
End with the top 3 fixes by impact/effort and what to re-test after.
