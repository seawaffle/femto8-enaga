# PICO-8 (femto8) on Enaga: working plan

Goal: femto8 as an Enaga app for the SmplTrek, as a showcase of Enaga. README.md has what it is and how to
build and run it. Enaga: ~/workspace/enaga (not modified). Emulator: ~/workspace/smpltrek-re/emulator.

## Decisions (mine; the user has not ruled on any)
- The port lives here with its own build script; Enaga is not modified. Gaps found go in "For Enaga".
- femto8 vendored in femto8/ (commit in VENDORED.txt), edited under `#ifdef ENAGA` / `ENAGA_FAST_DRAW`.
- femto8 keeps its blocking structure on its own 1 MiB stack (port/co.c), yielding to Enaga's main loop.
- libc: newlib 4.4 for tic6x-elf (tools/build_newlib.sh), far data, no unwind tables; syscalls in port/syscalls.c.
  Enaga's runtime malloc/free/mem*/str* are made local to its object (objcopy) so the app has one heap.
- Sound: femto8's SAMPLE_RATE is 48000 on Enaga and render_sounds runs in the audio callback; a busy flag
  replaces the mutex (a block rendered while the main context holds it leaves the queue and PCM ring alone).
- Controls and paths: README.md. Carts in /PICO8, cart data in <data folder>/CDATA.
- Nothing is committed: the repository is initialised and files are staged; the user has not asked for a commit.

## Verified (all on the emulator, 2026-11-26; nothing on a unit)
- Boots to the cart browser listing /PICO8; .p8 and .p8.png carts load (Celeste both ways).
- Celeste: title, start, first level, 30 frames a second, ~20% busy while playing; sound in the captured audio;
  audio callback peak ~6% of a block, 0 overruns.
- The eight other game carts tried (now in carts-local/, not in git) load and run at their rate (Picad at 60); Desert Drift ~86-90% busy.
  Super Oval stops with "unfinished string at line 8": its source has a NUL byte in a string, which femto8's
  text loader takes as the end of the script. Upstream behaviour, not looked into further.
- Pause menu (F5), "quit" back to the browser; cartdata reaches the card (Desert Drift: 256 bytes, best time).
- Longest run without yielding to Enaga: 74 ms (watchdog: 1000).
- tools/test_draw.py: 20 scenes pixel-identical between the fast drawing paths and femto8's loops.
- No frame over 16 KiB in femto8, the port or newlib (-Werror=frame-larger-than; build_newlib.sh reports).

## Not verified
- A real unit. Pads as buttons (the emulator runs used keys). Enaga's menu opened over a cart, card removal
  mid-cart, switching the unit off in a cart (stop() saves open files: untested).
- Carts beyond the ones named here; long sessions (heap growth); the 2 MiB Lua limit is whatever femto8 does.

## Performance notes
- Was: pixel_set ~60% of a frame (camera, clip, fill pattern read per pixel; GCC's C6x code is slow on
  branches). Now sprites, filled rectangles/lines, characters and cls take the state once per call
  (ENAGA_FAST_DRAW in p8_lua_helper.h) and the screen conversion works a byte at a time: Celeste 66% -> 20%.
- Left: pixel_set from sspr/line/circ and styled text (draw_text), Lua itself (luaV_execute, luaH_get), 64-bit
  division for fix32 (Enaga runtime's shift-and-subtract __c6xabi_divlli, 3-5%).

## Remaining / ideas
1. Try it on a unit (README "Build"); check pads, sound level, the greys (m_colors in p8_emu.c, by luminance).
2. Colour: 16 colours on 16 greys by luminance puts some pairs on the same grey (e.g. red 8 and dark grey 5
   both 5); an alternative ramp or an option in the pause menu.
3. More speed if carts need it (see Performance notes).
4. Upstream the Super Oval NUL-byte finding to femto8, if it matters.

## For Enaga (proposals, not done)
- An optional libc for apps (or at least realloc, setjmp/longjmp, snprintf, strtod, qsort); the runtime's
  malloc is first-fit with a linear free list, and its memcpy/memset work a byte at a time.
- build_app.py: subfolders, per-app flags, extra libraries, assembly sources.
- A second-stack helper in the SDK (co_switch) for porting programs with a blocking main loop.
- Faster 64-bit division in the runtime (or libgcc's without its unwind tables).
- Writing outside the app's data folder (a shared folder for carts), if ports should save there.
