--!strict
--[[
	MusicCrossfade — adaptive music zones for Roblox. game-audio v1.8.0.

	Two looping Sound instances in a SoundGroup; Play(trackId) crossfades
	volume over `fadeTime` seconds, then stops the old track. Call it from
	zone triggers, combat state changes, boss phases, menu open/close.

	EQUAL-POWER fades: gains follow cos/sin, not linear ramps — a
	linear crossfade of uncorrelated tracks dips ~3 dB at midpoint
	(the "hole" players hear as the music shrinking). Simulated and
	asserted in examples/adaptive_music.py.

	BAR-QUANTIZED transitions: PlayQuantized(id, bpm) waits for the
	next bar line of the CURRENT track before fading, so harmony
	never changes mid-bar. Needs tracks authored at that bpm with
	loop length = whole bars (see adaptive_music.py stems).

	STEM LAYERS: LoadStems({id0, id1, ...}) starts every layer
	looped in sync (same start, same length — author them that
	way); SetIntensity(0..1) fades layers in by threshold with
	hysteresis (a layer turns on at its threshold, off 0.08 below
	it) so intensity hovering at a boundary does not flap layers.
	Layer 0 is always on. This is vertical adaptive music; Play()
	above is horizontal (zone/boss track swaps).

	STINGERS: PlayStinger(id) one-shot over the music with a short
	duck — combat-start / victory punctuation (stinger_combat /
	stinger_victory in adaptive_music.py).

	Client-side only (music is presentation). Put in ReplicatedStorage,
	require from a LocalScript:

		local Music = require(ReplicatedStorage.MusicCrossfade)
		Music.Play("rbxassetid://123456789")          -- menu theme
		Music.Play("rbxassetid://987654321", 2.5)     -- boss theme, 2.5s fade
		Music.SetDucked(true)                          -- dialogue: -12 dB-ish
		Music.Stop()

	Tracks must be uploaded audio assets you own or have rights to, and
	should be authored as seamless loops (see audio-mixing-mastering skill).
]]

local SoundService = game:GetService("SoundService")
local TweenService = game:GetService("TweenService")

local MusicCrossfade = {}

local BASE_VOLUME = 0.5
local DUCKED_VOLUME = 0.12
local DEFAULT_FADE = 1.5

-- Reuse RobloxMixing's Music group if it set one up; two groups
-- named "Music" would split slider/duck control between modules.
local existing = SoundService:FindFirstChild("Music")
local group: SoundGroup
if existing and existing:IsA("SoundGroup") then
	group = existing
else
	group = Instance.new("SoundGroup")
	group.Name = "Music"
	group.Volume = 1
	group.Parent = SoundService
end

local function makeSound(): Sound
	local sound = Instance.new("Sound")
	sound.Looped = true
	sound.Volume = 0
	sound.SoundGroup = group
	sound.Parent = SoundService
	return sound
end

local current: Sound? = nil
local currentId: string? = nil
local ducked = false
local fadeToken = 0 -- cancels stale fades when Play is spammed

local function targetVolume(): number
	return if ducked then DUCKED_VOLUME else BASE_VOLUME
end

local function fade(sound: Sound, goal: number, time: number): Tween
	local tween = TweenService:Create(
		sound,
		TweenInfo.new(time, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut),
		{ Volume = goal }
	)
	tween:Play()
	return tween
end

-- Equal-power crossfade between two sounds via a tweened proxy:
-- out = cos(t*pi/2), in = sin(t*pi/2), total power constant.
local function equalPowerFade(outgoing: Sound?, incoming: Sound, time: number, token: number)
	local proxy = Instance.new("NumberValue")
	proxy.Value = 0
	local startOut = if outgoing then outgoing.Volume else 0
	local goal = targetVolume()
	proxy.Changed:Connect(function(t: number)
		if token ~= fadeToken then
			return
		end
		incoming.Volume = goal * math.sin(t * math.pi / 2)
		if outgoing then
			outgoing.Volume = startOut * math.cos(t * math.pi / 2)
		end
	end)
	local tween = TweenService:Create(
		proxy,
		TweenInfo.new(time, Enum.EasingStyle.Linear),
		{ Value = 1 }
	)
	tween.Completed:Connect(function()
		proxy:Destroy()
		if outgoing and outgoing ~= current then
			outgoing:Destroy()
		end
	end)
	tween:Play()
end

function MusicCrossfade.Play(soundId: string, fadeTime: number?)
	if currentId == soundId and current and current.IsPlaying then
		return -- already on this track; don't restart the loop
	end
	local time = fadeTime or DEFAULT_FADE
	fadeToken += 1
	local token = fadeToken

	local incoming = makeSound()
	incoming.SoundId = soundId
	incoming.Volume = 0
	incoming:Play()

	local outgoing = current
	current = incoming
	currentId = soundId
	equalPowerFade(outgoing, incoming, time, token)
end

-- Wait for the next bar line of the current track, then Play.
-- bpm/beatsPerBar describe the CURRENT track's grid.
function MusicCrossfade.PlayQuantized(soundId: string, bpm: number, fadeTime: number?, beatsPerBar: number?)
	local barSeconds = (beatsPerBar or 4) * 60 / bpm
	if current and current.IsPlaying and current.TimeLength > 0 then
		local pos = current.TimePosition % barSeconds
		local wait = barSeconds - pos
		if wait > 0.05 and wait < barSeconds - 0.05 then
			task.wait(wait)
		end
	end
	MusicCrossfade.Play(soundId, fadeTime)
end

-- Vertical layers ---------------------------------------------------

local stems: { Sound } = {}
local stemOn: { boolean } = {}
local intensity = 0

function MusicCrossfade.LoadStems(stemIds: { string })
	for _, s in stems do
		s:Destroy()
	end
	stems = {}
	stemOn = {}
	for i, id in stemIds do
		local sound = makeSound()
		sound.SoundId = id
		sound.Volume = if i == 1 then targetVolume() else 0
		sound:Play() -- same frame start = sync, if lengths match
		table.insert(stems, sound)
		table.insert(stemOn, i == 1)
	end
end

-- intensity 0..1; layer i (2..n) threshold = (i-1)/(n) roughly,
-- hysteresis 0.08 so boundary hover does not flap the layer.
function MusicCrossfade.SetIntensity(value: number, fadeTime: number?)
	intensity = math.clamp(value, 0, 1)
	local n = #stems
	for i, sound in stems do
		if i == 1 then
			fade(sound, targetVolume(), fadeTime or 1.2)
			continue
		end
		local threshold = (i - 1) / n
		local on = stemOn[i]
		if not on and intensity >= threshold then
			on = true
		elseif on and intensity < threshold - 0.08 then
			on = false
		end
		if on ~= stemOn[i] then
			stemOn[i] = on
			fade(sound, if on then targetVolume() else 0, fadeTime or 1.2)
		end
	end
end

function MusicCrossfade.Intensity(): number
	return intensity
end

-- Smoothed intensity (v2.0.0): raw gameplay intensity is spiky
-- (enemy count flickers). Asymmetric EMA: attack fast so an ambush
-- registers, release slow so music does not calm the frame an enemy
-- dies. Same constants as adaptive_music.py intensity_smoothing.
-- Call every frame/heartbeat with dt; layer changes additionally
-- respect a minimum dwell (bars) unless the jump is huge (boss).
local ATTACK_TAU = 0.35
local RELEASE_TAU = 2.8
local MIN_DWELL_BARS = 2
local smoothedIntensity = 0
local lastLayerApply = 0
local appliedIntensity = 0

function MusicCrossfade.SetIntensitySmoothed(value: number, dt: number, bpm: number?)
	local target = math.clamp(value, 0, 1)
	local tau = if target > smoothedIntensity then ATTACK_TAU else RELEASE_TAU
	smoothedIntensity += (target - smoothedIntensity) * (1 - math.exp(-dt / tau))
	local barSeconds = 4 * 60 / (bpm or 140)
	local now = os.clock()
	local bigJump = math.abs(smoothedIntensity - appliedIntensity) > 0.35
	if bigJump or now - lastLayerApply >= MIN_DWELL_BARS * barSeconds then
		appliedIntensity = smoothedIntensity
		lastLayerApply = now
		MusicCrossfade.SetIntensity(smoothedIntensity)
	end
	return smoothedIntensity
end

-- One-shot punctuation over the music, with a short duck.
function MusicCrossfade.PlayStinger(soundId: string, volume: number?)
	local stinger = Instance.new("Sound")
	stinger.SoundId = soundId
	stinger.Volume = volume or 0.9
	stinger.SoundGroup = group
	stinger.Parent = SoundService
	stinger.Ended:Connect(function()
		stinger:Destroy()
	end)
	local wasDucked = ducked
	if current and not wasDucked then
		fade(current, DUCKED_VOLUME, 0.12)
		task.delay(0.9, function()
			if current and not ducked then
				fade(current, BASE_VOLUME, 0.6)
			end
		end)
	end
	stinger:Play()
end

function MusicCrossfade.SetDucked(value: boolean, fadeTime: number?)
	ducked = value
	if current then
		fade(current, targetVolume(), fadeTime or 0.4)
	end
end

function MusicCrossfade.Stop(fadeTime: number?)
	fadeToken += 1
	local outgoing = current
	current = nil
	currentId = nil
	if outgoing then
		local tween = fade(outgoing, 0, fadeTime or DEFAULT_FADE)
		tween.Completed:Connect(function()
			outgoing:Destroy()
		end)
	end
end

function MusicCrossfade.CurrentId(): string?
	return currentId
end

return MusicCrossfade
