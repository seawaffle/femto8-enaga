#!/usr/bin/env python3
"""Run femto8 for Enaga in the SmplTrek emulator's web panel (live display, keys, pads and audio).

    python3 -B tools/run_panel.py [--cart FILE ...] [--card-mib N] [-- panel options]

Builds the app and Enaga's firmware, writes a card image (build/panel/card.img) with the app and the carts
(*.p8 and *.p8.png in ./carts and ./carts-local unless --cart names others) in /FEMTO8, and starts the emulator's panel, stock_ui.py
($ENAGA_EMULATOR, default ../smpltrek-re/emulator). Open the address it prints (default http://127.0.0.1:8766)
and press Enable audio. Ctrl-C stops it. Options after -- go to the panel, e.g. `-- --port 8770`.
"""
import argparse
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("ENAGA_EMULATOR", str(ROOT.parent / "smpltrek-re" / "emulator"))
sys.path.insert(0, str(ROOT / "tools"))
import build_femto8 as build  # noqa: E402  (sets ENAGA_BUILD and Enaga's tools path)
import card  # noqa: E402  (Enaga's tools/card.py)
import paths  # noqa: E402  (Enaga's tools/paths.py)

WORK = ROOT / "build" / "panel"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cart", action="append", default=[], type=Path)
    ap.add_argument("--card-mib", type=int, default=64, help="card size: a power of two, 2-1024 MiB")
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args, panel_args = ap.parse_args(argv[:split]), argv[split + 1:]
    paths.use_emulator()

    # The emulator has its own `build` module; load the firmware's by path under a distinct name.
    spec = importlib.util.spec_from_file_location("enaga_firmware_build", build.ENAGA / "firmware" / "build.py")
    firmware_build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(firmware_build)
    firmware = firmware_build.build()

    package = build.build()["package"]
    carts = args.cart or build.default_carts()
    files = {"/ENAGA/APPS/FEMTO8/APP.ENA": package, **{f"/FEMTO8/{c.name}": c for c in carts}}
    image = card.make(WORK / "card.img", args.card_mib, "fat", files)
    print(f"firmware {firmware['image_path']}, card {image}, {len(carts)} carts")
    command = [sys.executable, "-B", str(paths.EMULATOR / "stock_ui.py"),
               "--firmware", str(firmware["image_path"]), "--card", str(image), *panel_args]
    try:
        return subprocess.call(command)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
