/* Entry point and helpers shared by the 32-bit pass host and the DOS host.
 *   msc7 [CL options] files...        run the recompiled compiler driver in the current directory
 *   msc7 --run NAME "command line"    run one tool (used internally when a tool starts another)
 * TOOLSET names the original compiler directory (BIN, INCLUDE, LIB). Its files supply the data
 * segments; no original code is executed natively. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <ctype.h>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif
#include "host.h"
#include "util.h"
#ifdef _WIN32
/* when a file was last written, in units of 100 ns since 1601; 0 when that cannot be read. The C library's stat drops
 * the fraction of a second. Give a path, or NULL and a file descriptor. */
uint64_t host_file_time(const char *path, int fd) {
    FILETIME t; WIN32_FILE_ATTRIBUTE_DATA info;
    if (path) { if (!GetFileAttributesExA(path, GetFileExInfoStandard, &info)) return 0; t = info.ftLastWriteTime; }
    else if (fd < 0 || !GetFileTime((HANDLE)_get_osfhandle(fd), NULL, NULL, &t)) return 0;
    return (uint64_t)t.dwHighDateTime << 32 | t.dwLowDateTime;
}
#endif
#ifndef HOST_HELPERS_ONLY
int run_pass(const char *name, const char *cmdline);
#endif

#ifndef MAIN_PROGRAM
#define MAIN_PROGRAM "CL"             /* the program a build starts; tools/recompile.py sets it for other tools */
#endif

const char *toolset;
int host_new_case;               /* 1: a file that does not exist yet keeps the caller's spelling, as NTFS would */
#ifndef HOST_HELPERS_ONLY
static const char *self;
#endif

void die(const char *fmt, ...) {
    va_list a; va_start(a, fmt); fputs("msc7: ", stderr); vfprintf(stderr, fmt, a); va_end(a); fputc('\n', stderr); exit(250);
}

static int same_name(const char *a, const char *b) {
    while (*a && toupper((unsigned char)*a) == toupper((unsigned char)*b)) a++, b++;
    return !*a && !*b;
}

/* The DOS programs capitalise every name. A name the user spelled on the command line (/Foout.obj, -oout.obj) is created
 * the way it was spelled, since a harness on Linux looks for exactly that; the default names stay capitals. The passes
 * run as programs of their own, so the command line reaches them through the environment. */
void keep_spelling(int argc, char **argv) {
#ifndef _WIN32
    static char all[4096]; size_t n = 0; int k;
    if (getenv("HOST_SPELLING")) return;
    for (k = 1; k < argc && n < sizeof all; k++) n += (size_t)snprintf(all + n, sizeof all - n, " %s", argv[k]);
    setenv("HOST_SPELLING", all, 1);
#else
    (void)argc; (void)argv;
#endif
}
static const char *spelled(const char *part) {
    const char *all = getenv("HOST_SPELLING"), *p, *t; size_t n = strlen(part);
    if (!all || !strchr(part, '.')) return NULL;
    for (p = t = all; *p; p++) {
        if (strchr(" \"\\/:", *p)) { t = p + 1; continue; }
        if (p - t > 2 || (p != t && !(t[0] == '-' || (t > all && t[-1] == '/')))) continue;  /* a name, or one behind /Fo or -o */
        if (!strncasecmp(p, part, n) && (!p[n] || strchr(" \"", p[n]))) return p;
    }
    return NULL;
}

/* DOS path to host path, matching each component without regard to case. */
void host_path(const char *dos, char *out, size_t n) {
    char p[600], *part; size_t k;
    snprintf(p, sizeof p, "%s", dos);
    for (k = 0; p[k]; k++) if (p[k] == '\\') p[k] = '/';
    part = p;
    snprintf(out, n, ".");
    if (p[0] && p[1] == ':') { if (toupper((unsigned char)p[0]) == 'C') snprintf(out, n, "%s", toolset); part = p + 2; }
    else if (p[0] == '/') part = p;
    for (part = strtok(part, "/"); part; part = strtok(NULL, "/")) {
        char found[300]; DIR *d; struct dirent *e;
        if (!strcmp(part, ".")) continue;
        for (k = 0; part[k] && k < sizeof found - 1; k++) found[k] = host_new_case ? part[k] : (char)toupper((unsigned char)part[k]);
        found[k] = 0;
        if (!host_new_case) { const char *as = spelled(part); if (as) memcpy(found, as, k); }
        if ((d = opendir(out))) {
            while ((e = readdir(d))) if (same_name(e->d_name, part)) { snprintf(found, sizeof found, "%s", e->d_name); break; }
            closedir(d);
        }
        k = strlen(out); snprintf(out + k, n - k, "/%s", found);
    }
}

int wild_match(const char *p, const char *s) {
    if (!strcmp(p, "*.*")) return 1;
    if (!*p) return !*s;
    if (*p == '*') return wild_match(p + 1, s) || (*s && wild_match(p, s + 1));
    if (*s && (*p == '?' || toupper((unsigned char)*p) == toupper((unsigned char)*s))) return wild_match(p + 1, s + 1);
    return 0;
}

char *env_to_hex(const uint8_t *b, size_t n) {
    char *h = malloc(2 * n + 1); size_t k;
    for (k = 0; k < n; k++) sprintf(h + 2 * k, "%02x", b[k]);
    h[2 * n] = 0; return h;
}

size_t env_from_hex(const char *h, uint8_t *out, size_t max) {
    size_t n = 0; unsigned v;
    while (h[0] && h[1] && n < max && sscanf(h, "%2x", &v) == 1) out[n++] = (uint8_t)v, h += 2;
    return n;
}

#ifndef HOST_HELPERS_ONLY
static int is_16bit(const char *tool) {
    char path[700], rel[64]; unsigned char h[64]; uint32_t lfa; FILE *f; int pe = 0;
    snprintf(rel, sizeof rel, "C:\\BIN\\%s.EXE", tool); host_path(rel, path, sizeof path);
    if (!(f = fopen(path, "rb"))) die("cannot open %s", path);
    if (fread(h, 1, sizeof h, f) == sizeof h && h[0] == 'M' && h[1] == 'Z') {
        char sig[2];
        lfa = h[60] | h[61] << 8 | (uint32_t)h[62] << 16 | (uint32_t)h[63] << 24;
        if (lfa && !fseek(f, (long)lfa, SEEK_SET) && fread(sig, 1, 2, f) == 2) pe = sig[0] == 'P' && sig[1] == 'E';
    }
    fclose(f); return !pe;
}

#ifdef _WIN32
static char *quote(const char *s, char *out) {
    char *q = out; size_t slashes = 0, n = 0;
    *q++ = '"';
    for (; *s && n < 2040; s++, n++) {
        if (*s == '"') { while (slashes) *q++ = '\\', slashes--; *q++ = '\\'; }
        slashes = *s == '\\' ? slashes + 1 : 0;
        *q++ = *s;
    }
    while (slashes) *q++ = '\\', slashes--;
    *q++ = '"'; *q = 0; return out;
}
#endif

/* Run another tool in a fresh process of this program and return its exit code. */
int spawn(const char *tool, const char *tail, const char *envhex) {
    const char *argv[5]; int rc;
    static char var[70000];
    if (envhex) { snprintf(var, sizeof var, "HOSTENV=%s", envhex); putenv(var); }
    argv[0] = self; argv[1] = "--run"; argv[2] = tool; argv[3] = tail; argv[4] = NULL;
    fflush(NULL);
#ifdef _WIN32
    {   /* _spawnv joins arguments with spaces, so each one is quoted the way the C runtime parses it */
        static char qself[2100], qtail[4200];
        argv[0] = quote(self, qself); argv[3] = quote(tail, qtail);
        rc = (int)_spawnv(_P_WAIT, self, argv);
        if (rc < 0) die("cannot start %s", tool);
    }
#else
    {
        pid_t pid = fork(); int status = 0;
        if (pid == 0) { execv(self, (char *const *)argv); _exit(249); }
        if (pid < 0 || waitpid(pid, &status, 0) < 0) die("cannot start %s", tool);
        rc = WIFEXITED(status) ? WEXITSTATUS(status) : 250;
    }
#endif
    return rc;
}

#endif

/* "toolset" beside the program, or up to two directories above it. */
const char *find_toolset(const char *argv0, const char *folder) {
    static const char *rel[] = { "", "../", "../../" };
    static char dir[1024], path[1200], me[1024];
    char *cut = NULL, *p; size_t k;
    const char *exe = argv0;
#ifdef _WIN32
    exe = _pgmptr;
#else
    { ssize_t got = readlink("/proc/self/exe", me, sizeof me - 1); if (got > 0) me[got] = 0, exe = me; }
#endif
    (void)me;
    snprintf(dir, sizeof dir, "%s", exe);
    for (p = dir; *p; p++) if (*p == '/' || *p == '\\') cut = p;
    if (cut) *cut = 0; else snprintf(dir, sizeof dir, ".");
    for (k = 0; k < 3; k++) {
        FILE *f;
        snprintf(path, sizeof path, "%s/%s%s/BIN/" MAIN_PROGRAM ".EXE", dir, rel[k], folder);
        if (!(f = fopen(path, "rb"))) continue;
        fclose(f);
        path[strlen(path) - strlen("/BIN/" MAIN_PROGRAM ".EXE")] = 0;
        return path;
    }
    return NULL;
}

#ifndef HOST_HELPERS_ONLY
int main(int argc, char **argv) {
    static char me[1024], line[2048];
    int k; size_t n;
#ifdef _WIN32
    for (k = 0; k < 3; k++) _setmode(k, _O_BINARY);         /* the tools write their own CR LF */
    self = _pgmptr;
#else
    { ssize_t got = readlink("/proc/self/exe", me, sizeof me - 1); self = got > 0 ? me : argv[0]; }
#endif
    (void)me;
    toolset = getenv("TOOLSET");
    if (!toolset) toolset = find_toolset(self, "toolset");
    if (!toolset) die("set TOOLSET to the compiler directory (the one containing BIN), or put it beside this program as 'toolset'");
    if (argc == 4 && !strcmp(argv[1], "--run")) {
        if (is_16bit(argv[2])) return run_dos16(argv[2], argv[3]);
        return run_pass(argv[2], argv[3]);
    }
    keep_spelling(argc, argv);
    n = (size_t)snprintf(line, sizeof line, "C:\\BIN\\" MAIN_PROGRAM ".EXE");
    for (k = 1; k < argc && n < sizeof line; k++) n += (size_t)snprintf(line + n, sizeof line - n, " %s", argv[k]);
    return run_pass(MAIN_PROGRAM, line);
}
#endif
