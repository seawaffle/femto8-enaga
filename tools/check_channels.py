#!/usr/bin/env python3
"""Checks what a computer records from a cart over USB, on the emulator: the four sound channels and the PCM apart.

    python3 -B tools/check_channels.py

Plays carts/welcome.p8 (a tune on all four channels), then carts/pcmtest.p8 (PCM alone), while the emulator's USB host
records the unit's 18-channel Multitrack device. Outs 1-5 must add up to Main, frame by frame and to a unit of the 16
bits, and the channels a cart plays on must sound while the others are silent. Then the same carts with nothing
recording, to show what the Outs cost the audio callback.
"""
import array
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("ENAGA_EMULATOR", str(ROOT.parent / "smpltrek-re" / "emulator"))
sys.path.insert(0, str(ROOT / "tools"))
import build_femto8 as build  # noqa: E402  (sets ENAGA_BUILD and Enaga's tools path)
import emulate as enaga_emulate  # noqa: E402  (Enaga's tools/emulate.py)

MS = enaga_emulate.MS
DOWN, OK, F7 = 25, 23, 21
MULTITRACK, ENDPOINT, CHANNELS = 5, 0x84, 18        # Enaga's USB interface with all channels (firmware/usb)
CARTS = {"welcome.p8": {1, 2, 3, 4}, "pcmtest.p8": {5}}     # the Outs each plays on


def record(package, cart, usb, ms=3000):
    """(the 18 channels, the audio callback's average load per mille); no channels without usb."""
    files = {"/ENAGA/APPS/FEMTO8/APP.ENA": package, f"/FEMTO8/{cart}": ROOT / "carts" / cart}
    with enaga_emulate.Emulation(card_files=files, card_mib=16) as emu:
        def run(ms):
            error = emu.run(ms * MS)["error"]
            if error:
                raise SystemExit(f"{cart}: {error}")

        def press(key):
            emu.key(key, True)
            run(60)
            emu.key(key, False)
            run(340)

        run(1000)
        if usb:
            emu.cpu.usb_attach()
            emu.cpu.usb_enumerate()
        run(1500)
        if usb:
            assert emu.cpu.usb_set_interface(MULTITRACK, 1)["status"] == "ok"
            emu.cpu.usb_iso_stream_in(ENDPOINT, 8 * (ms + 3000), wait=False)     # a packet each 125 us
        for key in (DOWN, OK):
            press(key)
        run(1000)
        press(F7)                                       # pcmtest.p8 starts its sound on O
        if usb:
            emu.cpu.usb_iso_collect(ENDPOINT)
        run(ms)
        data = b"".join(bytes(r["data"]) for r in emu.cpu.usb_iso_collect(ENDPOINT)) if usb else b""
        load = (emu.word("audio_cycles_smooth") >> 8) * 1000 / enaga_emulate.BLOCK_CYCLES
        status = emu.report()["app_status"]
        if status != "APP RUNNING":
            raise SystemExit(f"{cart}: {status}")
    samples = array.array("h", data[:len(data) // (2 * CHANNELS) * 2 * CHANNELS])
    return [samples[i::CHANNELS] for i in range(CHANNELS)], load


def main():
    package, failed = build.build()["package"], False
    for cart, playing in CARTS.items():
        channels, load = record(package, cart, usb=True)
        _, quiet = record(package, cart, usb=False)
        main_left, outs = channels[0], [channels[2 * k] for k in range(1, 9)]
        off = max((abs(m - sum(s)) for m, *s in zip(main_left, *outs)), default=None)
        peaks = {k + 1: max(map(abs, out), default=0) for k, out in enumerate(outs)}
        heard = {k for k, peak in peaks.items() if peak}
        ok = bool(main_left) and off <= 1 and heard == playing and channels[0::2] == channels[1::2]
        failed |= not ok
        print(f"{'ok' if ok else 'FAILED'}: {cart}: {len(main_left)} frames, Main and the sum of the Outs at most {off} "
              f"apart, peaks {peaks}, audio load {load / 10:.1f}% recording, {quiet / 10:.1f}% not")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
