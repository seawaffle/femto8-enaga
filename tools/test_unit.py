#!/usr/bin/env python3
"""Runs tests/unit/ on a unit over USB, with Enaga's tools/unit_test.py (an Enaga checkout, not the SDK).

    python3 -B tools/test_unit.py                # on the unit (needs python-rtmidi)
    python3 -B tools/test_unit.py --emulator     # the same script on the emulator

Builds the release files into build/unit first. The transcript and the screens go to build/unit/results. On a unit it
installs the app as FEMTO8 and writes CARTS/welcome.p8 in its data folder. Other options go to unit_test.py.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("ENAGA_EMULATOR", str(ROOT.parent / "smpltrek-re" / "emulator"))
sys.path.insert(0, str(ROOT / "tools"))
import release  # noqa: E402  (sets ENAGA_BUILD and Enaga's tools path)
import unit_test  # noqa: E402  (Enaga's)

if __name__ == "__main__":
    packages = ROOT / "build" / "unit"
    release.make(packages)
    sys.exit(unit_test.main(["--scripts", str(ROOT / "tests" / "unit"), "--packages", str(packages),
                             "--out", str(packages / "results"), *sys.argv[1:]]))
