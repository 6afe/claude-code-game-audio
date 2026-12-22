#!/usr/bin/env python3
"""Decoded-PCM band-power gate for the shipped soundlab cues.

Why this exists: the 2.1.0/2.2.0 docs claimed the shipped explosion
failed the fixture gate ">=10% power at 250-4000 Hz" with ~3.8%.
That was a band-index misread of audio.json: band_percent is
[0-60, 60-250, 250-1000, 1k-4k, 4k-12k, 12k-24k], so 250-4000 Hz is
16.217 + 3.058 = 19.275%, not 3.058 + 0.788. This gate recomputes
band power from the decoded WAV bytes (never from a hand-copied
table) so the misread cannot recur, and it must FAIL on a
low-passed negative control.

  python3 band_gate.py [--strict]

Gates (fixture-specific, from skills/phoenix-soundlab):
  click     > 50% power at 1-4 kHz
  hit       > 15% power at 250-4000 Hz
  explosion >= 10% power at 250-4000 Hz (phone must carry size)
  roar      >= 10% power at 250-4000 Hz
Plus hygiene on every cue: finite, unclipped, |DC| < 0.001.
Honest scope: spectral measurement of decoded PCM only. Nothing
here was auditioned; a pass does not certify the sound design.
"""
import sys, wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
AUDIO = HERE / "phoenix_audio"
BANDS = [(0, 60), (60, 250), (250, 1000), (1000, 4000),
         (4000, 12000), (12000, 24001)]
GATES = {  # cue -> (lo_hz, hi_hz, min_percent, strict_greater)
    "click": (1000, 4000, 50.0, True),
    "hit": (250, 4000, 15.0, True),
    "explosion": (250, 4000, 10.0, False),
    "roar": (250, 4000, 10.0, False),
}


def read_wav(path):
    with wave.open(str(path), "rb") as f:
        sr, ch, n = f.getframerate(), f.getnchannels(), f.getnframes()
        raw = np.frombuffer(f.readframes(n), dtype="<i2").astype(float) / 32768
    return sr, raw.reshape(-1, ch).mean(axis=1)


def band_percent(x, sr):
    f = np.fft.rfftfreq(len(x), 1 / sr)
    e = np.abs(np.fft.rfft(x)) ** 2
    total = e.sum()
    return [100 * e[(f >= a) & (f < b)].sum() / total for a, b in BANDS]


def power_between(x, sr, lo, hi):
    f = np.fft.rfftfreq(len(x), 1 / sr)
    e = np.abs(np.fft.rfft(x)) ** 2
    return 100 * e[(f >= lo) & (f < hi)].sum() / e.sum()


def check(name, x, sr):
    lo, hi, floor, strict = GATES[name]
    pct = power_between(x, sr, lo, hi)
    ok = pct > floor if strict else pct >= floor
    hygiene = (np.all(np.isfinite(x)) and np.abs(x).max() < 1.0
               and abs(float(x.mean())) < 0.001)
    bands = band_percent(x, sr)
    print(f"{name:9s} {lo}-{hi}Hz={pct:6.2f}% (floor {'>' if strict else '>='}"
          f"{floor:g}%) bands={[round(b, 2) for b in bands]} "
          f"hygiene={'ok' if hygiene else 'BAD'} -> {'PASS' if ok and hygiene else 'FAIL'}")
    return ok and hygiene


def main():
    results = {}
    for name in GATES:
        sr, x = read_wav(AUDIO / f"{name}.wav")
        results[name] = check(name, x, sr)
    # Negative control: explosion with everything above 250 Hz removed
    # (FFT brick-wall, offline only) MUST fail the phone-band gate.
    sr, x = read_wav(AUDIO / "explosion.wav")
    spec = np.fft.rfft(x)
    spec[np.fft.rfftfreq(len(x), 1 / sr) >= 250] = 0
    control = np.fft.irfft(spec, len(x))
    control_ok = check("explosion", control, sr)
    print(f"negative control (explosion low-passed <250Hz): "
          f"{'FAIL (expected)' if not control_ok else 'PASS?! gate is broken'}")
    ok = all(results.values()) and not control_ok
    print("band gate:", "ALL PASS + control correctly FAILS" if ok else "FAILURES PRESENT")
    if "--strict" in sys.argv and not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
