---
name: game-sfx-synthesis
description: Procedural game sound effects — synthesize jump, coin, hit, explosion, laser, powerup, UI and footstep SFX with the Web Audio API or Python (stdlib wave+math, numpy/scipy when available), using oscillators, noise, ADSR envelopes, pitch glides and filters, and export WAV packs. Use when a game needs SFX without audio assets, when generating or tuning retro/stylized sounds, or when building a variation system so repeated sounds never sound identical.
---

Read skills/phoenix-soundlab/SKILL.md from this plugin first. Its 2.2.0 contract governs when older examples conflict. A spectral pass cannot certify the sound design. Report unheard assets explicitly.

# Game SFX Synthesis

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

1. [ ] List sounds + identity features; pick waveform/filter per recipe
2. [ ] Write seeded generator (stdlib wave/math/random/struct; numpy only if already available)
3. [ ] 3 variants per repeatable sound, 1 per unique
4. [ ] RUN generator; verify WAV headers (SR/channels) + duration/size per file
5. [ ] RUN identity + loudness QA (peak/RMS/centroid targets, neighbour separation); fix outliers
6. [ ] Integration: jitter, voice caps, combo ladder for repeatable pickups
7. [ ] listen.html showcase + tuning knobs (brighter/darker/bigger = named numbers)

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Combo ladder only with no repeatable pickup, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Generator/QA not run, clipping, or pack loudness unmatched = FAIL/INCOMPLETE.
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

A game needs sound effects and there is no asset library, no budget, or no
time: game jams, prototypes, Roblox experiences, web games, chiptune/retro
projects. Procedural synthesis gives unlimited variations, tiny file sizes,
and parameters you can tune in code review instead of a DAW.

Honest scope: this produces clean stylized/retro SFX. It does not produce
recorded foley (real footsteps on gravel, a real sword ring) — layer or
license samples when realism is the point.

## Core building blocks

Every recipe in this skill is a combination of five primitives:

1. **Oscillator** — sine (pure, soft), square (retro, hollow), saw (bright,
   aggressive), triangle (mellow, flute-ish). Waveform choice is 80% of
   character.
2. **Pitch envelope** — frequency gliding over time. Pitch up = rising,
   collecting, powering. Pitch down = falling, shooting, dying. Use
   *exponential* glides (equal ratios per unit time); linear glides sound
   wrong because pitch perception is logarithmic.
3. **Amplitude envelope (ADSR)** — attack, decay, sustain, release. Attack
   under 5 ms reads as percussive; slow attack reads as swelling. Never end
   a sound at non-zero amplitude: the click is the waveform jumping to zero.
4. **Noise** — white noise through filters. Lowpass cutoff sweeps turn hiss
   into rumble (explosion) or wind; bandpass turns it into breath, surf,
   or a snare body.
5. **Filter** — one-pole lowpass for cheap smoothing
   (`y += a * (x - y)`), biquad for resonant sweeps. A falling lowpass
   cutoff is the single most convincing "big thing" cue.

## Python: stdlib-only synthesis

`wave` + `math` + `random` + `struct` is enough for a full pack — no
installs, runs in CI. The plugin ships a working pack generator at
`examples/sfx_pack.py`; its structure is the template:

```python
import math, random, struct, wave
SR = 22050  # 44100 for production; 22050 halves size, fine for retro

def adsr(n, attack=0.005, decay=0.05, sustain=0.6, release=0.05):
    a, d, r = (max(1, int(t * SR)) for t in (attack, decay, release))
    s = max(0, n - a - d - r)
    env = [i / a for i in range(a)]
    env += [1 - (1 - sustain) * i / d for i in range(d)]
    env += [sustain] * s
    env += [sustain * (1 - i / r) for i in range(r)]
    return (env + [0.0] * n)[:n]

def tone(duration, f0, f1=None, wave_type="sine", envelope=None):
    n = int(duration * SR)
    f1 = f0 if f1 is None else f1
    envelope = envelope or adsr(n)
    out, phase = [], 0.0
    for i in range(n):
        t = i / max(1, n - 1)
        freq = f0 * (f1 / f0) ** t          # exponential glide
        phase += 2 * math.pi * freq / SR    # integrate, don't compute sin(2πft)
        v = math.sin(phase)
        if wave_type == "square":
            v = 1.0 if v >= 0 else -1.0
        elif wave_type == "saw":
            v = 2.0 * (phase / (2 * math.pi) % 1.0) - 1.0
        out.append(v * envelope[i])
    return out
```

Critical detail: **integrate phase** (`phase += 2πf/SR`). Computing
`sin(2π * f(t) * t)` with a changing `f` produces wrong pitch and artifacts.

Mixing: sum layers, soft-clip with `tanh`, peak-normalize to −1 dBFS
(×0.89). Hard clipping crackles; tanh saturates like tape.

With numpy/scipy available the same recipes vectorize and you gain
`scipy.signal` filters (Butterworth lowpass/highpass, `sosfilt`) — prefer
them for explosions and whooshes where filter quality is audible. Always
ship a stdlib fallback path in examples so the pack builds anywhere.

## Web Audio: runtime synthesis

For web games, synthesize at runtime — zero download, infinite variation:

```js
const ctx = new AudioContext();

function blip({ from = 880, to = 440, dur = 0.15, type = "square", gain = 0.2 }) {
  const osc = ctx.createOscillator();
  const amp = ctx.createGain();
  const t = ctx.currentTime;
  osc.type = type;
  osc.frequency.setValueAtTime(from, t);
  osc.frequency.exponentialRampToValueAtTime(Math.max(1, to), t + dur);
  amp.gain.setValueAtTime(gain, t);
  amp.gain.exponentialRampToValueAtTime(0.0001, t + dur); // never ramp to 0
  osc.connect(amp).connect(ctx.destination);
  osc.start(t);
  osc.stop(t + dur + 0.02);
}

function noiseBurst({ dur = 0.4, cutoffFrom = 4000, cutoffTo = 200, gain = 0.5 }) {
  const len = Math.floor(ctx.sampleRate * dur);
  const buffer = ctx.createBuffer(1, len, ctx.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
  const src = ctx.createBufferSource();
  src.buffer = buffer;
  const filter = ctx.createBiquadFilter();
  filter.type = "lowpass";
  const t = ctx.currentTime;
  filter.frequency.setValueAtTime(cutoffFrom, t);
  filter.frequency.exponentialRampToValueAtTime(cutoffTo, t + dur);
  const amp = ctx.createGain();
  amp.gain.setValueAtTime(gain, t);
  amp.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  src.connect(filter).connect(amp).connect(ctx.destination);
  src.start(t);
}
```

Web Audio pitfalls:

- **Autoplay policy**: `AudioContext` starts suspended; resume it inside the
  first user gesture (click/keydown) or every sound is silently dropped.
- `exponentialRampToValueAtTime` cannot target 0 or cross zero — ramp to
  0.0001.
- Create one shared context and a master gain; a context per sound leaks
  and hits browser limits (~6 contexts in some browsers).
- Pre-render repeated sounds into `AudioBuffer`s (OfflineAudioContext) and
  replay buffers — cheaper than rebuilding node graphs at 60 fps.

## Recipe table

Starting points; verify by spectral identity QA in code, then tune
by ear against the game (blind test), not in isolation.

| Sound | Wave | Pitch | Duration | Envelope / filter notes |
|---|---|---|---|---|
| Jump | sine | 300 → 900 Hz up | 0.15–0.25 s | fast attack, decay to silence |
| Coin | square | B5 (988) then E6 (1319) | 0.07 + 0.35 s | two notes, second rings |
| Laser | saw | 1600 → 180 Hz down | 0.2–0.3 s | + noise fizz, lowpass falling |
| Explosion | sine + noise | 120 → 32 Hz | 0.7–1.2 s | noise lowpass 0.9+, crack attack layer |
| Hit / hurt | triangle + noise | 220 → 90 Hz | 0.08–0.15 s | short, mostly transient |
| Powerup | triangle arp | C5 E5 G5 C6 up | 0.07 s/note | overlapping tails |
| UI click | noise tick | — | 0.02–0.04 s | lowpass heavy, very quiet |
| UI confirm | sine two-note | 660 → 990 Hz | 0.12 s | soft attack |
| UI error | square | 220 → 185 Hz | 0.18 s | minor second down = "no" |
| Footstep | noise burst | — | 0.05–0.09 s | lowpass by surface: wood 0.7, gravel 0.3, snow 0.85 |
| Sword swing | noise bandpass | sweep 400 → 2400 Hz | 0.18 s | whoosh = bandpass sweep up then down |
| Door creak | saw + vibrato | 180 → 140 Hz, 6 Hz vibrato | 0.6 s | slow attack, irregular |
| Splash | noise | lowpass 0.5 → 0.9 | 0.4 s | droplets: add sparse sine pings |
| Level up | square arp | C5 E5 G5 C6 E6 G6 | 0.09 s/note | add sparkle octave |
| Game over | triangle | descending minor line | 1.2 s | slow release, reverb tail |

## Variation: kill repetition

The same sample 200 times is the #1 amateur tell. Per trigger, randomize:

- **Pitch** ±2–4% (footsteps, hits, coins). More than ±6% sounds drunk.
- **Volume** ±10–20%, and tie volume to gameplay (distance, impact force).
- **Duration / playback rate** ±5% where the engine allows.
- **Layer choice**: generate 3–5 variants per sound (different seeds) and
  round-robin with no immediate repeats.
- **Combo pitch ladder**: consecutive pickups within 1 s step up a scale
  (coin 1 = C, coin 2 = D, coin 3 = E…) — deeply satisfying, cheap.

In Roblox this is `Sound.PlaybackSpeed` jitter; in Web Audio,
`bufferSource.playbackRate`; in Unity, `AudioSource.pitch`. Same idea.

## Layering for weight

Big sounds are three layers: **transient** (first 30 ms, the crack),
**body** (the pitched/noise bulk), **tail** (reverb/decay). An explosion
with only noise is a whoosh; add the sub-sine drop (120→32 Hz) and it has
chest thump. A sword hit = metallic ping (high sine partials, inharmonic:
×1, ×2.76, ×5.4) + noise slice + body knock.

## Export checklist

- [ ] 16-bit WAV master; convert to OGG for shipping (see mixing skill)
- [ ] Peak ≤ −1 dBFS, no DC offset, silence trimmed at head (<5 ms)
- [ ] Tail fades to true zero — no end click
- [ ] Mono for positional/3D sounds, stereo only for UI/music
- [ ] Filenames: `sfx_<category>_<name>_<variant>.wav`, consistent forever
- [ ] Loudness matched across the pack (see audio-mixing-mastering)
- [ ] Variants generated with recorded seeds so the pack is reproducible

## Pitfalls

- **Aliasing**: square/saw above ~8 kHz at 22050 Hz sample rate folds back
  as harsh inharmonic noise. Lowpass or raise sample rate for bright sounds.
- **Phase reset clicks** when retriggering oscillators — start each voice
  fresh or crossfade.
- **Too-perfect loops** of noise sound mechanical; modulate filter cutoff
  slowly (LFO 0.1–0.3 Hz) for wind/fire/water ambience.
- **Sub-bass nobody hears**: phone/laptop speakers cut below ~120 Hz. If
  the thump matters, add a harmonic at 2×/3× so small speakers imply it.
- Generating at maximum volume then mixing in engine: leave headroom,
  normalize the pack as a set, not file by file.
