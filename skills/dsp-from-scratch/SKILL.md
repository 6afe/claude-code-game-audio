---
name: dsp-from-scratch
description: Implement audio DSP from scratch with no libraries — RBJ biquad filter design (lowpass/highpass/bandpass coefficients), FM synthesis with index envelopes for bells and metal, AM and ring modulation, Karplus-Strong plucked-string physical modeling, Schroeder reverb (feedback combs + allpasses), waveshaping/distortion, and granular synthesis basics, in Python stdlib or Web Audio. Use when building a synth voice, effect, or procedural sound and you need the actual algorithm and coefficients rather than a preset or plugin.
---

# DSP From Scratch

## Execution contract (medium-effort proof) — mandatory, read first

This workflow is built to survive **medium effort**: effort changes how
deep each step goes, never which steps exist. A shorter answer that
skips a step is a failed answer, not an efficient one. Generators and
QA assertions **must actually run and pass** — writing the script is
not running it, and describing expected output is not evidence.

### Default parameters (fill before starting; user values override)

| Parameter | Default |
|---|---|
| Conventions | SR stated (44100 default), floats in [-1,1], phase accumulated, cutoff clamped < Nyquist (0.49*SR) |
| Stability | feedback gain <1, DC blocked after feedback/shaping, no NaN/inf |
| Output | peak <=0.89 after normalize, RMS >0.01 (not near-silent), tail RMS verified decaying |
| Aliasing | measured/decided per bright voice: oversample or darken — a stated decision with numbers, never 'considered' |
| Parameters | exposed + seeded; envelope on the perceptually right parameter (FM index, cutoff) |

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Choose algorithm for the timbre (FM=metal, KS=string, noise+filter=weather/impact)
2. [ ] Implement from formulas; clamp cutoff, bound feedback
3. [ ] RUN the DSP example/generator
4. [ ] RUN assertions: peak/RMS/DC/NaN, tail decay, spectral target (e.g. FM sidebands, KS pitch, reverb decay time)
5. [ ] Aliasing decision recorded with the measurement that forced it
6. [ ] Report parameters + honest label (structurally verified, not auditioned)

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Reverb-tail row only when no feedback effect is built, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Coefficients copied without formulas, unstable/DC-offset output, or QA not run = FAIL/INCOMPLETE.
5. End with a checklist status table (`Step | PASS/FAIL/N-A | Evidence`)
   plus an `Unverified:` line naming what never ran (including "not
   auditioned — ear test pending" whenever audio was generated). If
   the gate fails, lead with FAIL/INCOMPLETE/BLOCKED and the next
   concrete fix; never call the work done, ready, or proven beyond
   the evidence.
6. Never substitute a summary for the artifact: generator code, WAV/MIDI
   files, measured tables, and file paths the checklist asks for must
   actually appear.

Every effect and synth voice in game audio is a handful of arithmetic
operations per sample. This skill is those operations, with the
formulas, so you can implement them anywhere — Python stdlib offline
renders, Web Audio `AudioWorklet`, Luau buffer processing — instead
of depending on a DSP library you can't tune.

Runnable companion: `examples/dsp_lab.py` (stdlib only) implements
the biquad, FM bell, Karplus-Strong pluck, and Schroeder reverb
below and renders `fm_bell.wav`, `karplus_pluck.wav`,
`filtered_noise_sweep.wav`, `reverb_tail.wav` into `examples/output/`.

Conventions: `SR` = sample rate, samples are floats in [-1, 1],
phase accumulates (`phase += 2*pi*f/SR`) rather than computing
`sin(2*pi*f*t)` so frequency can change mid-note without clicks.

## Biquad filters (RBJ Audio EQ Cookbook)

A biquad is the workhorse filter: two poles, two zeros.

```
y[i] = b0*x[i] + b1*x[i-1] + b2*x[i-2] - a1*y[i-1] - a2*y[i-2]
```

Coefficients for cutoff `fc`, quality `Q` (0.707 = flat, higher =
resonant peak at cutoff), with `w = 2*pi*fc/SR`,
`alpha = sin(w)/(2*Q)`:

| Type | b0 | b1 | b2 | a0 | a1 | a2 |
|---|---|---|---|---|---|---|
| Lowpass | (1-cos w)/2 | 1-cos w | (1-cos w)/2 | 1+alpha | -2 cos w | 1-alpha |
| Highpass | (1+cos w)/2 | -(1+cos w) | (1+cos w)/2 | 1+alpha | -2 cos w | 1-alpha |
| Bandpass (peak) | alpha | 0 | -alpha | 1+alpha | -2 cos w | 1-alpha |
| Notch | 1 | -2 cos w | 1 | 1+alpha | -2 cos w | 1-alpha |

Divide all `b` and `a1,a2` by `a0` once, at coefficient-set time.

```python
class Biquad:
    def __init__(self):
        self.b0, self.b1, self.b2, self.a1, self.a2 = 1, 0, 0, 0, 0
        self.x1 = self.x2 = self.y1 = self.y2 = 0.0
    def set_lowpass(self, fc, q=0.707):
        w = 2 * math.pi * min(fc, SR * 0.49) / SR
        alpha, c = math.sin(w) / (2 * q), math.cos(w)
        a0 = 1 + alpha
        self.b0 = self.b2 = (1 - c) / 2 / a0
        self.b1 = (1 - c) / a0
        self.a1, self.a2 = -2 * c / a0, (1 - alpha) / a0
    def process(self, x):
        y = (self.b0*x + self.b1*self.x1 + self.b2*self.x2
             - self.a1*self.y1 - self.a2*self.y2)
        self.x2, self.x1, self.y2, self.y1 = self.x1, x, self.y1, y
        return y
```

Practical rules:

- **Clamp cutoff** below `SR/2` (Nyquist); coefficients explode near
  it. `min(fc, SR*0.49)` and a floor like 20 Hz.
- **Sweeping**: recompute coefficients every 16–64 samples, *keep*
  the x/y history — resetting state clicks. Sweep cutoff
  exponentially (equal time per octave).
- **Resonance gain**: high Q boosts level near cutoff a lot (the
  dsp_lab noise sweep peaks at 2.88 pre-normalize at Q=9). Normalize
  after, or scale input by `1/sqrt(Q)`.
- **Steeper slopes**: cascade two biquads for 24 dB/octave. A
  one-pole (`y += a*(x-y)`, `a = 1-exp(-2*pi*fc/SR)`) is enough for
  cheap smoothing inside feedback loops.

## FM synthesis (bells, metal, brass, bass)

Frequency modulation: a modulator oscillator wobbles the carrier's
phase. Sidebands appear at `fc ± k*fm`; their strength is set by the
modulation index `I`.

```
y = sin(2*pi*fc*t + I(t) * sin(2*pi*fm*t))
```

- **Ratio** `fm/fc` picks the family: integer ratios (1, 2, 3) =
  harmonic spectra (brass, organ, bass); inharmonic (1.41, 3.01,
  1.5 with detune) = bells, metal, gamelan.
- **Index envelope** is the timbre envelope: `I` starts high (5–15,
  bright strike) and decays faster than amplitude, so the sound
  mellows as it rings. Static `I` sounds like a cheap organ.
- **Amplitude envelope** usually a plain exponential decay
  `exp(-t/tau)`; bells want tau 0.3–1.5 s.

```python
def fm_bell(duration=1.6, carrier=523.25, ratio=1.41, index0=9.0):
    n = int(duration * SR)
    out = []
    for i in range(n):
        t = i / SR
        index = 0.4 + index0 * math.exp(-t / 0.18)   # fast timbre decay
        phase = (2 * math.pi * carrier * t
                 + index * math.sin(2 * math.pi * carrier * ratio * t))
        out.append(math.sin(phase) * math.exp(-t / 0.45))  # slower amp decay
    return out
```

Variants: two modulators (parallel, ratios 1.41 + 3.9) for richer
metal; modulator feedback (`sin(phase + fb*last)`, fb 0.2–0.5) for
saw-like buzz; index tied to velocity for playable instruments.
Watch aliasing: sidebands above Nyquist fold back as harsh noise —
keep `fc + I*fm` under `SR/2` or render at 44.1 kHz+.

## AM and ring modulation

Multiply two signals. The difference is whether the carrier survives:

```python
am   = carrier * (1 + depth * modulator)   # tremolo / vibrato-ish swell
ring = carrier * modulator                 # carrier cancelled: fc±fm only
```

- **AM/tremolo**: modulator 4–8 Hz, depth 0.3–0.8 — helicopter,
  pulsing alarm, underwater wobble. Modulator at audio rate with
  depth 1 approaches ring modulation.
- **Ring mod**: modulator at audio rate (e.g. 30–300 Hz, inharmonic
  to the carrier) gives metallic, robotic, Dalek/alien voices and
  sci-fi machinery. Classic game use: ring-mod a voice or drone at
  ~50 Hz for "possessed/robot" without any recording.
- Both create sidebands only — no new harmonics of the carrier
  itself — so the result is hollow and inharmonic by construction.

## Karplus-Strong plucked string

Physical modeling in five lines: a noise burst circulating in a
delay line whose length is one period of the pitch, lowpassed a
little each trip so high harmonics die first, like a real string.

```python
def karplus(freq, duration, damping=0.996):
    n, period = int(duration * SR), max(2, round(SR / freq))
    buf = [random.uniform(-1, 1) for _ in range(period)]
    mean = sum(buf) / period
    buf = [v - mean for v in buf]        # zero-mean: DC rings forever
    out, idx = [], 0
    for _ in range(n):
        cur, nxt = buf[idx], buf[(idx + 1) % period]
        buf[idx] = damping * 0.5 * (cur + nxt)   # averaging = lowpass
        out.append(cur)
        idx = (idx + 1) % period
    return dc_block(out)
```

Knobs: `damping` sets ring time (0.99 short/muted, 0.998 long);
burst shape sets pick character (noise = bright, lowpassed noise =
nylon/finger, short pulse = pick near bridge); blending factor in
the average (`0.5*(cur+nxt)` vs mostly `cur`) sets brightness decay.
Pitch is quantized by integer delay length — at high frequencies
(short periods) tuning gets coarse; fractional-delay interpolation
fixes it if you need concert pitch above ~1 kHz. Same structure with
a longer loop + allpass = waveguide reverb/chorus building block.

## Schroeder reverb (combs + allpasses)

The classic algorithmic reverb (Manfred Schroeder, 1962): parallel
feedback comb filters create the echo density, series allpass
filters smear it so it doesn't sound like discrete repeats.

```
input ─┬─ comb(1116) ─┬─ allpass(556) ─ allpass(441) ─ wet
       ├─ comb(1188) ─┤
       ├─ comb(1277) ─┤        (delay lengths in samples @ 44.1 kHz;
       └─ comb(1356) ─┘         scale by SR/44100)
dry ─────────────────────────────────────────────────── mix
```

- **Feedback comb**: `buf[i] = x + feedback * lowpass(buf[i])`.
  The in-loop one-pole lowpass (`damp`) darkens each repeat like
  wall absorption. Delay lengths mutually prime-ish so resonances
  don't stack into a metallic buzz.
- **Allpass**: `y = -g*x + delayed; buf[i] = x + g*delayed`,
  g ≈ 0.5. Flat magnitude, scrambled phase — diffusion.
- **Feedback vs sample rate**: halving SR halves delays, doubling
  loops per second, so decay doubles in speed. Compensate:
  0.84 @ 44.1 kHz ≈ 0.90 @ 22.05 kHz for the same tail. Past ~0.95
  the tail stops decaying and howls.
- **Pre-delay** (10–50 ms of dry before wet) keeps speech/UI clear;
  wet 0.15–0.3 for rooms, 0.4–0.6 for caverns. Always DC-block the
  output — combs accumulate offset.

Freeverb is this topology with 8 combs + 4 allpasses and stereo
spread; implement Schroeder first, scale up if it sounds sparse.

## Waveshaping and distortion

Pass the signal through a nonlinear curve to add harmonics:

```python
def drive(x, amount=4.0):            # tanh soft clip: warm, tube-ish
    return math.tanh(amount * x) / math.tanh(amount)
def fold(x, amount=2.0):             # wavefolder: harsh, synthy, metallic
    return math.sin(amount * x)       # or triangle-fold for more bite
def crush(x, bits=6):                # bitcrush: retro/lo-fi
    steps = 2 ** bits
    return round(x * steps) / steps
```

- Drive amount 1.5–3 = saturation/glue; 5+ = distortion. Follow
  with a lowpass (3–6 kHz) to tame fizz, and highpass before the
  shaper so bass doesn't turn to mud.
- Asymmetric curves (e.g. `tanh` with DC bias added before) add
  even harmonics — warmer; remove the DC after with a blocker.
- Aliasing is the tax: harmonics above Nyquist fold back. Render
  driven sounds at 2–4× SR and downsample (average + decimate), or
  keep drive moderate at 44.1 kHz.
- Sample-rate reduction (hold each sample for k steps) is the other
  half of the lo-fi sound; combine with bitcrush for retro damage.

## Granular synthesis basics

Chop a source (or a synthesized tone/noise) into tiny grains
(20–100 ms, Hann-windowed) and schedule them densely with jitter:

```python
def grain(source, start, length):
    return [source[start + i] * math.sin(math.pi * i / length) ** 2
            for i in range(length)]          # Hann window: no clicks
```

- Grain rate 20–100/s with random position jitter = frozen, evolving
  textures (magic shimmer, alien ambience, stretched pads).
- Randomize grain playback rate (± octave) for pitch clouds;
  reverse grains for swelling, impossible attacks.
- Overlap-add into the output buffer; normalize after — density
  adds level fast.
- Works on purely synthesized sources too: grains of an FM bell
  scattered over 4 s = enchanted sparkle bed, no samples needed.

## DC blocker (keep it in the toolbox)

Feedback structures and asymmetric shapers accumulate DC offset,
which wastes headroom and thumps. One pole fixes it:

```python
def dc_block(samples, coeff=0.995):
    out, x1, y1 = [], 0.0, 0.0
    for x in samples:
        y = x - x1 + coeff * y1
        out.append(y); x1, y1 = x, y
    return out
```

Check `mean(samples) ≈ 0` in verification; if it's 0.05+, something
upstream needs blocking.

## Pitfalls

- **Aliasing**: naive square/saw, high FM index, hard waveshaping
  all fold harmonics above Nyquist into inharmonic fizz. Oversample
  or band-limit (PolyBLEP) when it matters; at 22.05 kHz keep
  content darker.
- **Filter blow-up**: cutoff ≥ Nyquist or Q huge with sweeping
  coefficients can go unstable (NaN/inf). Clamp cutoff and Q,
  sanity-check output peak, fail loudly rather than writing NaNs
  into a WAV.
- **State resets**: new filter per note is fine; resetting mid-note
  or per block clicks. One state object per voice, coefficients
  updated in place.
- **Feedback runaway**: combs, KS, delay echoes — loop gain must
  stay < 1 *including* the in-loop filter's DC gain. Test the tail:
  quarter-by-quarter RMS must fall.
- **Phase resets**: restarting oscillator phase each note is a
  timbre choice (consistent attack); resetting mid-note is a click.
  Accumulate phase, wrap at 2π to keep float precision.
- **Performance**: pure-Python per-sample loops are ~1–5 M
  samples/s — fine offline, not realtime. For realtime use Web
  Audio nodes/worklets or pre-render to WAV (usually the right
  answer for games).

## Checklist

- [ ] Algorithm chosen for the timbre (FM=metal, KS=string, noise+filter=weather/impacts)
- [ ] Coefficients from formulas, cutoff clamped below Nyquist
- [ ] Envelopes on the perceptually right parameter (FM index, filter cutoff)
- [ ] Feedback loop gain < 1; tail RMS verified decaying
- [ ] DC blocked after feedback/shaping; mean ≈ 0
- [ ] Peak ≤ 0.89 after normalize; no NaN/inf samples
- [ ] Aliasing measured and decided (oversample or darken) for bright/harsh sounds, decision + numbers recorded
- [ ] Parameters exposed and seeded (see `first-principles-generation`)
- [ ] Verified structurally; not auditioned — say so
