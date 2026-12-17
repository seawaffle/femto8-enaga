#!/usr/bin/env python3
"""Run femto8 for Enaga on the SmplTrek emulator ($ENAGA_EMULATOR, default ../smpltrek-re/emulator).

    python3 -B tools/run_emulator.py [--ms 3000] [--key KEY@MS ...] [--shot MS ...] [--cart FILE ...]

Builds the app (tools/build_femto8.py), puts it and the carts (*.p8 in carts/ and carts-local/ unless --cart) in /FEMTO8 on a card image, boots
Enaga's firmware and runs for --ms milliseconds of the unit's time. --key presses an Enaga key (its number in
<enaga/abi.h>, or up/down/left/right/ok/clr/f5) at a time, for 60 ms. --shot saves the screen at a time as
build/emulate/shot-<ms>.png; the last screen is always saved as build/emulate/frame.png, the sound as audio.wav.
Prints Enaga's log and state: the frames a second femto8 made and how many reached the screen.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("ENAGA_EMULATOR", str(ROOT.parent / "smpltrek-re" / "emulator"))
sys.path.insert(0, str(ROOT / "tools"))
import build_femto8 as build  # noqa: E402  (sets ENAGA_BUILD and Enaga's tools path)
import emulate as enaga_emulate  # noqa: E402  (Enaga's tools/emulate.py)

MS = enaga_emulate.MS
KEYS = dict(up=17, right=18, left=24, down=25, ok=23, clr=30, f5=22, f7=21, f8=28)
OUT = ROOT / "build" / "emulate"


def print_profile(profile, app_symbols, firmware_symbols, rows=30):
    """The sampled program counters by function: the app's symbols, then the firmware's."""
    import bisect
    table = sorted((address, name) for name, address in {**firmware_symbols, **app_symbols}.items())
    addresses = [address for address, _ in table]
    counts = {}
    for row in profile["pcs"]:
        i = bisect.bisect_right(addresses, row["pc"]) - 1
        name = table[i][1] if i >= 0 else hex(row["pc"])
        counts[name] = counts.get(name, 0) + row["samples"]
    total = sum(counts.values()) or 1
    print(f"profile: {total} samples")
    for name, n in sorted(counts.items(), key=lambda item: -item[1])[:rows]:
        print(f"  {n * 100 / total:5.1f}%  {name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ms", type=int, default=3000)
    ap.add_argument("--key", action="append", default=[], metavar="KEY@MS")
    ap.add_argument("--shot", action="append", default=[], type=int, metavar="MS")
    ap.add_argument("--cart", action="append", default=[], type=Path)
    ap.add_argument("--profile", type=int, metavar="MS",
                    help="from this time on, sample where the processor is; prints the functions with most samples")
    ap.add_argument("--slow-draw", action="store_true", help="the build with femto8's own drawing loops")
    ap.add_argument("--out", type=Path, default=OUT, help="where the screens and the sound go (build/emulate)")
    ap.add_argument("--get", action="append", default=[], metavar="CARD_PATH",
                    help="after the run, say what this file on the card holds and save it under build/emulate/card/")
    ap.add_argument("--hold", type=int, default=60, help="how long a --key is held, ms")
    args = ap.parse_args()
    built = build.build(slow_draw=args.slow_draw)
    out = args.out
    package = built["package"]
    carts = args.cart or build.default_carts((".p8",))
    files = {"/ENAGA/APPS/FEMTO8/APP.ENA": package, **{f"/FEMTO8/{c.name}": c for c in carts}}
    events = [(ms, "shot", None) for ms in args.shot]
    if args.profile is not None:
        events.append((args.profile, "profile", None))
    for item in args.key:
        key, at = item.split("@")
        key = KEYS[key] if key in KEYS else int(key, 0)
        events += [(int(at), "key", (key, True)), (int(at) + args.hold, "key", (key, False))]
    out.mkdir(parents=True, exist_ok=True)
    symbols = build.build_app.symbols(built["elf"])

    def word(emu, name):                        # a 32-bit variable of the app
        return int.from_bytes(emu.cpu.read(symbols[name], 4), "little")

    marks = []                                  # (ms, femto8's frames, ms slept, frames shown) at each event
    with enaga_emulate.Emulation(card_files=files, card_mib=16, keep_audio=True) as emu:
        from display import png             # the emulator's module, importable once Emulation has its path
        now, result = 0, None
        for at, kind, data in sorted(events, key=lambda e: e[0]) + [(args.ms, None, None)]:
            if at > now:
                result = emu.run((at - now) * MS)
                now = at
                marks.append((now, word(emu, "m_frames"), word(emu, "enaga_idle_ms"), word(emu, "enaga_shown_frames")))
                if result["error"]:
                    break
            if kind == "key":
                emu.key(*data)
            elif kind == "profile":
                emu.cpu.profile_guest(1009)
            elif kind == "shot":
                (out / f"shot-{at}.png").write_bytes(png(emu.cpu.oled_frame()[0]))
        report = emu.report()
        (out / "frame.png").write_bytes(png(emu.cpu.oled_frame()[0]))
        wav, _ = emu.audio_wav()
        if wav:
            (out / "audio.wav").write_bytes(wav)
        print(json.dumps({k: report[k] for k in ("app_status", "app_name", "crash_reason", "audio_overruns",
                                                 "audio_cycles_peak", "log")}, indent=1))
        for (ms0, frames0, idle0, shown0), (ms1, frames1, idle1, shown1) in zip(marks, marks[1:]):
            if ms1 - ms0 >= 500 and frames1 >= frames0:
                print(f"{ms0:6d}-{ms1:6d} ms: {(frames1 - frames0) * 1000 / (ms1 - ms0):5.1f} frames a second, "
                      f"{(shown1 - shown0) * 1000 / (ms1 - ms0):5.1f} shown, "
                      f"{100 - (idle1 - idle0) * 100 / (ms1 - ms0):3.0f}% of the time busy")
        print(f"cart rate {word(emu, 'm_fps')}, audio peak {report['audio_cycles_peak'] / 4960:.1f}% of a block, "
              f"longest run without a yield {word(emu, 'enaga_longest_run_ms')} ms (the watchdog allows 1000)")
        if args.profile is not None:
            print_profile(emu.cpu.guest_profile(), symbols, emu.names)
        for path in args.get:
            data = emu.card_file(path)
            if data is None:
                print(f"{path}: not on the card")
            else:
                local = out / "card" / path.lstrip("/")
                local.parent.mkdir(parents=True, exist_ok=True)
                local.write_bytes(data)
                print(f"{path}: {len(data)} bytes, starts {data[:16].hex()}")
        print(f"run: {result}")
        return 1 if result and result["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
