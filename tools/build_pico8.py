#!/usr/bin/env python3
"""Build femto8 for Enaga: femto8/src and port/ -> build/PICO8/APP.ENA.

    python3 -B tools/build_pico8.py [-o /media/card/ENAGA/APPS/PICO8/APP.ENA]

Enaga's own tools/build_app.py builds one flat folder without a C library. femto8 has subfolders and needs a libc,
so this script compiles and links itself, with Enaga's compiler, app runtime, linker script, DSP library (for its
float libm) and package format, taken from the Enaga checkout ($ENAGA, default ../enaga), and newlib from
build/newlib (tools/build_newlib.sh).

Flags are build_app.py's where the hardware asks for them: far data, no frame over 16 KiB, no VLAs or alloca
(Enaga's interrupt entry uses the 16 KiB below the stack pointer). femto8 is compiled hosted (newlib's headers)
and without -Werror; port/ with -Wall -Wextra -Werror.

Enaga's runtime defines malloc, free and the mem*/str* functions for apps without a libc. They are made local to
the runtime's object here, so that the rest of the app gets newlib's (one heap for malloc and realloc; word-wise
memcpy and memset).
"""
import argparse
import os
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENAGA = Path(os.environ.get("ENAGA", ROOT.parent / "enaga")).resolve()
BUILD = ROOT / "build"
os.environ.setdefault("ENAGA_BUILD", str(BUILD / "enaga"))      # Enaga's tools build here, not in its checkout
sys.path.insert(0, str(ENAGA / "tools"))
import build_app  # noqa: E402
import paths  # noqa: E402

NEWLIB = BUILD / "newlib" / "tic6x-elf"
SRC = ROOT / "femto8" / "src"
PORT = ROOT / "port"
OUT = BUILD / "PICO8"
NAME = "PICO-8"

MACHINE = ["-march=c674x", "-mlittle-endian", "-O2", "-msdata=none", "-ffunction-sections", "-fdata-sections",
           "-fno-asynchronous-unwind-tables", "-fno-exceptions",
           "-Werror=frame-larger-than=16384", "-Werror=vla", "-Werror=alloca"]
INCLUDES = [f"-I{PORT / 'include'}", f"-I{PORT}", f"-isystem{NEWLIB / 'include'}",
            *(f"-I{SRC / d}" for d in (".", "data", "lua", "lodepng", "lexaloffle"))]
DEFINES = ["-DENAGA", "-DLODEPNG_NO_COMPILE_ENCODER", "-DLODEPNG_NO_COMPILE_DISK",
           "-DLODEPNG_NO_COMPILE_ANCILLARY_CHUNKS", "-DLODEPNG_NO_COLOR_CONVERT"]
FEMTO8_FLAGS = ["-std=gnu11", *MACHINE, "-Wall", "-Wno-unused-parameter", *DEFINES, *INCLUDES]
PORT_FLAGS = ["-std=gnu11", *MACHINE, "-Wall", "-Wextra", "-Werror", *DEFINES, *INCLUDES]
RUNTIME_LOCAL = ["malloc", "free", "memcpy", "memmove", "memset", "memcmp", "strlen", "strcmp", "strncmp",
                 "strchr", "strrchr", "abort"]
SKIP = {"main.c",           # port/main.c instead
        "ltests.c"}         # Lua's internal tests


def run(args):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if result.returncode:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(f"build: {Path(str(args[0])).name} failed on {args[-1]}")
    return result.stderr


def compile_c(job):
    src, flags = job
    obj = OUT / "obj" / (src.relative_to(ROOT).as_posix().replace("/", "_") + ".o")
    inputs = [src, Path(__file__), *HEADERS]
    if obj.exists() and obj.stat().st_mtime >= max(p.stat().st_mtime for p in inputs):
        return obj, ""
    return obj, run([build_app.GCC, *flags, "-c", "-o", obj, src])


def default_carts(suffixes=(".p8", ".p8.png")):
    """The carts the emulator tools put on the card: carts/ (test carts) and carts-local/ (your own, not in git)."""
    folders = [ROOT / "carts", ROOT / "carts-local"]
    return sorted((p for d in folders if d.is_dir() for p in d.iterdir() if p.name.endswith(suffixes)),
                  key=lambda p: p.name)


def build(verbose=False, slow_draw=False):
    """slow_draw: femto8's own drawing loops instead of the port's shorter paths (-DENAGA_SLOW_DRAW), built in
    build/PICO8-slow, for tools/test_draw.py."""
    global OUT, FEMTO8_FLAGS
    if not (NEWLIB / "lib" / "libc.a").exists():
        raise SystemExit(f"build: no newlib in {NEWLIB}: run tools/build_newlib.sh")
    if slow_draw:
        OUT = BUILD / "PICO8-slow"
        FEMTO8_FLAGS = [*FEMTO8_FLAGS, "-DENAGA_SLOW_DRAW"]
    (OUT / "obj").mkdir(parents=True, exist_ok=True)
    global HEADERS
    HEADERS = [*SRC.rglob("*.h"), *PORT.rglob("*.h")]
    femto8 = [p for d in (".", "lua", "lodepng", "lexaloffle") for p in sorted((SRC / d).glob("*.c"))
              if p.name not in SKIP]
    jobs = [(p, FEMTO8_FLAGS) for p in femto8] + [(p, PORT_FLAGS) for p in sorted(PORT.glob("*.c"))]
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        compiled = list(pool.map(compile_c, jobs))
    if verbose:
        for _, warnings in compiled:
            sys.stderr.write(warnings)
    objs = [obj for obj, _ in compiled]

    platform = OUT / "obj" / "port_platform.cpp.o"
    run([build_app.GXX, *build_app.CXXFLAGS, f"-I{PORT}", "-c", "-o", platform, PORT / "platform.cpp"])
    runtime = OUT / "obj" / "enaga.runtime.cpp.o"
    run([build_app.GXX, *build_app.CXXFLAGS, "-c", "-o", runtime, build_app.RUNTIME / "runtime.cpp"])
    run([build_app.OBJCOPY, *(f"--localize-symbol={name}" for name in RUNTIME_LOCAL), runtime])

    elf = OUT / "app.elf"
    run([build_app.LD, "-EL", "-T", build_app.RUNTIME / "app.ld", "-nostdlib", "--gc-sections", "-u", "enaga_entry",
         "--no-warn-rwx-segments", "--orphan-handling=error", "-Map", OUT / "app.map", "-o", elf,
         platform, runtime, *objs, build_app.dsp_library(),
         "--start-group", NEWLIB / "lib" / "libc.a", NEWLIB / "lib" / "libm.a", paths.libgcc(), "--end-group"])
    undefined = subprocess.run([str(build_app.NM), "-u", str(elf)], capture_output=True, text=True,
                               check=True).stdout.split()
    if undefined:
        raise SystemExit("build: undefined symbols: " + " ".join(sorted(set(undefined) - {"U"})))
    raw = OUT / "app.raw"
    run([build_app.OBJCOPY, "-O", "binary", "-j", ".text", "-j", ".rodata", "-j", ".init_array", "-j", ".data",
         elf, raw])
    payload = raw.read_bytes()
    sym = build_app.symbols(elf)
    base = build_app.BASE
    if not base + len(payload) <= sym["__bss_start"] <= sym["__bss_end"] <= build_app.LIMIT:
        raise SystemExit("build: bss does not follow the payload inside the app window")
    bss = sym["__bss_end"] - (base + len(payload))
    icon_file = PORT / "icon.txt"
    icon = build_app.read_icon(icon_file) if icon_file.exists() else b""
    header = build_app.HEADER.pack(build_app.MAGIC, build_app.HEADER.size, build_app.ABI_VERSION, base, len(payload),
                                   bss, sym["enaga_entry"] - base, zlib.crc32(payload) & 0xFFFFFFFF, 1,
                                   build_app.FLAG_ICON if icon else 0, NAME.encode("ascii"))
    package = OUT / "APP.ENA"
    package.write_bytes(header + payload + icon)
    return {"package": package, "elf": elf, "payload_size": len(payload), "bss_size": bss}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", "--output", type=Path, help="also copy the package here")
    ap.add_argument("--slow-draw", action="store_true", help="femto8's own drawing loops (build/PICO8-slow)")
    ap.add_argument("-v", "--verbose", action="store_true", help="show compiler warnings in femto8's sources")
    args = ap.parse_args()
    b = build(args.verbose, args.slow_draw)
    if args.output:
        args.output.write_bytes(b["package"].read_bytes())
    print(f"wrote {args.output or b['package']}: payload {b['payload_size']} bytes, bss {b['bss_size']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
