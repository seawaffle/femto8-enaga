# femto8 on Enaga: working plan

Goal: femto8 as an Enaga app for the SmplTrek, as a showcase of Enaga. README.md has what it is and how to
build it, docs/guide.md how to use it. Enaga: ~/workspace/enaga (not modified). Emulator: ~/workspace/smpltrek-re/emulator.

## Decisions (mine, unless they say the user's)
- The port lives here with its own build script; Enaga is not modified. Gaps found go in "For Enaga".
- femto8 vendored in femto8/ (commit in VENDORED.txt), edited under `#ifdef ENAGA` / `ENAGA_FAST_DRAW`.
- femto8 keeps its blocking structure on its own 1 MiB stack (port/co.c), yielding to Enaga's main loop.
- libc: newlib 4.4 for tic6x-elf (tools/build_newlib.sh), far data, no unwind tables; syscalls in port/syscalls.c.
  Enaga's runtime malloc/free/mem*/str* are made local to its object (objcopy) so the app has one heap.
- Sound: femto8's SAMPLE_RATE is 48000 on Enaga and render_sounds runs in the audio callback; a busy flag
  replaces the mutex (a block rendered while the main context holds it leaves the queue and PCM ring alone).
- Named femto8 (package folder FEMTO8, carts in /FEMTO8), the user's choice of 2026-12-09; until then it was "PICO-8",
  PICO8 and /PICO8. "PICO-8" now only means Lexaloffle's console and its carts.
- Controls and paths: docs/guide.md. Carts in /FEMTO8 or <data folder>/CARTS (the only folder Enaga's USB tools and the
  Apps page can write to), cart data in <data folder>/CDATA.
- Not on Enaga's background worker (enaga::worker, 0.6.0), though it is a second stack too: worker_yield returns at
  once within its 1 ms slice, so a cart sleeping to its next frame would spin instead of letting the processor sleep,
  and its stack is 256 KiB. port/co.c yields a whole pass, and has its own overflow check since 2026-12-09.
- Enaga's USB Outs carry the four channels and the PCM apart (m_stems in p8_audio.c): differences of the mix, so they
  add up to it exactly; worked out only while a computer records Multitrack.
- The manifest's "enaga" is 1.0.0 (2026-12-16): frame_rate is new in it, so the build needs its SDK and the app its
  firmware (0.6.0 says APP ENTRY FAILED). 1.0 freezes the interface for 1.x.
- Draws follow the cart: frame_rate(m_fps), held to 20-60, asked in enaga_frame_end when it changes. 30 for a 30 frames
  a second cart shows all of them on the emulator (60 would only add draws); the canvas is still painted every draw,
  as the API asks.
- newlib's memcpy/memset/memmove stay (Enaga's runtime ones stay local): 1.0's faster runtime memcpy and memset made no
  difference to Desert Drift's load on the emulator, and the runtime's memmove is still a byte at a time.
- Not on Enaga's Try page (WebAssembly): it builds only apps without a build script of their own or stack switching.
- files::rename (1.0) is not wired to newlib's rename: nothing in femto8 renames.

## Verified 2026-12-16, against Enaga 1.0.0 (a929a2a), on the emulator
- Built unchanged with 1.0's SDK (newlib not rebuilt: same compiler). test_draw.py (24 scenes), check_channels.py,
  test_unit.py --emulator and release.py (manifest with "documentation") pass; the carts in carts-local/ run as before.
- Frames shown (run_emulator.py's "shown", new): Celeste and Desert Drift 30 of 30, Picad 62.5 of 62.5 (femto8's
  16 ms frames), where Enaga drew 20. Desert Drift's load about 1 point more (55-60%).
- Folders under the root open in the browser: card_path folds "//" (Enaga refuses an empty path part, and always
  did), and p8_make_full_path joins "/" and a name as "/NAME".
- Not done: the release workflow on a tag with the 1.0.0 SDK (its asset names are checked to exist).

## Verified 2026-12-09, against Enaga 0.6.0 (0b8f963), on the emulator
- The APP.ENA of 2026-11-26 is ABI 0, which 0.6.0 refuses; the sources needed no change to run. Neither it nor the
  newlib of then had the GCC dp2 bug's pattern (Enaga's tools/check_dp2_slots.py); both rebuilt with the fixed compiler.
- test_draw.py (24 scenes), check_channels.py and test_unit.py --emulator pass; the nine carts in carts-local/ run as
  before (Super Oval still stops, below). Desert Drift, same scenes: about 80% busy -> 55%, and 30 frames a second
  where it had dropped to 27.7.
- The release build in a clean copy with the 0.6.0 SDK and toolchain as released, as the workflow does it. The
  workflow itself ran on a trial tag (since deleted); its FEMTO8.ENA loads and plays the welcome cart.
- cstore from a cart in CARTS (itself and a named file) and from /FEMTO8 (a named file); reload reads it back.

## Verified 2026-11-26 (on the emulator; nothing on a unit)
- Boots to the cart browser listing /FEMTO8; .p8 and .p8.png carts load (Celeste both ways).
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
- A real unit. Draws at 30 and 60 a second there (Enaga's docs: about 0.75 ms a simple frame). Pads as buttons (the emulator runs used keys). Enaga's menu opened over a cart, card removal
  mid-cart, switching the unit off in a cart (stop() saves open files: untested).
- Carts beyond the ones named here; long sessions (heap growth); the 2 MiB Lua limit is whatever femto8 does.

## Performance notes
- Was: pixel_set ~60% of a frame (camera, clip, fill pattern read per pixel; GCC's C6x code is slow on
  branches). Now sprites, filled rectangles/lines, characters and cls take the state once per call
  (ENAGA_FAST_DRAW in p8_lua_helper.h) and the screen conversion works a byte at a time: Celeste 66% -> 20%.
- 2026-12-09: scaled sprites, lines and styled text without an outline the same way (Desert Drift 80% -> 55%).
- Left: pixel_set from circles and outlined text, Lua itself (luaV_execute, luaH_get), 64-bit
  division for fix32 (Enaga runtime's shift-and-subtract __c6xabi_divlli, 3-5%).

## Remaining / ideas
1. Try it on a unit: tools/test_unit.py does the first round over USB; then by hand the pads, the sound level and
   the greys (m_colors in p8_emu.c, by luminance).
2. Colour: 16 colours on 16 greys by luminance puts some pairs on the same grey (e.g. red 8 and dark grey 5
   both 5); an alternative ramp or an option in the pause menu.
3. More speed if carts need it (see Performance notes).
4. Upstream to femto8, if it matters: the Super Oval NUL byte; stat(20-23) and stat(50-53) answering the sample
   position instead of the note number (fixed here under ENAGA).
5. femto8's sound is far from PICO-8's, which shows on an instrument: sound loops (an sfx's loop start and end), the
   phaser waveform, the filters and music's fades and channel mask are not there, and a wave's period is a whole
   number of samples, so high notes are out of tune (up to 72 cents, at 2093 Hz). Enaga's oscillators could replace
   p8_dsp.c's.

## For Enaga (proposals, not done; the faster draw rate came in 1.0.0)
- release_app.py and the Apps page's workflow for apps with a build of their own (tools/release.py here repeats it).
- An optional libc for apps (or at least realloc, setjmp/longjmp, snprintf, strtod, qsort); the runtime's
  malloc is first-fit with a linear free list, and its memcpy/memset work a byte at a time.
- build_app.py: extra libraries and include folders, assembly sources (subfolders and flags came in 0.6.0).
- A second-stack helper in the SDK (co_switch) for porting programs with a blocking main loop.
- Faster 64-bit division in the runtime (or libgcc's without its unwind tables).
- Writing outside the app's data folder (a shared folder for carts), if ports should save there.
