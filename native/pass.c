/* Run one lifted DOSX32 pass: load its image, serve its Win32 imports, execute the generated C. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <time.h>
#include <unicorn/unicorn.h>
#include "host.h"
#include "memstatus.h"
#include "util.h"
#include "rt32.h"
#include "passlayout.h"
#include "valloc.h"
#include "reloc.h"

#define SIZE (MASK + 1u)
/* where LINK maps its .ilk, for a 32-bit build (native/modules.c), and how much of that has memory behind it */
#ifdef ILK_WINDOW_7
#define WINDOW 0x4fff0000u
#else
#define WINDOW 0x43ff0000u
#endif
#define WINDOW_BACKED 0x04000000u
/* The Windows a tool is told it runs on, as GetVersion gives it: build << 16 | minor << 8 | major. NT 4.0 unless the spec
 * says otherwise. It matters: from 5.0 on, the 7.1 run-time takes its memory from HeapAlloc and not from a heap of its
 * own, and Visual C++ 7.1 orders some functions by where their records lie (docs/quirks.md). */
#ifndef LAST_ADDRESS                 /* the end of the address space as GetSystemInfo gives it: LINK 7.10 spaces its .ilk mappings by it */
#define LAST_ADDRESS 0x7ffeffffu
#endif
#ifndef WINDOWS
#define WINDOWS 0x05650004u
#endif
#define STUB (SIZE - 0x100000u)
#ifndef HEAP
#define HEAP 0x1000000u
#endif
/* LOW_STACK puts the stack below the program, where Windows has it. LINK 7.10 needs that: it compares records with the
 * top byte of a stack address in their padding, and 0 there makes a relink drop the symbols it has already
 * (docs/quirks.md). */
#ifdef LOW_STACK
#define STACK 0x1e0000u
#define SPACE_END (SIZE - 0x1100000u)
#else
#define STACK (SIZE - 0x1000000u)
#define SPACE_END (STACK - 0x100000u)
#endif
#define TEB 0x200000u
#define CMD 0x210000u
#define ENVA 0x211000u
#define MODN 0x221000u
#define GDT 0x1f0000u
#define BAD 0xffffffffu
#define FIXED_TIME 725000000            /* fixed clock, so output is reproducible */

#ifdef PE_MODULES
int host_windows_x87 = 1;          /* a module build whose driver does not set it is a Win32 tool */
#else
int host_windows_x87;              /* set by the drivers of Win32 tools; C 7.0 and VC 1.5 ran under a DOS extender */
#endif
static uint8_t *mem;
static uint32_t *seen_addr; static size_t nseen, capseen;
static void note_interpreted(uint32_t a) {
    static uint8_t *bits;                               /* one bit per guest address: each is listed once */
    if (!bits && !(bits = calloc((MASK + 1u) / 8 + 1, 1))) die("out of memory");
    if (bits[(a & MASK) >> 3] >> (a & 7) & 1) return;
    bits[(a & MASK) >> 3] |= (uint8_t)(1u << (a & 7));
    if (nseen == capseen) { capseen = capseen ? capseen * 2 : 256; seen_addr = realloc(seen_addr, capseen * sizeof *seen_addr); if (!seen_addr) die("out of memory"); }
    seen_addr[nseen++] = a;
}
static void write_profile(const char *name) {
    const char *dir = getenv("MSC7_PROFILE"); char path[900]; FILE *f; size_t k;
    if (!dir || !nseen) return;
    snprintf(path, sizeof path, "%s/%s.addr", dir, name);
    if (!(f = fopen(path, "a"))) return;
    for (k = 0; k < nseen; k++) fprintf(f, "%x\n", (unsigned)seen_addr[k]);
    fclose(f);
}
int host_keep_case;              /* set by hosts whose tool expects NTFS names (Borland); the MS passes expect DOS ones */
static uc_engine *uc;
static CPU cpu;
static uint32_t lasterr, nexthandle = 16, brk_ = HEAP, image_base;
static char *temp_of[1024];                  /* files to remove when their handle closes */
static int files[1024], std_h[3] = {1, 2, 3}, exited = -1;
static struct { char dir[512], pat[64]; DIR *d; } finds[1024];
static int proc_code[1024];

static uint32_t r32(uint32_t a) { return rd32(&cpu, a); }
static void w32(uint32_t a, uint32_t v) { memcpy(mem + (a & MASK), &v, 4); }
static void w16(uint32_t a, uint16_t v) { memcpy(mem + (a & MASK), &v, 2); }

/* Code page 1252: 0x80-0x9F are not Latin-1. Windows maps the five unassigned bytes to themselves. */
static const uint16_t high_1252[32] = {0x20ac, 0x81, 0x201a, 0x192, 0x201e, 0x2026, 0x2020, 0x2021, 0x2c6, 0x2030,
    0x160, 0x2039, 0x152, 0x8d, 0x17d, 0x8f, 0x90, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2013, 0x2014, 0x2dc,
    0x2122, 0x161, 0x203a, 0x153, 0x9d, 0x17e, 0x178};
static uint16_t cp1252_unit(int b) { return b >= 0x80 && b < 0xa0 ? high_1252[b - 0x80] : (uint16_t)b; }
static int cp1252_byte(int u) {                                /* -1: not in the code page */
    int k;
    if (u < 0x80 || (u >= 0xa0 && u < 0x100)) return u;
    for (k = 0; k < 32; k++) if (high_1252[k] == u) return 0x80 + k;
    return -1;
}
static char *str(uint32_t a) { return (char *)mem + (a & MASK); }
static uint32_t fail(uint32_t code, uint32_t ret) { lasterr = code; return ret; }
static uint32_t newh(int fd) {
    uint32_t h = nexthandle;
    if (h < 1024) nexthandle += 4;
    else {                          /* all numbers used once: take a closed one (Borland opens each header afresh) */
        for (h = 16; h < 1024 && (files[h] || finds[h].d); h += 4) ;
        if (h >= 1024) die("out of handles");
    }
    files[h] = fd + 1; return h;
}
static int fd_of(uint32_t h) { return h < 1024 ? files[h] - 1 : -1; }

static void filetime(uint32_t p, time_t t) {
    uint64_t v = ((uint64_t)t + 11644473600ull) * 10000000ull;
    w32(p, (uint32_t)v); w32(p + 4, (uint32_t)(v >> 32));
}
/* a file's time, with the fraction of a second Windows keeps where the host's stat gives one */
static void file_time(uint32_t p, const struct stat *st, const char *path, int fd) {
    uint64_t v = ((uint64_t)st->st_mtime + 11644473600ull) * 10000000ull;
#ifdef __linux__
    v += (uint64_t)st->st_mtim.tv_nsec / 100; (void)path; (void)fd;
#else       /* Windows itself knows: LINK compares this time with the one in its .ilk */
    { uint64_t exact = host_file_time(path, fd); if (exact) v = exact; }
#endif
    w32(p, (uint32_t)v); w32(p + 4, (uint32_t)(v >> 32));
}
static void systime(uint32_t p, time_t t) {
    struct tm *g = gmtime(&t);
    w16(p, (uint16_t)(g->tm_year + 1900)); w16(p + 2, (uint16_t)(g->tm_mon + 1)); w16(p + 4, (uint16_t)g->tm_wday);
    w16(p + 6, (uint16_t)g->tm_mday); w16(p + 8, (uint16_t)g->tm_hour); w16(p + 10, (uint16_t)g->tm_min);
    w16(p + 12, (uint16_t)g->tm_sec); w16(p + 14, 0);
}

static uint32_t find_next(uint32_t h, uint32_t out) {
    struct dirent *e; char full[900]; struct stat st;
    if (h >= 1024 || !finds[h].d) return fail(18, 0);
    while ((e = readdir(finds[h].d))) {
        size_t k;
        if (e->d_name[0] == '.' || !wild_match(finds[h].pat, e->d_name)) continue;
        snprintf(full, sizeof full, "%s/%s", finds[h].dir, e->d_name);
        if (stat(full, &st)) continue;
        memset(mem + (out & MASK), 0, 318);
        w32(out, S_ISDIR(st.st_mode) ? 0x10 : 0x20);
        file_time(out + 4, &st, full, -1); file_time(out + 12, &st, full, -1); file_time(out + 20, &st, full, -1);
        w32(out + 32, (uint32_t)st.st_size);
        for (k = 0; e->d_name[k] && k < 259; k++) mem[(out + 44 + k) & MASK] = (uint8_t)(host_keep_case ? (unsigned char)e->d_name[k] : toupper((unsigned char)e->d_name[k]));
        return 1;
    }
    return fail(18, 0);
}

static uint32_t create_process(const uint32_t *a) {
    const char *line = a[1] ? str(a[1]) : str(a[0]);
    const char *src = a[0] ? str(a[0]) : line, *p, *tail;
    char tool[64]; size_t n = 0; uint32_t h; char *hex = NULL;
    for (p = src; *p && (*p != ' ' || a[0]); p++) { if (*p == '\\' || *p == '/') n = 0; else if (n < 63) tool[n++] = (char)toupper((unsigned char)*p); }
    tool[n] = 0; if (strchr(tool, '.')) *strchr(tool, '.') = 0;
    tail = strchr(line, ' '); while (tail && *tail == ' ') tail++;
    if (a[6]) {                                             /* child environment block */
        uint32_t e = a[6];
        while (mem[e & MASK] || mem[(e + 1) & MASK]) e++;
        hex = env_to_hex(mem + (a[6] & MASK), e + 2 - a[6]);
    }
    {   /* 32-bit passes receive the whole command line; DOS programs only the tail */
        char path[700], rel[80]; unsigned char hd[64]; FILE *f; int is32 = 0;
        snprintf(rel, sizeof rel, "C:\\BIN\\%s.EXE", tool); host_path(rel, path, sizeof path);
        if ((f = fopen(path, "rb"))) {
            if (fread(hd, 1, 64, f) == 64) { uint32_t lfa; char sig[2]; memcpy(&lfa, hd + 60, 4);
                if (lfa && !fseek(f, (long)lfa, SEEK_SET) && fread(sig, 1, 2, f) == 2) is32 = sig[0] == 'P' && sig[1] == 'E'; }
            fclose(f);
        }
        /* the child inherits the standard handles this tool set up (CL sends its passes' stderr to stdout) */
        int saved[3], k;
        fflush(NULL);
        for (k = 0; k < 3; k++) { int fd = fd_of((uint32_t)std_h[k]); saved[k] = -1; if (fd >= 0 && fd != k) { saved[k] = dup(k); dup2(fd, k); } }
        h = newh(-1); proc_code[h] = spawn(tool, is32 ? line : tail ? tail : "", hex) & 0xff;
        for (k = 0; k < 3; k++) if (saved[k] >= 0) { dup2(saved[k], k); close(saved[k]); }
    }
    free(hex);
    w32(a[9], h); w32(a[9] + 4, h); w32(a[9] + 8, 0x200); w32(a[9] + 12, 0x201);
    return 1;
}

static uint32_t tls[64], ntls, rsrc_rva;       /* the headers are not loaded: load_image keeps the resource RVA */
/* a UTF-16 guest string as Latin-1 */
static const char *narrow(uint32_t a) {
    static char s[700]; size_t n;
    for (n = 0; n < sizeof s - 1 && (mem[(a + 2 * n) & MASK] || mem[(a + 2 * n + 1) & MASK]); n++) s[n] = (char)mem[(a + 2 * n) & MASK];
    s[n] = 0; return s;
}
/* LoadStringA from the image's own string-table resources (blocks of 16 counted UTF-16 strings) */
static uint32_t load_string(uint32_t id, uint32_t out, uint32_t max, int wide) {
    uint32_t rsrc = image_base + rsrc_rva, dir = rsrc, want[2], level, k, p;
    want[0] = 6; want[1] = id / 16 + 1;
    for (level = 0; level < 3; level++) {
        uint32_t count = (r32(dir + 12) & 0xffff) + (r32(dir + 12) >> 16), found = 0;
        for (k = 0; k < count && !found; k++) {
            uint32_t name = r32(dir + 16 + 8 * k), off = r32(dir + 20 + 8 * k);
            if (level == 2 || name == want[level]) found = off;
        }
        if (!found) return fail(1814, 0);
        dir = rsrc + (found & 0x7fffffffu);
    }
    p = image_base + r32(dir);
    for (k = 0; k < id % 16; k++) p += 2 + 2 * (r32(p) & 0xffff);
    {   uint32_t n = r32(p) & 0xffff, j;
        if (!max) return 0;
        if (n > max - 1) n = max - 1;
        if (wide) { for (j = 0; j < n; j++) w16(out + 2 * j, (uint16_t)r32(p + 2 + 2 * j)); w16(out + 2 * n, 0); return n; }
        for (j = 0; j < n; j++) mem[(out + j) & MASK] = mem[(p + 2 + 2 * j) & MASK];
        mem[(out + n) & MASK] = 0; return n;
    }
}

/* Returns the value for EAX. *nargs is set for the one cdecl function. */
static uint32_t api(const char *name, uint32_t sp) {
    uint32_t a[10]; int k; char path[700];
#define IS(s) (!strcmp(name, "_" s))
    char base[64]; const char *at = strchr(name, '@'); size_t len = at ? (size_t)(at - name) : strlen(name);
    if (len >= sizeof base) die("bad import %s", name);
    memcpy(base, name, len); base[len] = 0; name = base;
    for (k = 0; k < 10; k++) a[k] = r32(sp + 4 + 4 * (uint32_t)k);
    static int trace = -1;
    if (trace < 0) trace = getenv("MSC7_TRACE") != NULL;
    if (trace) fprintf(stderr, "api %s %x %x %x %x %x\n", name, a[0], a[1], a[2], a[3], a[4]);
    if (IS("CreateFileA")) {
        static const int disp[] = {0, O_CREAT | O_EXCL, O_CREAT | O_TRUNC, 0, O_CREAT, O_TRUNC};
        int wr = (a[1] & 0x40000000u) != 0, rd = (a[1] & 0x80000000u) != 0, fd;
        host_path(str(a[0]), path, sizeof path);
        fd = open(path, (wr && rd ? O_RDWR : wr ? O_WRONLY : O_RDONLY) | O_BINARY | (a[4] < 6 ? disp[a[4]] : 0), 0644);
        if (trace) fprintf(stderr, "    \"%.120s\" -> %s fd %d errno %d\n", str(a[0]), path, fd, fd < 0 ? errno : 0);
        if (fd < 0) return fail(a[4] == 1 && errno == EEXIST ? 80 : 2, BAD);
        {   uint32_t h = newh(fd); free(temp_of[h]); temp_of[h] = NULL;
            if (a[5] & 0x04000000u) { temp_of[h] = malloc(strlen(path) + 1); if (temp_of[h]) strcpy(temp_of[h], path); }   /* delete on close */
            return h; }
    }
    if (IS("ReadFile") || IS("WriteFile")) {
        int fd = fd_of(a[0]), n;
        if (fd < 0) return fail(6, 0);
        n = IS("ReadFile") ? (int)read(fd, str(a[1]), a[2]) : (int)write(fd, str(a[1]), a[2]);
        if (n < 0) return fail(5, 0);
        if (a[3]) w32(a[3], (uint32_t)n);
        return 1;
    }
    /* A seek before the start is ERROR_NEGATIVE_SEEK (131), as on Windows: the run-time's open of a text file for update
       seeks to one byte before the end to look for a ^Z and accepts that error, and only that one, for an empty file. */
    if (IS("SetFilePointer")) { int fd = fd_of(a[0]); long at_ = fd < 0 ? -1 : lseek(fd, (int32_t)a[1], (int)a[3]); return at_ < 0 ? fail(fd >= 0 && errno == EINVAL ? 131 : 25, BAD) : (uint32_t)at_; }
    if (IS("SetEndOfFile")) {
        int fd = fd_of(a[0]);
#ifdef _WIN32
        _chsize(fd, lseek(fd, 0, SEEK_CUR));
#else
        if (ftruncate(fd, lseek(fd, 0, SEEK_CUR))) return 0;
#endif
        return 1;
    }
    if (IS("FlushFileBuffers") || IS("SetConsoleMode") || IS("SetConsoleCtrlHandler") || IS("SetEnvironmentVariableA") || IS("VirtualFree")) return 1;
    if (IS("GetStdHandle")) { int n = -(int32_t)a[0] - 10; return n >= 0 && n < 3 ? (uint32_t)std_h[n] : BAD; }
    if (IS("SetStdHandle")) { int n = -(int32_t)a[0] - 10; if (n >= 0 && n < 3) std_h[n] = (int)a[1]; return 1; }
    if (IS("GetFileType")) { int fd = fd_of(a[0]); return fd >= 0 && fd <= 2 ? 2 : 1; }
    if (IS("GetFileAttributesA")) { struct stat st; host_path(str(a[0]), path, sizeof path); return stat(path, &st) ? fail(2, BAD) : S_ISDIR(st.st_mode) ? 0x10 : 0x20; }
    if (IS("DeleteFileA")) { host_path(str(a[0]), path, sizeof path); if (getenv("KEEP")) return 1; return unlink(path) ? fail(2, 0) : 1; }
    if (IS("CloseHandle")) { int fd = fd_of(a[0]); if (a[0] >= 1024 || !files[a[0]]) return fail(6, 0); files[a[0]] = 0; if (fd > 2) close(fd); if (temp_of[a[0]]) { unlink(temp_of[a[0]]); free(temp_of[a[0]]); temp_of[a[0]] = NULL; } return 1; }
    if (IS("DuplicateHandle")) { int fd = fd_of(a[1]); if (fd < 0) return fail(6, 0); w32(a[3], newh(fd > 2 ? dup(fd) : fd)); return 1; }
    if (IS("GetFileTime")) { struct stat st; if (fstat(fd_of(a[0]), &st)) return 0; for (k = 1; k < 4; k++) if (a[k]) file_time(a[k], &st, NULL, fd_of(a[0])); return 1; }
    if (IS("GetFileSize")) { struct stat st; int fd = fd_of(a[0]); if (fd < 0 || fstat(fd, &st)) return fail(6, BAD); if (a[1]) w32(a[1], (uint32_t)((uint64_t)st.st_size >> 32)); return (uint32_t)st.st_size; }
    if (IS("GetSystemTime")) { systime(a[0], FIXED_TIME); return 0; }
    if (IS("FileTimeToSystemTime")) { uint64_t v = r32(a[0]) | (uint64_t)r32(a[0] + 4) << 32; systime(a[1], (time_t)(v / 10000000ull - 11644473600ull)); return 1; }
    if (IS("GetCurrentDirectoryA")) {                          /* "D:\\" + NUL; a short buffer gets the required size and no text */
        if (a[0] < 4) return 4;
        memcpy(str(a[1]), "D:\\", 4); return 3;
    }
    if (IS("GetEnvironmentStrings")) return ENVA;
    if (IS("GetEnvironmentVariableA")) {
        const char *e = str(ENVA); size_t n = strlen(str(a[0]));
        for (; *e; e += strlen(e) + 1) {
            const char *v = e + n + 1; size_t j = 0;
            while (j < n && e[j] && toupper((unsigned char)e[j]) == toupper((unsigned char)str(a[0])[j])) j++;
            if (j != n || e[n] != '=') continue;
            if (strlen(v) >= a[2]) return (uint32_t)strlen(v) + 1;
            strcpy(str(a[1]), v); return (uint32_t)strlen(v);
        }
        return fail(203, 0);                                    /* ERROR_ENVVAR_NOT_FOUND */
    }
    if (IS("GetFullPathNameA")) {                              /* relative names are under D:\ */
        const char *s = str(a[0]); char full[700]; char *p, *last; size_t n;
        if (!strcmp(s, ".") || ((s[0] == 'D' || s[0] == 'd') && !strcmp(s + 1, ":."))) snprintf(full, sizeof full, "D:\\");  /* the current folder is D:\ itself */
        else if (host_above(s, full, sizeof full)) ;
        else if (s[0] && s[1] == ':') snprintf(full, sizeof full, "%s", s);
        else if (host_absolute(s)) snprintf(full, sizeof full, "Z:%s", s);
        else snprintf(full, sizeof full, "D:%s%s", s[0] == '\\' || s[0] == '/' ? "" : "\\", s);
        for (p = full; *p; p++) if (*p == '/') *p = '\\';
        n = strlen(full); if (n >= a[1]) return (uint32_t)n + 1;
        memcpy(str(a[2]), full, n + 1);
        if (a[3]) { last = strrchr(full, '\\'); w32(a[3], last && last[1] ? a[2] + (uint32_t)(last + 1 - full) : 0); }
        return (uint32_t)n;
    }
    if (IS("FileTimeToDosDateTime")) {
        uint64_t v = r32(a[0]) | (uint64_t)r32(a[0] + 4) << 32; time_t t = (time_t)(v / 10000000ull - 11644473600ull); struct tm *g = gmtime(&t);
        w16(a[1], (uint16_t)((g->tm_year - 80) << 9 | (g->tm_mon + 1) << 5 | g->tm_mday));
        w16(a[2], (uint16_t)(g->tm_hour << 11 | g->tm_min << 5 | g->tm_sec / 2)); return 1;
    }
    if (IS("GetSystemInfo")) {                                 /* one 386-class processor, 4 KB pages */
        memset(str(a[0]), 0, 36); w32(a[0] + 4, 0x1000); w32(a[0] + 8, 0x10000); w32(a[0] + 12, LAST_ADDRESS);
        w32(a[0] + 16, 1); w32(a[0] + 20, 1); w32(a[0] + 24, 586); w32(a[0] + 28, 0x10000); return 0;
    }
    if (IS("GetVolumeInformationA")) {                         /* an NTFS volume, so names keep their case */
        if (a[1] && a[2]) mem[a[1] & MASK] = 0;
        if (a[3]) w32(a[3], 0x12345678u);
        if (a[4]) w32(a[4], 255);
        if (a[5]) w32(a[5], 6);                                /* case preserved, Unicode: what NTFS reports */
        if (a[6] && a[7] >= 5) memcpy(str(a[6]), "NTFS", 5);
        return 1;
    }
    /* one thread, no user interface: what Borland C++ 5.02's run-time asks for at start-up */
    if (IS("EnterCriticalSection") || IS("LeaveCriticalSection") || IS("InitializeCriticalSection")) return 0;
    /* one thread a process; Visual C++ 6.0 names its temporary files after it, so copies running at once must differ. Five
       digits at most, so the names keep their length (which can change an object) */
    if (IS("GetCurrentThreadId")) return (uint32_t)(getpid() - 1) % 99999u + 1;
    if (IS("FreeLibrary") || IS("VirtualProtect")) { if (!strcmp(name, "_VirtualProtect") && a[3]) w32(a[3], 0x40); return 1; }
    if (IS("LoadLibraryA")) return fail(126, 0);               /* optional DLLs are absent */
    if (IS("GetACP")) return 1252;
    if (IS("IsDBCSLeadByteEx") || IS("EnumThreadWindows")) return 0;
    if (IS("MultiByteToWideChar")) {                           /* code page 1252, as the reference machine uses */
        int n = (int32_t)a[3] < 0 ? (int)strlen(str(a[2])) + 1 : (int)a[3], j;
        if (a[5]) { if (n > (int)a[5]) return fail(122, 0); for (j = 0; j < n; j++) w16(a[4] + 2 * j, cp1252_unit(mem[(a[2] + j) & MASK])); }
        return (uint32_t)n;
    }
    if (IS("GlobalMemoryStatus")) {
        memcpy(str(a[0]), memory_status, sizeof memory_status); return 0;
    }
    if (IS("MessageBoxA")) { fprintf(stderr, "%s: %s\n", str(a[2]), str(a[1])); return 1; }
    /* what Borland C++ 5.5.1's run-time adds */
    if (IS("LoadStringA") || IS("LoadStringW")) return load_string(a[1], a[2], a[3], IS("LoadStringW"));
    if (IS("CreateFileW") || IS("GetFileAttributesW")) {
        uint32_t t = 0x2000000u - 0x1000u;                     /* a scratch spot below the stack for the narrowed name */
        snprintf(str(t), 700, "%s", narrow(a[0]));
        w32(sp + 4, t); return api(IS("CreateFileW") ? "_CreateFileA@28" : "_GetFileAttributesA@4", sp);
    }
    if (IS("TlsAlloc")) return ntls < 64 ? ntls++ : BAD;
    if (IS("TlsGetValue")) { lasterr = 0; return a[0] < 64 ? tls[a[0]] : 0; }
    if (IS("TlsSetValue")) { if (a[0] >= 64) return 0; tls[a[0]] = a[1]; return 1; }
    if (IS("TlsFree")) return 1;
    if (IS("LocalAlloc")) { uint32_t n = (a[1] + 15) & ~15u, p; if (!block_fits(brk_, a[1], SPACE_END)) return fail(8, 0); p = brk_ + 8; brk_ += n + 16; w32(p - 8, a[1]); return p; }
    if (IS("LocalReAlloc")) { uint32_t n = (a[1] + 15) & ~15u, old = r32(a[0] - 8), p; if (a[1] <= old) return a[0];
        if (!block_fits(brk_, a[1], SPACE_END)) return fail(8, 0); p = brk_ + 8; brk_ += n + 16; w32(p - 8, a[1]); memcpy(mem + p, mem + a[0], old); if (a[2] & 0x40) memset(mem + p + old, 0, a[1] - old); return p; }
#ifdef HOST_NTDLL_CRT                             /* spec key ntdll_crt */
    if (IS("DbgPrint")) return 0;
#endif
    if (IS("LocalFree")) return 0;
    if (IS("LoadLibraryExA")) return fail(126, 0);
    if (IS("GetOEMCP")) return 437;
    if (IS("GetThreadLocale")) return 0x409;
    if (IS("GetCPInfo")) { memset(str(a[1]), 0, 20); w32(a[1], 1); mem[(a[1] + 4) & MASK] = '?'; return 1; }
    if (IS("GetLocaleInfoA") || IS("GetLocaleInfoW")) {        /* English (United States), for setlocale */
        /* what Windows gives for 0x01 to 0x57 and from 0x1001. A question left open is not harmless: the C run-time takes
           the failure for a null pointer (docs/quirks.md). */
        static const char *const low[] = {
        "0409", "English (United States)", "ENU", "English", "1", "United States", "USA", "United States", "0409", "1", "437", ",", "1", ".", ",",
        "3;0", "2", "1", "0123456789", "$", "USD", ".", ",", "3;0", "2", "2", "0", "0", "/", ":", "M/d/yyyy", "dddd, MMMM d, yyyy", "0", "0", "0", "1",
        "0", "0", "0", "AM", "PM", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "Mon", "Tue", "Wed", "Thu", "Fri",
        "Sat", "Sun", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December", "Jan",
        "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "", "-", "3", "0", "1", "0", "1", "0" };
        static const char *const high[] = {
        "English", "United States", "h:mm:ss tt", "1252", "0", "MMMM yyyy", "US Dollar", "US Dollar", "1", "1", "0", "6", "0", "", "", "1", "10000",
        "037", "Default", "1" };
        uint32_t id = a[1] & 0xffff;
        const char *v = id - 1 < sizeof low / sizeof *low ? low[id - 1] : id - 0x1001 < sizeof high / sizeof *high ? high[id - 0x1001] :
                        id == 0x59 ? "en" : id == 0x5a ? "US" : 0;
        size_t j, n;
        if (!v) return fail(87, 0);
        n = strlen(v) + 1;
        if (!a[3]) return (uint32_t)n;                          /* size query */
        if (a[3] < n) return fail(122, 0);
        if (IS("GetLocaleInfoW")) for (j = 0; j < n; j++) w16(a[2] + 2 * (uint32_t)j, (uint16_t)v[j]); else strcpy(str(a[2]), v);
        return (uint32_t)n;
    }
    if (IS("GetLocaleInfoA") || IS("GetDateFormatA")) return fail(87, 0);
    if (IS("CharToOemA")) { if (a[0] != a[1]) strcpy(str(a[1]), str(a[0])); return 1; }
    if (IS("GetShortPathNameA")) { size_t n = strlen(str(a[0])); if (n >= a[2]) return (uint32_t)n + 1; memmove(str(a[1]), str(a[0]), n + 1); return (uint32_t)n; }
    if (IS("GetStringTypeW")) {
        int n = (int32_t)a[2], j;
        for (j = 0; j < n; j++) { int ch = mem[(a[1] + 2 * j) & MASK];
            w16(a[3] + 2 * j, (uint16_t)(isupper(ch) ? 0x101 : islower(ch) ? 0x102 : isdigit(ch) ? 0x84 : isspace(ch) ? 0x8 : iscntrl(ch) ? 0x20 : 0x10)); }
        return 1;
    }
    if (IS("WideCharToMultiByte")) {
        int n = (int32_t)a[3], j;
        if (n < 0) { for (n = 0; mem[(a[2] + 2 * n) & MASK]; n++) ; n++; }
        if (a[5]) { if (n > (int)a[5]) return fail(122, 0); for (j = 0; j < n; j++) { int b = cp1252_byte((int)(r32(a[2] + 2 * j) & 0xffff)); mem[(a[4] + j) & MASK] = (uint8_t)(b < 0 ? '?' : b); } }
        return (uint32_t)n;
    }
    if (IS("GetSystemTimeAsFileTime")) { filetime(a[0], FIXED_TIME); return 0; }
    if (IS("GetTimeZoneInformation")) { memset(str(a[0]), 0, 172); return 0; }
    if (IS("GetVersionExA")) { w32(a[0] + 4, WINDOWS & 0xff); w32(a[0] + 8, WINDOWS >> 8 & 0xff); w32(a[0] + 12, WINDOWS >> 16); w32(a[0] + 16, 2); mem[(a[0] + 20) & MASK] = 0; return 1; }
    if (IS("VirtualQuery")) {
        uint32_t page = a[0] & ~0xfffu, f[7];
        f[0] = page; f[1] = page >= image_base && page < HEAP ? image_base : page; f[2] = 4; f[3] = 0x1000; f[4] = 0x1000; f[5] = 4; f[6] = 0x20000;
        memcpy(str(a[1]), f, sizeof f); return sizeof f;
    }
    if (IS("RegOpenKeyExA") || IS("RegQueryValueExA")) return 2;   /* no registry: ERROR_FILE_NOT_FOUND */
    if (IS("RegCloseKey")) return 0;
    if (IS("RegCreateKeyExA")) return 5;                       /* no registry to write: ERROR_ACCESS_DENIED */
    if (IS("RegQueryInfoKeyA")) return 6;
    if (IS("lstrlenA")) return a[0] ? (uint32_t)strlen(str(a[0])) : 0;
    if (IS("lstrcpyA")) { memmove(str(a[0]), str(a[1]), strlen(str(a[1])) + 1); return a[0]; }
    if (IS("lstrcmpiA")) { const unsigned char *x = (const unsigned char *)str(a[0]), *y = (const unsigned char *)str(a[1]); while (*x && tolower(*x) == tolower(*y)) x++, y++; return (uint32_t)(tolower(*x) - tolower(*y)); }
    if (IS("OemToCharA")) { if (a[0] != a[1]) strcpy(str(a[1]), str(a[0])); return 1; }
    if (IS("CharUpperA") || IS("CharLowerA")) {                /* a string, or one character in the low word */
        int up = IS("CharUpperA"); char *q;
        if (a[0] < 0x10000) return (uint32_t)(up ? toupper((int)a[0] & 0xff) : tolower((int)a[0] & 0xff));
        for (q = str(a[0]); *q; q++) *q = (char)(up ? toupper((unsigned char)*q) : tolower((unsigned char)*q));
        return a[0];
    }
    if (IS("CharUpperBuffA")) { uint32_t j; char *q = str(a[0]); for (j = 0; j < a[1]; j++) q[j] = (char)toupper((unsigned char)q[j]); return a[1]; }
    if (IS("GetSystemMetrics")) return 0;                      /* no display, no DBCS */
    if (IS("GetUserDefaultLangID")) return 0x409;
    if (IS("GetTickCount")) return 0;
    if (IS("FlushViewOfFile") || IS("SetFileAttributesA")) return 1;
    if (IS("OutputDebugStringA")) return 0;
    if (IS("IIDFromString")) {                                 /* "{xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx}" to a GUID */
        const char *s = narrow(a[0]); unsigned d1, d2, d3, b[8]; int n = 0, j;
        if (sscanf(s, "{%8x-%4x-%4x-%2x%2x-%2x%2x%2x%2x%2x%2x}%n", &d1, &d2, &d3, &b[0], &b[1], &b[2], &b[3], &b[4], &b[5], &b[6], &b[7], &n) != 11 || n != 38 || s[n]) return 0x800401f4u;   /* CO_E_IIDSTRING */
        w32(a[1], d1); w16(a[1] + 4, (uint16_t)d2); w16(a[1] + 6, (uint16_t)d3);
        for (j = 0; j < 8; j++) mem[(a[1] + 8 + j) & MASK] = (uint8_t)b[j];
        return 0;
    }
    if (IS("RaiseException")) die("the compiler raised Win32 exception %08x", (unsigned)a[0]);
    if (IS("GetCommandLineA")) return CMD;
    if (IS("GetLastError")) return lasterr;
    if (IS("VirtualAlloc")) {
        /* A Win32 tool gets 64 KB boundaries, as on Windows. The MS DOSX32 passes take the block where the last one ended,
           sized in 4 KB pages like their original DPMI host: their front ends order some symbols by address. */
        uint32_t at;
        if (a[0]) return a[0];
        if (!(at = valloc_for(&brk_, a[1], SPACE_END, host_windows_x87))) return fail(8, 0);
        return at;
    }
    if (IS("GetCurrentProcess")) return BAD;
    /* The passes name their temporary files from the process id (D:\000256sy and so on), so two compiles in one
       directory with one fixed id overwrite each other's files and hang. The host's own id keeps them apart. */
    if (IS("GetCurrentProcessId")) return (uint32_t)getpid();
    if (IS("RtlUnwind")) { w32(TEB, a[0] ? a[0] : BAD); return cpu.g.r[0]; }
    if (IS("GetConsoleMode")) { w32(a[1], 3); return 1; }
    if (IS("FindFirstFileA")) {
        char *slash; uint32_t h; host_path(str(a[0]), path, sizeof path);
        h = newh(-1); slash = strrchr(path, '/'); if (!slash) return fail(2, BAD);
        *slash = 0; snprintf(finds[h].dir, sizeof finds[h].dir, "%s", path); snprintf(finds[h].pat, sizeof finds[h].pat, "%s", slash + 1);
        finds[h].d = opendir(path);
        if (!finds[h].d || !find_next(h, a[1])) return fail(2, BAD);
        return h;
    }
    if (IS("FindNextFileA")) return find_next(a[0], a[1]);
    if (IS("FindClose")) { if (a[0] < 1024) { if (finds[a[0]].d) closedir(finds[a[0]].d); finds[a[0]].d = NULL; files[a[0]] = 0; } return 1; }
    if (IS("CreateProcessA")) return create_process(a);
    if (IS("WaitForSingleObject")) return 0;
    if (IS("GetExitCodeProcess")) { w32(a[1], a[0] < 1024 ? (uint32_t)proc_code[a[0]] : 1); return 1; }
    if (IS("ExitProcess")) { exited = (int)(a[0] & 0x7fffffff); return 0; }   /* negative here means still running */
    if (IS("TerminateProcess")) { exited = (int)(a[1] & 0x7fffffff); return 0; }        /* only ever itself: the C run-time on a fault */
    if (IS("GetSystemDefaultLCID")) return 0x409;            /* English (United States), as GetACP and GetLocaleInfo say */
    if (IS("IsBadStringPtrA")) return 0;
#ifdef HOST_STARTUPINFO_SIZE                      /* spec key startupinfo_size */
    if (IS("GetStartupInfoA")) { memset(str(a[0]), 0, HOST_STARTUPINFO_SIZE); w32(a[0], HOST_STARTUPINFO_SIZE); return 0; }
#else
    if (IS("GetStartupInfoA")) { memset(str(a[0]), 0, 48); w32(a[0], 48); return 0; }
#endif
    if (IS("GetPrivateProfileStringA")) {      /* (section, key, default, buffer, size, file): only a missing .INI file */
        struct stat st; size_t n = a[2] ? strlen(str(a[2])) : 0;
        host_path(str(a[5]), path, sizeof path);
        if (!stat(path, &st)) die("%s: reading an .INI file is not supported", str(a[5]));
        while (n && str(a[2])[n - 1] == ' ') n--;                /* Windows drops the default's trailing blanks */
        if (!a[4]) return 0;
        if (n >= a[4]) n = a[4] - 1;
        if (n) memmove(str(a[3]), str(a[2]), n);
        mem[(a[3] + n) & MASK] = 0; return (uint32_t)n;
    }
    if (IS("WritePrivateProfileStringA")) die("writing an .INI file is not supported");
    if (IS("GetModuleFileNameA")) {                            /* truncated copy returns the size passed in */
        size_t n = strlen(str(MODN));
        if (a[2] <= n) { if (a[2]) { memcpy(str(a[1]), str(MODN), a[2] - 1); mem[(a[1] + a[2] - 1) & MASK] = 0; } return a[2]; }
        memcpy(str(a[1]), str(MODN), n + 1); return (uint32_t)n;
    }
    if (IS("GetVersion")) return 0x80000a03u;
    if (IS("GetProcessHeap")) return 0x300;
    if (IS("HeapAlloc") || IS("HeapReAlloc")) {                 /* bump allocator; each block carries its size before it */
        uint32_t size = IS("HeapAlloc") ? a[2] : a[3], old = IS("HeapAlloc") ? 0 : r32(a[2] - 8), p;
        if (!IS("HeapAlloc") && !a[2]) return 0;
        if (!block_fits(brk_, size, SPACE_END)) return fail(8, 0);
        p = brk_ + 8; brk_ += (size + 8 + 15) & ~15u;
        w32(p - 8, size);
        if (!IS("HeapAlloc")) memcpy(mem + (p & MASK), mem + (a[2] & MASK), old < size ? old : size);
        return p;
    }
    if (IS("HeapFree")) return 1;
    if (IS("HeapSize")) return r32(a[2] - 8);
    if (IS("GetModuleHandleA")) {   /* Borland's runtime asks for its shared memory manager, which is never loaded */
        if (a[0] && !strncasecmp(str(a[0]), "borlndmm", 8)) return fail(126, 0);
        return image_base;
    }
    if (IS("GetProcAddress")) {                                 /* export names resolve to their import stub */
        int j; for (j = 0; j < nexports; j++) if (!strncmp(exports_[j].name + 1, str(a[1]), strlen(str(a[1]))) && exports_[j].name[1 + strlen(str(a[1]))] == '@') return STUB + 4 * exports_[j].ordinal;
        return fail(127, 0);
    }
    if (IS("GetLocalTime")) { systime(a[0], FIXED_TIME); return 0; }
    if (IS("FileTimeToLocalFileTime")) { memcpy(mem + (a[1] & MASK), mem + (a[0] & MASK), 8); return 1; }
    if (IS("GetDriveTypeA")) { int dl = toupper((unsigned char)str(a[0])[0]); return (dl == 'C' || dl == 'D') ? 3 : 1; }   /* fixed disk, else no root dir */
    if (IS("GetLogicalDrives")) return 0xc;                    /* C: and D: */
    if (IS("GetFileInformationByHandle")) {
        struct stat st; int fd = fd_of(a[0]);
        if (fd < 0 || fstat(fd, &st)) return fail(6, 0);
        memset(mem + (a[1] & MASK), 0, 52);
        w32(a[1], S_ISDIR(st.st_mode) ? 0x10 : 0x20);
        file_time(a[1] + 4, &st, NULL, fd); file_time(a[1] + 12, &st, NULL, fd); file_time(a[1] + 20, &st, NULL, fd);
        /* BY_HANDLE_FILE_INFORMATION: three times, the volume's number at 28, the size at 32 (high) and 36, links at 40,
         * the file's own number at 44 and 48 */
        w32(a[1] + 32, (uint32_t)((uint64_t)st.st_size >> 32)); w32(a[1] + 36, (uint32_t)st.st_size);
        w32(a[1] + 40, (uint32_t)st.st_nlink);
        w32(a[1] + 44, (uint32_t)((uint64_t)st.st_ino >> 32)); w32(a[1] + 48, (uint32_t)st.st_ino);
        return 1;
    }
    if (IS("SetCurrentDirectoryA")) return 1;                  /* the current directory is fixed at D: */
    if (IS("MoveFileA")) {
        char dst[700]; host_path(str(a[0]), path, sizeof path); host_path(str(a[1]), dst, sizeof dst);
        return rename(path, dst) ? fail(2, 0) : 1;
    }
    if (IS("SetHandleCount")) return a[0];
    if (IS("UnhandledExceptionFilter")) return 0;              /* EXCEPTION_CONTINUE_SEARCH */
    die("unimplemented import %s", name); return 0;
}

static const int UREG[8] = {UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_ESP, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI};

static uint64_t descriptor(uint32_t base, unsigned access) {
    uint64_t lim = 0xfffff;
    return (lim & 0xffff) | (uint64_t)(base & 0xffffff) << 16 | (uint64_t)access << 40 | (lim >> 16 & 0xf) << 48 |
           (uint64_t)0xC << 52 | (uint64_t)(base >> 24) << 56;
}

#ifdef PE_MODULES
#define UC_LOW 0x10000u         /* never mapped, see native/fault.c */
static void raise_fault(uint32_t at, int writes);
static uint32_t uc_at; static int uc_wrote;
static int uc_fault(uc_engine *u, uc_mem_type type, uint64_t at, int size, int64_t value, void *arg) {
    (void)u; (void)size; (void)value; (void)arg; uc_at = (uint32_t)at; uc_wrote = type == UC_MEM_WRITE_UNMAPPED; return 0;
}
#else
#define UC_LOW 0u
#endif
/* Unicorn (for the few instructions not lifted) with flat segments and FS at the thread block. */
static void start_unicorn(void) {
    uint64_t gdt[4]; uc_x86_mmr r; uint32_t cr0; int cs = 8, ds = 0x10, fs = 0x18;
    if (uc_open(UC_ARCH_X86, UC_MODE_32, &uc) || uc_mem_map_ptr(uc, UC_LOW, SIZE - UC_LOW, UC_PROT_ALL, mem + UC_LOW)) die("cannot start the CPU emulator");
#ifdef PE_MODULES
    {   uc_hook h; if (uc_hook_add(uc, &h, UC_HOOK_MEM_UNMAPPED, (void *)uc_fault, NULL, 1, 0)) die("cannot start the CPU emulator"); }
#endif
#ifdef ILK_WINDOW      /* the interpreter sees the same bytes at both addresses (native/modules.c) */
    if (uc_mem_map_ptr(uc, WINDOW, WINDOW_BACKED, UC_PROT_ALL, mem + (WINDOW & MASK))) die("cannot start the CPU emulator");
#endif
    gdt[0] = 0; gdt[1] = descriptor(0, 0x9B); gdt[2] = descriptor(0, 0x93); gdt[3] = descriptor(TEB, 0x93);
    memcpy(mem + GDT, gdt, sizeof gdt);
    memset(&r, 0, sizeof r); r.base = GDT; r.limit = sizeof gdt - 1;
    uc_reg_write(uc, UC_X86_REG_GDTR, &r);
    uc_reg_read(uc, UC_X86_REG_CR0, &cr0); cr0 |= 1; uc_reg_write(uc, UC_X86_REG_CR0, &cr0);
    uc_reg_write(uc, UC_X86_REG_CS, &cs); uc_reg_write(uc, UC_X86_REG_SS, &ds); uc_reg_write(uc, UC_X86_REG_DS, &ds);
    uc_reg_write(uc, UC_X86_REG_ES, &ds); uc_reg_write(uc, UC_X86_REG_FS, &fs);
    /* The x87 as a new program finds it: all exceptions masked, empty stack. Windows gives 53-bit precision, a DOS
       extender 64: 1e10 * 0.1 is 1e9 only with 53. After a reset Unicorn computes with 64 bits but its control word reads
       as 0, and a program that stores the word and loads it again would get 24 bits and unmasked exceptions. */
    {   uint16_t cw = host_windows_x87 ? 0x27f : 0x37f, sw = 0, tw = 0xffff; uint32_t mxcsr = 0x1f80;
        uc_reg_write(uc, UC_X86_REG_FPCW, &cw); uc_reg_write(uc, UC_X86_REG_FPSW, &sw); uc_reg_write(uc, UC_X86_REG_FPTAG, &tw);
        uc_reg_write(uc, UC_X86_REG_MXCSR, &mxcsr);
    }
}

/* Lifted code and the host write memory without Unicorn seeing it, so an instruction it translated before may have new
 * bytes now. Remember what was there, and drop the translation when it differs. */
static void fresh_code(uint32_t at) {
    static struct { uint32_t at; uint8_t bytes[16]; } seen[4096];
    unsigned k = (at ^ at >> 12) & 4095;
    if (seen[k].at == at && !memcmp(seen[k].bytes, mem + (at & MASK), 16)) return;
    uc_ctl_remove_cache(uc, (uint64_t)at, (uint64_t)at + 16);
    seen[k].at = at; memcpy(seen[k].bytes, mem + (at & MASK), 16);
}

static void interpret_one(void) {
    int k; uint32_t fl = cpu.flags | 2, at = cpu.eip, now = 0, ecx = 0; uc_err e;
    if (!uc) start_unicorn();
    for (k = 0; k < 8; k++) uc_reg_write(uc, UREG[k], &cpu.g.r[k]);
    uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl);
    fresh_code(at);
    e = uc_emu_start(uc, at, 0, 0, 1);
    /* Unicorn 2.1.4: an instruction that writes into the code being run is started again, and the restart uses up a
       count of 1, so nothing happens, for ever. Nothing moved (a REP would have counted ECX down): ask for two. */
    if (!e) { uc_reg_read(uc, UC_X86_REG_EIP, &now); uc_reg_read(uc, UC_X86_REG_ECX, &ecx); if (now == at && ecx == cpu.g.r[1]) e = uc_emu_start(uc, at, 0, 0, 2); }
#ifdef PE_MODULES
    if ((e == UC_ERR_READ_UNMAPPED || e == UC_ERR_WRITE_UNMAPPED) && uc_at < UC_LOW) { raise_fault(uc_at, uc_wrote); return; }
#endif
    if (e) die("crash at %08x: %s", (unsigned)cpu.eip, uc_strerror(e));
    for (k = 0; k < 8; k++) uc_reg_read(uc, UREG[k], &cpu.g.r[k]);
    uc_reg_read(uc, UC_X86_REG_EFLAGS, &cpu.flags); uc_reg_read(uc, UC_X86_REG_EIP, &cpu.eip);
}

static int std_layout;           /* VC 1.5 style standard PE32, not the C 7.0 pre-release layout */
static uint32_t moved_stack;     /* entry stack pointer and end of image of a pass put elsewhere (passlayout.h) */
static uint32_t moved_end;
static void load_image(const char *name, uint32_t *entry) {
    char rel[80], path[700]; FILE *f; long n; unsigned char *d; uint32_t h, v[3], p, rec[6]; uint16_t optsz = 0, magic = 0, nsec = 0;
    snprintf(rel, sizeof rel, "C:\\BIN\\%s.EXE", name); host_path(rel, path, sizeof path);
    if (!(f = fopen(path, "rb"))) die("cannot open %s", path);
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    d = malloc((size_t)n);
    if (!d || fread(d, 1, (size_t)n, f) != (size_t)n) die("cannot read %s", path);
    fclose(f);
    memcpy(&h, d + 0x3c, 4);
    memcpy(&optsz, d + h + 20, 2); memcpy(&magic, d + h + 24, 2); memcpy(&nsec, d + h + 6, 2);
    if (optsz >= 0xe0 && magic == 0x10b) {
        std_layout = 1;                    /* standard PE32: header fields in the optional header */
        uint32_t so = h + 24 + optsz, i;
        memcpy(&v[0], d + h + 24 + 16, 4); memcpy(&v[1], d + h + 24 + 28, 4); memcpy(&v[2], d + h + 24 + 56, 4);
        image_base = v[1];
        memcpy(&rsrc_rva, d + h + 24 + 96 + 16, 4);
        for (i = 0; i < nsec; i++) {
            uint32_t vs, rva, rs, off;
            memcpy(&vs, d + so + 40 * i + 8, 4); memcpy(&rva, d + so + 40 * i + 12, 4);
            memcpy(&rs, d + so + 40 * i + 16, 4); memcpy(&off, d + so + 40 * i + 20, 4);
            if (!off || !rs) continue;                       /* uninitialised data: stays zero */
            if (off + rs > (uint32_t)n || rva >= v[2]) die("bad section %u in %s", (unsigned)i, path);
            {   uint32_t c = vs ? vs : rs; if (c > rs) c = rs; if (c > v[2] - rva) c = v[2] - rva;
                memcpy(mem + image_base + rva, d + off, c); }
        }
        if (pass_base(name)) {                               /* move it, as the relocation table says (passlayout.h) */
            uint32_t at = pass_base(name), rel, size, reserve;
            memcpy(&rel, d + h + 24 + 96 + 40, 4); memcpy(&size, d + h + 24 + 96 + 44, 4); memcpy(&reserve, d + h + 24 + 72, 4);
            if (!rel) die("%s cannot be moved", path);
            if (at > SIZE || v[2] > SIZE - at) die("%s does not fit the guest address space", path);
            memmove(mem + at, mem + image_base, v[2]);
            if (at > image_base) memset(mem + image_base, 0, at - image_base < v[2] ? at - image_base : v[2]);
            if (!pe_relocate(mem + at, v[2], rel, size, at - image_base)) die("%s: bad relocation table", path);
            image_base = at; moved_end = at + v[2]; moved_stack = pass_stack(at, v[2], reserve);
        }
        free(d); *entry = image_base + v[0];
        return;
    }
    memcpy(v, d + h + 0x24, 12);        /* entry, base, size */
    image_base = v[1];
    for (p = h + 0xc4; p + 24 <= (uint32_t)n; p += 24) {
        memcpy(rec, d + p, 24);
        if (!(rec[0] && rec[2] && rec[3] && rec[0] < v[2] && rec[2] + rec[3] <= (uint32_t)n && (rec[4] & 0x2000))) break;
        memcpy(mem + image_base + rec[0], d + rec[2], rec[3] < v[2] - rec[0] ? rec[3] : v[2] - rec[0]);
    }
    free(d); *entry = image_base + v[0];
}

#ifdef PE_MODULES
#include "modules.c"
#endif

int run_pass(const char *name, const char *cmdline) {
    const Pass *p = NULL; int k, stats = getenv("STATS") != NULL, interp_only = getenv("MSC7_INTERP") != NULL; uint32_t entry;
    unsigned long long native = 0, fallback = 0;
    const char *hex = getenv("HOSTENV");
#ifdef PE_MODULES
    return run_modules(name, cmdline);
#endif
    for (k = 0; k < npasses; k++) if (!strcmp(passes[k].name, name)) p = &passes[k];
    if (!p) die("%s was not built into this program", name);
    if (!(mem = calloc(SIZE + 4096, 1))) die("out of memory");
    mem = (uint8_t *)(((uintptr_t)mem + 4095) & ~(uintptr_t)4095);
    cpu.mem = mem;
    load_image(p->name, &entry);
    for (k = 0; k < p->nimp; k++) w32(image_base + p->imp[k].slot, STUB + 4 * p->imp[k].ordinal);
    snprintf(str(CMD), 0x1000, "%s", cmdline);
    if (hex) env_from_hex(hex, mem + ENVA, 0xffff); else default_env(mem + ENVA, 0xffff);
    snprintf(str(MODN), 0x1000, "C:\\BIN\\%s.EXE", name);
    w32(TEB, BAD); w32(TEB + 0x18, TEB); w32(TEB + 4, STACK); w32(TEB + 8, STACK - 0x100000);
    cpu.g.r[4] = STACK - 16;
    if (moved_stack) { cpu.g.r[4] = moved_stack; w32(TEB + 4, moved_stack + 16); w32(TEB + 8, moved_end); }
    files[1] = 1; files[2] = 2; files[3] = 3;
    brk_ = pass_heap_start(name, std_layout, HEAP);
    cpu.mem = mem; cpu.eip = entry; cpu.flags = 0x202;
    while (exited < 0) {
        if (cpu.eip >= STUB) {
            uint32_t ord = (cpu.eip - STUB) / 4, sp = cpu.g.r[4], ret = r32(sp), pop = 0;
            const char *fn = NULL, *at; int lo = 0;
            for (lo = 0; lo < nexports; lo++) if (exports_[lo].ordinal == ord) { fn = exports_[lo].name; break; }
            if (!fn) die("jump to unknown import %u", (unsigned)ord);
            if ((at = strchr(fn, '@'))) pop = (uint32_t)atoi(at + 1);
            cpu.g.r[0] = api(fn, sp); cpu.g.r[4] = sp + 4 + pop; cpu.eip = ret;
        } else if (cpu.eip < image_base) die("wild jump to %08x", (unsigned)cpu.eip);
        else {
            cpu.nw = 0;
            if (!interp_only && (p->hot(&cpu) || p->cold(&cpu))) native++;
            else { if (getenv("MSC7_PROFILE")) note_interpreted(cpu.eip); interpret_one(); fallback++; }
        }
    }
    fflush(NULL);
    write_profile(name);
    if (stats) fprintf(stderr, "%s: exit %d; native %llu, interpreted %llu\n", name, exited, native, fallback);
    return exited;
}
