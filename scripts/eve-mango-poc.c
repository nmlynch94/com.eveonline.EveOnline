#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <sys/prctl.h>

/* Linux UAPI value since 6.4; older build headers may omit it. */
#ifndef PR_SET_MEMORY_MERGE
#define PR_SET_MEMORY_MERGE 67
#endif
#include <unistd.h>

static const char *basename_any(const char *path)
{
    const char *base = path;
    for (; *path; ++path)
        if (*path == '/' || *path == '\\')
            base = path + 1;
    return base;
}

static int is_client(const char *arg)
{
    return strcasecmp(basename_any(arg), "exefile.exe") == 0;
}

static int is_wine_loader(const char *arg)
{
    const char *base = basename_any(arg);
    return !strcmp(base, "wine") || !strcmp(base, "wine64") ||
           !strcmp(base, "wine-preloader") || !strcmp(base, "wine64-preloader");
}

static int is_eve_client(void)
{
    /* Wine can start with the PE image as argv[0], or with its loader as
       argv[0] and the image as argv[1]. Do not match arbitrary arguments. */
    char args[8192];
    int fd = open("/proc/self/cmdline", O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return 0;
    ssize_t n = read(fd, args, sizeof(args));
    close(fd);
    if (n <= 0)
        return 0;

    char *end = memchr(args, '\0', (size_t)n);
    if (!end)
        return 0;
    if (is_client(args))
        return 1;
    if (!is_wine_loader(args))
        return 0;
    char *next = end + 1;
    return next < args + n && memchr(next, '\0', (size_t)(args + n - next))
        && is_client(next);
}

static int background_fps(const char *dir)
{
    char path[4096];
    int n = snprintf(path, sizeof(path), "%s/../policy.fps", dir);
    int foreground, background = 5;
    if (n < 0 || (size_t)n >= sizeof(path))
        return background;
    FILE *f = fopen(path, "r");
    if (!f)
        return background;
    int parsed = fscanf(f, "%d %d", &foreground, &background);
    fclose(f);
    return parsed == 2 && foreground >= 0 && foreground <= 240 &&
           background >= 0 && background <= 240 ? background : 5;
}

static int make_config(const char *path, int fps)
{
    char config[128];
    int length = snprintf(config, sizeof(config),
        "fps_limit=%d\nfps_only\nshow_fps_limit\nposition=bottom-left\n", fps);
    if (length < 0 || (size_t)length >= sizeof(config))
        return 0;
    int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) {
        /* Preserve the active limiter on a second exec of the same PID. */
        struct stat st;
        return errno == EEXIST && lstat(path, &st) == 0 &&
            S_ISREG(st.st_mode) && st.st_uid == getuid();
    }
    size_t offset = 0;
    while (offset < (size_t)length) {
        ssize_t n = write(fd, config + offset, (size_t)length - offset);
        if (n < 0 && errno == EINTR)
            continue;
        if (n <= 0)
            break;
        offset += (size_t)n;
    }
    int closed = close(fd);
    if (offset != (size_t)length || closed != 0) {
        unlink(path);
        return 0;
    }
    return 1;
}

static int enabled(const char *name)
{
    const char *value = getenv(name);
    return value && strcmp(value, "1") == 0;
}

static void enable_ksm(void)
{
    if (prctl(PR_SET_MEMORY_MERGE, 1UL, 0UL, 0UL, 0UL) == 0)
        fprintf(stderr, "[eve-ksm] pid=%ld memory merging enabled\n", (long)getpid());
    else
        fprintf(stderr, "[eve-ksm] pid=%ld PR_SET_MEMORY_MERGE failed: %s\n",
                (long)getpid(), strerror(errno));
}

__attribute__((constructor))
static void eve_mango_init(void)
{
    int mango = enabled("EVE_MANGO_POC");
    int ksm = enabled("EVE_KSM");
    if ((!mango && !ksm) || !is_eve_client())
        return;

    /* No global KSM changes. Unsupported/blocked kernels fail open. */
    if (ksm)
        enable_ksm();
    if (!mango)
        return;

    const char *dir = getenv("EVE_MANGO_POC_DIR");
    if (!dir || !*dir)
        return;

    char path[4096];
    int n = snprintf(path, sizeof(path), "%s/%ld.conf", dir, (long)getpid());
    if (n < 0 || (size_t)n >= sizeof(path) || !make_config(path, background_fps(dir))) {
        fprintf(stderr, "[eve-mango-poc] pid=%ld cannot initialize config\n", (long)getpid());
        return;
    }

    /* Runtime config, not a fixed MANGOHUD_CONFIG FPS override. */
    if (unsetenv("MANGOHUD_CONFIG") || unsetenv("MANGOHUD_FPS_LIMIT") ||
        unsetenv("DXVK_FRAME_RATE") || setenv("MANGOHUD_CONFIGFILE", path, 1) ||
        setenv("MANGOHUD", "1", 1) || setenv("DXVK_HUD", "fps", 1)) {
        fprintf(stderr, "[eve-mango-poc] pid=%ld environment setup failed\n", (long)getpid());
        return;
    }
    fprintf(stderr, "[eve-mango-poc] pid=%ld config=%s\n", (long)getpid(), path);
}
