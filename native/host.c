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

/* "." and ".." in the names of p, taken out in place. In a rooted path ".." at the top stays there, as under DOS, so no
 * such name leads out of the folder that stands for its drive. In a relative one (climbs) it stays in the path and means
 * the folder above the current one, so /I../inc finds what it names. Windows drops a name's trailing dots and blanks, so
 * ".. " and "..." count as ".." here too, on every host. */
static void flatten(char *p, int climbs) {
    char *from = p, *to = p, *floor = p;          /* floor: the end of the ".." names kept, which nothing takes away */
    while (*from) {
        char *end = strchr(from, '/'); size_t n = end ? (size_t)(end - from) : strlen(from), tail = n > 2 ? 2 : n;
        char *next = from + (end ? n + 1 : n);
        while (tail < n && (from[tail] == '.' || from[tail] == ' ')) tail++;
        if (n > 1 && from[0] == '.' && from[1] == '.' && tail == n) {
            if (to > floor) { while (to > floor && *--to != '/') ; }
            else if (climbs) { if (to > p) *to++ = '/'; *to++ = '.'; *to++ = '.'; floor = to; }
        } else if (n && !(n == 1 && from[0] == '.')) { if (to > p) *to++ = '/'; memmove(to, from, n); to += n; }
        from = next;
    }
    *to = 0;
}

/* Is this a path of the host, as in /Fo/tmp/x.obj or /I/opt/inc? It starts at the root, its first name is there, and
 * either the folder it names a file in is there too or the current folder has nothing of the first name. (Otherwise DOS's
 * "root of the drive" keeps its meaning.) Never on Windows,
 * where such a name has no drive to be told apart by. */
int host_absolute(const char *s) {
#ifdef _WIN32
    (void)s; return 0;
#else
    char first[600]; size_t n = 1; struct stat st; DIR *d; struct dirent *e; int here = 0;
    if ((s[0] != '/' && s[0] != '\\') || !s[1] || s[1] == '/' || s[1] == '\\') return 0;
    first[0] = '/';
    while (s[n] && s[n] != '/' && s[n] != '\\' && n < sizeof first - 1) first[n] = s[n], n++;
    first[n] = 0;
    if (!strcmp(first, "/.") || !strcmp(first, "/..") || stat(first, &st)) return 0;
    {   char folder[600]; char *end;
        snprintf(folder, sizeof folder, "%s", s);
        for (end = folder; *end; end++) if (*end == '\\') *end = '/';
        end = strrchr(folder, '/');
        if (end > folder) { *end = 0; if (!stat(folder, &st) && S_ISDIR(st.st_mode)) return 1; }
    }
    if ((d = opendir("."))) {
        while (!here && (e = readdir(d))) here = same_name(e->d_name, first + 1);
        closedir(d);
    }
    return !here;
#endif
}

/* The full name of a relative path that climbs above the current folder, as Z:/... ; 0 if it does not climb. Written as
 * D:\..\x it would stop at the drive's root and name something else. */
int host_above(const char *s, char *full, size_t n) {
#ifdef _WIN32
    (void)s; (void)full; (void)n; return 0;
#else
    char rel[600], cwd[600], all[1200]; size_t k;
    if (s[0] && s[1] == ':') { if (toupper((unsigned char)s[0]) != 'D') return 0; s += 2; }
    if (*s == '/' || *s == '\\') return 0;
    snprintf(rel, sizeof rel, "%s", s);
    for (k = 0; rel[k]; k++) if (rel[k] == '\\') rel[k] = '/';
    flatten(rel, 1);
    if (strncmp(rel, "..", 2) || (rel[2] && rel[2] != '/') || !getcwd(cwd, sizeof cwd)) return 0;
    snprintf(all, sizeof all, "%s/%s", cwd + 1, rel);
    flatten(all, 0);
    return (size_t)snprintf(full, n, "Z:/%s", all) < n;
#endif
}

/* The environment a tool starts with. TMP is D:\, the current folder, unless TOOL_TMP names a folder. It is not taken
 * from the host's TMP: Visual C++ 6.0 and 7.1 order some functions by where their temporary files' names lie, so a long
 * folder name can change an object. */
size_t default_env(uint8_t *out, size_t max) {
    static const char fixed[] = "PATH=C:\\BIN\0INCLUDE=C:\\INCLUDE\0LIB=C:\\LIB";
#ifdef _WIN32
    const char *tmp = NULL;              /* a Windows folder on C: or D: would name one of the tool's own two drives */
#else
    const char *tmp = getenv("TOOL_TMP");
#endif
    char value[600] = "D:\\"; struct stat st; size_t n = sizeof fixed, k;
    if (tmp && *tmp && strlen(tmp) < sizeof value - 3 && !stat(tmp, &st) && S_ISDIR(st.st_mode)) {
        snprintf(value, sizeof value, "%s%s", host_absolute(tmp) ? "Z:" : "", tmp);
        for (k = 0; value[k]; k++) if (value[k] == '/') value[k] = '\\';
        while (k > 3 && value[k - 1] == '\\') value[--k] = 0;
    }
    if (n + strlen(value) + 6 > max) die("environment too large");
    memcpy(out, fixed, n);
    n += (size_t)snprintf((char *)out + n, max - n, "TMP=%s", value) + 1;
    out[n++] = 0; return n;
}

/* DOS path to host path, matching each component without regard to case. C: is the toolset and D: the current folder;
 * Z: is the host's root, where an absolute host path goes (host_absolute). There is no other drive: its names come out
 * empty, so whatever opens or looks for one fails. */
void host_path(const char *dos, char *out, size_t n) {
    char p[600], *part; size_t k; int c = 0, root = 0, climbs;
    snprintf(p, sizeof p, "%s", dos);
    for (k = 0; p[k]; k++) if (p[k] == '\\') p[k] = '/';
    part = p;
    snprintf(out, n, ".");
    if (p[0] && p[1] == ':') {
        int drive = toupper((unsigned char)p[0]);
#ifndef _WIN32
        root = drive == 'Z' && p[2] == '/';     /* only as host_absolute's paths are spelled: Z:/... */
#endif
        if (drive != 'C' && drive != 'D' && !root) { out[0] = 0; return; }
        if ((c = drive == 'C')) snprintf(out, n, "%s", toolset);
        part = p + 2;
    } else root = host_absolute(p);
    if (root) out[0] = 0;
    climbs = !c && !root && *part != '/';         /* no drive or D:, and nothing that starts at its root */
    flatten(part, climbs);
    /* TOOL_SYSTEM_DLLS: a folder that stands for C:\WINDOWS\SYSTEM32. There is none otherwise, and LINK /bind with no
     * path= binds against the DLLs it finds there (docs/quirks.md). */
    const char *system = getenv("TOOL_SYSTEM_DLLS"); static const char in[] = "WINDOWS/SYSTEM32/";
    for (k = 0; in[k] && toupper((unsigned char)part[k]) == in[k]; k++) ;
    if (c && system && !in[k]) { snprintf(out, n, "%s", system); part += k; }
    for (part = strtok(part, "/"); part; part = strtok(NULL, "/")) {
        char found[300]; DIR *d; struct dirent *e;
        for (k = 0; part[k] && k < sizeof found - 1; k++) found[k] = host_new_case ? part[k] : (char)toupper((unsigned char)part[k]);
        found[k] = 0;
        if (!host_new_case) { const char *as = spelled(part); if (as) memcpy(found, as, k); }
        struct stat st; char exact[900];
        snprintf(exact, sizeof exact, "%s/%s", out, part);
        if (root && !stat(exact, &st)) snprintf(found, sizeof found, "%s", part);
        else if ((d = opendir(*out ? out : "/"))) {
            while ((e = readdir(d))) if (same_name(e->d_name, part)) { snprintf(found, sizeof found, "%s", e->d_name); break; }
            closedir(d);
        }
        k = strlen(out); snprintf(out + k, n - k, "/%s", found);
    }
    if (root && !*out) snprintf(out, n, "/");
}

/* are two host names one file? Each must exist */
int host_same_file(const char *a, const char *b) {
#ifdef _WIN32
    BY_HANDLE_FILE_INFORMATION info[2]; const char *name[2] = {a, b}; int k;
    for (k = 0; k < 2; k++) {
        HANDLE h = CreateFileA(name[k], 0, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, NULL);
        int ok = h != INVALID_HANDLE_VALUE && GetFileInformationByHandle(h, &info[k]);
        if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
        if (!ok) return 0;
    }
    return info[0].dwVolumeSerialNumber == info[1].dwVolumeSerialNumber && info[0].nFileIndexHigh == info[1].nFileIndexHigh &&
           info[0].nFileIndexLow == info[1].nFileIndexLow;
#else
    struct stat x, y;
    return !stat(a, &x) && !stat(b, &y) && x.st_dev == y.st_dev && x.st_ino == y.st_ino;
#endif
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
