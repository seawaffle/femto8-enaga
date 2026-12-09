#!/usr/bin/env python3
"""Build femto8 for Enaga: femto8/src and port/ -> build/FEMTO8/APP.ENA.

    python3 -B tools/build_femto8.py [-o /media/card/ENAGA/APPS/FEMTO8/APP.ENA]

Enaga's own tools/build_app.py builds an app without a C library. femto8 needs a libc, so this script compiles and
links itself, with Enaga's compiler, object cache, app runtime, linker script, DSP library (for its float libm) and
package format, taken from an Enaga checkout or SDK, 0.6.0 or later ($ENAGA, default ../enaga), and newlib from
build/newlib (tools/build_newlib.sh). The app's name is enaga-app.json's.

Flags are build_app.py's where the hardware asks for them: far data, no frame over 16 KiB, no VLAs or alloca
(Enaga's interrupt entry uses the 16 KiB below the stack pointer). femto8 is compiled hosted (newlib's headers)
and without -Werror; port/ with -Wall -Wextra -Werror. --checks is build_app.py's, for port/ only.

Enaga's runtime defines malloc, free and the mem*/str* functions for apps without a libc. They are made local to
the runtime's object here, so that the rest of the app gets newlib's (one heap for malloc and realloc; word-wise
memcpy and memset).
"""
import argparse
import json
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
import objcache  # noqa: E402
import paths  # noqa: E402

NEWLIB = BUILD / "newlib" / "tic6x-elf"
SRC = ROOT / "femto8" / "src"
PORT = ROOT / "port"
OUT = BUILD / "FEMTO8"
APP = json.loads((ROOT / "enaga-app.json").read_text())["apps"][0]
NAME = APP["name"]

MACHINE = ["-march=c674x", "-mlittle-endian", "-O2", "-msdata=none", "-ffunction-sections", "-fdata-sections",
           "-fno-asynchronous-unwind-tables", "-fno-exceptions",
           "-Werror=frame-larger-than=16384", "-Werror=vla", "-Werror=alloca"]
INCLUDES = [f"-I{PORT / 'include'}", f"-I{PORT}", f"-isystem{NEWLIB / 'include'}",
            *(f"-I{SRC / d}" for d in (".", "data", "lua", "lodepng", "lexaloffle"))]
DEFINES = ["-DENAGA", "-DLODEPNG_NO_COMPILE_ENCODER", "-DLODEPNG_NO_COMPILE_DISK",
           "-DLODEPNG_NO_COMPILE_ANCILLARY_CHUNKS", "-DLODEPNG_NO_COLOR_CONVERT"]
FEMTO8_FLAGS = ["-std=gnu11", *MACHINE, "-Wno-unused-parameter", *DEFINES, *INCLUDES]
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


def compiler_identity():
    """The compiler proper (cc1), as tools/build_newlib.sh writes it to build/newlib/compiler.txt."""
    cc1 = Path(subprocess.run([str(build_app.GCC), "-print-prog-name=cc1"], capture_output=True, text=True,
                              check=True).stdout.strip()).stat()
    return f"{cc1.st_size} {int(cc1.st_mtime)}"


def compile_source(job):
    """src compiled into OUT/obj, unless Enaga's object cache says nothing it reads, nor the compiler, has changed."""
    src, flags, name = job
    compiler = build_app.GCC if src.suffix == ".c" else build_app.GXX
    obj = OUT / "obj" / f"{name or src.relative_to(ROOT).as_posix().replace('/', '_')}.o"
    try:
        return objcache.compile([compiler, *flags, "-c", "-o", obj, src], compiler, obj, OUT / "obj", "gcc")
    except subprocess.CalledProcessError:
        raise SystemExit(f"build: {Path(compiler).name} failed on {src}")


def default_carts(suffixes=(".p8", ".p8.png")):
    """The carts the emulator tools put on the card: carts/ (test carts) and carts-local/ (your own, not in git)."""
    folders = [ROOT / "carts", ROOT / "carts-local"]
    return sorted((p for d in folders if d.is_dir() for p in d.iterdir() if p.name.endswith(suffixes)),
                  key=lambda p: p.name)


def build(verbose=False, slow_draw=False, checks=False):
    """verbose: with the compiler's warnings on femto8's sources. checks: port/ checks the pointers it uses
    (build_app.py --checks), built in build/FEMTO8-checks. slow_draw: femto8's own drawing loops instead of the port's shorter paths (-DENAGA_SLOW_DRAW), built in
    build/FEMTO8-slow, for tools/test_draw.py."""
    global OUT
    femto8_flags = [*FEMTO8_FLAGS, *(["-Wall"] if verbose else [])]
    check_flags = build_app.CHECKS if checks else []
    if not (NEWLIB / "lib" / "libc.a").exists():
        raise SystemExit(f"build: no newlib in {NEWLIB}: run tools/build_newlib.sh")
    stamp = BUILD / "newlib" / "compiler.txt"
    if not stamp.exists() or stamp.read_text().strip() != compiler_identity():
        raise SystemExit("build: newlib was built by another compiler: run tools/build_newlib.sh again")
    OUT = BUILD / ("FEMTO8-checks" if checks else "FEMTO8-slow" if slow_draw else "FEMTO8")
    if slow_draw:
        femto8_flags.append("-DENAGA_SLOW_DRAW")
    (OUT / "obj").mkdir(parents=True, exist_ok=True)
    femto8 = [p for d in (".", "lua", "lodepng", "lexaloffle") for p in sorted((SRC / d).glob("*.c"))
              if p.name not in SKIP]
    cxxflags = [*build_app.CXXFLAGS, f"-I{PORT}", f"-I{SRC}", "-DENAGA"]
    jobs = ([(build_app.RUNTIME / "runtime.cpp", build_app.CXXFLAGS, "enaga.runtime.cpp"),
             (PORT / "platform.cpp", [*cxxflags, *check_flags], None)]
            + [(p, femto8_flags, None) for p in femto8]
            + [(p, [*PORT_FLAGS, *check_flags], None) for p in sorted(PORT.glob("*.c"))])
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        cached_runtime, *objs = pool.map(compile_source, jobs)
    runtime = OUT / "runtime.local.o"          # a copy: the cache's object stays as compiled
    runtime.write_bytes(cached_runtime.read_bytes())
    run([build_app.OBJCOPY, *(f"--localize-symbol={name}" for name in RUNTIME_LOCAL), runtime])

    elf = OUT / "app.elf"
    run([build_app.LD, "-EL", "-T", build_app.RUNTIME / "app.ld", "-nostdlib", "--gc-sections", "-u", "enaga_entry",
         "--no-warn-rwx-segments", "--orphan-handling=error", "-Map", OUT / "app.map", "-o", elf,
         runtime, *objs, build_app.dsp_library(),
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
    ap.add_argument("--slow-draw", action="store_true", help="femto8's own drawing loops (build/FEMTO8-slow)")
    ap.add_argument("--checks", action="store_true",
                    help="stop at a null or misaligned pointer in port/, naming the line (build/FEMTO8-checks)")
    ap.add_argument("-v", "--verbose", action="store_true", help="show compiler warnings in femto8's sources")
    args = ap.parse_args()
    b = build(args.verbose, args.slow_draw, args.checks)
    if args.output:
        args.output.write_bytes(b["package"].read_bytes())
    print(f"wrote {args.output or b['package']}: payload {b['payload_size']} bytes, bss {b['bss_size']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
