# game-audio · 2.1.0 → 2.2.0

Restored missing local production examples and the PhoenixSuite synth, then regenerated its WAVs. Work took place in an isolated copy. No publishing or installation was performed.

## Test this first

Play click, hit and roar from examples/phoenix_audio, then adaptive.wav at 4, 8, 16 and 20 seconds. Test repeated hits and voice masking over the music in engine. Use python examples/audition.py NEW to regenerate all outputs.

## Implementation

Added two moving formant bands and an opening jaw envelope to the procedural roar. Removed DC before normalizing effects. Added audition.py to read decoded WAVs and check format, loudness proxies, onset, spectrum, seams, summed stems and a phase-locked 24-second adaptive render. The demonstration transitions on bar boundaries with 125 ms gain changes.

The updated skill, commands and agent require an evidence table. Run python scripts/evidence_gate.py --self-test to verify that missing, blank, rejected and altered evidence fails. A digest protects against stale files. It cannot authenticate a person's visual judgment.

## Results and limits

10/10 decoded signals passed the numerical gates. The roar lasts 1.85 s and measured −7.001 dBFS peak, 325 Hz spectral centroid and 60.847% of power from 60–250 Hz. The adaptive demonstration is 1,152,000 samples at 48 kHz. Four state windows and five defective controls passed their expected checks. Listening quality, codec changes and in-game mix remain unscored.

Claude Code accepted the manifest locally. Listing warnings about icons, licenses or private metadata do not prove installation or privacy. Keep this project local. Validation transcripts are in evidence. Earlier measurements quoted in inherited notes are historical.

## Changed paths

The list compares this build with the restored working baseline. Generated evidence is tracked separately in the archive digest list.

- .claude-plugin/marketplace.json
- .claude-plugin/plugin.json
- agents/composer.md
- agents/sound-designer.md
- CHANGELOG.md
- commands/adaptive.md
- commands/audio-audit.md
- commands/ost.md
- commands/sfx.md
- examples/audition.py
- examples/phoenix_audio/adaptive.wav
- examples/phoenix_audio/audio.json
- examples/phoenix_audio/click.wav
- examples/phoenix_audio/decoded.json
- examples/phoenix_audio/explosion.wav
- examples/phoenix_audio/hit.wav
- examples/phoenix_audio/magic.wav
- examples/phoenix_audio/roar.wav
- examples/soundlab.py
- README.md
- scripts/evidence_gate.py
- skills/adaptive-music-system/SKILL.md
- skills/audio-mixing-mastering/SKILL.md
- skills/creature-vocalizations/SKILL.md
- skills/game-sfx-synthesis/SKILL.md
- skills/phoenix-soundlab/SKILL.md
