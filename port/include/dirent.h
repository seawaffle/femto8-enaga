/* <dirent.h> for femto8 on Enaga (newlib has none for this target): port/syscalls.c */
#ifndef PORT_DIRENT_H
#define PORT_DIRENT_H

struct dirent {
    char d_name[256];
};
typedef struct port_dir DIR;

DIR *opendir(const char *path);
struct dirent *readdir(DIR *dir);
int closedir(DIR *dir);

#endif
