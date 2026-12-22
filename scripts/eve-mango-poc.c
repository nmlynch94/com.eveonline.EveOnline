#define _GNU_SOURCE
#include <fcntl.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
#include <sys/stat.h>
/* Experimental: each ELF process gets its own config before Vulkan init.
 * No Wine executable replacement or game memory modification. */
__attribute__((constructor)) static void init(void) {
    const char *dir = getenv("EVE_MANGO_POC_DIR");
    if (!dir || !*dir) return;
    char path[4096];
    if (snprintf(path, sizeof path, "%s/%ld.conf", dir, (long)getpid()) >= (int)sizeof path) return;
    int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd >= 0) {
        const char cfg[] = "fps_limit=0\nfps_only\nshow_fps_limit\nposition=bottom-left\n";
        ssize_t n = write(fd, cfg, sizeof cfg - 1);
        close(fd);
        if (n != sizeof cfg - 1) { unlink(path); return; }
    } else if (errno != EEXIST) {
        return;
    }
    if (setenv("MANGOHUD_CONFIGFILE", path, 1) == 0)
        fprintf(stderr, "EVE MangoHud PoC: PID %ld config %s\n", (long)getpid(), path);
}
