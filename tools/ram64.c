/* Preloaded into Wine for the reference run of a spec with "reference_ram_mb": the program sees a machine with that
 * much memory. LINK steps to its next .ILK address by the size of physical memory (at least 64 MB). The recompiled
 * host reports 64 MB, so the original has to see the same, or it gives up where the recompiled one does not
 * (docs/quirks.md). Wine asks from 32-bit and 64-bit code, so it is built both ways. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/sysinfo.h>
#include <unistd.h>
#define RAM ((unsigned long)RAM_MB << 20)
int sysinfo(struct sysinfo *i) {
    static int (*real)(struct sysinfo *);
    if (!real) real = (int (*)(struct sysinfo *))dlsym(RTLD_NEXT, "sysinfo");
    int r = real(i);
    if (!r) { i->totalram = RAM / i->mem_unit; i->freeram = RAM / 2 / i->mem_unit; i->sharedram = i->bufferram = 0; }
    return r;
}
long sysconf(int name) {
    static long (*real)(int);
    if (!real) real = (long (*)(int))dlsym(RTLD_NEXT, "sysconf");
    if (name == _SC_PHYS_PAGES || name == _SC_AVPHYS_PAGES) return RAM / real(_SC_PAGESIZE);
    return real(name);
}
#include <stdio.h>
#include <string.h>
static FILE *fake(void) {
    static char text[256];
    int n = snprintf(text, sizeof text, "MemTotal: %lu kB\nMemFree: %lu kB\nMemAvailable: %lu kB\nBuffers: 0 kB\nCached: 0 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB\n",
                     RAM >> 10, RAM >> 11, RAM >> 11);
    return fmemopen(text, (size_t)n, "r");
}
FILE *fopen(const char *path, const char *mode) {
    static FILE *(*real)(const char *, const char *);
    if (!real) real = (FILE *(*)(const char *, const char *))dlsym(RTLD_NEXT, "fopen");
    return strcmp(path, "/proc/meminfo") ? real(path, mode) : fake();
}
FILE *fopen64(const char *path, const char *mode) { return fopen(path, mode); }
