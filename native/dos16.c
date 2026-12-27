/* Real-mode DOS host: generated C where available, Unicorn for the rest, int 21h in C. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <time.h>
#include <unicorn/unicorn.h>
#include "host.h"
#include "util.h"
#include "rt.h"
/* rt.h names registers with macros for the generated code; here they are ordinary words */
#undef ax
#undef cx
#undef dx
#undef bx
#undef al
#undef cl
#undef dl
#undef bl
#undef ah
#undef ch
#undef dh
#undef bh
/* one function per recorded program. A generic tool build (tools/recompile.py) names its own in DOS16_PROGRAMS_H;
 * otherwise these are the C 7.0 and C 6.00A programs, and build.sh / build-msc6.sh supply empty ones for the rest */
const char *dos16_env;                        /* extra NAME=VALUE strings for the default environment, each NUL-ended, set by a host */
#ifdef DOS16_PROGRAMS_H
#include DOS16_PROGRAMS_H
#else
int step16_Q23(CPU *, uint16_t); int step16_CL(CPU *, uint16_t); int step16_C1(CPU *, uint16_t);
int step16_C2(CPU *, uint16_t); int step16_C3(CPU *, uint16_t);
static const struct { const char *name; int (*step)(CPU *, uint16_t); } PROGRAMS[] = {
    {"Q23", step16_Q23}, {"CL", step16_CL}, {"C1", step16_C1}, {"C2", step16_C2}, {"C3", step16_C3}};
#endif

#define MEMSZ 0x110000u
#ifdef DOS16_DPMI
#define MEMTOP 0x1000000u                     /* 16 MB: the DPMI server's extended memory lies above the first 2 */
#include "pm_memtop.h"
#if PM_MEMTOP > MEMTOP
#error "translated code (recomp/rt.h) would reach past this host's memory"
#endif
#else
#define MEMTOP MEMSZ
#endif
/* where DOSBox puts its first program: C 6.0 sizes its pools from free memory, so this shows in its output */
#define ENVSEG 0x0188u
#define TOP 0x9fffu
#define MAXDEPTH 8
static uint8_t *mem; static uc_engine *uc; static int done = -1;
static uint8_t *seen_at;                      /* the 16 bytes at each address when Unicorn last ran it */
static uint32_t dta;
static int files[100];                       /* host descriptor + 1, the running program's handle table */
static uint8_t made[1024];                   /* host descriptors of files a program created: their time is the DOS clock */
static struct { uint16_t seg, size, owner; } blocks[256]; static int nblocks;
static struct Proc { uint16_t psp; char name[16]; int (*step)(CPU *, uint16_t); uint16_t regs[13]; uint32_t flags, dta; int files[100]; } procs[MAXDEPTH];
static unsigned psp0;                        /* the first program's PSP: just past its environment */
static int depth; static uint16_t psp; static int (*step)(CPU *, uint16_t); static unsigned last_rc;
static struct { char dir[600], pat[64]; DIR *d; uint32_t key; } find;

#ifdef DOS16_DPMI
/* sim: an int 31h 0300 call is running, on registers from the program's structure instead of the CPU's */
static int sim, simid[9]; static uint16_t simreg[9], simflags;
static int pm, pending, client; static uint16_t pend[3];
static int lift_pm;                           /* 0 with DOS16_INTERP=all: protected-mode code is interpreted too */
static uint16_t *simulated(int r) { int k; for (k = 0; k < 9; k++) if (simid[k] == r) return &simreg[k]; return NULL; }
static unsigned reg(int r) {
    uint32_t v = 0; uint16_t *s;
    if (sim && (s = simulated(r))) return *s;
    uc_reg_read(uc, r, &v); return v & 0xffff;
}
static void setreg(int r, unsigned v) {
    uint16_t x = (uint16_t)v, *s;
    if (sim && (s = simulated(r))) { *s = x; return; }
    /* a segment register in protected mode needs its descriptor loaded: left for pm_resume */
    if (pm && (r == UC_X86_REG_DS || r == UC_X86_REG_ES || r == UC_X86_REG_SS)) {
        pend[r == UC_X86_REG_DS ? 0 : r == UC_X86_REG_ES ? 1 : 2] = x; pending = 1; return; }
    uc_reg_write(uc, r, &x);
}
static void setflag_c(int on) {
    uint32_t f;
    if (sim) { simflags = (uint16_t)(on ? simflags | 1 : simflags & ~1); return; }
    uc_reg_read(uc, UC_X86_REG_EFLAGS, &f); f = on ? f | 1 : f & ~1u; uc_reg_write(uc, UC_X86_REG_EFLAGS, &f);
}
static uint32_t lin_of(unsigned seg, unsigned off);
static uint32_t room(unsigned seg, unsigned off);
#else
static unsigned reg(int r) { uint32_t v = 0; uc_reg_read(uc, r, &v); return v & 0xffff; }
static void setreg(int r, unsigned v) { uint16_t x = (uint16_t)v; uc_reg_write(uc, r, &x); }
static void setflag_c(int on) {
    uint32_t f; uc_reg_read(uc, UC_X86_REG_EFLAGS, &f); f = on ? f | 1 : f & ~1u; uc_reg_write(uc, UC_X86_REG_EFLAGS, &f);
}
static uint32_t lin_of(unsigned seg, unsigned off) { return seg * 16u + off; }
static uint32_t room(unsigned seg, unsigned off) { return MEMTOP - lin_of(seg, off); }    /* real mode cannot reach past it */
#endif
/* No address the program gives reaches the host's memory: each is checked against its segment (room) and `mem`. */
static void outside(uint32_t a) {
    die("unhandled DOS: address %08x outside the segment or memory, at %04x:%04x", (unsigned)a, reg(UC_X86_REG_CS), reg(UC_X86_REG_IP));
}
static uint32_t g_at(unsigned seg, unsigned off, uint32_t len) {          /* len bytes from seg:off */
    uint32_t a = lin_of(seg, off); if (len > room(seg, off)) outside(a); return a;
}
static uint32_t g_str(unsigned seg, unsigned off) {                       /* a name that ends in a NUL */
    uint32_t a = g_at(seg, off, 1); if (!memchr(mem + a, 0, room(seg, off))) outside(a); return a;
}
static uint16_t g16(uint32_t a) { if (a > MEMTOP - 2) outside(a); return (uint16_t)(mem[a] | mem[a + 1] << 8); }
static void p16(uint32_t a, unsigned v) { if (a > MEMTOP - 2) outside(a); mem[a] = (uint8_t)v; mem[a + 1] = (uint8_t)(v >> 8); }
static unsigned dos_error;                                    /* for int 21h ah=59 */
static void carry(int err) {
    if (err) dos_error = (unsigned)err;
    setflag_c(err != 0);
    if (err) setreg(UC_X86_REG_AX, (unsigned)err);
}
/* DOS16_PROFILE=<dir>: note every instruction that had to be interpreted in <dir>/<PROGRAM>.db, in the generator's
 * "segment:ip bytes" form (15 bytes; the generator keeps the first instruction), so the next build has it as C. */
static char progname[16];
static void profile(uint32_t pc) {
    static const char *dir; static int off; static uint32_t done_at[MEMSZ]; static FILE *f; static char open_for[16];
    uint32_t key, head; int k;
    if (off) return;
#ifdef DOS16_DPMI
    /* A real-mode key is a segment relative to the program's: meaningless for a DPMI client's resident loader, which
     * runs as whichever program it serves. Protected-mode code is recorded by offset alone (emit16.PM). */
    if (client && !pm) return;
#endif
    if (!dir && !(dir = getenv("DOS16_PROFILE"))) { off = 1; return; }
#ifdef DOS16_DPMI
    if (pm) {                                /* pc is the linear address; a table of its own, over all memory */
        static uint32_t *seen_pm;
        if (pc >= MEMTOP - 15) return;
        if (!seen_pm && !(seen_pm = calloc(MEMTOP, sizeof *seen_pm))) die("out of memory");
        memcpy(&head, mem + pc, 4);
        if (seen_pm[pc] == head) return;
        seen_pm[pc] = head;
    } else
#endif
    {
        if (pc >= MEMSZ - 15) return;
        memcpy(&head, mem + pc, 4);
        if (done_at[pc] == head) return;
        done_at[pc] = head;
    }
    if (!f || strcmp(open_for, progname)) {
        char path[700]; if (f) fclose(f);
        snprintf(path, sizeof path, "%s/%s.db", dir, progname); strcpy(open_for, progname);
        if (!(f = fopen(path, "a"))) { off = 1; return; }
    }
    key = (uint32_t)(uint16_t)(reg(UC_X86_REG_CS) - (psp + 16)) << 16 | reg(UC_X86_REG_IP);
#ifdef DOS16_DPMI
    if (pm) key = 0xffff0000u | reg(UC_X86_REG_IP);
#endif
    fprintf(f, "%08x ", (unsigned)key);
    for (k = 0; k < 15; k++) fprintf(f, "%02x", mem[pc + k]);
    fputc('\n', f);
}
/* DOS cuts every part of a path to eight characters and three: BCC opens strstream.h and gets STRSTREA.H. A file that
 * exists under the longer name is still found by it, so host files with long names keep working. */
static void dospath(uint32_t a, char *out, size_t n) {
    const char *s = (const char *)mem + a; char cut[600]; size_t k = 0, len = 0, limit = 8; struct stat st;
    host_path(s, out, n);
    if (!stat(out, &st)) return;
    for (; *s && k < sizeof cut - 1; s++) {
        if (*s == '\\' || *s == '/' || *s == ':') len = 0, limit = 8;
        else if (*s == '.' && len) len = 0, limit = 3;
        else if (*s != '.' && len++ >= limit) continue;
        cut[k++] = *s;
    }
    cut[k] = 0;
    host_path(cut, out, n);
}
#ifdef _WIN32
#define NULLDEV "NUL"
#else
#define NULLDEV "/dev/null"
#endif
static int fd_of(unsigned h) { return h < 100 ? files[h] - 1 : -1; }
static int max_handles = 20;                   /* the size of a program's handle table; int 21h ah=67 raises it */
/* the host's null device, standing for AUX, PRN and NUL */
static int is_nul(int fd) { struct stat a, b; return fd >= 0 && !fstat(fd, &a) && !stat(NULLDEV, &b) && S_ISCHR(a.st_mode) && a.st_rdev == b.st_rdev; }
static int copy_fd(int fd) {                 /* dup, keeping what is known about the file */
    int n = dup(fd); if (n >= 0 && n < 1024) made[n] = fd >= 0 && fd < 1024 && made[fd]; return n;
}
static int new_handle(int fd) { int h; for (h = 3; h < max_handles; h++) if (!files[h]) { files[h] = fd + 1; return h; } return -1; }

/* memory blocks: a sorted-free list, one paragraph of header before each */
static unsigned block_end(int k) { return blocks[k].seg + blocks[k].size; }
/* first fit, as DOS: `at` is the paragraph of the free block's header, the data starts one above it */
static unsigned fit;                        /* int 21h 5801h: 0 first fit, 1 best (taken as first), 2 last */
static unsigned alloc_at(unsigned paras, unsigned *largest) {
    unsigned at = psp0 - 1, best = 0, hit = 0;
    for (;;) {
        unsigned next = 0x10000; int k, n = -1, size;
        for (k = 0; k < nblocks; k++) if (blocks[k].seg > at && blocks[k].seg < next) next = blocks[k].seg, n = k;
        size = n < 0 ? (int)TOP - (int)at - 1 : (int)next - 2 - (int)at;
        if (size > (int)best) best = (unsigned)size;
        if (size >= (int)paras && (!hit || (fit & 3) == 2)) hit = (fit & 3) == 2 ? at + 1 + (unsigned)size - paras : at + 1;
        if (n < 0) break;
        at = block_end(n);
    }
    if (largest) *largest = best;
    return hit;
}
static void add_block(unsigned seg, unsigned size, unsigned owner) {
    if (nblocks >= 256) die("too many DOS memory blocks");
    blocks[nblocks].seg = (uint16_t)seg; blocks[nblocks].size = (uint16_t)size; blocks[nblocks].owner = (uint16_t)owner; nblocks++;
}
/* the control block DOS keeps in the paragraph before each block; CVPACK walks the chain to size its heap */
static void mcb(unsigned at, int last, unsigned owner, unsigned size) {
    mem[at * 16u] = last ? 'Z' : 'M'; p16(at * 16u + 1, owner); p16(at * 16u + 3, size);
}
static void write_mcbs(void) {
    unsigned at = psp0 - 1;
    for (;;) {
        int k, n = -1; unsigned next = 0x10000;
        for (k = 0; k < nblocks; k++) if (blocks[k].seg > at && blocks[k].seg < next) next = blocks[k].seg, n = k;
        if (n < 0) { if (at < TOP) mcb(at, 1, 0, TOP - at - 1); return; }
        if (next - 1 > at) { mcb(at, 0, 0, next - 1 - at - 1); at = next - 1; }        /* a free gap */
        mcb(at, block_end(n) >= TOP - 1, blocks[n].owner, blocks[n].size);
        if (block_end(n) >= TOP - 1) return;
        at = block_end(n);
    }
}
static const int SREG[13] = {UC_X86_REG_AX, UC_X86_REG_CX, UC_X86_REG_DX, UC_X86_REG_BX, UC_X86_REG_SP, UC_X86_REG_BP,
    UC_X86_REG_SI, UC_X86_REG_DI, UC_X86_REG_ES, UC_X86_REG_CS, UC_X86_REG_SS, UC_X86_REG_DS, UC_X86_REG_IP};

/* ---- programs ---------------------------------------------------------------------------- */
typedef struct { unsigned char *data; size_t image; unsigned need, max; } Exe;
/* Tools built for Microsoft's 286 DOS extender (LINK 5.30, CVPACK 4.00) are three MZ files end to end: a loader, the
 * extender, then the program, each on a paragraph boundary. The program also runs in real mode, so start that. */
static size_t bound_program(const unsigned char *d, size_t n) {
    size_t at = 0, k, last = 0;
    for (k = 0; k + 6 < n && k < 4096 && memcmp(d + k, "DOSX16", 6); k++) ;
    if (k + 6 >= n || k >= 4096) return 0;
    while (at + 28 < n && d[at] == 'M' && d[at + 1] == 'Z') {
        unsigned partial = d[at + 2] | d[at + 3] << 8, pages = d[at + 4] | d[at + 5] << 8;
        last = at; at = (at + (size_t)pages * 512 - (partial ? 512 - partial : 0) + 15) & ~(size_t)15;
    }
    return last;
}
static int read_exe(const char *path, Exe *x) {
    FILE *f = fopen(path, "rb"); long n; unsigned char *d;
    if (!f) return 0;
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    d = malloc((size_t)n);
    if (!d || n < 28 || fread(d, 1, (size_t)n, f) != (size_t)n) die("cannot read %s", path);
    fclose(f);
    {   size_t skip = bound_program(d, (size_t)n); if (skip) memmove(d, d + skip, (size_t)n - skip); }
#define H(i) ((unsigned)(d[2 * (i)] | d[2 * (i) + 1] << 8))
    x->data = d; x->image = (size_t)H(2) * 512 - (H(1) ? 512 - H(1) : 0) - (size_t)H(4) * 16;
    x->need = H(5) + (unsigned)((x->image + 15) / 16) + 16;
    x->max = H(6) + (unsigned)((x->image + 15) / 16) + 16;
    return 1;
}
/* A program may read another's header itself and then load it (LINK does, to become CVPACK), so reads of a bound
 * executable must see the same carved program that the loader does. */
static int carve_fd(int fd) {
    unsigned char *d; long n = (long)lseek(fd, 0, SEEK_END); size_t skip; int out = -1;
    lseek(fd, 0, SEEK_SET);
    if (n < 4096 || n > 0x400000 || !(d = malloc((size_t)n))) return fd;
    if (read(fd, d, (unsigned)n) == n && (skip = bound_program(d, (size_t)n))) {
#ifdef _WIN32
        /* tmpfile() wants to write in the drive's root, which needs administrator rights: use the temp directory */
        char *name = _tempnam(NULL, "carve");
        if (name) out = open(name, O_RDWR | O_CREAT | O_EXCL | O_BINARY | _O_TEMPORARY, 0600), free(name);
#else
        FILE *t = tmpfile(); if (t) out = copy_fd(fileno(t)), fclose(t);
#endif
        if (out >= 0 && write(out, d + skip, (unsigned)((size_t)n - skip)) != (int)((size_t)n - skip)) close(out), out = -1;
    }
    free(d);
    if (out < 0) { lseek(fd, 0, SEEK_SET); return fd; }
    close(fd); lseek(out, 0, SEEK_SET); return out;
}
/* int 21h 4B03: load a program's image at a segment and relocate it, without a PSP or a change of registers */
static void load_overlay(uint32_t pathaddr, uint32_t pb) {
    char path[700]; Exe x; const unsigned char *d; unsigned load = g16(pb), factor = g16(pb + 2); int k;
    dospath(pathaddr, path, sizeof path);
    if (!read_exe(path, &x)) { carry(2); return; }
    d = x.data;
    if (load * 16u + x.image > MEMSZ) { free(x.data); carry(8); return; }
    memcpy(mem + load * 16u, d + H(4) * 16, x.image);
    for (k = 0; k < (int)H(3); k++) {
        const unsigned char *r = d + H(12) + 4 * k;
        uint32_t a = (uint32_t)(load + (r[2] | r[3] << 8)) * 16 + (r[0] | r[1] << 8);
        p16(a, g16(a) + factor);
    }
    uc_ctl_remove_cache(uc, (uint64_t)load * 16, (uint64_t)load * 16 + x.image + 16);
    free(x.data);
}
/* load at PSP `at` and point the registers at its entry */
static void start_exe(const Exe *x, unsigned at) {
    const unsigned char *d = x->data; unsigned load = at + 16; int k;
    memcpy(mem + load * 16, d + H(4) * 16, x->image);
    for (k = 0; k < (int)H(3); k++) {
        const unsigned char *r = d + H(12) + 4 * k;
        uint32_t a = (uint32_t)(load + (r[2] | r[3] << 8)) * 16 + (r[0] | r[1] << 8);
        p16(a, g16(a) + load);
    }
    setreg(UC_X86_REG_DS, at); setreg(UC_X86_REG_ES, at); setreg(UC_X86_REG_SS, load + H(7)); setreg(UC_X86_REG_SP, H(8));
    setreg(UC_X86_REG_CS, load + H(11)); setreg(UC_X86_REG_IP, H(10)); setreg(UC_X86_REG_AX, 0); setreg(UC_X86_REG_BX, 0);
    uc_ctl_remove_cache(uc, (uint64_t)load * 16, (uint64_t)load * 16 + x->image + 16);
}
/* "C:\BIN\C2.EXE" -> the recorded C for C2, if any */
static int (*step_for(const char *dos_path))(CPU *, uint16_t) {
    char name[16]; const char *p; size_t n = 0, k;
    for (p = dos_path; *p; p++) { if (*p == '\\' || *p == '/' || *p == ':') n = 0; else if (n < sizeof name - 1) name[n++] = (char)toupper((unsigned char)*p); }
    name[n] = 0; if (strchr(name, '.')) *strchr(name, '.') = 0;
    strcpy(progname, name);
    {   const char *off = getenv("DOS16_INTERP");             /* e.g. "C1,C2": interpret those, to localise a lifting fault */
        if (off && (!strcmp(off, "all") || strstr(off, name))) return NULL; }
    for (k = 0; k < sizeof PROGRAMS / sizeof *PROGRAMS; k++) if (!strcmp(name, PROGRAMS[k].name)) return PROGRAMS[k].step;
    return NULL;
}
static void exec_child(uint32_t pathaddr, uint32_t pb) {
    char path[700], prog[200]; Exe x; unsigned src, envseg, want, big, at, P, paras, k, tl; size_t vars = 0, n;
    static uint8_t envb[0x8000 + 256];
    dospath(pathaddr, path, sizeof path);
    if (depth >= MAXDEPTH || !read_exe(path, &x)) { carry(2); return; }
    src = g16(pb); if (!src) src = g16(psp * 16u + 0x2c);                     /* the parent's environment, copied */
    while (vars < 0x7ffe && (mem[src * 16u + vars] || mem[src * 16u + vars + 1])) vars++;
    vars += 2;
    memcpy(envb, mem + src * 16u, vars); n = vars; envb[n++] = 1; envb[n++] = 0;
    for (k = 0; k < sizeof prog - 1 && mem[pathaddr + k]; k++) prog[k] = (char)toupper(mem[pathaddr + k]);
    prog[k] = 0; memcpy(envb + n, prog, k + 1); n += k + 1;
    paras = (unsigned)((vars + 83 + 15) / 16);                                 /* DOSBox keeps 83 bytes spare */
    envseg = alloc_at(paras, NULL);                                            /* DOS allocates the environment first */
    if (!envseg) { carry(8); free(x.data); return; }
    add_block(envseg, paras, 0);
    alloc_at(0, &big); want = x.max < big ? x.max : big;
    at = want < x.need ? 0 : alloc_at(want, NULL);
    if (!at) { nblocks--; carry(8); free(x.data); return; }
    P = at; add_block(P, want, P); blocks[nblocks - 2].owner = (uint16_t)P;
    memcpy(mem + envseg * 16u, envb, n);
    {   struct Proc *s = &procs[depth++];
        s->psp = psp; s->step = step; strcpy(s->name, progname); s->dta = dta; uc_reg_read(uc, UC_X86_REG_EFLAGS, &s->flags);
        for (k = 0; k < 13; k++) s->regs[k] = (uint16_t)reg(SREG[k]);
        memcpy(s->files, files, sizeof files);
        for (k = 3; k < 100; k++) if (files[k]) files[k] = copy_fd(files[k] - 1) + 1;   /* the child's own handle table */
    }
    memset(mem + P * 16u, 0, 256);
    mem[P * 16u] = 0xcd; mem[P * 16u + 1] = 0x20; p16(P * 16u + 2, P + want); p16(P * 16u + 0x16, psp); p16(P * 16u + 0x2c, envseg);
    {   uint32_t t = g16(pb + 4) * 16u + g16(pb + 2);
        tl = mem[t]; if (tl > 126) tl = 126;
        memcpy(mem + P * 16u + 0x80, mem + t, tl + 2);
    }
    psp = (uint16_t)P; dta = P * 16u + 0x80; step = step_for(prog);
    start_exe(&x, P); free(x.data);
}
static void child_exit(unsigned rc, unsigned keep) {          /* keep: paragraphs that stay resident, or 0 */
    struct Proc *s = &procs[--depth]; int k; uint32_t fl;
    for (k = 3; k < 100; k++) if (files[k]) close(files[k] - 1);
    memcpy(files, s->files, sizeof files);
    for (k = nblocks - 1; k >= 0; k--) if (blocks[k].owner == psp) {
        if (!keep) blocks[k] = blocks[--nblocks];
        else if (blocks[k].seg == psp && keep < blocks[k].size) blocks[k].size = (uint16_t)keep;
    }
    psp = s->psp; strcpy(progname, s->name); step = s->step; dta = s->dta; last_rc = rc;
    for (k = 0; k < 13; k++) setreg(SREG[k], s->regs[k]);
    fl = s->flags & ~1u; uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl);
}
#ifdef DOS16_DPMI
static void dpmi_leave(void);
static int parent_exit(unsigned rc);
#endif
static void terminate(unsigned rc) {
#ifdef DOS16_DPMI
    if (depth) dpmi_leave();
#endif
    if (depth) {
#ifdef DOS16_DPMI
        if (parent_exit(rc)) return;
#endif
        child_exit(rc, 0);
    } else { done = (int)rc; uc_emu_stop(uc); } }

/* A file's time as DOS packs it. A file written during this run has the DOS clock's time, so that output does not
 * change from run to run; any other file has its own. */
static time_t run_began;
static void file_time(const struct stat *st, int written, unsigned *t, unsigned *d) {
    time_t when = st->st_mtime; const struct tm *m;
    *t = 0x10a5; *d = 0x1997;
    if (written || !S_ISREG(st->st_mode) || !(m = localtime(&when)) || m->tm_year < 80) return;
    *t = (unsigned)(m->tm_hour << 11 | m->tm_min << 5 | m->tm_sec / 2);
    *d = (unsigned)((m->tm_year - 80) << 9 | (m->tm_mon + 1) << 5 | m->tm_mday);
}
#ifdef DOS16_DPMI
static void check_dta(void);
#endif
static void fill_dta(const char *path, const char *name) {
    struct stat st; int k; unsigned t, d;
    if (stat(path, &st)) return;
    if (dta > MEMTOP - 43) outside(dta);
#ifdef DOS16_DPMI
    check_dta();
#endif
    mem[dta + 21] = S_ISDIR(st.st_mode) ? 0x10 : 0x20;
    file_time(&st, st.st_mtime >= run_began, &t, &d); p16(dta + 22, t); p16(dta + 24, d);
    p16(dta + 26, (unsigned)st.st_size); p16(dta + 28, (unsigned)(st.st_size >> 16));
    for (k = 0; k < 12 && name[k]; k++) mem[dta + 30 + k] = (uint8_t)toupper((unsigned char)name[k]);
    mem[dta + 30 + k] = 0;
}
static int find_step(void) {
    struct dirent *e; char full[900];
    while (find.d && (e = readdir(find.d))) {
        if (e->d_name[0] == '.' || !wild_match(find.pat, e->d_name)) continue;
        snprintf(full, sizeof full, "%s/%s", find.dir, e->d_name); fill_dta(full, e->d_name); return 1;
    }
    return 0;
}

#ifdef DOS16_DPMI
static void dpmi_resident(unsigned rc, unsigned paras);
#endif
static void dos_call(void) {
    unsigned ax = reg(UC_X86_REG_AX), bx = reg(UC_X86_REG_BX), cx = reg(UC_X86_REG_CX), dx = reg(UC_X86_REG_DX);
    unsigned ds = reg(UC_X86_REG_DS), es = reg(UC_X86_REG_ES), ah = ax >> 8, al = ax & 0xff;
    char path[700], other[700]; int fd, k, h; uint32_t at, n;          /* n: bytes left in the segment */
    carry(0);
    switch (ah) {
    case 0x00: case 0x4c: terminate(al); break;
#ifdef DOS16_DPMI
    case 0x31: dpmi_resident(0x300u | al, dx < 6 ? 6 : dx); break;          /* Borland's loader stays for its client */
#endif
    case 0x0c:                                                               /* flush typed-ahead input, then function AL */
        if (al == 0x0a) { at = g_at(ds, dx, 3); mem[at + 1] = 0; mem[at + 2] = 13; } else setreg(UC_X86_REG_AX, ax & 0xff00);
        break;
    case 0x0b: setreg(UC_X86_REG_AX, ax & 0xff00); break;                      /* stdin: no input ready */
    case 0x52: p16(0x800 + 0x24, psp0 - 1); setreg(UC_X86_REG_ES, 0x80); setreg(UC_X86_REG_BX, 0x26); break;  /* list of lists: the word before it is the first MCB */
    case 0x63: setreg(UC_X86_REG_DS, 0x50); setreg(UC_X86_REG_SI, 0); break;  /* no DBCS lead bytes: the table is the untouched zero word at 0050:0 */
    case 0x4d: setreg(UC_X86_REG_AX, last_rc); break;
    case 0x4b: if (al == 3) load_overlay(g_str(ds, dx), g_at(es, bx, 4)); else if (al) carry(1); else exec_child(g_str(ds, dx), g_at(es, bx, 6)); break;
    case 0x29: {                                                           /* parse a filename into the FCB at ES:DI */
        const char *s = (const char *)mem + g_at(ds, dx, 1); size_t i = 0; uint8_t *f = mem + g_at(es, reg(UC_X86_REG_DI), 12); int n, wild = 0;
        char t[256] = {0};                  /* what is parsed: no more than the segment holds */
        { size_t have = room(ds, dx); memcpy(t, s, have < sizeof t - 1 ? have : sizeof t - 1); }
        while (t[i] && strchr(" \t;=", t[i])) i++;
        f[0] = 0;
        if (t[i] && t[i + 1] == ':' && isalpha((unsigned char)t[i])) { f[0] = (uint8_t)(toupper((unsigned char)t[i]) - 64); i += 2; }
        memset(f + 1, ' ', 11);
        for (n = 0; t[i] && !strchr("./\\ ;,=+\t:", t[i]); i++, n++) { if (n < 8) f[1 + n] = (uint8_t)toupper((unsigned char)t[i]); wild |= t[i] == '*' || t[i] == '?'; }
        if (t[i] == '.') for (i++, n = 0; t[i] && !strchr(" ;,=+\t:/\\.", t[i]); i++, n++) { if (n < 3) f[9 + n] = (uint8_t)toupper((unsigned char)t[i]); wild |= t[i] == '*' || t[i] == '?'; }
        setreg(UC_X86_REG_SI, (unsigned)(dx + i)); setreg(UC_X86_REG_AX, (unsigned)wild);
        break; }
    case 0x02: case 0x06: { char c = (char)dx; if (write(1, &c, 1) < 0) break; } break;
    case 0x09: { uint8_t *e; at = g_at(ds, dx, 1); n = room(ds, dx); e = memchr(mem + at, '$', n < 0x1000 ? n : 0x1000);
                 if (e && write(1, mem + at, (size_t)(e - mem - at)) < 0) break; } break;
    case 0x38: {                                        /* country information: the 24 bytes DOSBox writes, country 1 */
        static const uint8_t us[24] = {0,0, '$',0,0,0,0, ',',0, '.',0, '-',0, ':',0, 0, 2, 0, 0x60,0x15,0x00,0xf0, ',',0};
        if (al) die("unimplemented int 21h ah=38 al=%02x", al);
        memcpy(mem + g_at(ds, dx, sizeof us), us, sizeof us); mem[0xf1560] = 0xcb;            /* the case-mapping routine: a far return */
        setreg(UC_X86_REG_AX, 1); setreg(UC_X86_REG_BX, 1); break;
    }
    case 0x30: setreg(UC_X86_REG_AX, 0x0005); setreg(UC_X86_REG_BX, 0); setreg(UC_X86_REG_CX, 0); break;
    case 0x25: p16(al * 4, dx); p16(al * 4 + 2, ds); break;
    case 0x35: setreg(UC_X86_REG_BX, g16(al * 4)); setreg(UC_X86_REG_ES, g16(al * 4 + 2)); break;
    case 0x1a: dta = g_at(ds, dx, 1); break;
    case 0x2f: setreg(UC_X86_REG_ES, dta >> 4); setreg(UC_X86_REG_BX, dta & 15); break;
    case 0x2a: setreg(UC_X86_REG_CX, 1992); setreg(UC_X86_REG_DX, 12 << 8 | 23); setreg(UC_X86_REG_AX, 0x2a03); break;
    case 0x2c: setreg(UC_X86_REG_CX, 0 << 8 | 2); setreg(UC_X86_REG_DX, 5 << 8); break;
    case 0x2b:                              /* set date: the clock stays. DESQview is detected with a year that is none */
        setreg(UC_X86_REG_AX, (ax & 0xff00) | (reg(UC_X86_REG_CX) - 1980u < 120 ? 0 : 0xff)); break;
    case 0x58:                              /* allocation strategy; no upper memory to link */
        if (al == 0) setreg(UC_X86_REG_AX, fit);
        else if (al == 1) fit = bx;
        else if (al == 2) setreg(UC_X86_REG_AX, ax & 0xff00);
        else { setreg(UC_X86_REG_AX, 1); carry(1); }
        break;
    case 0x19: setreg(UC_X86_REG_AX, 0x1903); break;
    case 0x0e: setreg(UC_X86_REG_AX, 0x0e1a); break;
    case 0x47: mem[g_at(ds, reg(UC_X86_REG_SI), 1)] = 0; break;
    case 0x33: setreg(UC_X86_REG_DX, 0); setreg(UC_X86_REG_AX, ax & 0xff00); break;
    case 0x37: setreg(UC_X86_REG_DX, 0x2f00); setreg(UC_X86_REG_AX, ax & 0xff00); break;
    case 0x51: case 0x62: setreg(UC_X86_REG_BX, psp); break;
#ifdef DOS16_DPMI
    case 0x50: psp = (uint16_t)bx; step = NULL; break;           /* Borland's loader, resident, runs as its client's program */
    case 0x5d: if (al != 6) die("unimplemented int 21h ah=5d al=%02x", al);      /* the swappable data area: an idle DOS */
               setreg(UC_X86_REG_DS, 0x50); setreg(UC_X86_REG_SI, 0); setreg(UC_X86_REG_CX, 0x80); setreg(UC_X86_REG_DX, 0x1a); break;
    case 0x34: setreg(UC_X86_REG_ES, 0x50); setreg(UC_X86_REG_BX, 0); break;    /* InDOS: a zero byte */
#endif
    case 0x48: {
        unsigned big, at = alloc_at(bx, &big);
        if (!at) { setreg(UC_X86_REG_BX, big); carry(8); }
        else { add_block(at, bx, psp); setreg(UC_X86_REG_AX, at); }
        break; }
    case 0x49: for (k = 0; k < nblocks; k++) if (blocks[k].seg == es) { blocks[k] = blocks[--nblocks]; break; } break;
    case 0x4a: {
        unsigned limit = TOP; int me = -1;
        for (k = 0; k < nblocks; k++) { if (blocks[k].seg == es) me = k; else if (blocks[k].seg > es && blocks[k].seg - 1u < limit) limit = blocks[k].seg - 1u; }
        if (es + bx <= limit) { if (me >= 0) blocks[me].size = (uint16_t)bx; } else { setreg(UC_X86_REG_BX, limit - es); carry(8); }
        break; }
    case 0x3c: case 0x5b: case 0x3d:
        dospath(g_str(ds, dx), path, sizeof path);
        fd = ah == 0x3d ? open(path, ((al & 3) == 0 ? O_RDONLY : (al & 3) == 1 ? O_WRONLY : O_RDWR) | O_BINARY)
                        : open(path, O_RDWR | O_CREAT | O_TRUNC | O_BINARY | (ah == 0x5b ? O_EXCL : 0), 0644);
        if (fd >= 0 && fd < 1024) made[fd] = ah != 0x3d;
        if (fd >= 0 && ah == 0x3d && !(al & 3)) {
            size_t n = strlen(path);
            if (n > 4 && path[n - 4] == '.' && toupper((unsigned char)path[n - 3]) == 'E' && toupper((unsigned char)path[n - 2]) == 'X' && toupper((unsigned char)path[n - 1]) == 'E') fd = carve_fd(fd);
        }
        h = fd < 0 ? -1 : new_handle(fd);
        if (fd < 0) carry(2); else if (h < 0) { close(fd); carry(4); } else setreg(UC_X86_REG_AX, (unsigned)h);
        break;
    case 0x3e: fd = fd_of(bx); if (fd < 0) carry(6); else if (bx > 2) { close(fd); files[bx] = 0; } break;
    case 0x3f: case 0x40:
        fd = fd_of(bx); if (fd < 0) { carry(6); break; }
        at = lin_of(ds, dx);
        if (cx) { at = g_at(ds, dx, 1); n = room(ds, dx); if (cx > n) cx = n; }   /* no further than the segment */
        if (ah == 0x3f) {
            int got = (int)read(fd, mem + at, cx); if (got < 0) { carry(6); break; }
            setreg(UC_X86_REG_AX, (unsigned)got); if (got) uc_ctl_remove_cache(uc, (uint64_t)at, (uint64_t)at + (unsigned)got); break; }
        if (cx) { if (write(fd, mem + at, cx) != (int)cx) { carry(5); break; } }
        else if (bx > 2) {
#ifdef _WIN32
            _chsize(fd, lseek(fd, 0, SEEK_CUR));
#else
            if (ftruncate(fd, lseek(fd, 0, SEEK_CUR))) { carry(5); break; }
#endif
        }
        setreg(UC_X86_REG_AX, cx); break;
    case 0x42: {
        long at = 0; fd = fd_of(bx); if (fd < 0) { carry(6); break; }
        if (bx > 2) at = lseek(fd, (int32_t)((uint32_t)cx << 16 | dx), (int)al);
        setreg(UC_X86_REG_DX, (unsigned)(at >> 16)); setreg(UC_X86_REG_AX, (unsigned)at); break; }
    case 0x44: if (al == 0 && bx > 2 && fd_of(bx) < 0) carry(6);   /* a closed handle: bound family-API stubs scan all 20 at startup */
               else if (al == 0) setreg(UC_X86_REG_DX, bx < 3 && fd_of(bx) == (int)bx ? 0x80d3 : is_nul(fd_of(bx)) ? (bx == 4 ? 0xa8c0 : 0x80c0) : 3);       /* a redirected standard handle is a file */ else if (al == 8) setreg(UC_X86_REG_AX, 1); else if (al == 9 || al == 0x0e) setreg(UC_X86_REG_AX, 0); break;
    case 0x45: fd = fd_of(bx); h = fd < 0 ? -1 : new_handle(copy_fd(fd)); if (h < 0) carry(fd < 0 ? 6 : 4); else setreg(UC_X86_REG_AX, (unsigned)h); break;
    case 0x46: fd = fd_of(bx); if (fd < 0 || cx >= 100) carry(6); else files[cx] = copy_fd(fd) + 1; break;
    case 0x57: if (al == 0) {                   /* a file's time: an input's own, the fixed clock for what was written here */
                   struct stat st; unsigned t = 0x10a5, d = 0x1997; fd = fd_of(bx);
                   if (fd > 2 && fd < 1024 && !fstat(fd, &st)) file_time(&st, made[fd], &t, &d);
                   setreg(UC_X86_REG_CX, t); setreg(UC_X86_REG_DX, d); }
               break;
    case 0x67: max_handles = bx > 100 ? 100 : bx < 20 ? 20 : (int)bx; break;  /* set handle count */
    case 0x68: break;                                                        /* commit */
    case 0x41: dospath(g_str(ds, dx), path, sizeof path); if (unlink(path)) carry(2); break;
    case 0x43: { struct stat st; dospath(g_str(ds, dx), path, sizeof path); if (stat(path, &st)) carry(2); else setreg(UC_X86_REG_CX, S_ISDIR(st.st_mode) ? 0x10 : 0x20); break; }
    case 0x56: dospath(g_str(ds, dx), path, sizeof path); dospath(g_str(es, reg(UC_X86_REG_DI)), other, sizeof other); if (rename(path, other)) carry(2); break;
    case 0x4e: {
        char *slash; dospath(g_str(ds, dx), path, sizeof path); slash = strrchr(path, '/');
        if (find.d) closedir(find.d), find.d = NULL;
        if (slash) { *slash = 0; snprintf(find.dir, sizeof find.dir, "%s", path); snprintf(find.pat, sizeof find.pat, "%s", slash + 1); find.d = opendir(path); }
        if (!find_step()) carry(18);
        break; }
    case 0x4f: if (!find_step()) carry(18); break;
    case 0x59:                                                             /* extended error information */
        setreg(UC_X86_REG_AX, dos_error); setreg(UC_X86_REG_BX, (dos_error == 2 || dos_error == 3 ? 8u : 0u) << 8 | 1);
        setreg(UC_X86_REG_CX, cx & 0xff); break;
    default: die("unimplemented int 21h ah=%02x", ah);
    }
}

/* One DOS call. With MSC7_TRACE set, each call, its path and its result go to stderr, to find where a run goes wrong. */
static void dos(void) {
    static int trace = -1;
    unsigned ax = reg(UC_X86_REG_AX), ah = ax >> 8;
    uint32_t f;
    if (trace < 0) trace = getenv("MSC7_TRACE") != NULL;
    if (trace) {
        fprintf(stderr, "int21 ah=%02x al=%02x bx=%04x cx=%04x", ah, ax & 0xff, reg(UC_X86_REG_BX), reg(UC_X86_REG_CX));
        if (ah == 0x3c || ah == 0x3d || ah == 0x5b || ah == 0x41 || ah == 0x43 || ah == 0x56 || ah == 0x4e)
            { unsigned s = reg(UC_X86_REG_DS), o = reg(UC_X86_REG_DX); uint32_t a = lin_of(s, o), most = room(s, o);
              fprintf(stderr, " \"%.*s\"", most < 80 ? (int)most : 80, most ? (char *)mem + a : ""); }
    }
    dos_call();
    if (ah == 0x48 || ah == 0x49 || ah == 0x4a || ah == 0x4b || ah == 0x4c || !ah) write_mcbs();
    if (trace) {
        uc_reg_read(uc, UC_X86_REG_EFLAGS, &f);
#ifdef DOS16_DPMI
        if (sim) f = simflags;
#endif
        fprintf(stderr, " -> cf=%u ax=%04x\n", (unsigned)(f & 1), reg(UC_X86_REG_AX));
    }
}

#ifdef DOS16_DPMI
static int dpmi_2f(void);
#endif
/* the interrupts the host answers itself, apart from int 21h */
static void bios_int(unsigned n) {
#ifdef DOS16_DPMI
    if (n == 0x2f && dpmi_2f()) return;
#endif
    if (n == 0x2f) setreg(UC_X86_REG_AX, reg(UC_X86_REG_AX) & 0xff00);     /* no XMS */
    else if (n == 0x20) terminate(0);
    else if (n == 0x1a && !(reg(UC_X86_REG_AX) >> 8)) {                          /* BIOS tick count, fixed like the DOS clock */
        setreg(UC_X86_REG_CX, 0); setreg(UC_X86_REG_DX, 2275); setreg(UC_X86_REG_AX, 0);
    }
    else if (n == 0x11) setreg(UC_X86_REG_AX, 0x0022);                           /* equipment: coprocessor, colour text */
    else if (n == 0x67) setreg(UC_X86_REG_AX, 0x8400);                           /* no EMS */
    else die("unhandled int %02x", (unsigned)n);
}
#ifdef DOS16_DPMI
#include "dpmi16.h"
#endif

static void interrupt(uc_engine *u, uint32_t n, void *unused) {
    unsigned off, seg;
    (void)u; (void)unused;
#ifdef DOS16_DPMI
    if (pm) { pm_interrupt(n); return; }
    if (n == 0xfe && reg(UC_X86_REG_CS) == STUB) {
        if (reg(UC_X86_REG_IP) == S_RAW + 2) raw_switch(); else if (reg(UC_X86_REG_IP) == S_RMRET + 2) real_return(); else dpmi_enter();
        return;
    }
    if (n == 0xfd && reg(UC_X86_REG_CS) == STUB) { bios_int(0x2f); return; }     /* the handler DOS has for int 2F */
#endif
    off = g16(n * 4); seg = g16(n * 4 + 2);
    if (n == 0x21 && !off && !seg) { dos(); return; }
    if (off || seg) {                                        /* the program hooked it */
        unsigned ss = reg(UC_X86_REG_SS), sp = reg(UC_X86_REG_SP);
        uint32_t fl; uc_reg_read(uc, UC_X86_REG_EFLAGS, &fl);
        sp = (sp - 2) & 0xffff; p16(ss * 16 + sp, fl);
        sp = (sp - 2) & 0xffff; p16(ss * 16 + sp, reg(UC_X86_REG_CS));
        sp = (sp - 2) & 0xffff; p16(ss * 16 + sp, reg(UC_X86_REG_IP));
        setreg(UC_X86_REG_SP, sp); setreg(UC_X86_REG_CS, seg); setreg(UC_X86_REG_IP, off);
    } else if (n == 0x21) dos();
    else bios_int(n);
}

int run_dos16(const char *tool, const char *tail) {
    CPU c; uint16_t *field[13]; char rel[80], path[700]; uc_hook hook; Exe x;
    unsigned long long native = 0, interpreted = 0; int k; size_t len; unsigned size;
    const char *hex = getenv("HOSTENV");
    static const char defenv[] = "COMSPEC=Z:\\COMMAND.COM\0BLASTER=A220 I7 D1 H5 T6\0PATH=C:\\BIN\0INCLUDE=C:\\INCLUDE\0";
    static uint8_t envb[0x8000]; size_t envn;
    /* the slack holds what lifted code reaches from a base just below MEMTOP: int 31h lets no base lie higher */
    if (!(mem = calloc(MEMTOP + 0x10000 + 8192, 1))) die("out of memory");
    mem = (uint8_t *)(((uintptr_t)mem + 4095) & ~(uintptr_t)4095);
    run_began = time(NULL);
    if (!(seen_at = calloc(MEMTOP, 16))) die("out of memory");
    snprintf(rel, sizeof rel, "C:\\BIN\\%s.EXE", tool); host_path(rel, path, sizeof path);
    if (!read_exe(path, &x)) die("cannot open %s", path);
    /* environment, then the program's full path as DOS 3+ provides it */
    if (hex) { envn = env_from_hex(hex, envb, sizeof envb - 128); if (envn) envn--; }
    else { memcpy(envb, defenv, sizeof defenv); envn = sizeof defenv - 1;
           { const char *v; for (v = dos16_env; v && *v; v += strlen(v) + 1) { strcpy((char *)envb + envn, v); envn += strlen(v) + 1; } } }
    memcpy(mem + ENVSEG * 16, envb, envn); len = envn;
    mem[ENVSEG * 16 + len++] = 0; mem[ENVSEG * 16 + len++] = 1; mem[ENVSEG * 16 + len++] = 0;
    snprintf((char *)mem + ENVSEG * 16 + len, 64, "C:\\BIN\\%s.EXE", tool);
    psp0 = ENVSEG + (unsigned)((envn + 1 + 83 + 15) / 16) + 1;                 /* 0x194 for the default environment, as in DOSBox */
    psp = (uint16_t)psp0; step = step_for(rel); dta = psp0 * 16 + 0x80;
    size = x.max < TOP - psp0 ? x.max : TOP - psp0;                            /* DOS honours the header's maxalloc */
    mem[psp * 16] = 0xcd; mem[psp * 16 + 1] = 0x20; p16(psp * 16 + 2, psp + size); p16(psp * 16 + 0x2c, ENVSEG);
    len = strlen(tail); if (len > 125) len = 125;
    mem[psp * 16 + 0x80] = (uint8_t)(len + (len ? 1 : 0));
    if (len) { mem[psp * 16 + 0x81] = ' '; memcpy(mem + psp * 16 + 0x82, tail, len); }
    mem[psp * 16 + 0x81 + len + (len ? 1 : 0)] = '\r';
    add_block(psp, size, psp);
    write_mcbs();
    files[0] = 1; files[1] = 2; files[2] = 3;
    /* DOS starts a program with 3 (AUX) and 4 (PRN) open too, so its first file is 5; bound family-API stubs rely on it */
    files[3] = open(NULLDEV, O_RDWR) + 1; files[4] = open(NULLDEV, O_RDWR) + 1;

    if (uc_open(UC_ARCH_X86, UC_MODE_16, &uc) || uc_mem_map_ptr(uc, 0, MEMTOP, UC_PROT_ALL, mem)) die("cannot start the CPU emulator");
    uc_hook_add(uc, &hook, UC_HOOK_INTR, (void *)interrupt, NULL, 1, 0);
    {   uint16_t cw = 0x37f, sw = 0, tw = 0xffff;       /* as FNINIT leaves it; Unicorn's reads as 0 after a reset */
        uc_reg_write(uc, UC_X86_REG_FPCW, &cw); uc_reg_write(uc, UC_X86_REG_FPSW, &sw); uc_reg_write(uc, UC_X86_REG_FPTAG, &tw); }
    start_exe(&x, psp); free(x.data);
#ifdef DOS16_DPMI
    write_stubs();
#endif
    memset(&c, 0, sizeof c); c.mem = mem;
    field[0] = &c.g.w[0]; field[1] = &c.g.w[1]; field[2] = &c.g.w[2]; field[3] = &c.g.w[3]; field[4] = &c.sp; field[5] = &c.bp; field[6] = &c.si;
    field[7] = &c.di; field[8] = &c.es; field[9] = &c.cs; field[10] = &c.ss; field[11] = &c.ds; field[12] = &c.ip;
#ifdef DOS16_DPMI
    {   const char *off = getenv("DOS16_INTERP"); lift_pm = !(off && (!strcmp(off, "all") || strstr(off, tool))); }
#endif
    while (done < 0) {
        uint32_t fl, pc; uc_err e; unsigned long run = 0;
        if (step) {
            for (k = 0; k < 13; k++) *field[k] = (uint16_t)reg(SREG[k]);
            uc_reg_read(uc, UC_X86_REG_EFLAGS, &fl); c.flags = (uint16_t)fl;
            while (step(&c, (uint16_t)(psp + 16))) run++;
            if (run) {
                for (k = 0; k < 13; k++) setreg(SREG[k], *field[k]);
                fl = (uint32_t)c.flags | 2; uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl);
                native += run;
            }
        }
        pc = reg(UC_X86_REG_CS) * 16 + reg(UC_X86_REG_IP);      /* also how Unicorn takes a selector */
#ifdef DOS16_DPMI
        if (pm) {
            uint32_t at = desc_base(reg(UC_X86_REG_CS)) + reg(UC_X86_REG_IP);
            if (at >= MEMTOP - 16) die("unhandled DPMI: %s: execution at %08x, outside memory", tool, (unsigned)at);
            if (memcmp(seen_at + (size_t)at * 16, mem + at, 16)) {
                uc_ctl_remove_cache(uc, (uint64_t)at, (uint64_t)at + 16);
                memcpy(seen_at + (size_t)at * 16, mem + at, 16);
            }
            if (lift_pm) {   unsigned long run = 0;       /* lifted code first; DS, ES and SS stay as they are, so only CS needs loading */
                uint32_t wide;
                for (k = 0; k < 13; k++) *field[k] = (uint16_t)reg(SREG[k]);
                uc_reg_read(uc, UC_X86_REG_EFLAGS, &wide); c.flags = (uint16_t)wide;
                while (step16_pm(&c, 0)) run++;
                if (run) {
                    for (k = 0; k < 13; k++) if (k < 8 || k == 12 || (k == 9 && c.cs != reg(UC_X86_REG_CS))) setreg(SREG[k], *field[k]);
                    wide = (uint32_t)c.flags | 2; uc_reg_write(uc, UC_X86_REG_EFLAGS, &wide);
                    native += run;
                    pc = reg(UC_X86_REG_CS) * 16 + reg(UC_X86_REG_IP); at = desc_base(reg(UC_X86_REG_CS)) + reg(UC_X86_REG_IP);
                    if (at >= MEMTOP - 16) die("unhandled DPMI: %s: execution at %08x, outside memory", tool, (unsigned)at);
                    if (memcmp(seen_at + (size_t)at * 16, mem + at, 16)) {
                        uc_ctl_remove_cache(uc, (uint64_t)at, (uint64_t)at + 16);
                        memcpy(seen_at + (size_t)at * 16, mem + at, 16);
                    }
                }
            }
            profile(at);
            e = uc_emu_start(uc, pc, 0xffffffffu, 0, 1); interpreted++;
            if (e) die("%s: %s at %04x:%04x", tool, uc_strerror(e), reg(UC_X86_REG_CS), reg(UC_X86_REG_IP));
            continue;
        }
#endif
        if (memcmp(seen_at + (size_t)pc * 16, mem + pc, 16)) {
            /* generated C and overlays rewrite code behind Unicorn's back: drop what it translated from the old bytes */
            uc_ctl_remove_cache(uc, (uint64_t)pc, (uint64_t)pc + 16);
            memcpy(seen_at + (size_t)pc * 16, mem + pc, 16);
        }
        profile(pc);
        {   unsigned cx = reg(UC_X86_REG_CX);
            e = uc_emu_start(uc, pc, MEMSZ - 1, 0, 1); interpreted++;
            /* a write into the code being run restarts the instruction and uses up the count (see native/pass.c) */
            if (!e && done < 0 && reg(UC_X86_REG_CS) * 16 + reg(UC_X86_REG_IP) == pc && reg(UC_X86_REG_CX) == cx)
                e = uc_emu_start(uc, pc, MEMSZ - 1, 0, 2);
        }
        if (e) die("%s: %s at %04x:%04x", tool, uc_strerror(e), reg(UC_X86_REG_CS), reg(UC_X86_REG_IP));
    }
    if (getenv("STATS")) fprintf(stderr, "%s: exit %d; native %llu, interpreted %llu\n", tool, done, native, interpreted);
    return done;
}
