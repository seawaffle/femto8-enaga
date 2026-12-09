#!/usr/bin/env bash
# Builds newlib (libc and libm) for Enaga apps into ./build/newlib, with Enaga's GCC for tic6x-elf
# ($ENAGA_TOOLCHAIN, or $ENAGA/tools/tic6x). Enaga apps get no C library; femto8 and its Lua need one
# (setjmp, stdio, strtod, qsort, ...). The system calls underneath are in port/syscalls.c.
#
# Flags as Enaga's tools/build_app.py compiles apps: far data (an app has no data page pointer), no unwind
# tables (an app cannot link the unwinder). -Wframe-larger-than reports frames over the 16 KiB that Enaga's
# interrupt entry leaves below the stack pointer; check make.log for it after a build.
# Built again from the start when the compiler isn't the one it was built with (build/newlib/compiler.txt, which
# tools/build_femto8.py checks too): Enaga's releases fix code generation in GCC's C6x back end.
# Needs curl, tar, make. Takes a few minutes.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
ENAGA="${ENAGA:-$ROOT/../enaga}"
TOOLCHAIN="${ENAGA_TOOLCHAIN:-$ENAGA/tools/tic6x}"
VER="${NEWLIB_VERSION:-4.4.0.20231231}"
WORK="$ROOT/build/newlib-src"
PREFIX="$ROOT/build/newlib"
[ -x "$TOOLCHAIN/bin/tic6x-elf-gcc" ] || { echo "no tic6x-elf-gcc in $TOOLCHAIN/bin" >&2; exit 1; }
export PATH="$TOOLCHAIN/bin:$PATH"
COMPILER="$(stat -L -c '%s %Y' "$(tic6x-elf-gcc -print-prog-name=cc1)")"     # as build_femto8.py's compiler_identity
[ "$(cat "$PREFIX/compiler.txt" 2> /dev/null)" = "$COMPILER" ] || rm -rf "$WORK/obj" "$PREFIX"
mkdir -p "$WORK" && cd "$WORK"
[ -f newlib.tar.gz ] || curl -sSL -o newlib.tar.gz "https://sourceware.org/pub/newlib/newlib-$VER.tar.gz"
[ -d "newlib-$VER" ] || tar xf newlib.tar.gz
FLAGS="-march=c674x -mlittle-endian -O2 -msdata=none -ffunction-sections -fdata-sections"
FLAGS="$FLAGS -fno-asynchronous-unwind-tables -fno-unwind-tables -fno-exceptions -Wframe-larger-than=16384"
mkdir -p obj && cd obj
if [ ! -f Makefile ]; then
  "../newlib-$VER/configure" --target=tic6x-elf --prefix="$PREFIX" \
    --disable-multilib --disable-nls --disable-libgloss --disable-newlib-supplied-syscalls \
    --enable-newlib-io-c99-formats --disable-newlib-wide-orient --disable-newlib-mb \
    --enable-newlib-global-atexit --disable-newlib-atexit-dynamic-alloc \
    CFLAGS_FOR_TARGET="$FLAGS" > configure.log 2>&1
fi
make -j"$(nproc)" MAKEINFO=true all-target-newlib > make.log 2>&1
make MAKEINFO=true install-target-newlib > install.log 2>&1
echo "$COMPILER" > "$PREFIX/compiler.txt"
if grep -q "warning: the frame size" make.log; then
  echo "frames over 16 KiB:"; grep -B2 "warning: the frame size" make.log
fi
echo "BUILD_OK: $PREFIX/tic6x-elf/lib/libc.a"
