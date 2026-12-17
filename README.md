# femto8 on Enaga

<img src="docs/screen.png" width="256" align="right" alt="The welcome cart on the SmplTrek's screen">

[femto8](https://github.com/benbaker76/femto8), an open-source reimplementation of the PICO-8 fantasy console, as
an app for [Enaga](https://github.com/seawaffle/enaga) on the Sonicware SmplTrek: carts (`.p8`, `.p8.png`) picked
from the SD card and played on the 128 x 128 OLED, 16 colours as 16 greys, with sound.

**[How to use it](docs/guide.md)**: installing, adding carts, the controls, saved games, recording, and what differs
from PICO-8. **[Download the latest release](https://github.com/seawaffle/femto8-enaga/releases/latest)**. The rest of this page is for building femto8 and working on it.

**Status:** runs on the SmplTrek emulator (smpltrek-re); not yet tried on a unit. On the emulated 372 MHz C6748,
Celeste runs at its 30 frames a second using about 20% of the processor, and the heaviest cart tried (Desert
Drift) holds 30 using about 55%. The screen shows every frame, at the cart's 30 or 60 a second. You
need your own carts: `carts/` has only a welcome cart and femto8's test carts. Games are not included, as their
authors' licences are not ours to pass on; put yours in `carts-local/` (not in git) and the emulator tools pick
them up.

## Build

Needs Enaga 1.0.0 or later, as a checkout with its compiler built or as the SDK with the toolchain unpacked in it
(`../enaga` by default, or `$ENAGA`), curl and make. What it builds needs Enaga 1.0.0 or later on the unit (Enaga
0.6.0 says `APP ENTRY FAILED`). The build asks for `build_newlib.sh` again when Enaga's compiler has changed.

```sh
tools/build_newlib.sh                 # once, a few minutes: a C library for the C6748 into build/newlib
python3 -B tools/build_femto8.py      # -> build/FEMTO8/APP.ENA
```

[The guide](docs/guide.md#install-femto8) has how to put it on the card, by copying or over USB. To try a build from
memory, without installing it, `../enaga/enaga send build/FEMTO8/APP.ENA`: its data folder is then
`/ENAGA/DATA/APP/`.

## Try it without a unit

With the emulator from [smpltrek-re](https://github.com/seawaffle/smpltrek-re) in `../smpltrek-re/emulator` (or
`$ENAGA_EMULATOR`):

```sh
python3 -B tools/run_emulator.py --cart carts-local/Celeste.p8 --key down@2500 --key ok@2900 --ms 8000 --shot 6000
python3 -B tools/test_draw.py         # the port's drawing paths against femto8's own, scene by scene
python3 -B tools/check_channels.py    # what a computer records over USB: the channels apart
python3 -B tools/test_unit.py --emulator    # app and cart sent over USB, played; without --emulator, on a unit
```

`run_emulator.py` prints Enaga's log, the frame rate (made and shown) and how busy the processor was, and saves
screens and the sound under `build/emulate/`; `--profile MS` lists the functions the time goes to. On a unit,
`../enaga/enaga video femto8.mp4` records its screen and sound over USB into a video (Enaga's debug port guide).

## Publishing

`enaga-app.json` describes the app for Enaga's [Apps page](https://seawaffle.github.io/enaga/apps/). On a version tag,
`.github/workflows/release.yml` builds it with the SDK of the Enaga release named there (`tools/release.py`) and
attaches it to the GitHub release. The page lists it once the repository is public and has the topic `enaga-app`.

## How it fits

- `femto8/`: femto8's source at the commit in `femto8/VENDORED.txt`, changed only under `#ifdef ENAGA` (and
  `ENAGA_FAST_DRAW`, the shorter drawing paths).
- `port/platform.cpp`: the Enaga app. femto8 keeps its blocking main loop, pause menu and dialogs: it runs on a
  stack of its own (`port/co.c`) and yields to Enaga's main loop once a frame, while it sleeps or waits for the
  card, and from Lua's count hook, so Enaga's watchdog and file service never wait on a cart. Enaga draws at the
  cart's rate (`frame_rate`). Sound is rendered in Enaga's audio callback at 48 kHz.
- `port/syscalls.c`: newlib's system calls on Enaga's file API (files, folders, the C heap, the log).
- `tools/build_femto8.py`: compiles and links with Enaga's compiler, object cache, runtime, linker script and package
  format.

femto8 is MIT-licensed (`femto8/LICENSE`); PICO-8 is Lexaloffle's.
