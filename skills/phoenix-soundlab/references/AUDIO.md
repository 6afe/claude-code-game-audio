> Integrated from PhoenixSuite (Astra) 2026-12-18, verbatim below.
> Path mapping in this plugin: `soundlab.py` -> `examples/soundlab.py`.
> Not auditioned; listening/mix status pending.

# Procedural audio | communicate an event before adding polish

## 1. Write the cue sheet first

Define trigger, listener distance, priority, sound start, contact time, release, voice cap and two likely competitors. A UI accept needs a clean immediate transient. A heavy blow needs both contact and mass. A roar needs a changing voiced core and irregular breath. An explosion needs a brief rupture followed by an expanding low tail. Magic needs a stable pitch signature. Let timing and spectrum identify the event with the screen off.

`python soundlab.py fresh_audio --seed 37` writes mono 48 kHz 16-bit PCM examples and a numerical report. Standard Python with NumPy suffices. Inspect `soundlab.py` for complete oscillators, envelopes, summation, seeded noise, loop wrapping, quantization and readback. Treat the files as reproducible studies. Use float64 inside the generator. Keep a float master for production. Quantize once at delivery. If reducing bit depth for a quiet exposed tail, audition TPDF dither of two independent uniform random numbers subtracted and scaled by one output LSB before rounding. The deterministic fixtures omit dither so endpoint tests remain exact.

### Core operations

- For changing pitch use integrated phase. For sample n, add 2π f[n]/48000 to the previous phase. Multiplying an instantaneous sweep frequency by absolute time produces the wrong trajectory. For a half-life h an exponential coefficient is ln(2)/h. The code uses an e-folding time d, so the amplitude is .368 after d.
- `burst(t,a,d)` rises linearly through a seconds and then decays exponentially. An attack of .001 s is 48 samples. Multiply by the source before summing. Fade each one-shot to silence over the last 6 ms. Recheck reverse tails and onset after resampling.
- Shape real white noise in the FFT domain with gain 1/sqrt((1+(lo/f)^8)(1+(f/hi)^8)). Suppress DC, take the inverse at the original length, divide by standard deviation and apply the time envelope. This operation is offline, symmetric and noncausal. For streaming substitute causal filters and remeasure timing.
- Avoid hard-edged high-frequency oscillators. Limit partials to the allowed band. For audible aliasing after saturation, oversample 2–4×, apply the nonlinearity, low-pass below the original Nyquist frequency with a transition band, then decimate. Check offending harmonics with a spectrogram.

## 2. Five recipes

Time is in seconds, frequencies in Hz, gains linear before final sample-peak scaling. The order of steps and relative gains matter. Keep the same seed while debugging, change it only after the function reads clearly.

### Large creature roar · 1.85 s · −7 dBFS

1. Interpolate fundamental at 0/.11/.32/.94/1.44/1.85 through 61/107/92/76/53/44. Add 3.8% vibrato at 23 Hz and 1.5% normalized low-rate noise at 7–46 Hz. Slow the pitch descent for authority, keep the first upward push.
2. Sum harmonics 1–23, .78 for the first and .45/k^.55 for the rest. Add a .21 half-frequency subharmonic. Saturate with tanh at drive 1.4 then multiply by 1+.19 sin(2π31t). Subharmonic and roughness are character controls.
3. Add .26 noise at 320–880 and .12 at 1300–3400. Amplitude points (0,0), (.055,.34), (.14,1), (.40,.73), (.62,.91), (1.3,.5), (1.85,0). Underlay .13 breath at 430–1400 with .08 attack and .5 decay.
4. For an original smaller creature increase pitch by 1.35 and shift the air bands by 1.20 independently. For a hollow monster, audition broader resonances near 410 and 1080 Hz, Q 3–6, boost 2–4 dB. For jaw animation match the .14 and .62 pressure peaks to two open poses. A single pitch-shifted sine sounds like a motor. Check the spectrogram for widening bands, pitch reversal, irregular amplitude and a breath release.

### Combat hit · .43 s · −6 dBFS

Use phase of 68+185 exp(−t/.031) with gain .94 and attack/decay .002/.075. Contact is .42 noise at 1700–8500 over .0009/.012. Body is .40 noise at 320–960 over .003/.047 plus .29 sine at 387 over .005/.044. Anchor the crack to contact within one animation frame. Play a separate .08–.16 s rising whoosh before it. If the hit sounds like a kick drum, raise the mid layer 2 dB and shorten the low decay by 20%. For metal add inharmonic modes at 1310, 2270 and 3700 with .19/.11/.06 decay. For cloth remove those modes and low-pass the scrape around 2600. Re-scale once after all changes.

### UI click · .084 s · −12 dBFS

Glide 1700→940 with a .007 time constant, .70 amplitude and .001/.013 envelope. Add .18 noise at 2300–6800 with .0006/.004, and .19 560 Hz body at .0016/.016. Successful confirmation can repeat the pitched layer once at +7 semitones after 55 ms. Cancel drops 3 semitones and shortens the tail. A disabled control may use a quiet 360 Hz doublet. Avoid pitched confirmation on an unconfirmed transaction. Audition twenty rapid taps. If they merge into a whine, reduce duration and cap redundant hover sounds to one per 70 ms.

### Explosion · 2.10 s · −7 dBFS

Layer .41 rupture at 2100–9400 (.001/.026), .56 body at 85–630 (.014/.26), .28 at 360–1590 (.027/.24), unity pitch glide 156→39 over .065 (.006/.23), .53 terrain rumble at 32–118 (.052/.47). Add five debris ticks at .083/.154/.299/.49/.705 with .12 gain, 840–4100, .001/.024. Use shorter tails indoors only after deciding whether a separate environment return is active. If the tail dominates, lower 32–118 by 3 dB before compressing. On a phone check that the midrange still communicates size. Reserve very low energy for rare events.

### Magic · 1.40 s · −9 dBFS

Layer 440 Hz times 1, 1.5, 2, 2.505 and 3 with .042 s between entries. Each rises from 94% pitch over .025 and decays over .29 after an .008 attack. Start phase modulation at .46 rad, ratio 2.01, decay .17. Reduce gain to 1/(1+.5j) per entry. Add .085 air at 1600–5300 with .15/.24. The code adds delayed copies sequentially at .147 and .294 with .21 and .09 gains, including a small cross-echo. Use consonant upward arrivals for healing. For a time spell repeat a short detuned tick exactly on subdivision boundaries before release. Keep the dry onset legible under tails.

## 3. Adaptive music and implementation

The included four-bar study uses 120 BPM, 4/4, 8 seconds and 384,000 samples per stem. One beat is .5 s, one bar 2 s. Chord roots D, B♭, F, C. MIDI pitch m becomes 440×2^((m−69)/12). The pad releases .25 s into the next bar. Wrap notes past the end onto the beginning with modulo sample indexing. The pulse has kicks on quarters and filtered noise on eighth-note offbeats. The motif uses offsets 0/.375/.75/1.5 inside each bar. Independent sample-peak starting points are −17/−16/−19 dBFS. `full.wav` is a reference sum. Never play it alongside its three sources.

| State | Bed | Pulse | Motif | Enter and leave |
|---|---:|---:|---:|---|
| Menu | 0 dB | muted | −9 dB | first safe start |
| Explore | 0 | −12 | muted | scheduled bar |
| Fight | −2 | 0 | −5 | danger ≥.55 for .5 s |
| Climax | −2 | −1 | 0 | danger ≥.85 for 1 s |
| Release | 0 | −9 | −7 | danger <.40 for 3 s, hold one bar |

Preload all stems. Start against a common audio clock, keep muted loops running. Measure decoded length, encoder padding and drift in the target player. For a scheduled change at sample n with lead L, the next boundary is ceil((n+L)/96000)×96000. Use a half-beat ramp, 12,000 samples. For a change in gain of the same stem use linear interpolation between amplitudes 10^(dB/20). For two unrelated versions use cos(πt/2) and sin(πt/2). Correlated copies can peak 3 dB higher at the midpoint of equal-power fades. Test all transitions and the sum. If the platform cannot synchronize stems, pre-bounce state mixes and schedule at verified bar boundaries. Do not claim sample accuracy from a frame callback.

## 4. Measurements and failure routing

Measure the rendered and decoded signal. The report uses whole-clip sample peak, RMS, crest factor, arithmetic DC, energy-weighted spectral centroid, absolute loop seam step and power percentages for 0–60, 60–250, 250–1000, 1–4k, 4–12k and 12–24k. It uses a rectangular whole-record FFT. For time diagnosis use a 2048-point Hann and 256 hop for attacks, 8192 and 1024 for bass. At 48 kHz the respective bin spacings are 23.44 and 5.86 Hz. Inspect the first 30 ms separately. Whole-file RMS can hide a painfully sharp onset.

| Proposed gate | Failure response |
|---|---|
| All samples finite, no clipped PCM, absolute mean <.001 and endpoints within one LSB of zero for one-shots | Fix generator or subtract measured DC before fading. Recheck peak. |
| Click >50% power at 1–4k. Hit >15% at 250–4000. Explosion and roar retain ≥10% at 250–4000. | Rebalance mids, compare after a 250 Hz high-pass and listen at matched loudness. These are fixture-specific checks. |
| Adjacent loop wrap magnitude <.005 for these soft loops and no repeating tick in 16 repeats | Cross-boundary render releases, inspect slope and compare with surrounding 10 ms. A zero endpoint alone proves little. |
| Stems same sample count, no cumulative drift over 16 repeats | Fix padding or clock. Verify once after asset transcoding. |
| Full scene starting range −20 to −16 LUFS integrated over a representative 60–120 s replay, true peak ≤−1 dBTP | Adjust bus gain, competing cues and voice limits. Check before and after encoding. The raw stems are intentionally quieter. |
| At least 4/5 blind listeners name the function within one play at matched volume | Redesign the first 120 ms, then repeat in gameplay noise. No automated metric proves emotion or perceived size. |

Measure loudness per [ITU-R BS.1770](https://www.itu.int/rec/R-REC-BS.1770-5-202311-I). Example using [FFmpeg ebur128](https://ffmpeg.org/ffmpeg-filters.html#ebur128-1).

```sh
ffmpeg -hide_banner -nostats -i full.wav -af ebur128=peak=true -f null -
```

Short isolated clicks may have no useful gated integrated loudness. Use repeated representative sequences, short-window RMS, listening and peak. For one ordinary hit, start music ducking at −2 dB with 15 ms attack and 140 ms release. For a boss roar try −4 dB with 35 ms attack and 300 ms release. Limit repeat hits per emitter to 3 voices, global high-priority one-shots to 12 for the first profile, then budget against the actual device. Eight perfectly aligned identical samples can add 18.06 dB. Stress-test clustered hits. Never solve a dense mix by individually normalizing everything to full scale.

**Phoenix minimum.** Define cue and competing sounds, synthesize the transient and body separately, measure their sum, audition small-speaker and full-range versions, then check the representative scene. If no runtime or listener is available, deliver the WAVs, parameter log and measured values with listening and mix status pending.
