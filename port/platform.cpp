// femto8 on Enaga: the app. Enaga calls in here; femto8 (C, port/main.c and femto8/src) runs on a stack of its
// own and comes back with enaga_yield() (enaga_port.h).
//
// Contexts: everything here but audio() is Enaga's main context, on either stack. audio() is the audio interrupt
// and calls femto8's render_sounds, which takes no lock (femto8/src/p8_audio.c, ENAGA).
#include <enaga/app.hpp>
#include <initializer_list>

#include "co.h"
#include "enaga_port.h"

extern "C" {
#include "p8_audio.h"
void render_sounds(int16_t *buffer, int total_samples);     // femto8/src/p8_audio.c: mono, SAMPLE_RATE = 48 kHz
extern unsigned m_fps;                                      // femto8/src/p8_emu.c: the cart's frames a second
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
uint32_t g_frames, g_drawn;                     // frames femto8 finished; the last of them draw() showed
unsigned g_draw_rate;                           // the frame_rate asked of Enaga
uint16_t g_keys, g_pads_o, g_pads_x, g_latched;
volatile uint32_t g_audio_on;
char g_cartdata[ENAGA_FILE_PATH_MAX + 1], g_carts[ENAGA_FILE_PATH_MAX + 1];
uint32_t *g_stack;                              // femto8's stack, from its low end: kCanaryWords of kCanary first
constexpr uint32_t kCanaryWords = 16, kCanary = 0x38504143u;

static_assert(STEM_SAMPLES >= ENAGA_BLOCK_FRAMES && STEM_COUNT <= int(ENAGA_USB_OUTPUTS));

void data_path(char *out, const char *name) {   // "<the app's data folder><name>"
    unsigned n = 0;
    for (const char *part : {enaga::host().file_data_folder(), name})
        for (; *part && n < ENAGA_FILE_PATH_MAX; part++) out[n++] = *part;
    out[n] = 0;
}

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
uint32_t enaga_shown_frames;                    // frames that reached the screen (tools/run_emulator.py)
void enaga_frame_end(void) {
    g_frames++;
    // draw() as often as the cart makes frames (Enaga's 20 a second, unless asked): a 30 frames a second cart
    // otherwise shows 20, two in three, unevenly
    unsigned rate = m_fps < ENAGA_FRAME_RATE ? ENAGA_FRAME_RATE
                  : m_fps > ENAGA_FRAME_RATE_MAX ? ENAGA_FRAME_RATE_MAX : m_fps;
    if (rate != g_draw_rate && enaga::system::frame_rate(int(rate)) == 0) g_draw_rate = rate;
    enaga_yield();
}

void enaga_read_buttons(uint16_t *buttons) {
    uint16_t held = g_keys | (g_pads_o ? kO : 0) | (g_pads_x ? kX : 0);
    buttons[0] = held | g_latched;              // a press shorter than a frame still counts
    buttons[1] = 0;
    g_latched = 0;
}

const char *enaga_cartdata_path(void) { return g_cartdata; }
const char *enaga_carts_path(void) { return g_carts; }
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

class Femto8 : public enaga::App {
public:
    bool init() override {
        data_path(g_cartdata, "/CDATA");
        data_path(g_carts, "/CARTS");
        g_stack = new uint32_t[kStackBytes / sizeof(uint32_t)];
        for (uint32_t i = 0; i < kCanaryWords; i++) g_stack[i] = kCanary;
        g_emulator.reg[11] = (uint32_t(uintptr_t(g_stack)) + kStackBytes - 8) & ~7u;   // B15, the stack pointer
        g_emulator.reg[12] = uint32_t(uintptr_t(&emulator_entry));                   // B3, where co_switch returns
        return true;
    }

    void update(uint32_t) override {
        g_yielded_ms = enaga::ms();
        g_in_emulator = true;
        co_switch(&g_main, &g_emulator);        // until femto8 yields
        uint32_t ran = enaga::ms() - g_yielded_ms;
        if (ran > enaga_longest_run_ms) enaga_longest_run_ms = ran;
        for (uint32_t i = 0; i < kCanaryWords; i++)
            if (g_stack[i] != kCanary) enaga::fatal("femto8 stack overflow");
        port_files_sync(0);
    }

    void draw(enaga::Canvas &canvas) override {
        if (g_drawn != g_frames) enaga_shown_frames++;
        g_drawn = g_frames;
        __builtin_memcpy(canvas.data(), g_frame, sizeof(g_frame));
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
            // A computer recording Multitrack gets channels 0-3 on Outs 1-4 and the cart's PCM on Out 5
            static int16_t stems[STEM_COUNT][STEM_SAMPLES];
            m_stems = enaga::usb::outputs() ? stems : nullptr;
            render_sounds(mono, int(frames));
            to_stereo(mono, out, frames);
            if (m_stems) {
                float pair[2 * ENAGA_BLOCK_FRAMES];
                for (int i = 0; i < STEM_COUNT; i++) {
                    to_stereo(stems[i], pair, frames);
                    enaga::usb::send(i + 1, pair, frames);
                }
            }
        } else {
            for (uint32_t i = 0; i < 2 * frames; i++) out[i] = 0.0f;
        }
    }

private:
    static void to_stereo(const int16_t *mono, float *out, uint32_t frames) {
        for (uint32_t i = 0; i < frames; i++) out[2 * i] = out[2 * i + 1] = float(mono[i]) * (1.0f / 32768.0f);
    }
};

ENAGA_APP(Femto8)
