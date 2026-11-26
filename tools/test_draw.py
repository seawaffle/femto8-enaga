#!/usr/bin/env python3
"""Checks the port's shorter drawing paths against femto8's own loops, on the emulator.

    python3 -B tools/test_draw.py

Runs tests/drawtest.p8 (fixed scenes, the next on each press of O) in the normal build and in the --slow-draw build
(-DENAGA_SLOW_DRAW: femto8's loops over pixel_set), presses through the scenes, takes the screen of each and compares.
The screens are kept in build/test_draw/fast and build/test_draw/slow. Takes a few minutes.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CART = ROOT / "tests" / "drawtest.p8"
OUT = ROOT / "build" / "test_draw"
FIRST_MS, SCENE_MS = 4500, 1200             # the cart starts about 3.2 s after power-on; a scene a press


def main():
    scenes = len(re.findall(r"^ function\(\)", CART.read_text(), re.M))
    shots = [FIRST_MS + i * SCENE_MS for i in range(scenes)]
    for kind in ("fast", "slow"):
        command = [sys.executable, "-B", str(ROOT / "tools" / "run_emulator.py"), "--cart", str(CART),
                   "--key", "down@2500", "--key", "ok@2900", "--ms", str(shots[-1] + 200), "--out", str(OUT / kind),
                   *(arg for ms in shots[:-1] for arg in ("--key", f"f7@{ms + 200}")),
                   *(arg for ms in shots for arg in ("--shot", str(ms))), *(["--slow-draw"] if kind == "slow" else [])]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode:
            sys.stderr.write(result.stdout + result.stderr)
            return 2
    different = [i + 1 for i, ms in enumerate(shots)
                 if (OUT / "fast" / f"shot-{ms}.png").read_bytes() != (OUT / "slow" / f"shot-{ms}.png").read_bytes()]
    blank = len({(OUT / "fast" / f"shot-{ms}.png").read_bytes() for ms in shots}) < scenes
    if different or blank:
        print(f"FAILED: scenes that differ: {different}" + ("; some scenes show the same screen" if blank else ""))
        return 1
    print(f"ok: {scenes} scenes, the same screens from both builds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
