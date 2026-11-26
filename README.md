# PICO-8 on Enaga

[femto8](https://github.com/benbaker76/femto8), an open-source reimplementation of the PICO-8 fantasy console, as
an app for [Enaga](https://github.com/seawaffle/enaga) on the Sonicware SmplTrek: carts (`.p8`, `.p8.png`) picked
from the SD card and played on the 128 x 128 OLED, 16 colours as 16 greys, with sound.

**Status:** runs on the SmplTrek emulator (smpltrek-re); not yet tried on a unit. On the emulated 372 MHz C6748,
Celeste plays at its 30 frames a second using about 20% of the processor, and the heaviest cart tried (Desert
Drift) holds 30 with about 10% to spare. You need your own carts: `carts/` has only femto8's test carts. Games are not included, as their
authors' licences are not ours to pass on; put yours in `carts-local/` (not in git) and the emulator tools pick
them up.

## Build

Needs an Enaga checkout with its compiler built (`../enaga` by default, or `$ENAGA`), curl and make.

```sh
tools/build_newlib.sh                 # once, a few minutes: a C library for the C6748 into build/newlib
python3 -B tools/build_pico8.py       # -> build/PICO8/APP.ENA
```

Copy `build/PICO8/APP.ENA` to `/ENAGA/APPS/PICO8/APP.ENA` on the card and carts to `/PICO8/`.

## Controls

| SmplTrek | PICO-8 |
|---|---|
| UP, DOWN, LEFT, RIGHT | the d-pad |
| OK, F7, lower row of pads | O (in menus: select) |
| CLR, F8, upper row of pads | X (in the cart browser: menu) |
| F5 | pause menu (continue, restart, quit to the cart browser) |
| F1 + POWER | Enaga's menu |

Cart data (`cartdata`, `dset`) is kept in `/ENAGA/DATA/PICO8/CDATA/`. Enaga lets an app write only in its own
folders, so a cart cannot save itself or other files into `/PICO8` (`cstore`, `printh` to a file).

## Try it without a unit

With the emulator from [smpltrek-re](https://github.com/seawaffle/smpltrek-re) in `../smpltrek-re/emulator` (or
`$ENAGA_EMULATOR`):

```sh
python3 -B tools/run_emulator.py --cart carts-local/Celeste.p8 --key down@2500 --key ok@2900 --ms 8000 --shot 6000
python3 -B tools/test_draw.py         # the port's drawing paths against femto8's own, scene by scene
```

`run_emulator.py` prints Enaga's log, the frame rate and how busy the processor was, and saves screens and the
sound under `build/emulate/`; `--profile MS` lists the functions the time goes to.

## How it fits

- `femto8/`: femto8's source at the commit in `femto8/VENDORED.txt`, changed only under `#ifdef ENAGA` (and
  `ENAGA_FAST_DRAW`, the shorter drawing paths).
- `port/platform.cpp`: the Enaga app. femto8 keeps its blocking main loop, pause menu and dialogs: it runs on a
  stack of its own (`port/co.c`) and yields to Enaga's main loop once a frame, while it sleeps or waits for the
  card, and from Lua's count hook, so Enaga's watchdog and file service never wait on a cart. Sound is rendered
  in Enaga's audio callback at 48 kHz.
- `port/syscalls.c`: newlib's system calls on Enaga's file API (files, folders, the C heap, the log).
- `tools/build_pico8.py`: compiles and links with Enaga's compiler, runtime, linker script and package format.

femto8 is MIT-licensed (`femto8/LICENSE`); PICO-8 is Lexaloffle's.
