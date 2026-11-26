// femto8 on Enaga: the app. Enaga calls in here; femto8 (C, port/main.c and femto8/src) runs on a stack of its
// own and comes back with enaga_yield() (enaga_port.h).
//
// Contexts: everything here but audio() is Enaga's main context, on either stack. audio() is the audio interrupt
// and calls femto8's render_sounds, which takes no lock (femto8/src/p8_audio.c, ENAGA).
#include <enaga/app.hpp>

#include "co.h"
#include "enaga_port.h"

extern "C" {
void render_sounds(int16_t *buffer, int total_samples);     // femto8/src/p8_audio.c: mono, SAMPLE_RATE = 48 kHz
void port_files_sync(int all);                              // syscalls.c
[[noreturn]] void _exit(int status);
}

namespace {
constexpr uint32_t kStackBytes = 1u << 20;      // femto8's stack: Lua's parser and its C calls recurse
constexpr uint32_t kHeapBytes = 48u << 20;      // the C heap: Lua, carts, buffers
constexpr uint32_t kPollMs = 10;

// PICO-8 buttons, as femto8's BUTTON_ bits (p8_input.h)
enum : uint16_t { kLeft = 1, kRight = 2, kUp = 4, kDown = 8, kO = 16, kX = 32, kPause = 64 };

co_context g_main, g_emulator;
bool g_in_emulator;                             // the emulator's stack is the one running
uint32_t g_yielded_ms;
uint8_t g_frame[ENAGA_SCREEN_W * ENAGA_SCREEN_H];
uint32_t g_frames;
uint16_t g_keys, g_pads_o, g_pads_x, g_latched;
volatile uint32_t g_audio_on;
char g_cartdata[ENAGA_FILE_PATH_MAX + 1];

uint16_t key_button(int key) {
    switch (key) {
    case ENAGA_KEY_LEFT: return kLeft;
    case ENAGA_KEY_RIGHT: return kRight;
    case ENAGA_KEY_UP: return kUp;
    case ENAGA_KEY_DOWN: return kDown;
    case ENAGA_KEY_OK: case ENAGA_KEY_F7: return kO;
    case ENAGA_KEY_CLR: case ENAGA_KEY_F8: return kX;
    case ENAGA_KEY_F5: return kPause;
    default: return 0;
    }
}

void emulator_entry() {
    enaga_emulator_main();
    enaga::fatal("femto8 ended");
}

struct Wait {
    bool done = false;
    int32_t result = 0;
    enaga_list_entry_fn entry = nullptr;
    void *user = nullptr;
};
void wait_done(void *user, int32_t result) {
    Wait *wait = static_cast<Wait *>(user);
    wait->result = result;
    wait->done = true;
}
void wait_entry(void *user, const enaga_file_info_t *info) {
    Wait *wait = static_cast<Wait *>(user);
    wait->entry(wait->user, info->name, (info->flags & ENAGA_FILE_FOLDER) != 0);
}
int32_t wait_for(Wait &wait, int32_t queued) {
    if (queued < 0) return queued;
    if (!g_in_emulator) enaga::fatal("file wait outside the emulator");
    while (!wait.done) enaga_yield();
    return wait.result;
}
}  // namespace

extern "C" {
uint32_t enaga_ms(void) { return enaga::ms(); }

void enaga_yield(void) {
    if (!g_in_emulator) return;
    g_in_emulator = false;
    co_switch(&g_emulator, &g_main);
}

void enaga_poll(void) {
    if (enaga::ms() - g_yielded_ms >= kPollMs) enaga_yield();
}

uint32_t enaga_longest_run_ms;                  // the longest femto8 kept the processor: Enaga's watchdog allows 1 s
uint32_t enaga_idle_ms;                         // slept in all: what a cart leaves of its frames (tools/run_emulator.py)
void enaga_sleep_ms(unsigned ms) {
    uint32_t start = enaga::ms();
    while (enaga::ms() - start < ms) enaga_yield();
    enaga_idle_ms += enaga::ms() - start;
}

uint8_t *enaga_frame_begin(void) { return g_frame; }
void enaga_frame_end(void) {
    g_frames++;
    enaga_yield();
}

void enaga_read_buttons(uint16_t *buttons) {
    uint16_t held = g_keys | (g_pads_o ? kO : 0) | (g_pads_x ? kX : 0);
    buttons[0] = held | g_latched;              // a press shorter than a frame still counts
    buttons[1] = 0;
    g_latched = 0;
}

const char *enaga_cartdata_path(void) { return g_cartdata; }
void enaga_log(const char *text) { enaga::log(text); }
void enaga_audio_run(int on) { g_audio_on = on ? 1u : 0u; }

void *enaga_heap(uint32_t *bytes) {
    *bytes = kHeapBytes;
    return new uint8_t[kHeapBytes];
}

int32_t enaga_file_load_wait(const char *path, void *buffer, uint32_t max) {
    Wait wait;
    return wait_for(wait, enaga::host().file_load(path, buffer, max, wait_done, &wait));
}
int32_t enaga_file_list_wait(const char *path, enaga_list_entry_fn entry, void *user) {
    Wait wait;
    wait.entry = entry;
    wait.user = user;
    return wait_for(wait, enaga::host().file_list(path, wait_entry, wait_done, &wait));
}
int32_t enaga_file_save(const char *path, const void *data, uint32_t bytes) {
    return enaga::host().file_save(path, data, bytes);
}
int32_t enaga_file_info(const char *path, uint32_t *size, int *is_folder) {
    static enaga_file_info_t info;              // 264 bytes: not on the stack of every stat()
    int32_t result = enaga::host().file_info(path, &info);
    if (result < 0) return result;
    *size = info.size;
    *is_folder = (info.flags & ENAGA_FILE_FOLDER) != 0;
    return 0;
}
int32_t enaga_file_remove(const char *path) { return enaga::host().file_remove(path); }
int32_t enaga_file_make_folder(const char *path) { return enaga::host().file_make_folder(path); }

void _exit(int) { enaga::fatal("femto8: exit"); }
}

class Pico8 : public enaga::App {
public:
    bool init() override {
        const char *folder = enaga::host().file_data_folder();
        unsigned n = 0;
        for (; folder[n] && n < sizeof(g_cartdata) - 7; n++) g_cartdata[n] = folder[n];
        for (const char *p = "/CDATA"; *p; p++) g_cartdata[n++] = *p;
        g_cartdata[n] = 0;
        uint8_t *stack = new uint8_t[kStackBytes];
        g_emulator.reg[11] = (uint32_t(uintptr_t(stack)) + kStackBytes - 8) & ~7u;   // B15, the stack pointer
        g_emulator.reg[12] = uint32_t(uintptr_t(&emulator_entry));                   // B3, where co_switch returns
        return true;
    }

    void update(uint32_t) override {
        g_yielded_ms = enaga::ms();
        g_in_emulator = true;
        co_switch(&g_main, &g_emulator);        // until femto8 yields
        uint32_t ran = enaga::ms() - g_yielded_ms;
        if (ran > enaga_longest_run_ms) enaga_longest_run_ms = ran;
        port_files_sync(0);
    }

    void draw(enaga::Canvas &canvas) override {
        uint8_t *out = canvas.data();
        for (unsigned i = 0; i < sizeof(g_frame); i++) out[i] = g_frame[i];
    }

    void stop() override { port_files_sync(1); }

    void on_key(int key, bool down) override {
        uint16_t button = key_button(key);
        if (down) { g_keys |= button; g_latched |= button; }
        else g_keys &= ~button;
    }
    // The lower row of pads (even numbers) is O, the upper row X
    void on_pad_press(int pad, int) override {
        if (pad & 1) { g_pads_x |= 1u << pad; g_latched |= kX; }
        else { g_pads_o |= 1u << pad; g_latched |= kO; }
    }
    void on_pad_release(int pad) override {
        g_pads_x &= ~(1u << pad);
        g_pads_o &= ~(1u << pad);
    }

    void audio(const float *, float *out, uint32_t frames) override {
        int16_t mono[ENAGA_BLOCK_FRAMES];
        if (g_audio_on && frames <= ENAGA_BLOCK_FRAMES) {
            render_sounds(mono, int(frames));
            for (uint32_t i = 0; i < frames; i++) out[2 * i] = out[2 * i + 1] = float(mono[i]) * (1.0f / 32768.0f);
        } else {
            for (uint32_t i = 0; i < 2 * frames; i++) out[i] = 0.0f;
        }
    }
};

ENAGA_APP(Pico8)
