# Contributing

Thanks for helping improve game-audio.

## Ground rules

- Skills must stay concrete: real code, real numbers (frequencies, dB,
  milliseconds), pitfalls, and a checklist. No vibes-only advice.
- Examples must run with the Python standard library only (no pip
  installs) and produce verifiable output. If you add an example, run it
  and include the output stats in your PR description.
- Keep generated binaries small (< 500 KB total in `examples/output/`).
- Honest scope: don't claim procedural synthesis replaces recorded
  audio. Document limits where they exist.
- Roblox guidance must respect asset ownership/moderation rules — no
  advice that depends on using audio you don't have rights to.

## Before submitting

```bash
node scripts/validate.mjs
python3 examples/sfx_pack.py
python3 examples/midi_loop.py
```

All three must pass/run clean. Update `CHANGELOG.md` with your change.
