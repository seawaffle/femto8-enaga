/* femto8 on Enaga: the emulator's main(), on its own stack (platform.cpp). The cart browser, a cart, and back
 * to the browser when the cart ends or the pause menu's "quit" leaves it. */
#include <stdio.h>
#include <string.h>

#include "p8_browse.h"
#include "p8_emu.h"
#include "p8_lua.h"

const char *femto8_version = "1.0.00 enaga";

void enaga_emulator_main(void)
{
    if (p8_init() != 0) {
        enaga_log("femto8: p8_init failed");
        return;
    }
    mkdir(DEFAULT_CARTS_PATH, 0777);            /* refused by Enaga outside the app's folders: the card's owner makes it */
    for (;;) {
        char file_name[PATH_MAX] = {0};
        if (browse_for_cart(file_name, sizeof(file_name)) < 0)
            return;
        if (file_name[0] == '\0')
            continue;
        if (p8_load(file_name, NULL, NULL, NULL) != 0) {
            const char *lines[] = {"could not load", file_name};
            p8_show_error_dialog(lines, 2, P8_ERROR_ERROR);
            continue;
        }
        if (p8_run() != 0)
            p8_show_lua_error_dialog();
    }
}
