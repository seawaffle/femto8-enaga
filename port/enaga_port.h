/* femto8 on Enaga: what the emulator's sources use of the platform (port/platform.cpp, port/syscalls.c).
 *
 * femto8 keeps its blocking structure (main loop, pause menu, dialogs, the cart browser). It runs on a stack of
 * its own and gives the processor back to Enaga's main loop with enaga_yield(): once a frame, while it sleeps,
 * while it waits for the card, and from the Lua count hook when a cart computes for long. */
#ifndef ENAGA_PORT_H
#define ENAGA_PORT_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* femto8's drawing has shorter paths for this processor (p8_lua_helper.h, clear_screen and on); build with
 * -DENAGA_SLOW_DRAW to compare them against the original loops (tools/build_femto8.py --slow-draw). */
#ifndef ENAGA_SLOW_DRAW
#define ENAGA_FAST_DRAW
#endif

#define DEFAULT_CARTS_PATH "/FEMTO8"                 /* carts on the card */
#define CARTDATA_PATH enaga_cartdata_path()         /* "<the app's data folder>/CDATA" */
                                                    /* enaga_carts_path(): "<the app's data folder>/CARTS" */

uint32_t enaga_ms(void);                            /* milliseconds since boot */
void enaga_yield(void);                             /* back to Enaga's main loop until its next pass */
void enaga_poll(void);                              /* yields if the last yield is 10 ms or more ago */
void enaga_sleep_ms(unsigned ms);
uint8_t *enaga_frame_begin(void);                   /* the frame to render: 128 x 128 greys 0-15 */
void enaga_frame_end(void);                         /* it is complete: shown by the next draw(); yields */
void enaga_read_buttons(uint16_t *buttons);         /* m_buttons: held now, or pressed since the last read */
const char *enaga_cartdata_path(void);
const char *enaga_carts_path(void);                 /* carts sent over USB, and those installed with the app */
void enaga_audio_run(int on);                       /* whether the audio callback calls render_sounds */
void enaga_log(const char *text);
void *enaga_heap(uint32_t *bytes);                  /* the C heap's memory, for _sbrk */
void enaga_emulator_main(void);                     /* femto8's main(): port/main.c */

/* Host services for syscalls.c, as Enaga's file calls (negative: an enaga_file_error) */
int32_t enaga_file_load_wait(const char *path, void *buffer, uint32_t max);   /* waits by yielding */
int32_t enaga_file_save(const char *path, const void *data, uint32_t bytes);
int32_t enaga_file_info(const char *path, uint32_t *size, int *is_folder);
int32_t enaga_file_remove(const char *path);
int32_t enaga_file_make_folder(const char *path);
typedef void (*enaga_list_entry_fn)(void *user, const char *name, int is_folder);
int32_t enaga_file_list_wait(const char *path, enaga_list_entry_fn entry, void *user);

#ifdef __cplusplus
}
#endif

#endif
