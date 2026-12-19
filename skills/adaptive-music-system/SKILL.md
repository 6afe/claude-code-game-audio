---
name: adaptive-music-system
description: Implement adaptive game music systems — vertical layering by intensity, horizontal transitions quantized to bar/beat boundaries, stingers, boss phases, and state machines — with working Luau (Roblox) and Web Audio implementations. Use when music must react to gameplay (explore/combat/boss, danger, victory), when layers drift out of sync, or when transitions click, clash harmonically, or feel late.
---

Read skills/phoenix-soundlab/SKILL.md from this plugin first. Its 2.2.0 contract governs when older examples conflict. A spectral pass cannot certify the sound design. Report unheard assets explicitly.

# Adaptive Music System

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

1. [ ] Draw state graph with intensity source, thresholds, hysteresis, min state time
2. [ ] Stem plan table; one BPM/key/length; horizontal segments named
3. [ ] Implement sync (single t0 / same-frame + drift correction) + quantized transitions
4. [ ] Stingers in key with ducking + cap; boss/victory/death paths end-to-end
5. [ ] RUN stem QA: equal sample lengths, subset sums <=-1 dBFS, seam jump, RMS ordering, centroid rises with intensity
6. [ ] Flapping test (intensity oscillating at threshold) + 5-min drift check where runnable; rest Unverified

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Boss rows only with no boss, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Unequal stems, clipping subsets, mid-bar cuts, flapping states, or QA not run = FAIL/INCOMPLETE.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

Composition (`game-music-composition`) decides *what* the layers are.
This skill is the *machine* that plays them: a state machine driven by
gameplay intensity, sample-accurate layer sync, transitions that land
on musical boundaries, and stingers that don't fight the loop.

## The two axes

| Axis | Technique | Changes | Use for |
|---|---|---|---|
| Vertical | Layer stems, fade gains | Density/intensity, same harmony | Explore → danger → combat |
| Horizontal | Swap segments at boundaries | Harmony/melody/section | Area change, boss phase, victory |

Most shipped systems combine both: vertical inside a scene, horizontal
between scenes. Design the state graph first, audio second:

```
menu --start--> explore <---> danger <---> combat
                  |                          |
                  +-------- boss P1 -> boss P2 -> victory sting -> explore
```

Rules that keep it musical:

- **One tempo, one key per scene.** Every layer/segment in a scene
  shares BPM, key, and loop length. Horizontal moves to a different
  key go through a transition segment (drum fill, riser, silence beat)
  or a stinger that masks the join.
- **Intensity is a float, states are thresholds.** Gameplay writes
  `intensity` 0..1 (enemies near, health, timer). The music system
  maps it to layer gains with hysteresis so it never flaps:
  enter combat at ≥0.65, leave at ≤0.45, minimum 4 s per state.
- **Never transition mid-bar** (except emergency stingers). Queue the
  change; execute on the next bar boundary. Players hear mid-bar cuts
  as bugs, bar-boundary changes as music.
- **Layers enter on phrase boundaries** (every 2 or 4 bars):
  drums/percussion may enter on any bar, melody only on phrases —
  mandatory, not a preference.

## Vertical layering design

Stem plan for a typical action scene (all same length, e.g. 8 bars):

| Layer | Content | Intensity |
|---|---|---|
| L0 base | Pad/chords, soft bass | always |
| L1 pulse | Arp or pluck pattern | ≥0.25 |
| L2 groove | Drums (kick/hat), bassline full | ≥0.5 |
| L3 lead | Melody / brass / choir | ≥0.75 |
| L4 peak | Extra percussion, risers, double-time hats | ≥0.9, boss only |

- Mix layers so **any subset sums safely**: each stem peaks ≈ −8 dBFS,
  no stem carries the whole low end alone (bass lives in L0/L2 only,
  never doubled in two layers — phase cancellation).
- Fade times: 1–2 bars for layer gains (musical), 0.3 s only for
  ducking under dialogue/stingers.
- Compose layers to be *additive*: L2 drums must groove against L0
  alone and under L3. Test every subset, not just the full stack.

## Sync: the part everyone gets wrong

All layers must start at the **same sample** and loop at the **same
length**. Starting sounds "at the same time" from separate calls is
not sync — scheduler jitter of 5–30 ms turns drums into flam.

- **Web Audio**: schedule every layer with one `start(t0)` where
  `t0 = ctx.currentTime + 0.1`; loop with `loop = true` on identical
  buffer lengths. Transitions use `gain.linearRampToValueAtTime`
  anchored to computed bar times from `t0` (see implementation).
- **Roblox**: `Sound.TimePosition` is not sample-accurate and differs
  per client. Start all layer Sounds in the same frame, same
  `PlaybackSpeed`, identical asset lengths; re-sync drift every loop
  by checking `TimePosition` against the master layer and nudging
  `PlaybackSpeed` ±1% — never hard-seek mid-loop (audible jump).
  Accept ±20 ms on Roblox; compose layers tolerant to it (pads/arp
  forgive, tight unison drums don't — keep drums in ONE layer).
- **Loop length in samples**: export stems trimmed to exact bar length
  (`bars × beats × 60/BPM × sampleRate`), reverb tail rendered into
  the head or cut identically on every stem. MP3 breaks this
  (encoder delay) — use OGG/WAV for stems.

## Bar-boundary transition math

```
secondsPerBar = beatsPerBar * 60 / bpm
nextBarTime   = t0 + ceil((now - t0) / secondsPerBar) * secondsPerBar
```

Queue horizontal changes for `nextBarTime`; start crossfades one bar
*before* if the incoming segment has a pickup/anacrusis. For phrase
quantization, round up to a multiple of 4 bars from `t0`.

## Reference renderer (examples/adaptive_music.py, v1.4.0)

Working vertical-layering render, one scene: 140 BPM, D minor,
Dm-Bb-F-C, 4 bars = exactly 302400 samples per stem. L0 pad+sub,
L1 16th arp (ping-pong pan), L2 drums+bassline, L3 saw lead with
dotted-8th circular delay, L4 boss peak (string ostinato, taiko,
choir, double-time hats, A-pedal tension over bar 4). Stems peak
at -8 dBFS each so any subset sums safely; explore/combat/boss
mixes are literal stem subsets mastered to RMS -16/-14.5/-13.5 dB
(menu scene separate: 96 BPM Am9-Fmaj7-Cmaj7-G6, RMS -17).
Note/delay tails wrap circularly into the head; QA asserts exact
lengths, subset safety, ceiling, seam jump, RMS ordering
menu<explore<combat<boss, boss brighter than explore.

## Stingers

Short one-shots over the loop: victory, death, item get, boss phase
change, low-health warning.

- Tune stingers to the scene key (tonic/dominant notes) or make them
  purely percussive — a random-key fanfare over the loop is the #1
  amateur tell.
- Duck music −6 dB for the stinger duration, restore over 0.5 s.
- Quantize *musical* stingers (phase change, victory) to the next
  beat/bar; *feedback* stingers (hit, pickup) play immediately.
- Cap stinger polyphony (1 at a time, priority queue) — five victory
  stings stacked is a bug players will clip and mock.

## Boss phases

- Phase = horizontal segment swap (new progression/tempo feel via
  double-time drums, same BPM) + vertical peak layer unlocked.
- Trigger: health threshold → queue at next bar → phase stinger
  (roar + drum fill) masks the join → P2 loop. Final phase adds L4
  and a heartbeat/low pulse under everything.
- Death: cut to outro segment or sting + silence; never just stop
  all sounds mid-bar (sounds like a crash). 0.5 s fade minimum.

## Implementation — Web Audio

```js
class AdaptiveMusic {
  constructor(ctx, bpm, beatsPerBar = 4) {
    this.ctx = ctx; this.bpm = bpm; this.beatsPerBar = beatsPerBar;
    this.secPerBar = beatsPerBar * 60 / bpm;
    this.layers = new Map(); // name -> {source, gain, minIntensity}
    this.t0 = null; this.intensity = 0;
  }
  addLayer(name, buffer, minIntensity) {
    const gain = this.ctx.createGain(); gain.gain.value = 0;
    gain.connect(this.ctx.destination);
    this.layers.set(name, { buffer, gain, minIntensity, source: null });
  }
  start() {
    this.t0 = this.ctx.currentTime + 0.1;
    for (const layer of this.layers.values()) {
      const src = this.ctx.createBufferSource();
      src.buffer = layer.buffer; src.loop = true;
      src.connect(layer.gain); src.start(this.t0); // one t0 = sync
      layer.source = src;
    }
    this.applyIntensity(this.intensity);
  }
  nextBar(after = this.ctx.currentTime) {
    const bars = Math.ceil((after - this.t0) / this.secPerBar);
    return this.t0 + bars * this.secPerBar;
  }
  setIntensity(v) { // call from gameplay; hysteresis handled by caller
    this.intensity = v;
    const at = this.nextBar();            // musical, not instant
    for (const layer of this.layers.values()) {
      const target = v >= layer.minIntensity ? 0.8 : 0.0;
      const g = layer.gain.gain;
      g.cancelScheduledValues(at);
      g.setValueAtTime(g.value, at);
      g.linearRampToValueAtTime(target, at + this.secPerBar); // 1-bar fade
    }
  }
  stinger(buffer, { quantize = true, duckDb = -6 } = {}) {
    const at = quantize ? this.nextBar() : this.ctx.currentTime;
    const src = this.ctx.createBufferSource(); src.buffer = buffer;
    src.connect(this.ctx.destination); src.start(at);
    // duck layers around the stinger, restore after
    const duck = Math.pow(10, duckDb / 20);
    for (const layer of this.layers.values()) {
      const g = layer.gain.gain;
      g.setTargetAtTime(g.value * duck, at, 0.05);
      g.setTargetAtTime(g.value, at + buffer.duration, 0.25);
    }
  }
}
```

Notes: `cancelScheduledValues` + re-anchor prevents ramp pile-up when
intensity changes rapidly. For horizontal swaps, keep two segment
groups and crossfade gains at `nextBar()` with the incoming group
started at that same bar time (offset into its loop = 0).

## Implementation — Roblox (Luau)

```lua
--!strict
-- AdaptiveMusic.luau — vertical layers + bar-quantized state changes.
-- Layers are looped Sounds of IDENTICAL length in a SoundGroup.
local RunService = game:GetService("RunService")

export type Layer = { sound: Sound, minIntensity: number, targetVolume: number }

local AdaptiveMusic = {}
AdaptiveMusic.__index = AdaptiveMusic

function AdaptiveMusic.new(bpm: number, beatsPerBar: number?)
	local self = setmetatable({}, AdaptiveMusic)
	self.secPerBar = (beatsPerBar or 4) * 60 / bpm
	self.layers = {} :: { Layer }
	self.intensity = 0
	self.state = "explore"
	self._stateSince = os.clock()
	self._queued = nil :: string?
	self._t0 = 0
	return self
end

function AdaptiveMusic:addLayer(sound: Sound, minIntensity: number, volume: number)
	sound.Looped = true
	sound.Volume = 0
	table.insert(self.layers, {
		sound = sound, minIntensity = minIntensity, targetVolume = volume,
	})
end

function AdaptiveMusic:start()
	self._t0 = os.clock()
	for _, layer in self.layers do
		layer.sound:Play() -- same frame; identical lengths keep sync
	end
	-- Drift correction: nudge PlaybackSpeed toward master, never seek.
	RunService.Heartbeat:Connect(function()
		local master = self.layers[1].sound
		for i = 2, #self.layers do
			local s = self.layers[i].sound
			local drift = s.TimePosition - master.TimePosition
			s.PlaybackSpeed = if math.abs(drift) > 0.03
				then 1 - math.clamp(drift, -0.02, 0.02) else 1
		end
	end)
end

function AdaptiveMusic:_nextBarDelay(): number
	local elapsed = os.clock() - self._t0
	return self.secPerBar - (elapsed % self.secPerBar)
end

function AdaptiveMusic:setIntensity(v: number)
	-- Hysteresis + minimum state time prevent flapping.
	local now = os.clock()
	local want = if v >= 0.65 then "combat"
		elseif v <= 0.45 then "explore" else self.state
	if want ~= self.state and now - self._stateSince >= 4 then
		self._queued = want
	end
	self.intensity = v
end

function AdaptiveMusic:update() -- call every frame or on Heartbeat
	if self._queued then
		local target = self._queued
		self._queued = nil
		task.delay(self:_nextBarDelay(), function()
			self.state = target
			self._stateSince = os.clock()
			local fadeTime = self.secPerBar -- one-bar layer fades
			for _, layer in self.layers do
				local goal = if self.intensity >= layer.minIntensity
					then layer.targetVolume else 0
				local tween = game:GetService("TweenService"):Create(
					layer.sound,
					TweenInfo.new(fadeTime, Enum.EasingStyle.Linear),
					{ Volume = goal })
				tween:Play()
			end
		end)
	end
end

return AdaptiveMusic
```

Roblox caveats: music is per-client — run this in a LocalScript;
server only broadcasts state/intensity via RemoteEvent. Asset lengths
must match to the sample before upload (trim in a DAW, export OGG).
Volume tweens are linear in amplitude; for perceptually even fades use
`Enum.EasingStyle.Sine` or tween a `NumberValue` and map `v^2`.

## Pitfalls

- **Flapping**: intensity hovering at a threshold toggles combat music
  every second. Hysteresis + min-state-time, always.
- **Layer drift**: different stem lengths or MP3 padding. Measure
  samples, not seconds, before export.
- **Harmonic clash on horizontal swap**: segments in different keys
  crossfaded = mud. Transition segment or sting-mask it.
- **Everything at once**: L4 peak + stinger + dialogue + SFX = clip.
  Budget: music bus −10 LUFS under SFX, duck on stingers/dialogue.
- **Late transitions**: queueing for next *phrase* (4 bars) when the
  player needs feedback now. Danger layer = next bar; section change
  = next phrase. Match latency to meaning.
- **Testing only the full stack**: solo/mute every subset; a layer
  that only works with all others on will break at low intensity.

## Checklist

- [ ] State graph drawn; intensity source + thresholds + hysteresis set
- [ ] All stems same BPM/key/length in samples; OGG/WAV, no MP3 stems
- [ ] Layers start from one scheduled t0 (Web) / same frame (Roblox)
- [ ] Transitions quantized: layers 1 bar, sections 1 phrase
- [ ] Stingers tuned to key, ducking set, polyphony capped
- [ ] Every layer subset sum measured; peaks ≤ −1 dBFS
- [ ] Boss phase / victory / death paths tested end-to-end
- [ ] Drift correction running (Roblox) or loop lengths verified (Web)

## Intensity identity + stingers (v1.7.0)

Layers must change what the player HEARS, measurably, per state:
assert RMS **and** centroid **and** spectral-flux onset energy
all rise menu < explore < combat < boss (`flux_energy` in
`examples/adaptive_music.py`). A layer that only adds loudness
reads as a volume knob, not danger. Stem staging is by RMS with
a peak cap — peak staging left the groove stem 6 dB under the
pad, so "adding groove" barely changed the mix. Assert **all
32 stem subsets** sum under the ceiling: mid-crossfade the
engine passes through combinations you did not design as mixes.

- **Equal-power crossfades** (cos/sin gains): linear fades of
  uncorrelated tracks dip ~3 dB at midpoint. Simulate and
  assert the dip difference; implement via tweened proxy
  (`MusicCrossfade.luau` `equalPowerFade`).
- **Bar-quantized swaps** (`PlayQuantized`): wait for the
  current track's next bar line; harmony never changes mid-bar.
- **Stem intensity with hysteresis** (`LoadStems` +
  `SetIntensity`): layer on at threshold, off 0.08 below it.
- **Stingers are transition punctuation**: combat stinger peaks
  <80 ms, louder/darker; victory brighter/softer, resolving.
  Assert attack position + RMS/centroid valence separation.
  Duck music ~0.9 s under the stinger, restore after.

## Transition simulation: hysteresis + dwell + quantization (v1.9.0)

Intensity is a noisy gameplay signal (enemy count hovering at the
combat threshold). A naive single-threshold switch flaps layers
on/off dozens of times a minute — the music sounds nervous.
Simulate before shipping (`transition_sim_report` in
`examples/adaptive_music.py`): 60 s of threshold-hugging noise
through hysteresis 0.08 (off = on - 0.08, same as Luau
`SetIntensity`) + minimum dwell 2 bars + bar-quantized changes.
Measured: 9 layer changes/60 s vs 29 naive, every change on a bar
line, dwell respected. Assert all three; tune hysteresis/dwell,
never remove them to make a transition feel "responsive" —
responsiveness comes from stingers, stability from the state
machine. Pending changes cancel quietly if the signal returns
before the bar line.

## Intensity smoothing + danger stinger (v2.0.0)

Raw intensity is spiky; hysteresis alone still lets layers breathe
with every enemy-count flicker. Smooth asymmetrically BEFORE the
thresholds: attack tau 0.35 s (ambush registers fast), release tau
2.8 s (music does not calm the frame an enemy dies).
`intensity_smoothing_report` asserts: step to 0.95 crosses 0.75 in
<1.2 s, step down crosses 0.25 only after >3 s, jitter variance
collapses >70%, max step <0.09/0.1 s (no zipper). Luau mirror:
`MusicCrossfade.SetIntensitySmoothed(value, dt, bpm)` with the same
taus + 2-bar minimum dwell, bypassed only by a >0.35 jump (boss).
Stinger family now three valences: combat (instant, dark, loud),
victory (bright, soft, resolving), danger (low choir swell +
taiko, slower/darker than combat — threat approaching, asserted
centroid + peak-time separation).
