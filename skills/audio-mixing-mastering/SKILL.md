---
name: audio-mixing-mastering
description: Mix and master game audio — gain staging, EQ, compression, limiting, loudness targets, ducking, format choices (WAV/OGG/MP3), file-size budgets, and sample-accurate loop points. Use when sounds are too quiet/loud/harsh, when a loop clicks at the seam, when preparing final assets for an engine, or when setting volume standards across an SFX pack and soundtrack.
---

Read skills/phoenix-soundlab/SKILL.md from this plugin first. Its 2.2.0 contract governs when older examples conflict. A spectral pass cannot certify the sound design. Report unheard assets explicitly.

# Audio Mixing & Mastering for Games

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

### Numbered checklist (execute in order; do not reorder or merge)

1. [ ] Measure before: peak/RMS/LUFS~ per file or bus
2. [ ] Gain-stage: working peaks ~-6 dBFS, hierarchy set by class bands
3. [ ] EQ carves (high-pass, presence dip, mud/harshness) with Hz/dB values
4. [ ] Bus compression + limiter -1 dBTP catching accidents only
5. [ ] RUN mastering/QA: after peak/RMS/LUFS, crest change, seam jump on loops; fix and re-run
6. [ ] Pack loudness matched by meter + class band (ear check requested, not assumed)
7. [ ] Formats/budgets per platform; low-volume phone-speaker hierarchy check

### Anti-skip rules

1. State the filled defaults and every assumption up front; ask a
   question only when a required input has no safe default and guessing
   could lose data, spend currency, or copy protected design/audio.
2. Check a box only with evidence: `file:line`, a measured number
   (peak/RMS/centroid/seam/duration), a command/test output, or the
   produced artifact itself. "Done" with no evidence counts as unchecked.
3. `N/A` is allowed only for: Loop seam row only when no loops ship, stated. Every other unchecked box makes
   the result **INCOMPLETE** — say so in the first line.
4. **GATE:** Peak >-1 dBFS, limiter working constantly, loudness unmeasured, or MP3 loop shipped = FAIL/INCOMPLETE.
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

Individual sounds exist but together they clip, bury each other, or vary
wildly in volume; a music loop clicks; final assets need formats and
budgets. Mixing is balance decisions; mastering is making the whole
package consistent and safe at any playback volume.

## Gain staging

- Record/generate with headroom: peaks around −6 dBFS while working,
  final assets peak-normalized to **−1 dBFS** (×0.89) so codecs and
  engine resampling don't clip.
- One master bus with a limiter at −1 dBTP ceiling. If the limiter is
  working constantly, the mix is too loud — turn buses down, not up.
- Balance hierarchy (starting point, adjust by genre):
  dialogue/voice > gameplay-critical SFX (damage, pickup) > music >
  ambience > UI. UI should be *felt* more than heard.
- Match loudness across an SFX pack by meter against the class
  bands below (mandatory, numbers reported), then request the ear
  check at fixed monitor volume — never claim the ear check happened. Peak-normalizing every file to the
  same peak does **not** match perceived loudness — a click and an
  explosion at −1 dBFS peak differ by 15 dB perceived.

## Loudness targets

Games have no broadcast standard, but these ranges behave:

| Content | Integrated loudness guide |
|---|---|
| Music loops | −16 to −14 LUFS |
| Ambience beds | −24 to −20 LUFS |
| Prominent SFX (explosion, level-up) | peaks −3 to −1 dBFS, short |
| UI sounds | −24 to −18 LUFS, never startling |
| Voice/dialogue | −18 to −16 LUFS, consistent per line |

Mobile reality: players on phone speakers at 50% volume. If the mix
only works on headphones at full volume, it doesn't work. Check every
mix at low volume on a small speaker; the important cues must survive.

## EQ: carve, don't boost

- **High-pass almost everything** except kick/bass/sub: SFX at 80–120 Hz,
  music pads at 60 Hz. Rumble you can't hear still eats headroom.
- **Music vs SFX**: dip music 2–3 dB around 2–5 kHz (presence region)
  so SFX transients and voice cut through without turning music down.
- **Harshness** lives at 3–6 kHz (square waves, cymbals, laser saws):
  gentle shelf cut −2 dB tames fatigue over long sessions.
- **Mud** lives at 200–400 Hz: bass + pad + low strings stacking. Cut
  the pad, keep the bass.
- **Air** above 10 kHz: a little on music, almost none on looped
  ambience (hiss fatigue).

## Compression and limiting

- **Bus compression** (music, SFX): ratio 2:1–4:1, attack 10–30 ms
  (let transients through), release 100–250 ms, gain reduction 2–4 dB
  on peaks only. More than that pumps audibly.
- **Sidechain ducking**: music compressor keyed by dialogue/SFX bus,
  −4 to −8 dB reduction, release ~300 ms. In engines without sidechain
  (Roblox), fake it with scripted volume tweens (see roblox-audio).
- **Limiter** on master only, ceiling −1 dBTP, as safety — not as a
  loudness strategy.
- **Transient shaping** beats compression for SFX punch: shorten decay,
  emphasize first 30 ms.

## Sample-accurate loops

A clicking loop is a waveform discontinuity: the last sample doesn't
flow into the first.

1. Compose/render an integer number of bars at exact tempo. At 140 BPM,
   4 bars of 4/4 = 6.857142… s — render that many samples, not "about
   6.86 s". Compute: `samples = bars * 4 * 60 / BPM * sample_rate`.
2. Reverb/delay tails: render the loop twice, take the second pass —
   the tail from pass 1 wraps into the head of pass 2, seam disappears.
   Or crossfade head/tail over 10–50 ms at a zero crossing (works for
   pads/ambience, smears drums).
3. Zero-crossing trim for SFX one-shots; fade last 2–5 ms to zero.
4. **MP3 breaks loops**: encoder delay pads ~50 ms of silence at the
   head. Use OGG Vorbis (or WAV) for anything that loops. This single
   fact causes half of all "my loop has a gap" bugs.
5. Verify the seam by measurement (mandatory): seam jump
   |first-last| and head/tail RMS reported in numbers; looping 20×
   and listening is the user's ear check — request it, never claim it.

## Formats and budgets

| Format | Use | Notes |
|---|---|---|
| WAV 16-bit 44.1 kHz | Masters, short SFX in-engine | ~10 MB/min stereo; mono halves it |
| OGG Vorbis q5 (~160 kbps) | Music loops, ambience, long SFX | Gapless looping, small |
| OGG q3 (~112 kbps) | Mobile/web music | Audible on cymbals/strings, fine elsewhere |
| MP3 192 kbps | Non-looping stingers only | Encoder delay kills loops |
| Opus | Voice chat/dialogue files | Best speech quality per bit |

Budget starting points: SFX pack < 5 MB total for web/mobile,
< 20 MB desktop; music 1–3 MB per loop OGG; ambience similar.
Mono for positional SFX (engine spatializes anyway), stereo for
music/UI/ambience. Sample rate 44.1 kHz standard; 22.05 kHz acceptable
for retro SFX packs and halves size.

Conversion with ffmpeg:

```bash
# Music loop: OGG q5, trim to exact length first in the editor
ffmpeg -i loop_master.wav -c:a libvorbis -q:a 5 loop.ogg

# SFX pack: mono, peak-safe, 44.1k
ffmpeg -i in.wav -ac 1 -ar 44100 -af "loudnorm=I=-16:TP=-1" out.wav

# Check loudness of a file
ffmpeg -i file.ogg -af loudnorm=print_format=json -f null -
```

## Mastering chain (per package, not per file)

1. Balance buses (music/SFX/ambience/UI/voice) in a test scene with
   real gameplay, not solo.
2. Bus EQ carves (above), bus compression light.
3. Master limiter −1 dBTP.
4. Export, then loudness-check the *set*: play every SFX back-to-back
   at fixed volume; fix outliers, not averages.
5. Loop-seam check on every looping file.
6. Small-speaker + low-volume pass; headphone pass for detail.
7. Name, version, and archive masters separately from shipped files.

## Implemented chain (examples/mastering.py, v1.4.0)

The chain above is runnable, not just advice: `mastering.master()`
runs DC block -> high-pass -> EQ carves (mud 300 Hz, presence
3.5 kHz dip, air shelf) -> stereo-linked bus compressor (2:1,
block envelope, one gain for both channels so the image never
wobbles) -> loudness gain to an RMS target -> lookahead limiter
(ceiling -1 dBFS) and returns before/after peak/RMS/LUFS-approx/
crest + compressor gain reduction, so mastering is auditable.
Loudness is K-weighting-flavoured RMS — close enough to match a
pack against itself, NOT a certified BS.1770 meter.

Loop mastering: render the loop twice, master the double, keep
pass 2 (`adaptive_music.master_loop`) — filter/compressor state
at the seam then matches the state at the end, seam stays quiet
(measured seam jump <0.06, typically <0.025).

SFX gain staging (`sfx_pack.RMS_TARGETS` + `PEAK_CAPS`): RMS by
class (explosion -11, combat -12..-15, magic -14..-19, footsteps
-21, UI -20..-23.5, ambience beds -22.5..-24) with peak caps.
Peak-normalising everything to -1 dBFS is the shouting-match
pitfall below, automated. Beds sit under footsteps, never above:
at bed -20 vs steps -21 the bed masked the steps in-band.

## Checklist

- [ ] Peaks ≤ −1 dBFS, limiter only catching accidents
- [ ] Hierarchy audible: voice > key SFX > music > ambience > UI
- [ ] High-pass on everything that isn't sub content
- [ ] Music presence dip so SFX/voice cut through
- [ ] Loops sample-accurate, OGG/WAV not MP3, seam jump measured
- [ ] Pack loudness matched by meter vs class bands, outliers fixed; ear check requested
- [ ] Formats/budgets per platform; mono positional, stereo music
- [ ] Low-volume phone-speaker hierarchy checked by numbers; ear pass requested

## Pitfalls

- Mastering each file to maximum loudness independently — the pack
  becomes a shouting match and the engine limiter pumps.
- Reverb on everything at the same wet level: distance cues die.
  Near = dry/bright, far = wet/dark; bake that into variants or use
  engine effects by distance.
- Stereo widening on music that collapses in mono (phone speaker):
  check mono compatibility; mid/side balance conservative.
- Chasing LUFS numbers for 0.2 s SFX — integrated loudness is
  meaningless there; match by peak/RMS class band against reference
  sounds, then request the ear check.
- Exporting from a DAW with dithering/noise shaping on loops: the
  dither noise breaks the seam. Disable dither for loop renders.

## Concurrent mix balance (v1.8.0, measured)

Solo-balanced files still clip together: realistic stacks
(explosion+hit+sword+coin+step+click; fire+ice+lightning+shield)
peaked 1.62-2.00 (+4.2..+6.3 dBFS) at file level. The asserted
recipe (`mix_balance_report` in `examples/sfx_pack.py`, 6 scenes):

1. **Group gains** first (SFX 0.9, UI 0.55, Ambience 0.35 — same
   numbers as `RobloxMixing.luau` GROUP_VOLUMES; music 0.45).
2. **Priority ducking**: non-critical layers step back -3..-6 dB
   under a blast/critical cue; ambience ducks -6 dB under combat
   and under menus. Never turn the cue down to fit the stack.
3. **Master headroom -5 dB** for summing; lookahead limiter at
   -1 dBFS catches beyond-scene stacks only. Mixed scene peaks
   measured 0.18-0.86 after this recipe.
4. **Cue-masking SNR** asserted per critical cue in its identity
   band vs overlapping maskers at mixed levels: sustained cues
   clearly positive (notification +12 dB over rain, low-health
   +6.7 dB in 30-160 Hz, footstep +4.0 dB over wind), transient
   cues may read ~0 dB by energy and still cut by onset
   (coin -0.4 dB over explosion, click +0.6 dB over ducked rain).
   A cue failing masking gets ducking/band carve, not just gain.
5. **Spectral hygiene** before the limiter: infrasound <25 Hz
   and ultrasonic >16 kHz energy asserted per file (beds were
   40-55% infrasound; 30 Hz high-pass fixed it) — inaudible
   energy must not spend headroom or trigger gain reduction.

## True peak + loudness range (v1.9.0)

Sample peak lies: a waveform can peak BETWEEN samples
(inter-sample peak) and clip a DAC or lossy encoder while every
sample sits under the ceiling. `true_peak_db` in
`examples/mastering.py` oversamples 4x (FFT zero-padding);
`master()` trims to the ceiling on TRUE peak and reports the trim
(`true_peak_trim_db`), never silently. Proof case: a sine at
SR/4, 45 degrees off phase, reads -3.5 dB sample peak but -0.4 dB
true peak; mastering it hot needed a 2.21 dB true-peak trim the
sample limiter alone would have shipped clipping. Report
`loudness_range_db` (10th-95th percentile of 400 ms block RMS)
alongside RMS/LUFS-approx: a master can hit its loudness target
while pumping or sitting flat, and LRA is how you notice.

## Cue-first mix scenes (v2.0.0)

Two more asserted scenes: boss_intro (earth_rumble + boss_warning
over wind; cue SNR +7.4 dB in 80-700 Hz) and parry_counter
(sword + parry_clang + grapple over rain; parry SNR +12.5 dB in
1.5-8 kHz). Rule: every new critical cue ships with a scene where
it must cut through its realistic maskers at mixed levels, or it
is not done — solo loudness proves nothing.
