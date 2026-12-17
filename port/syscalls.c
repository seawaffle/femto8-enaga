/* femto8 on Enaga: the system calls under newlib, onto Enaga's file API (enaga_port.h).
 *
 * Files are whole in memory while open: Enaga opens a file for reading or for writing (emptying it), and femto8
 * wants "r+b" for cart data. A file opened for reading is loaded at open; one opened for writing is saved (as
 * Enaga's file_save does it: the old file or the new one survives a pulled card) when it is closed, and by
 * port_files_sync() half a second after its last write, since femto8 keeps cart data open and only flushes.
 * Enaga lets an app write in its data folder, /SAMPLES and /RECORD only: a write elsewhere fails with EACCES.
 *
 * stdout and stderr go to Enaga's log, a line at a time. The C heap (_sbrk) is one block from the app's heap. */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/times.h>
#include <unistd.h>

#include "enaga_port.h"

#define FILES 12
#define FIRST_FD 3
#define SYNC_AFTER_MS 500u

typedef struct {
    int used, writable, dirty, append;
    uint32_t written_ms;
    char path[256];
    uint8_t *data;
    uint32_t size, capacity, position;
} port_file;

static port_file files[FILES];

/* Enaga's errors (enaga_file_error in <enaga/abi.h>) as errno values */
static int error_number(int32_t error)
{
    switch (error) {
    case -1: return ENODEV;         /* no card */
    case -2: return ENOENT;
    case -3: return EEXIST;
    case -4: return ENOSPC;
    case -5: return EACCES;
    case -6: return EMFILE;
    case -9: return EINVAL;         /* bad path */
    case -11: return EFBIG;
    case -12: return EBUSY;
    default: return EIO;
    }
}

/* femto8's path as a card path: absolute, no trailing or doubled '/', "." and "" are the root */
static int card_path(char *out, size_t size, const char *path)
{
    while (path[0] == '.' && path[1] == '/')
        path += 2;
    if (strcmp(path, ".") == 0)
        path = "";
    size_t n = strlen(path);
    while (n > 1 && path[n - 1] == '/')
        n--;
    int absolute = path[0] == '/';
    if (n + (absolute ? 0 : 1) >= size) {
        errno = ENAMETOOLONG;
        return -1;
    }
    char *p = out;
    if (!absolute)
        *p++ = '/';
    for (size_t i = 0; i < n; i++)
        if (path[i] != '/' || p == out || p[-1] != '/')    /* "//ENAGA" (the root's folders joined) is refused */
            *p++ = path[i];
    *p = '\0';
    return 0;
}

static int save(port_file *f)
{
    int32_t result = enaga_file_save(f->path, f->data, f->size);
    if (result < 0) {
        errno = error_number(result);
        return -1;
    }
    f->dirty = 0;
    return 0;
}

void port_files_sync(int all)
{
    uint32_t now = enaga_ms();
    for (int i = 0; i < FILES; i++) {
        port_file *f = &files[i];
        if (f->used && f->dirty && (all || now - f->written_ms >= SYNC_AFTER_MS))
            save(f);                /* on failure it stays dirty: tried again at close */
    }
}

int open(const char *name, int flags, ...)
{
    char path[256];
    if (card_path(path, sizeof(path), name) != 0)
        return -1;
    port_file *f = NULL;
    for (int i = 0; i < FILES && !f; i++)
        if (!files[i].used)
            f = &files[i];
    if (!f) {
        errno = EMFILE;
        return -1;
    }
    uint32_t size = 0;
    int is_folder = 0;
    int32_t found = enaga_file_info(path, &size, &is_folder);
    if (found == 0 && is_folder) {
        errno = EISDIR;
        return -1;
    }
    if (found < 0 && (found != -2 || !(flags & O_CREAT))) {
        errno = error_number(found);
        return -1;
    }
    memset(f, 0, sizeof(*f));
    f->writable = (flags & O_ACCMODE) != O_RDONLY;
    f->append = (flags & O_APPEND) != 0;
    if (found < 0 || (flags & O_TRUNC))
        size = 0;
    f->capacity = size + (f->writable ? 1024 : 0);
    f->data = malloc(f->capacity ? f->capacity : 1);
    if (!f->data) {
        errno = ENOMEM;
        return -1;
    }
    if (size) {
        int32_t loaded = enaga_file_load_wait(path, f->data, size);
        if (loaded < 0) {
            free(f->data);
            errno = error_number(loaded);
            return -1;
        }
        size = (uint32_t)loaded;
    }
    f->size = size;
    f->dirty = f->writable && (found < 0 || (flags & O_TRUNC));    /* the file is created even if never written */
    f->written_ms = enaga_ms();
    strcpy(f->path, path);
    f->used = 1;
    return FIRST_FD + (int)(f - files);
}

static port_file *file_of(int fd)
{
    if (fd < FIRST_FD || fd >= FIRST_FD + FILES || !files[fd - FIRST_FD].used) {
        errno = EBADF;
        return NULL;
    }
    return &files[fd - FIRST_FD];
}

int close(int fd)
{
    if (fd >= 0 && fd < FIRST_FD)
        return 0;
    port_file *f = file_of(fd);
    if (!f)
        return -1;
    int result = f->dirty ? save(f) : 0;
    free(f->data);
    f->used = 0;
    return result;
}

int read(int fd, void *buffer, size_t bytes)
{
    if (fd == 0)
        return 0;
    port_file *f = file_of(fd);
    if (!f)
        return -1;
    uint32_t left = f->position < f->size ? f->size - f->position : 0;
    if (bytes > left)
        bytes = left;
    memcpy(buffer, f->data + f->position, bytes);
    f->position += bytes;
    return (int)bytes;
}

static void log_bytes(const char *text, size_t bytes)
{
    static char line[40];           /* Enaga's log lines hold 39 characters */
    static size_t n;
    for (size_t i = 0; i < bytes; i++) {
        char c = text[i];
        if (c == '\n' || n == sizeof(line) - 1) {
            line[n] = '\0';
            if (n)
                enaga_log(line);
            n = 0;
        }
        if (c >= ' ' && c <= '~')
            line[n++] = c;
    }
}

int write(int fd, const void *buffer, size_t bytes)
{
    if (fd == 1 || fd == 2) {
        log_bytes(buffer, bytes);
        return (int)bytes;
    }
    port_file *f = file_of(fd);
    if (!f)
        return -1;
    if (!f->writable) {
        errno = EBADF;
        return -1;
    }
    if (f->append)
        f->position = f->size;
    uint32_t end = f->position + bytes;
    if (end > f->capacity) {
        uint32_t capacity = end + end / 2 + 1024;
        uint8_t *data = realloc(f->data, capacity);
        if (!data) {
            errno = ENOSPC;
            return -1;
        }
        f->data = data;
        f->capacity = capacity;
    }
    if (f->position > f->size)
        memset(f->data + f->size, 0, f->position - f->size);
    memcpy(f->data + f->position, buffer, bytes);
    f->position = end;
    if (end > f->size)
        f->size = end;
    f->dirty = 1;
    f->written_ms = enaga_ms();
    return (int)bytes;
}

off_t lseek(int fd, off_t offset, int whence)
{
    port_file *f = file_of(fd);
    if (!f)
        return -1;
    long base = whence == SEEK_SET ? 0 : whence == SEEK_CUR ? (long)f->position : (long)f->size;
    if (base + offset < 0) {
        errno = EINVAL;
        return -1;
    }
    f->position = (uint32_t)(base + offset);
    return (off_t)f->position;
}

int fstat(int fd, struct stat *st)
{
    memset(st, 0, sizeof(*st));
    if (fd >= 0 && fd < FIRST_FD) {
        st->st_mode = S_IFCHR;
        return 0;
    }
    port_file *f = file_of(fd);
    if (!f)
        return -1;
    st->st_mode = S_IFREG;
    st->st_size = f->size;
    return 0;
}

int isatty(int fd)
{
    return fd >= 0 && fd < FIRST_FD;
}

int stat(const char *name, struct stat *st)
{
    char path[256];
    if (card_path(path, sizeof(path), name) != 0)
        return -1;
    memset(st, 0, sizeof(*st));
    if (strcmp(path, "/") == 0) {
        st->st_mode = S_IFDIR;
        return 0;
    }
    uint32_t size = 0;
    int is_folder = 0;
    int32_t found = enaga_file_info(path, &size, &is_folder);
    if (found < 0) {
        errno = error_number(found);
        return -1;
    }
    st->st_mode = is_folder ? S_IFDIR : S_IFREG;
    st->st_size = size;
    return 0;
}

int access(const char *name, int mode)
{
    (void)mode;
    struct stat st;
    return stat(name, &st);
}

int unlink(const char *name)
{
    char path[256];
    if (card_path(path, sizeof(path), name) != 0)
        return -1;
    int32_t result = enaga_file_remove(path);
    if (result < 0) {
        errno = error_number(result);
        return -1;
    }
    return 0;
}

int mkdir(const char *name, mode_t mode)
{
    (void)mode;
    char path[256];
    if (card_path(path, sizeof(path), name) != 0)
        return -1;
    int32_t result = enaga_file_make_folder(path);     /* fine if it exists */
    if (result < 0) {
        errno = error_number(result);
        return -1;
    }
    return 0;
}

int link(const char *from, const char *to)
{
    (void)from;
    (void)to;
    errno = ENOSYS;
    return -1;
}

/* Folders: read whole at opendir. ".." comes first, except in the root: femto8's browser goes up with it. */
struct port_dir {
    char *names;                    /* NUL-terminated, one after another */
    uint32_t bytes, capacity, next;
    int failed;
    struct dirent entry;
};

static void add_name(void *user, const char *name, int is_folder)
{
    (void)is_folder;
    DIR *dir = user;
    uint32_t n = strlen(name) + 1;
    if (n > sizeof(dir->entry.d_name) || dir->failed)
        return;
    if (dir->bytes + n > dir->capacity) {
        uint32_t capacity = (dir->capacity + n) * 2 + 1024;
        char *names = realloc(dir->names, capacity);
        if (!names) {
            dir->failed = 1;
            return;
        }
        dir->names = names;
        dir->capacity = capacity;
    }
    memcpy(dir->names + dir->bytes, name, n);
    dir->bytes += n;
}

DIR *opendir(const char *name)
{
    char path[256];
    if (card_path(path, sizeof(path), name) != 0)
        return NULL;
    DIR *dir = calloc(1, sizeof(*dir));
    if (!dir) {
        errno = ENOMEM;
        return NULL;
    }
    if (strcmp(path, "/") != 0)
        add_name(dir, "..", 1);
    int32_t result = enaga_file_list_wait(path, add_name, dir);
    if (result < 0 || dir->failed) {
        errno = dir->failed ? ENOMEM : error_number(result);
        free(dir->names);
        free(dir);
        return NULL;
    }
    return dir;
}

struct dirent *readdir(DIR *dir)
{
    if (dir->next >= dir->bytes)
        return NULL;
    const char *name = dir->names + dir->next;
    dir->next += strlen(name) + 1;
    strcpy(dir->entry.d_name, name);
    return &dir->entry;
}

int closedir(DIR *dir)
{
    free(dir->names);
    free(dir);
    return 0;
}

/* The C heap */
void *sbrk(ptrdiff_t increment)
{
    static uint8_t *base, *top, *limit;
    if (!base) {
        uint32_t bytes = 0;
        base = top = enaga_heap(&bytes);
        limit = base + bytes;
    }
    if (increment > limit - top || increment < base - top) {
        errno = ENOMEM;
        return (void *)-1;
    }
    uint8_t *previous = top;
    top += increment;
    return previous;
}

/* Time: the SmplTrek has no clock that keeps the date. Seconds since boot, from 2026-01-01. */
int gettimeofday(struct timeval *tv, void *zone)
{
    (void)zone;
    uint32_t ms = enaga_ms();
    tv->tv_sec = 1767225600 + ms / 1000;
    tv->tv_usec = (ms % 1000) * 1000;
    return 0;
}

clock_t times(struct tms *buffer)
{
    (void)buffer;
    return (clock_t)-1;
}

int usleep(useconds_t microseconds)
{
    enaga_sleep_ms((microseconds + 999) / 1000);
    return 0;
}

int getpid(void)
{
    return 1;
}

int kill(int pid, int signal)
{
    (void)pid;
    (void)signal;
    errno = EINVAL;
    return -1;
}
