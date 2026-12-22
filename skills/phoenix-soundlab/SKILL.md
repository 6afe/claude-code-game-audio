---
name: phoenix-soundlab
description: PhoenixSuite soundlab method (Astra) — communicate an event before adding polish. Cue sheet first (trigger, distance, priority, start/contact/release, voice cap, two competitors), deterministic mono 48 kHz 16-bit synthesis in examples/soundlab.py (numpy+stdlib, float64, integrated phase, burst envelopes, FFT-shaped seeded noise, loop wrapping, quantize once), five measured recipes (roar 1.85s/-7dBFS, hit .43s/-6, click .084s/-12, explosion 2.10s/-7, magic 1.40s/-9) plus 120 BPM four-bar adaptive stems (bed/pulse/motif, state gain table, bar-quantized half-beat ramps), and measurement gates (peak/RMS/crest/DC/centroid/band power/loop seam, LUFS + true-peak scene targets, blind-listener test). Use when synthesizing game SFX or adaptive music stems from scratch, tuning a cue that must identify its event with the screen off, or auditing generated audio numerically. Studies, not auditioned masters — listening status pending until heard.
---

## Execution contract (medium-effort proof) · 2.2.0

1. Define source, energy, player action, attack time, length, pitch path and three frequency roles. Set a fresh seed and compose new envelopes. UI starts at 1 ms and decays in 84 ms. Combat adds a 1 ms crack over a 68 Hz body. Roar uses a 1.85 s contour with two moving formants. Redesign for the actual material, mass and distance.
2. Run python examples/audition.py NEW_FOLDER with NumPy. It builds the 48 kHz masters and a 24 s adaptive demonstration. Re-run on the folder to check modified source WAVs. Use the same playhead for all stems. Schedule intensity changes on the next bar, 125 ms raised-cosine fades. Update the two-second grid when BPM changes.
3. Check decoded.json against the cue sheet. The 1–4 kHz band must own over 50% for this click. Check the vocal body and high transient separately. Repeat after encoding. Audition in mono and headphones, solo then eight simultaneous voices against music. Reduce masking, listen through eight loop boundaries and verify the call remains recognizable at low volume.

Before handoff run `python scripts/evidence_gate.py --init run/evidence.json` in a fresh run directory. Replace the blanks with measured results, relative artifact filenames and SHA-256 digests. Set accepted only after the corresponding test and visual or listening review pass. Run `python scripts/evidence_gate.py run/evidence.json`. A missing row, pending value, changed file or failed review blocks release. This verifies evidence integrity only. Use examples/phoenix_audio/adaptive.wav for the transition test.

### Required evidence

| Check | Required result | Measured result | Artifact and run |
|---|---|---|---|
| Cue sheet | length, band intent and seed | pending | pending |
| Decoded WAV | 48 kHz, DC below .001 and peak ≤ −1 dBFS | pending | pending |
| Audition | headphones, mono, 8 voices, 8 loop boundaries | pending | pending |
| python examples/audition.py RUN | 4 adaptive states and 5 negative controls | pending | pending |

Replace every pending cell. Blank, guessed, stale or unavailable evidence = STOP. Report the last measured failure and next repair. Keep predecessor runs. No release on a weighted average.


# Phoenix Soundlab (PhoenixSuite / Astra method)

## Execution contract (medium-effort proof) — mandatory, read first
Generators and QA assertions **must actually run and pass** —
writing the script is not running it. Effort changes depth,
never which steps exist.

### Default parameters (fill before starting; user values override)
| Parameter | Default |
|---|---|
| Format | mono 48 kHz 16-bit PCM WAV, float64 inside, quantize once |
| Seed | 37 (keep while debugging; change only after it reads clearly) |
| Peak targets | roar/explosion -7, hit -6, magic -9, click -12 dBFS |
| Stems | 120 BPM 4/4, 8 s, 384000 samples, roots D/Bb/F/C |
| Gates | |DC| <.001, seam <.005, scene -20..-16 LUFS, TP <=-1 dBTP |

### Numbered checklist (execute in order; do not reorder or merge)
1. [ ] Cue sheet: trigger/distance/priority/start/contact/release/voice cap/competitors
2. [ ] Synthesize transient + body separately with reference recipe numbers
3. [ ] RUN generator; read back WAVs; measure peak/RMS/crest/DC/centroid/bands/seam
4. [ ] Check gates incl. band-power fixtures; route failures per reference, never lower a gate to fit
5. [ ] Audition small-speaker + full-range; blind-name test (>=4/5) or mark pending
6. [ ] Deliver WAVs + parameter log + measured values + Unverified line

### Anti-skip rules
1. State filled defaults/assumptions up front; ask only when no safe default exists.
2. Check a box only with evidence: measured number, command output, or artifact.
3. **GATE:** generator/QA not run, clipping, or a failed fixture gate
   hidden instead of reported = FAIL/INCOMPLETE.
4. End with `Step | PASS/FAIL/N-A | Evidence` table plus
   `Unverified:` naming what never ran (ear test whenever audio was generated).

Full method, verbatim: `references/AUDIO.md` in this skill folder.
Read it before synthesizing. This file is the execution contract;
the reference carries every recipe number and gate.

## Honest status
Integrated from PhoenixSuite 2026-12-18. `soundlab.py` was RUN
here: `python soundlab.py phoenix_audio --seed 37` produced
`examples/phoenix_audio/` (roar/hit/click/explosion/magic +
bed/pulse/motif/full WAVs + audio.json metrics). **Not
auditioned** — no ear test, no Roblox/Studio playback, no
loudness measurement of a representative scene. Correction (2.3.0): earlier docs claimed the shipped explosion
failed the >=10% power at 250-4000 Hz fixture gate with ~3.8%.
That was a band-index misread of audio.json (band_percent is
[0-60, 60-250, 250-1000, 1k-4k, 4k-12k, 12k-24k], so 250-4000 Hz
is 16.217 + 3.058 = 19.28%). `examples/band_gate.py --strict`
recomputes band power from the decoded WAV bytes — click 84.37%
at 1-4k, hit 22.70%, explosion 19.28%, roar 31.16% at 250-4000 —
all pass, and a low-passed negative control correctly fails.
Never hand-copy band numbers into a gate verdict again.

## Mandatory protocol
1. **Cue sheet first.** Trigger, listener distance, priority,
   sound start, contact time, release, voice cap, two likely
   competitors. Timing + spectrum must identify the event with
   the screen off (UI accept = clean immediate transient; heavy
   blow = contact + mass; roar = changing voiced core + irregular
   breath; explosion = brief rupture + expanding low tail; magic
   = stable pitch signature).
2. **Core operations (reference §1, exact).** Integrated phase
   for changing pitch (add 2pi f[n]/48000 per sample; never
   instantaneous f x absolute time). `burst(t,a,d)` linear attack
   then exponential decay (e-folding d, .368 after d). Fade
   one-shots to silence over last 6 ms. FFT-domain noise shaping
   1/sqrt((1+(lo/f)^8)(1+(f/hi)^8)), DC suppressed, normalized by
   std — offline/noncausal; streaming needs causal filters +
   remeasured timing. No hard-edged HF oscillators; oversample
   2-4x around saturation, low-pass, decimate. Float64 inside,
   float master for production, quantize once at delivery
   (TPDF dither auditioned only when reducing bit depth on quiet
   exposed tails; deterministic fixtures omit it).
3. **Five recipes (reference §2, exact numbers).** Roar, hit,
   click, explosion, magic with stated durations/peak targets.
   Order of steps and relative gains matter. Keep the same seed
   while debugging; change it only after the function reads
   clearly. Apply the reference failure routing per recipe
   (kick-drum hit -> +2 dB mid, -20% low decay; motor roar ->
   subharmonic/roughness/breath; merged rapid clicks -> shorten
   + 70 ms hover cap; phone explosion -> midrange must carry
   size, -3 dB on 32-118 Hz before compressing).
4. **Adaptive stems (reference §3).** 120 BPM, 4/4, 8 s,
   384,000 samples/stem, roots D/Bb/F/C, pad release wraps past
   the end by modulo indexing. State table (Menu/Explore/Fight/
   Climax/Release gains + danger thresholds/hysteresis) is in the
   reference — use it, don't invent parallel numbers. Preload
   stems, common audio clock, muted loops keep running; next
   boundary ceil((n+L)/96000)*96000; half-beat (12,000-sample)
   ramps; linear amplitude interpolation for same-stem gain,
   equal-power cos/sin for unrelated versions (correlated copies
   can peak +3 dB at midpoint). `full.wav` is a reference sum —
   never play it alongside its sources. No sample-accuracy claim
   from a frame callback; if stems cannot sync, pre-bounce state
   mixes at verified bar boundaries.
5. **Measure rendered AND decoded signal.** Whole-clip peak, RMS,
   crest, DC, energy-weighted centroid, loop seam step, band
   power 0-60/60-250/250-1000/1-4k/4-12k/12-24k; Hann 2048/256
   for attacks, 8192/1024 for bass; inspect first 30 ms
   separately (whole-file RMS hides sharp onsets).
6. **Gates (reference §4).** Finite samples, no clipped PCM,
   |mean| <.001, one-shot endpoints within 1 LSB of zero; click
   >50% power at 1-4k, hit >15% at 250-4000, explosion/roar
   >=10% at 250-4000 (fixture-specific; run
   `python3 examples/band_gate.py --strict` on decoded WAVs); loop wrap <.005
   and no tick in 16 repeats; stems equal length, no drift over
   16 repeats (recheck after transcoding); scene -20..-16 LUFS
   integrated over 60-120 s replay, true peak <=-1 dBTP
   (BS.1770 / ffmpeg ebur128); >=4/5 blind listeners name the
   function in one play at matched volume, else redesign first
   120 ms. Ducking starts: hit -2 dB 15/140 ms, boss roar -4 dB
   35/300 ms; <=3 voices/emitter, <=12 global high-priority
   one-shots first profile; 8 aligned identical samples = +18.06
   dB — stress clustered hits, never normalize everything to
   full scale.

## Deliverable (Phoenix minimum)
Cue + competing sounds defined; transient and body synthesized
separately; sum measured; small-speaker and full-range versions
auditioned; representative scene checked. If no runtime or
listener is available, deliver WAVs + parameter log + measured
values with listening/mix status explicitly pending.
