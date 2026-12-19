--!strict
--[[
	RobloxMixing — SoundGroup mixer, loudness targets, distance rolloff
	presets and voice caps for a Roblox experience. game-audio v1.8.0.

	Companion to MusicCrossfade.luau (music tracks) and the
	roblox-audio skill (the reasoning). This module is the MIXER:
	every sound in the game routes through a SoundGroup here, so
	player volume sliders, ducking and voice budgets have exactly
	one place to live.

	LOUDNESS TARGETS (measure the source file offline, before upload;
	Roblox Volume is a linear multiplier, not dB — balance at the
	source, trim with groups):
		Music loops      -17..-14 LUFS approx, peak <= -1 dBFS
		                 (explore -16, combat -14.5, boss -13.5)
		Gameplay SFX     peak -3..-1 dBFS, the loudest thing allowed
		Creature vocals  peak -4..-2 dBFS (they must read over music)
		UI               peak -12..-8 dBFS, RMS well under SFX
		Ambience loops   RMS -24..-19 dB, a bed, never an event
		Footsteps        peak -10..-7 dBFS before distance rolloff
	Group volumes below assume sources mastered to those targets;
	if a sound is wrong, fix the file, not the group.

	DISTANCE ROLLOFF (presets in ROLLOFF below):
		Linear:  gain falls evenly to 0 at RollOffMaxDistance.
		         Predictable — use for gameplay cues players act on.
		Inverse: gain ~ RollOffMinDistance / distance. Realistic,
		         never quite silent — ambience emitters, big events.
		Always set RollOffMaxDistance. The default (10000) means a
		footstep is a voice spent across the whole map.

	VOICE CAPS: every playing Sound is a voice. Budget ~24 total,
	per-key caps stop one spammy sound (coins, footsteps, hits)
	becoming a clipping wall. When a cap is full, the lowest
	priority / oldest voice is stolen — never the newest, which is
	the one the player just caused.

	PRIORITY TIERS (identity protection): a sound only steals from
	STRICTLY lower priority (or its own key). A coin can never eat
	the boss roar, and protected voices (priority >= 8: boss,
	dialogue, UI confirmation) are never stolen at all — the new
	sound is dropped instead. Defaults by group: UI 8, Voice 7,
	SFX 4, Ambience 1; override per call (boss roar = 10, footstep
	= 2). This is what keeps identity cues audible in a busy mix:
	the mixer's job is deciding what the player still recognises.

	SUMMING HEADROOM (v1.8.0, measured in sfx_pack mix scenes):
concurrent stacks peak +4..+6 dBFS at file level. Group gains +
priority ducking + ~-5 dB master headroom bring realistic scenes
to <=0.86; keep a limiter/compressor as safety, not strategy.
Duck ambience under low-health heartbeat and menus too, so cues
(notification, click, heartbeat) pass their masking SNR checks.

DUCKING respects the settings slider: duck amount multiplies
	the player's chosen group volume, and restore returns to the
	slider value — never to full base volume behind the player's
	back. Overlapping ducks: strongest (smallest) wins until it
	expires. DuckAmbience under combat so rain/wind beds step back
	for creature/combat cues without touching music.

	AIR ABSORPTION (opts.airAbsorption): distant sounds lose highs
	first in reality. At spawn, an EqualizerSoundEffect cuts
	HighGain by distance fraction of the rolloff range (0 to
	-12 dB), so a far explosion is dark thunder, not a quiet
	near explosion. Static per spawn (honest limit: no per-frame
	update for moving sources).

	Usage:
		local Mixing = require(ReplicatedStorage.RobloxMixing)
		Mixing.Setup()
		Mixing.PlayOneShot("rbxassetid://123", {
			group = "SFX", key = "coin", cap = 4,
			rolloff = "ability", parent = part, pitchJitter = 0.05,
		})
		Mixing.DuckMusic(0.35, 0.8)      -- dialogue / big moment
		Mixing.SetGroupVolume("Music", sliderValue)  -- settings UI
]]

local SoundService = game:GetService("SoundService")
local ContentProvider = game:GetService("ContentProvider")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local RobloxMixing = {}

-- Group volumes assume sources mastered to the targets above.
-- Music sits UNDER gameplay SFX by design: music is the floor,
-- SFX are the furniture. Ambience is a bed. UI is polite.
local GROUP_VOLUMES: { [string]: number } = {
	Music = 0.45,
	SFX = 0.9,
	Voice = 0.85, -- creature vocals / dialogue: must read over music
	Ambience = 0.35,
	UI = 0.55,
}

export type RolloffPreset = {
	mode: Enum.RollOffMode,
	minDistance: number,
	maxDistance: number,
}

-- Distance presets per sound class. maxDistance is also the cull
-- radius: PlayOneShot refuses to spawn a voice nobody can hear.
local ROLLOFF: { [string]: RolloffPreset } = {
	footstep = { mode = Enum.RollOffMode.Linear, minDistance = 6, maxDistance = 42 },
	ability = { mode = Enum.RollOffMode.Linear, minDistance = 10, maxDistance = 85 },
	creature = { mode = Enum.RollOffMode.Linear, minDistance = 14, maxDistance = 130 },
	explosion = { mode = Enum.RollOffMode.InverseTapered, minDistance = 24, maxDistance = 280 },
	ambientEmitter = { mode = Enum.RollOffMode.Inverse, minDistance = 18, maxDistance = 70 },
	ui = { mode = Enum.RollOffMode.Linear, minDistance = 10000, maxDistance = 10000 },
}

local GLOBAL_VOICE_CAP = 24
local DEFAULT_KEY_CAP = 6
local DEFAULT_COOLDOWN = 0.04 -- same key faster than this = one sound

type Voice = {
	sound: Sound,
	key: string,
	priority: number, -- higher survives stealing
	startedAt: number,
}

local groups: { [string]: SoundGroup } = {}
local baseVolumes: { [string]: number } = {}
local sliderFractions: { [string]: number } = {} -- player setting 0..1
local duckUntil: { [string]: number } = {} -- os.clock() expiry
local duckAmount: { [string]: number } = {} -- strongest active duck
local duckTweens: { [string]: Tween } = {}
local voices: { Voice } = {}
local lastPlayedAt: { [string]: number } = {}

local PROTECTED_PRIORITY = 8
local GROUP_PRIORITY: { [string]: number } = {
	UI = 8, Voice = 7, SFX = 4, Music = 5, Ambience = 1,
}

local function makeGroup(name: string, volume: number): SoundGroup
	local existing = SoundService:FindFirstChild(name)
	if existing and existing:IsA("SoundGroup") then
		groups[name] = existing
		baseVolumes[name] = volume
		existing.Volume = volume
		return existing
	end
	local group = Instance.new("SoundGroup")
	group.Name = name
	group.Volume = volume
	group.Parent = SoundService
	groups[name] = group
	baseVolumes[name] = volume
	return group
end

function RobloxMixing.Setup()
	for name, volume in GROUP_VOLUMES do
		makeGroup(name, volume)
	end

	-- Bus compressor on SFX: catches the frame where six things
	-- explode at once. Gentle ratio — it is a safety net, not the
	-- loudness strategy (that was mastering the source files).
	local sfx = groups.SFX
	if not sfx:FindFirstChildOfClass("CompressorSoundEffect") then
		local comp = Instance.new("CompressorSoundEffect")
		comp.Name = "BusCompressor"
		comp.Threshold = -14
		comp.Ratio = 3
		comp.Attack = 0.004
		comp.Release = 0.18
		comp.GainMakeup = 0
		comp.Parent = sfx
	end

	-- Ambience EQ: keep the bed out of the SFX presence band so
	-- gameplay cues cut through rain/wind without turning it down.
	local ambience = groups.Ambience
	if not ambience:FindFirstChildOfClass("EqualizerSoundEffect") then
		local eq = Instance.new("EqualizerSoundEffect")
		eq.Name = "BedCarve"
		eq.LowGain = -2
		eq.MidGain = -4
		eq.HighGain = -1
		eq.Parent = ambience
	end
end

function RobloxMixing.Group(name: string): SoundGroup?
	return groups[name]
end

-- Effective group volume = base * player slider * active duck.
-- One function owns this product so sliders and ducks can never
-- fight (old DuckMusic restored to full base, ignoring the slider).
local function applyGroupVolume(name: string, fadeTime: number?)
	local group = groups[name]
	local base = baseVolumes[name]
	if not group or not base then
		return
	end
	local duck = 1
	if duckUntil[name] and os.clock() < duckUntil[name] then
		duck = duckAmount[name] or 1
	end
	local goal = base * (sliderFractions[name] or 1) * duck
	if duckTweens[name] then
		duckTweens[name]:Cancel()
	end
	local tween = TweenService:Create(
		group,
		TweenInfo.new(fadeTime or 0.25, Enum.EasingStyle.Quad, Enum.EasingDirection.Out),
		{ Volume = goal }
	)
	duckTweens[name] = tween
	tween:Play()
end

-- Settings sliders call this; value is 0..1 of the group's base
-- volume, so a slider can never push a group past its mix balance.
function RobloxMixing.SetGroupVolume(name: string, fraction: number)
	sliderFractions[name] = math.clamp(fraction, 0, 1)
	applyGroupVolume(name, 0.1)
end

-- Duck a group under a bigger moment, then restore to the SLIDER
-- value. amount is a fraction (0.35 = -9 dB-ish). Overlapping
-- ducks: strongest wins; a weaker later duck does not lift it.
local function duckGroup(name: string, amount: number, holdSeconds: number)
	local until_ = os.clock() + holdSeconds
	local clamped = math.clamp(amount, 0, 1)
	if duckUntil[name] and os.clock() < duckUntil[name]
		and (duckAmount[name] or 1) <= clamped then
		duckUntil[name] = math.max(duckUntil[name], until_)
	else
		duckAmount[name] = clamped
		duckUntil[name] = until_
	end
	applyGroupVolume(name, 0.25)
	task.delay(holdSeconds, function()
		if duckUntil[name] and os.clock() >= duckUntil[name] - 0.01 then
			duckAmount[name] = nil
			duckUntil[name] = nil
			applyGroupVolume(name, 0.6)
		end
	end)
end

function RobloxMixing.DuckMusic(amount: number, holdSeconds: number)
	duckGroup("Music", amount, holdSeconds)
end

-- Combat/creature cues over the bed: duck ambience, keep music.
function RobloxMixing.DuckAmbience(amount: number, holdSeconds: number)
	duckGroup("Ambience", amount, holdSeconds)
end

local function removeVoice(voice: Voice)
	for i, v in voices do
		if v == voice then
			table.remove(voices, i)
			break
		end
	end
end

local function stealVictim(key: string?, cap: number, incomingPriority: number): boolean
	-- Returns true if a slot is available (possibly after stealing).
	local keyCount = 0
	for _, v in voices do
		if key and v.key == key then
			keyCount += 1
		end
	end
	if keyCount < cap and #voices < GLOBAL_VOICE_CAP then
		return true
	end
	-- Steal lowest priority, then oldest — but ONLY from strictly
	-- lower priority than the incoming sound, or the same key
	-- (twenty coins eat coins). Protected voices are never stolen:
	-- if nothing qualifies, the NEW sound is dropped, not the boss.
	local victim: Voice? = nil
	for _, v in voices do
		local sameKey = key ~= nil and v.key == key
		if keyCount >= cap and not sameKey then
			continue
		end
		if v.priority >= PROTECTED_PRIORITY and not sameKey then
			continue
		end
		if v.priority >= incomingPriority and not sameKey then
			continue
		end
		if victim == nil
			or v.priority < victim.priority
			or (v.priority == victim.priority and v.startedAt < victim.startedAt)
		then
			victim = v
		end
	end
	if victim then
		-- 30 ms fade before destroy: hard Stop() clicks
		local dying = victim.sound
		TweenService:Create(dying, TweenInfo.new(0.03), { Volume = 0 }):Play()
		task.delay(0.05, function()
			dying:Destroy()
		end)
		removeVoice(victim)
		return true
	end
	return false
end

export type OneShotOptions = {
	group: string?, -- default "SFX"
	key: string?, -- voice-cap / cooldown identity, default = sound id
	cap: number?, -- max simultaneous voices for this key
	cooldown: number?, -- min seconds between plays of this key
	priority: number?, -- higher survives stealing (boss roar = 10)
	volume: number?, -- per-sound trim, keep <= 1
	pitchJitter: number?, -- +/- fraction, e.g. 0.05 (footsteps/hits)
	playbackSpeed: number?, -- combo ladders: 2 ^ (combo / 12)
	rolloff: string?, -- ROLLOFF preset name; needs parent for 3D
	parent: Instance?, -- Part/Attachment for positional; nil = global
	airAbsorption: boolean?, -- distance high-cut EQ at spawn
}

-- Play a one-shot through the mixer. Returns the Sound, or nil if
-- culled (too far), cooled down, or voice-capped with no victim.
function RobloxMixing.PlayOneShot(soundId: string, options: OneShotOptions?): Sound?
	local opts: OneShotOptions = options or {}
	local key = opts.key or soundId
	local now = os.clock()

	local cooldown = opts.cooldown or DEFAULT_COOLDOWN
	if lastPlayedAt[key] and now - lastPlayedAt[key] < cooldown then
		return nil
	end

	-- Distance cull BEFORE spending a voice: if the listener is
	-- beyond the rolloff max, the sound is silence with a cost.
	local preset: RolloffPreset? = nil
	if opts.rolloff then
		preset = ROLLOFF[opts.rolloff]
	end
	if preset and opts.parent and opts.parent:IsA("BasePart") then
		local camera = Workspace.CurrentCamera
		if camera then
			local distance = (camera.CFrame.Position - opts.parent.Position).Magnitude
			if distance > preset.maxDistance then
				return nil
			end
		end
	end

	local groupName = opts.group or "SFX"
	local priority = opts.priority or GROUP_PRIORITY[groupName] or 4
	if not stealVictim(key, opts.cap or DEFAULT_KEY_CAP, priority) then
		return nil
	end
	lastPlayedAt[key] = now

	local sound = Instance.new("Sound")
	sound.SoundId = soundId
	sound.Volume = math.clamp(opts.volume or 1, 0, 1)
	sound.SoundGroup = groups[groupName]
	local speed = opts.playbackSpeed or 1
	if opts.pitchJitter and opts.pitchJitter > 0 then
		speed *= 1 + (math.random() * 2 - 1) * opts.pitchJitter
	end
	sound.PlaybackSpeed = speed
	if preset then
		sound.RollOffMode = preset.mode
		sound.RollOffMinDistance = preset.minDistance
		sound.RollOffMaxDistance = preset.maxDistance
		if opts.airAbsorption and opts.parent and opts.parent:IsA("BasePart") then
			local camera = Workspace.CurrentCamera
			if camera then
				local distance = (camera.CFrame.Position - opts.parent.Position).Magnitude
				local frac = math.clamp(
					(distance - preset.minDistance)
						/ math.max(preset.maxDistance - preset.minDistance, 1),
					0, 1)
				local eq = Instance.new("EqualizerSoundEffect")
				eq.Name = "AirAbsorption"
				eq.HighGain = -12 * frac -- far = dark, not just quiet
				eq.MidGain = -4 * frac
				eq.Parent = sound
			end
		end
	end
	-- Positional sounds parent to the part; global/UI to SoundService
	-- (client-side: call this from a LocalScript for music/UI, and
	-- replicate world events so each client mixes for its own ears).
	sound.Parent = opts.parent or SoundService

	local voice: Voice = {
		sound = sound,
		key = key,
		priority = priority,
		startedAt = now,
	}
	table.insert(voices, voice)
	sound.Ended:Connect(function()
		removeVoice(voice)
		sound:Destroy()
	end)
	sound:Play()
	return sound
end

-- Preload music + critical SFX before first play, or the first
-- trigger is silent/late. Call during loading, yield is expected.
function RobloxMixing.Preload(soundIds: { string })
	local sounds: { Instance } = {}
	for _, id in soundIds do
		local s = Instance.new("Sound")
		s.SoundId = id
		table.insert(sounds, s)
	end
	ContentProvider:PreloadAsync(sounds)
	for _, s in sounds do
		s:Destroy()
	end
end

-- Critical cues (v2.0.0): boss warning / low health / parry must
-- survive any mix. One call = protected priority (never stolen),
-- music + ambience ducked under it, no cooldown eating the cue.
export type CriticalCueOptions = {
	group: string?, -- default "SFX"
	volume: number?,
	duckSeconds: number?, -- default 1.2
	parent: Instance?, -- positional if set
	rolloff: string?,
}

function RobloxMixing.PlayCriticalCue(soundId: string, options: CriticalCueOptions?): Sound?
	local opts: CriticalCueOptions = options or {}
	local hold = opts.duckSeconds or 1.2
	RobloxMixing.DuckMusic(0.4, hold)
	RobloxMixing.DuckAmbience(0.3, hold)
	return RobloxMixing.PlayOneShot(soundId, {
		group = opts.group or "SFX",
		key = "critical:" .. soundId,
		cap = 2,
		cooldown = 0,
		priority = 10, -- above PROTECTED_PRIORITY: never stolen
		volume = opts.volume or 1,
		parent = opts.parent,
		rolloff = opts.rolloff,
		airAbsorption = true,
	})
end

-- Occlusion (v2.0.0): sound behind a wall = highs gone, not just
-- quieter. fraction 0 = clear, 1 = fully occluded. Raycast from
-- listener to source in game code; pass the blocked fraction here.
-- Reuses one named EQ per sound so repeated calls update, not stack.
function RobloxMixing.SetOcclusion(sound: Sound, fraction: number)
	local frac = math.clamp(fraction, 0, 1)
	local eq = sound:FindFirstChild("Occlusion") :: EqualizerSoundEffect?
	if not eq then
		local created = Instance.new("EqualizerSoundEffect")
		created.Name = "Occlusion"
		created.Parent = sound
		eq = created
	end
	eq.HighGain = -18 * frac
	eq.MidGain = -8 * frac
	eq.LowGain = -2 * frac
end

function RobloxMixing.ActiveVoices(): number
	return #voices
end

return RobloxMixing
