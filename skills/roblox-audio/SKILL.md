---
name: roblox-audio
description: Roblox game audio systems in Luau — SoundService and SoundGroups, 3D spatial sound with RollOffMode, SoundEffect classes (reverb, echo, EQ, distortion), music zones and crossfades, mixing with loudness targets per class, distance rolloff presets, voice caps with priority stealing, ducking, audio asset upload/moderation and ownership rules, and performance limits. Use when adding music or SFX to a Roblox experience, building zone-based adaptive music, or fixing sounds that are too loud, too quiet, or not spatial.
---

# Roblox Audio

## Execution contract (medium-effort proof) — mandatory, read first

This workflow is built to survive **medium effort**: effort changes how
deep each step goes, never which steps exist. A shorter answer that
skips a step is a failed answer, not an efficient one. Generators and
QA assertions **must actually run and pass** — writing the script is
not running it, and describing expected output is not evidence.

### Default parameters (fill before starting; user values override)

| Parameter | Default |
|---|---|
| Buses | SoundGroups Music 0.5 / SFX 0.9 / Ambience 0.4 / UI 0.7 (Voice per loudness table); every sound routed, sliders scale groups |
| Placement | music/UI client LocalScript in SoundService/PlayerGui; positional in Part/Attachment; server only for shared world events |
| Rolloff | explicit RollOffMode + min/max distance per class (never default map-wide); creature linear 14->130 studs |
| Voice caps | per-key cap + global cap (default 24) with priority stealing + retrigger cooldown; pitch jitter ±3% on repeats |
| Assets | preload music/critical SFX (PreloadAsync), OGG loops, owned/moderation-safe asset IDs only |
| Ceiling | master limiter -1 dBTP, final peaks <=-1 dBFS (0.89); limiter catches accidents only |
| Loudness | music -16..-14, voice -18..-16, ambience -24..-20, UI -24..-18 LUFS; prominent SFX peaks -3..-1 dBFS |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Route every sound through SoundGroups; player sliders scale groups
2. [ ] Place music/UI client-side, positional sounds in parts; state client/server per sound
3. [ ] Set explicit rolloff preset per class; restore listener after overrides
4. [ ] Voice caps (per-key + global 24) with priority stealing, cooldowns, ±3% jitter
5. [ ] Ducking, crossfades (bar-quantized where musical), preload critical sounds
6. [ ] Asset check: OGG loops, mono positional, owned/moderation-safe IDs, budget
7. [ ] Verify in Studio or label Unverified: sync, caps under spam, slider effect on everything

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Studio verification only when Studio is unavailable — then it is Unverified, never claimed tested. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Default rolloff, unrouted sounds, no voice cap on spammy SFX, or unowned/copyrighted assets = FAIL.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

## When to use

Adding music, ambience, or SFX to a Roblox experience; building music
zones; fixing spatial audio that behaves wrong; preparing audio assets
for upload. Assumes Luau fluency and the service/controller split from
the roblox-dev plugin if installed.

## Where sounds live

| Parent | Behavior |
|---|---|
| `SoundService` | Global, non-positional. Music, UI, announcements. |
| A `Part` / `Attachment` in workspace | 3D positional: volume/pan by distance to camera. |
| `PlayerGui` / GUI object | Client-local, non-positional. UI sounds. |
| Character part (HumanoidRootPart) | Positional, follows the character. Footsteps, abilities. |

Client vs server: music and UI audio are **client presentation** — play
them from LocalScripts. Server-played sounds replicate to everyone
(expensive, and every player hears them regardless of relevance). The
exception is world sounds everyone should hear positionally (explosion
at a location): parent to the part, play from server, or replicate a
remote and let each client play it locally with its own distance check —
the latter scales better and allows per-player volume settings.

## SoundGroups: mix buses

Route every sound through a `SoundGroup` under SoundService — this is
your mixer. Player settings sliders then control group volume, not
individual sounds.

```lua
--!strict
local SoundService = game:GetService("SoundService")

local function makeGroup(name: string, volume: number): SoundGroup
	local group = Instance.new("SoundGroup")
	group.Name = name
	group.Volume = volume
	group.Parent = SoundService
	return group
end

local Music = makeGroup("Music", 0.5)
local SFX = makeGroup("SFX", 0.9)
local Ambience = makeGroup("Ambience", 0.4)
local UI = makeGroup("UI", 0.7)
```

Group volumes multiply with each sound's own `Volume` (0–10, default 0.5;
above 1 distorts sooner than you expect — keep sounds ≤1 and balance
with groups). Persist player slider values in DataStore/profile data.

## 3D spatial audio

Positional sounds use three properties that matter:

- `RollOffMode`: `Inverse` (default, realistic falloff), `Linear`
  (predictable fade to silence at max distance — best for gameplay
  cues), `InverseTapered` / `LinearSquare` (hybrids).
- `RollOffMinDistance`: full volume inside this radius (default 10).
- `RollOffMaxDistance`: silence beyond this (default 10000 — set it!
  A footstep audible across the map wastes voices and confuses players).

```lua
local function spatialSound(parent: Instance, id: string, maxDist: number): Sound
	local sound = Instance.new("Sound")
	sound.SoundId = id
	sound.RollOffMode = Enum.RollOffMode.Linear
	sound.RollOffMinDistance = 8
	sound.RollOffMaxDistance = maxDist
	sound.Parent = parent
	return sound
end
-- footsteps: maxDist 40 | ability: 80 | explosion: 250 | ambient emitter: 60
```

Listener is the camera by default. For first-person or vehicle games,
`SoundService:SetListener(Enum.ListenerType.CFrame, cframe)` moves the
ears — remember to restore `Enum.ListenerType.Camera` afterwards.

## SoundEffects

Child instances of a Sound or SoundGroup; group-level effects are the
cheap way to theme a whole bus.

| Class | Use |
|---|---|
| `ReverbSoundEffect` | Caves, halls, interiors. `DecayTime`, `Density`, `Diffusion`, `DryLevel`, `WetLevel` |
| `EchoSoundEffect` | Canyons, announcements. `Delay`, `Feedback`, `DryLevel`, `WetLevel` |
| `EqualizerSoundEffect` | Muffle underwater/behind walls: cut `HighGain` to −30 |
| `DistortionSoundEffect` | Robot/radio voices, damaged speakers. `Level` 0–1 |
| `ChorusSoundEffect` | Thickening, magical shimmer |
| `CompressorSoundEffect` | Tame peaks on a bus (see mixing skill) |
| `PitchShiftSoundEffect` | Monster/deep voices, slow-mo. `Octave` 0.5–2 |
| `TremoloSoundEffect` | Helicopter, alarm pulse |

Underwater pattern: on camera submersion, tween an EqualizerSoundEffect
on the SFX group `HighGain` 0 → −35 and `MidGain` 0 → −10; reverse on
surface. One effect instance, whole game muffled — very cheap, very
effective. Same trick for "behind a door" music muffling.

## Music zones and crossfade

Never hard-cut music. Two looping sounds, volume crossfade, quantized
to zone changes with hysteresis so border-straddling doesn't flutter.
The plugin ships `examples/MusicCrossfade.luau` — a complete module:

```lua
local Music = require(ReplicatedStorage.MusicCrossfade)
Music.Play("rbxassetid://MENU_THEME")            -- on join
Music.Play("rbxassetid://BOSS_THEME", 2.5)       -- boss trigger, 2.5s fade
Music.SetDucked(true)                            -- dialogue/cutscene
```

Zone detection options, cheapest first:

1. **Region parts + Touched/TouchEnded** with a debounce and a
   "current zone" priority value. Simple, fine for a handful of zones.
2. **Distance checks** on Heartbeat throttled to 4 Hz against zone
   centers — no physics events, easy hysteresis (enter at R, exit at R+10).
3. **CollectionService tags** on zone parts + spatial query
   (`workspace:GetPartBoundsInBox`) for many zones.

Combat music: intensity from nearby hostile count, evaluated 2×/s,
mapped to track choice or layer volumes with a minimum hold time
(≥8 s) before stepping down — music that downshifts the instant the
last enemy dies feels broken; let it breathe out.

## Ducking and mixing in-game

- Dialogue/cutscene: duck Music group to ~25% over 0.4 s, restore after.
- Big SFX moments (explosion, level-up): brief music duck −30% for 0.6 s
  so the SFX reads. Implement as a tween on the group, not per sound.
- Cap simultaneous identical SFX: track last-played time per sound id,
  skip if <40 ms ago, or pool 4 voices round-robin. Twenty coins in one
  frame at full volume is a clipping wall, not twenty coins.
- Pitch jitter per trigger: `sound.PlaybackSpeed = 1 + (math.random() - 0.5) * 0.06`
  for footsteps/hits/pickups. Reset after; PlaybackSpeed persists.
- Combo ladder: pickup pitch steps up per consecutive pickup (reset after
  1 s idle) — `PlaybackSpeed = 2 ^ (combo / 12)` for semitone steps.

## Assets: upload, ownership, moderation

- Audio uploads go through Creator Dashboard → Audio. Assets are
  **moderated**; expect review time, and rejected audio (copyrighted
  music) simply never becomes playable. Only upload audio you made or
  have rights to — generated/procedural SFX and your own compositions
  are safe; ripped OSTs are not.
- **Ownership/permissions**: an experience can only play audio owned by
  the experience owner (user or group) or audio made public/licensed
  for use. The classic bug: works in Studio (your assets), silent in
  the published group game (assets owned by you, game owned by group).
  Upload under the owning group.
- Marketplace audio: check the asset's license/permissions before
  shipping; "free" library sounds can be revoked.
- Length limits and upload costs change over time — check current
  Creator Hub docs before planning a 10-minute OST upload; looping
  30–60 s tracks are the practical unit anyway.
- Keep source WAVs in the repo (Rojo project) even though Roblox stores
  its own compressed copy; you will re-export after every mix tweak.

## Performance

- Every playing Sound is a voice; dozens of simultaneous positional
  sounds cost CPU and muddy the mix. Budget: ~8–16 prominent SFX at
  once, ambience emitters sparse with tight max distances.
- `Sound.Loaded` / `ContentProvider:PreloadAsync` for music and critical
  SFX before first play, or the first trigger is silent/late.
- Destroy one-shot sounds after `Ended` (or reuse pooled instances);
  leaked Sound instances accumulate in long sessions.
- Long loops stream; short SFX should be fully loaded. Don't make a
  0.2 s click a 5-minute asset trimmed by playback region — export it
  at length.
- `Playing` sounds in unloaded/streamed-out areas: with StreamingEnabled,
  parent important emitters to persistent parts or accept dropouts.

## Mixing: loudness targets, rolloff, voice caps (v1.5.0)

Reference implementation: `examples/RobloxMixing.luau` — SoundGroup
tree (Music/SFX/Voice/Ambience/UI), bus compressor on SFX, ambience
EQ carve, ducking, per-key + global voice caps with priority
stealing, distance culling, preload. Built and locally checked;
not yet runtime-tested in Studio — treat numbers as starting
points to verify with real assets in a real place.

### Loudness targets (master the file, trim with groups)

Roblox `Volume` is a **linear multiplier, not dB** (0.5 ≈ −6 dB,
0.25 ≈ −12 dB), and group volume multiplies with sound volume.
Balance at the source file offline (LUFS-approx/RMS + peak, see
audio-mixing-mastering), then group volumes are small trims, not
rescue operations:

| Class | Source target | Group vol | Notes |
|---|---|---|---|
| Music explore/combat/boss | RMS −16/−14.5/−13.5 dB, peak ≤−1 dBFS | 0.45 | floor, not furniture |
| Menu music | RMS −17 dB | 0.45 | under UI |
| Gameplay SFX | peak −3..−1 dBFS | 0.9 | loudest thing allowed |
| Creature vocals/dialogue | peak −4..−2 dBFS | 0.85 | must read over music |
| UI | peak −12..−8 dBFS | 0.55 | polite; RMS far under SFX |
| Ambience loops | RMS −24..−19 dB | 0.35 | a bed, never an event |
| Footsteps | peak −10..−7 dBFS pre-rolloff | 0.9 (SFX) | distance does the rest |

Player sliders scale a group's base volume 0–1, never past it, so
settings can't break the mix balance. Duck Music to ~0.35× base
for dialogue/big moments (0.25 s down, 0.6 s restore), tween the
group — never individual sounds.

### Distance rolloff presets

Gain shapes: **Linear** falls evenly to silence at
`RollOffMaxDistance` (predictable — gameplay cues); **Inverse**
falls as ~min/distance (realistic, never quite silent — ambience
emitters, explosions with InverseTapered). Always set max distance;
the 10000 default spends voices across the map.

| Class | Mode | Min | Max (studs) |
|---|---|---|---|
| Footstep | Linear | 6 | 42 |
| Ability | Linear | 10 | 85 |
| Creature vocal | Linear | 14 | 130 |
| Explosion | InverseTapered | 24 | 280 |
| Ambient emitter | Inverse | 18 | 70 |

Cull before spawning: if the camera is beyond max distance, don't
create the Sound at all — silence with a voice cost is still a cost.

### Voice caps and priority stealing

Budget ~24 simultaneous voices total. Per-key caps stop spam
becoming a clipping wall: coins/pickups 4, footsteps 6, hits 6,
creature vocals 2–3 per type, boss roar 1. Same-key cooldown
~40 ms. When a cap is full, steal the **lowest-priority, oldest**
voice (prefer same key — twenty coins eat coins, not the boss
roar); never steal the newest, which the player just caused.
Priorities: boss/dialogue 10, player abilities 5, enemy vocals 3,
pickups/footsteps 1. Pitch jitter ±3–6% on repeatables via
`PlaybackSpeed` (reset after; it persists), combo ladder
`2^(combo/12)` for pickups.

Bus safety: `CompressorSoundEffect` on the SFX group (threshold
−14, ratio 3, attack 4 ms, release 180 ms) catches the frame six
things explode at once. It is a safety net, not the loudness
strategy. EQ-carve the Ambience group (mid −4 dB) so beds don't
mask SFX presence.

## Checklist

- [ ] Music/UI client-side; world SFX positional with set max distance
- [ ] All sounds routed through SoundGroups; player volume settings wired
- [ ] Crossfades everywhere music changes; no hard cuts
- [ ] Ducking for dialogue and big moments
- [ ] Pitch jitter + voice caps on repeatable SFX
- [ ] Assets owned by the experience owner; moderation passed
- [ ] Preloaded before first use; one-shots cleaned up
- [ ] Tested with headphones and phone speaker, at low volume

## Pitfalls

- Sound parented to a part that gets destroyed mid-play: sound dies with
  it. For death explosions, parent to a temporary invisible part in
  workspace and clean up on `Ended`.
- `Volume = 10` to "make it louder" — clipping, not loudness. Fix the
  source level or the group balance.
- Looped music with a click at the seam: the asset loop isn't
  sample-accurate. Fix the file (see audio-mixing-mastering), not code.
- Reverb on every individual sound instead of the group — CPU and mush.
- Forgetting `SoundGroup` on new sounds, so settings sliders don't
  affect them and players report "volume settings broken".

## Identity-preserving mix (v1.7.0)

The mixer's job is deciding what the player still recognises
when everything plays at once (`examples/RobloxMixing.luau`):

- **Priority tiers with protection**: a sound steals only from
  strictly lower priority or its own key; protected voices
  (priority >= 8: boss, dialogue, UI confirmation) are never
  stolen — the new sound drops instead. Defaults by group:
  UI 8, Voice 7, SFX 4, Ambience 1; boss roar 10, footstep 2.
  Without this, a coin at the global cap can eat the boss roar.
- **Ducking respects the slider**: effective volume = base x
  player slider x active duck, owned by one function. Restoring
  a duck to full base volume overrides the player's setting.
  Overlapping ducks: strongest wins until expiry.
  `DuckAmbience` steps beds back under combat/creature cues
  without touching music.
- **Air absorption**: distant sounds lose highs first. At spawn
  an `EqualizerSoundEffect` cuts HighGain 0..-12 dB by distance
  fraction of the rolloff range — far explosion = dark thunder,
  not a quiet near explosion. Static per spawn (no per-frame
  update); say so, don't fake tracking.
- **Stolen voices fade 30 ms** before destroy; hard `Stop()`
  clicks. Reuse an existing `Music` SoundGroup across modules —
  two groups with one name split slider/duck control.

## Critical cues, occlusion, distance identity (v2.0.0)

- **PlayCriticalCue**: boss warning / low health / parry in one
  call — priority 10 (above protected, never stolen), cooldown 0,
  music ducked to 0.4 and ambience to 0.3 for the cue. A critical
  cue that can be voice-stolen or masked by rain is a bug, not a
  mix choice.
- **SetOcclusion(sound, fraction)**: behind a wall highs die first
  (HighGain -18, MidGain -8, LowGain -2 at full occlusion), one
  named EQ updated in place. Raycast in game code, pass fraction.
- **Distance identity simulation**: `roblox_distance_report` in
  sfx_pack.py mirrors the Luau ROLLOFF presets (Linear gain) +
  airAbsorption EQ (approximated as 12 kHz->2.5 kHz lowpass sweep,
  labelled approximation) and asserts boss_warning still audible
  at 60 studs (RMS -16.9 dBFS), parry/boss centroid order survives
  at 40/60 studs, and footsteps cull to exactly 0 beyond
  maxDistance. Identity order at distance, not exact Roblox DSP.
