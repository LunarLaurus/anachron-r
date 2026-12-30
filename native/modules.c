/* A Win32 program that is split into DLLs (Visual C++ 5 and 6: CL loads the front end and the code generator).
 * Included by pass.c when a build defines PE_MODULES. Every module sits at the base the build lifted it for; the host
 * loads and relocates it, binds module imports to module exports, and serves the rest from api(). */
#include "modtab.h"
#include "fault.h"
#include <errno.h>
#include "md5.h"
#define MAXMOD 16
#define MAXSTUB 512
#define TRAMP (STUB + 4 * MAXSTUB)      /* a DllMain returns here */
#define SEH_TRAMP (TRAMP + 4)           /* an exception handler returns here while searching */
#define UNWIND_TRAMP (TRAMP + 8)        /* and here while unwinding */
#define DETACH_TRAMP (TRAMP + 12)       /* a DllMain returns here as the process ends */
#define CMDW 0x1f8000u                  /* the command line in UTF-16 */
#define K32 0x7ff00000u                 /* handle of the DLLs the host itself stands in for */

static struct { uint32_t base, size, entry, rsrc, tls, expdir, expsize; int dll, started; } md[MAXMOD];
static char stubs[MAXSTUB][48]; static int nstubs;
static struct { uint32_t ret, val; int module; } pend[64]; static int npend;
static int attached[MAXMOD], nattached;         /* DLLs whose DllMain has returned from attaching, in that order */

static int me;                          /* the program this process runs; its DLLs are every module that is not an .EXE */
static int is_program(int i) { const char *e = strrchr(modules[i].file, '.'); return e && !strcasecmp(e, ".EXE"); }
static uint32_t m16(uint32_t a) { return r32(a) & 0xffff; }
static const char *base_name(const char *p) {
    const char *s = p;
    for (; *p; p++) if (*p == '\\' || *p == '/') s = p + 1;
    return s;
}
/* "C:\BIN\c1xx.dll", "c1xx" and "C1XX.DLL" all name BIN/C1XX.DLL. Visual C++ 8.0's MSPDB80.DLL only passes its calls on
 * to a second program (MSPDBSRV.EXE, over RPC), which the host does not have. MSPDBCORE.DLL, the engine that program is
 * built on, has every function MSPDB80 exports, so a build that holds it gives it to those who ask for MSPDB80. */
static int find_module(const char *want) {
    int i; const char *w = base_name(want);
    if (!strncasecmp(w, "mspdb80", 7) && (!w[7] || w[7] == '.'))
        for (i = 0; i < nmodules; i++) if (md[i].size && !strncasecmp(base_name(modules[i].file), "mspdbcore.", 10)) return i;
    for (i = 0; i < nmodules; i++) {
        const char *f = base_name(modules[i].file); size_t n = 0;
        if (!md[i].size) continue;                 /* another program of this build: not loaded */
        while (f[n] && w[n] && toupper((unsigned char)f[n]) == toupper((unsigned char)w[n])) n++;
        if (!w[n] && (!f[n] || (!strchr(w, '.') && f[n] == '.'))) return i;
    }
    return -1;
}
static int find_name(int i, const char *program) {          /* is BIN/C2.EXE the program "C2"? File names are not case-sensitive */
    const char *f = base_name(modules[i].file); size_t n = strlen(program);
    return !strncasecmp(f, program, n) && f[n] == '.';
}
static int module_at(uint32_t a) {
    int i;
    for (i = 0; i < nmodules; i++) if (a - md[i].base < md[i].size) return i;
    return -1;
}
/* resource-only DLLs that the program loads by name at run time (1033\clui.dll): md[nmodules ..] */
static int ndyn; static char dyn_path[MAXMOD][700];
static int module_of_handle(uint32_t h) {
    int i;
    if (!h) return me;
    for (i = 0; i < nmodules + ndyn; i++) if (md[i].base == h) return i;
    return -1;
}

static void map_module(int i) {
    char path[700], rel[96]; FILE *f; long n; unsigned char *d; uint32_t h, pref, base = modules[i].base, delta, so, k;
    uint16_t nsec, optsz, chars; uint32_t hdrsize, reloc, relsize;
    snprintf(rel, sizeof rel, "C:\\%s", modules[i].file); host_path(rel, path, sizeof path);
    if (!(f = fopen(path, "rb"))) die("cannot open %s", path);
    fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
    d = malloc((size_t)n);
    if (!d || fread(d, 1, (size_t)n, f) != (size_t)n) die("cannot read %s", path);
    fclose(f);
#define U32(o) ({ uint32_t v_; memcpy(&v_, d + (o), 4); v_; })
    h = U32(0x3c);
    memcpy(&nsec, d + h + 6, 2); memcpy(&optsz, d + h + 20, 2); memcpy(&chars, d + h + 22, 2);
    pref = U32(h + 24 + 28); md[i].size = U32(h + 24 + 56); md[i].base = base; md[i].dll = (chars & 0x2000) != 0;
    md[i].entry = U32(h + 24 + 16) ? base + U32(h + 24 + 16) : 0;
    hdrsize = U32(h + 24 + 60); if (hdrsize > (uint32_t)n) hdrsize = (uint32_t)n;
    if (base + md[i].size > STUB) die("%s does not fit the guest address space", path);
    memcpy(mem + base, d, hdrsize);
    so = h + 24 + optsz;
    for (k = 0; k < nsec; k++) {
        uint32_t vs = U32(so + 40 * k + 8), rva = U32(so + 40 * k + 12), rs = U32(so + 40 * k + 16), off = U32(so + 40 * k + 20), c;
        if (!off || !rs) continue;
        if (off + rs > (uint32_t)n || rva >= md[i].size) die("bad section %u in %s", (unsigned)k, path);
        c = vs && vs < rs ? vs : rs; if (c > md[i].size - rva) c = md[i].size - rva;
        memcpy(mem + base + rva, d + off, c);
    }
    md[i].expdir = U32(h + 24 + 96); md[i].expsize = U32(h + 24 + 96 + 4); md[i].rsrc = U32(h + 24 + 96 + 16);
    md[i].tls = optsz >= 0xe0 ? U32(h + 24 + 96 + 72) : 0;   /* a short header has no TLS directory */
    reloc = U32(h + 24 + 96 + 40); relsize = U32(h + 24 + 96 + 44); delta = base - pref;
    if (delta) {
        uint32_t p = base + reloc, end = p + relsize;
        if (!reloc) die("%s cannot be moved", path);
#ifdef HOST_RELOC_TRIPLES                         /* spec key reloc_triples */
        if (optsz < 0xe0 && r32(base + reloc + 8) == 3) {   /* December 1991: relsize counts (site, target, type) records */
            uint32_t q; for (q = 0; q < relsize; q++) if (r32(base + reloc + 12 * q + 8) == 3) { uint32_t at = base + r32(base + reloc + 12 * q); w32(at, r32(at) + delta); }
            p = end;
        }
#endif
        while (p < end && r32(p + 4) >= 8) {
            uint32_t page = base + r32(p), bytes = r32(p + 4), e;
            for (e = 8; e + 2 <= bytes; e += 2) { uint32_t v = m16(p + e); if (v >> 12 == 3) w32(page + (v & 0xfff), r32(page + (v & 0xfff)) + delta); }
            p += bytes;
        }
    }
    free(d);
#undef U32
}

/* address of an export by name, or by ordinal when name is NULL; 0 if absent */
static uint32_t export_of(int i, const char *name, uint32_t ordinal) {
    uint32_t b = md[i].base, e, nnames, k, idx = BAD, rva;
    if (!md[i].expdir) return 0;
    e = b + md[i].expdir; nnames = r32(e + 24);
    if (name) {
        for (k = 0; k < nnames; k++) if (!strcmp(str(b + r32(b + r32(e + 32) + 4 * k)), name)) { idx = m16(b + r32(e + 36) + 2 * k); break; }
    } else idx = ordinal - r32(e + 16);
    if (idx >= r32(e + 20)) return 0;
    rva = r32(b + r32(e + 28) + 4 * idx);
    if (rva - md[i].expdir < md[i].expsize) die("%s forwards an export, which is not supported", modules[i].file);
    return rva ? b + rva : 0;
}

static uint32_t stub_for(const char *name) {
    int k, i, pop = -1; char dec[48];
    for (i = 0; i < nhostfns; i++) if (!strcmp(hostfns[i].name, name)) pop = hostfns[i].pop;
    if (pop < 0) snprintf(dec, sizeof dec, "?%s", name);                 /* reported only if it is called */
    else snprintf(dec, sizeof dec, "_%s@%d", name, pop);
    for (k = 0; k < nstubs; k++) if (!strcmp(stubs[k], dec)) return STUB + 4 * (uint32_t)k;
    if (nstubs == MAXSTUB) die("too many imports");
    strcpy(stubs[nstubs], dec); return STUB + 4 * (uint32_t)nstubs++;
}

static void bind_module(int i) {
    uint32_t b = md[i].base, lfa = r32(b + 0x3c), p = r32(b + lfa + 24 + 96 + 8);
    if (!p) return;
    for (p += b; r32(p + 12) || r32(p + 16); p += 20) {
        const char *dll = str(b + r32(p + 12)); int from = find_module(dll);
        uint32_t ft = b + r32(p + 16), names = r32(p) ? b + r32(p) : ft, k;
        for (k = 0; r32(names + 4 * k); k++) {
            uint32_t v = r32(names + 4 * k), to; const char *nm = v >> 31 ? NULL : str(b + v + 2);
            if (from >= 0) {
                if (!(to = export_of(from, nm, v & 0xffff))) die("%s: %s has no export %s", modules[i].file, dll, nm ? nm : "(ordinal)");
            } else {
                if (!nm) { char t[48]; snprintf(t, sizeof t, "%.30s#%u", dll, (unsigned)(v & 0xffff)); to = stub_for(t); }
                else to = stub_for(nm);
            }
            w32(ft + 4 * k, to);
        }
    }
}

/* run DllMain(base, DLL_PROCESS_ATTACH, 0) before control reaches ret with val in EAX */
static void start_dll(int i, uint32_t ret, uint32_t val) {
    md[i].started = 1;
    if (npend == 64) die("DLL loading nested too deeply");
    pend[npend].ret = ret; pend[npend].val = val; pend[npend].module = i; npend++;
    push32(&cpu, 0); push32(&cpu, 1); push32(&cpu, md[i].base); push32(&cpu, TRAMP);
    cpu.eip = md[i].entry;
}
/* calls DllMain(base, DLL_PROCESS_DETACH, not null: the process ends) of the next DLL, or says that none is left */
static int next_detach(void) {
    int i;
    if (!nattached) return 0;
    i = attached[--nattached];
    push32(&cpu, 1); push32(&cpu, 0); push32(&cpu, md[i].base); push32(&cpu, DETACH_TRAMP);
    cpu.eip = md[i].entry; return 1;
}
/* marks the modules that i imports, and those they import in turn */
static void mark_imports(int i, int *need) {
    uint32_t b = md[i].base, p = r32(b + r32(b + 0x3c) + 24 + 96 + 8);
    if (!p) return;
    for (p += b; r32(p + 12) || r32(p + 16); p += 20) {
        int m = find_module(str(b + r32(p + 12)));
        if (m >= 0 && m != me && !need[m]) { need[m] = 1; mark_imports(m, need); }
    }
}
/* start them: pushed in reverse, so the last one listed (the C run-time) runs first */
static void start_imports(int i) {
    int need[MAXMOD] = {0}, k;
    mark_imports(i, need); need[i] = 0;
    for (k = 0; k < nmodules; k++) if (need[k] && md[k].entry && !md[k].started) start_dll(k, cpu.eip, cpu.g.r[0]);
}

/* The guest's memory: one first-fit allocator for the heap, VirtualAlloc and mapped views. These compilers free and
 * allocate far more than they hold at once (115 MB passed through HeapAlloc for one file of 60 templates), so freed
 * memory has to come back. The free blocks are kept here, sorted by address. */
typedef struct { uint32_t at, len; } Span;
static Span *spans; static int nspans, capspans;
static struct { uint32_t at, len; } regions[256];               /* VirtualAlloc reservations */

static void span_insert(int i, uint32_t at, uint32_t len) {
    if (nspans == capspans) { capspans = capspans ? capspans * 2 : 1024; spans = realloc(spans, (size_t)capspans * sizeof *spans); if (!spans) die("out of memory"); }
    memmove(spans + i + 1, spans + i, (size_t)(nspans - i) * sizeof *spans); spans[i].at = at; spans[i].len = len; nspans++;
}
static void span_drop(int i) { memmove(spans + i, spans + i + 1, (size_t)(--nspans - i) * sizeof *spans); }
/* A 32-bit host cannot hold 2 GB, so such a build has a small space and ILK_WINDOW: the 64 MB from 0x43ff0000, where
 * LINK maps its .ilk, are the same bytes as that address masked. The lifted code masks every address already. The
 * heap stays out of those bytes and this map says which pages of the window are in use. LINK 7.10 maps at 0x4fff0000 and
 * reserves 256 MB there (ILK_WINDOW_7): that much can be reserved, and only its first 64 MB can hold a file. */
#define AT(a) (mem + ((a) & MASK))
#ifdef ILK_WINDOW
#ifdef ILK_WINDOW_7
#define WINDOW_LEN 0x10000000u
#else
#define WINDOW_LEN 0x04000000u
#endif
static uint8_t window[WINDOW_LEN >> 12];
static int window_take(uint32_t at, uint32_t len) {
    uint32_t p, first = (at - WINDOW) >> 12, n = (len + 0xfffu) >> 12;
    if (len > WINDOW_LEN - (at - WINDOW)) return 0;
    for (p = first; p < first + n; p++) if (window[p]) return 0;
    memset(window + first, 1, n); return 1;
}
#endif
static void span_cut(uint32_t lo, uint32_t hi) {                 /* takes a range out of the free space */
    int k;
    for (k = 0; k < nspans; k++) {
        uint32_t at = spans[k].at, end = at + spans[k].len;
        if (hi <= at || lo >= end) continue;
        if (lo > at) { spans[k].len = lo - at; if (hi < end) span_insert(k + 1, hi, end - hi); }
        else if (hi < end) { spans[k].at = hi; spans[k].len = end - hi; }
        else span_drop(k--);
    }
}
/* WINE_TOP: where the original's MEM_TOP_DOWN reservations went under Wine. One of 64 KB or less takes the last 64 KB below
 * 2 GB; the rest come down from 0x3fe00000. Visual C++ 8.0 LINK maps its temporary files at those places and the .ilk
 * records them (docs/quirks.md). Only a build with the whole 2 GB has room for it. */
#if defined(WINE_TOP) && MASK >= 0x7fffffffu
#define WINE_TOP_LAST 0x7fff0000u
#define WINE_TOP_REST 0x3fe00000u
#endif
static uint32_t take(uint32_t len, uint32_t align) {             /* zeroed; 0 when the address space is full */
    int i;
    if (!spans) {                                               /* the free space, around any module loaded inside it */
        int m;
        span_insert(0, HEAP, SPACE_END - HEAP);
#ifdef WINE_TOP_LAST
        span_insert(nspans, WINE_TOP_LAST, 0x10000u);
#endif
        for (m = 0; m < nmodules; m++) if (md[m].size) span_cut(md[m].base, (md[m].base + md[m].size + 0xffffu) & ~0xffffu);
#ifdef WINE_HIGH_TAKEN
        /* ILINK32 5.02 walks VirtualQuery and maps its state files in the middle of the widest gap, and writes those
         * addresses into them: under Wine nothing from this address up is free. */
        span_cut(WINE_HIGH_TAKEN, SPACE_END);
#endif
#ifdef ILK_WINDOW
        span_cut(WINDOW & MASK, (WINDOW & MASK) + WINDOW_BACKED);
#endif
    }
    for (i = 0; i < nspans; i++) {
        uint32_t at = (spans[i].at + align - 1) & ~(align - 1), skip = at - spans[i].at, rest;
        if (spans[i].len < skip || spans[i].len - skip < len) continue;
        rest = spans[i].len - skip - len;
        if (skip) { spans[i].len = skip; if (rest) span_insert(i + 1, at + len, rest); }
        else if (rest) { spans[i].at = at + len; spans[i].len = rest; }
        else span_drop(i);
        memset(mem + at, 0, len); return at;
    }
    return 0;
}
static void give(uint32_t at, uint32_t len) {
    int lo = 0, hi = nspans;
#ifdef ILK_WINDOW
    if (at - WINDOW < WINDOW_LEN) { memset(window + ((at - WINDOW) >> 12), 0, (len + 0xfffu) >> 12); return; }
#endif
    while (lo < hi) { int mid = (lo + hi) / 2; if (spans[mid].at < at) lo = mid + 1; else hi = mid; }
    span_insert(lo, at, len);
    if (lo + 1 < nspans && spans[lo].at + spans[lo].len == spans[lo + 1].at) { spans[lo].len += spans[lo + 1].len; span_drop(lo + 1); }
    if (lo && spans[lo - 1].at + spans[lo - 1].len == spans[lo].at) { spans[lo - 1].len += spans[lo].len; span_drop(lo); }
}
/* a heap block has its requested size at p-8 and the length taken at p-4 */
static uint32_t heap_alloc(uint32_t size) {
    uint32_t len, at;
    if (size > 0x0f000000u) return fail(8, 0);
    len = (size + 8 + 15) & ~15u;
    if (!(at = take(len, 8))) return fail(8, 0);
    w32(at, size); w32(at + 4, len); return at + 8;
}
static void heap_free(uint32_t p) {
    uint32_t len;
    if (!p) return;
    len = r32(p - 4); if (!len) return;                       /* freed already */
    w32(p - 4, 0); give(p - 8, len);
}
/* A given range of the address space, if all of it is free: LINK maps its .ilk at a chosen address, then reserves the
 * rest of the 64 MB behind it so that the mapping can grow. Wine has something at 0x40000000, so there LINK's first
 * choice (0x3fff0000) is refused and it takes 0x43ff0000; the .ilk records the address, so the same is refused here
 * (docs/quirks.md). */
static int take_at(uint32_t at, uint32_t len) {
    int i;
    if (at < 0x40010000u && at + len > 0x40000000u) return 0;
    if (!spans) take(0x1000, 0x1000);                          /* builds the free list */
#ifdef ILK_WINDOW
    if (at - WINDOW < WINDOW_LEN) { if (!window_take(at, len)) return 0; if (at - WINDOW < WINDOW_BACKED) memset(AT(at), 0, len < WINDOW + WINDOW_BACKED - at ? len : WINDOW + WINDOW_BACKED - at); return 1; }
#endif
    for (i = 0; i < nspans; i++) {
        uint32_t lo = spans[i].at, end = lo + spans[i].len;
        if (at < lo || at >= end || len > end - at) continue;
        if (at > lo) { spans[i].len = at - lo; if (at + len < end) span_insert(i + 1, at + len, end - at - len); }
        else if (at + len < end) { spans[i].at = at + len; spans[i].len = end - at - len; }
        else span_drop(i);
        memset(mem + at, 0, len);
        return 1;
    }
    return 0;
}
/* MEM_TOP_DOWN: the highest free place. Visual C++ 7.1 reserves its main heap so, and orders some functions by address. */
static uint32_t take_top(uint32_t len) {
    int i;
    if (!spans) take(0x1000, 0x1000);
#ifdef WINE_TOP_LAST
    if (len <= 0x10000u && take_at(WINE_TOP_LAST, len)) return WINE_TOP_LAST;
#endif
    for (i = nspans - 1; i >= 0; i--) {
        uint32_t lo = spans[i].at, end = lo + spans[i].len, at;
#ifdef WINE_TOP_LAST
        if (lo >= WINE_TOP_REST) continue;
        if (end > WINE_TOP_REST) end = WINE_TOP_REST;
#endif
        if (end - lo < len) continue;
        at = (end - len) & ~0xffffu;
        if (at >= lo && take_at(at, len)) return at;
    }
    return 0;
}
static uint32_t virtual_alloc(uint32_t want, uint32_t size, uint32_t how) {
    uint32_t len = (size + 0xfffu) & ~0xfffu, at; int k;
    if (size > 0xfffff000u) return fail(8, 0);                /* it would round up to nothing */
    if (want && !(how & 0x2000u)) return want;                /* committing part of a reservation, zeroed already */
    for (k = 0; k < 256 && regions[k].len; k++) ;
    if (k == 256) die("too many VirtualAlloc regions");
    if (!want) { if (!(at = how & 0x100000u ? take_top(len) : take(len, 0x10000))) return fail(8, 0); }   /* Windows reserves on 64 KB boundaries */
    else if (take_at(at = want, len)) ;
    else return fail(487, 0);
    regions[k].at = at; regions[k].len = len; return at;
}
static uint32_t virtual_free(uint32_t at, uint32_t size, uint32_t how) {
    int k;
    if (how & 0x4000u) { if (size && (at & MASK) < STUB) memset(AT(at), 0, size); return 1; }   /* decommit: zero when used again */
    for (k = 0; k < 256; k++) if (regions[k].len && regions[k].at == at) { give(at, regions[k].len); regions[k].len = 0; return 1; }
    return fail(487, 0);
}

/* File mappings (the Processor Pack's code generator and the front ends use them): a view is a copy of the file in
 * guest memory, written back when it is unmapped. Handles are MAPH + slot, apart from the file handles. */
#define MAPH 0x00600000u
#define HASHH 0x00640000u
static struct { int used, fd; uint32_t size; } maps[64];
static struct { uint32_t at, cap, len, off; int map, write, fd, chosen; } views[128];

static uint32_t map_create(const uint32_t *a) {
    int k, fd = a[0] == BAD ? -1 : fd_of(a[0]); struct stat st; uint32_t size = a[4];
    if (a[0] != BAD && (fd < 0 || fstat(fd, &st))) return fail(6, 0);
    if (!size && fd >= 0) size = (uint32_t)st.st_size;
    if (!size) return fail(1006, 0);
    for (k = 0; k < 64 && maps[k].used; k++) ;
    if (k == 64) die("too many file mappings");
    maps[k].used = 1; maps[k].fd = fd < 0 ? -1 : dup(fd); maps[k].size = size;
    if (fd >= 0 && (uint32_t)st.st_size < size) {               /* CreateFileMapping grows the file */
#ifdef _WIN32
        _chsize(fd, (long)size);
#else
        if (ftruncate(fd, size)) return fail(112, 0);
#endif
    }
    lasterr = 0; return MAPH + (uint32_t)k;
}
static uint32_t map_view(const uint32_t *a) {                   /* (mapping, access, offset high, offset low, length) */
    uint32_t k = a[0] - MAPH, off = a[3], len = a[4], cap; int v;
    if (k >= 64 || !maps[k].used || off >= maps[k].size) return fail(6, 0);
    if (!len || len > maps[k].size - off) len = maps[k].size - off;
    cap = (len + 0xffff) & ~0xffffu;
    if (getenv("MSC7_TRACE") && a[5]) fprintf(stderr, "view at %08x length %x\n", a[5], cap);
    if (a[5]) {                                                 /* a view at a chosen address */
        for (v = 0; v < 128 && !(views[v].map == 0 && views[v].at == a[5] && views[v].cap >= cap); v++) ;
        if (v == 128) {
            for (v = 0; v < 128 && views[v].cap; v++) ;
            if (v == 128) die("too many mapped views");
#ifdef ILK_WINDOW
            if (a[5] - WINDOW < WINDOW_LEN && cap > WINDOW_BACKED - (a[5] - WINDOW)) return fail(487, 0);
#endif
            if ((a[5] & 0xffff) || !take_at(a[5], cap)) return fail(487, 0);
            views[v].at = a[5]; views[v].cap = cap; views[v].chosen = 1;
        }
    } else {
    for (v = 0; v < 128 && !(views[v].map == 0 && views[v].cap >= cap); v++) ;
    if (v == 128) {
        for (v = 0; v < 128 && views[v].cap; v++) ;
        if (v == 128) die("too many mapped views");
        if (!(views[v].at = take(cap, 0x10000))) return fail(8, 0);
        views[v].cap = cap;
    }
    }
    views[v].fd = maps[k].fd < 0 ? -1 : dup(maps[k].fd);       /* a view outlives its mapping's handle */
    views[v].map = (int)k + 1; views[v].len = len; views[v].off = off; views[v].write = (a[1] & 2) != 0;
    memset(AT(views[v].at), 0, views[v].cap);
    if (maps[k].fd >= 0) {                              /* the descriptors share the file position, which a mapping leaves alone */
        long was = lseek(maps[k].fd, 0, SEEK_CUR);
        if (lseek(maps[k].fd, off, SEEK_SET) < 0 || read(maps[k].fd, AT(views[v].at), len) < 0) return fail(5, 0);
        lseek(maps[k].fd, was, SEEK_SET);
    }
    return views[v].at;
}
static uint32_t unmap_view(uint32_t at) {
    int v;
    for (v = 0; v < 128; v++) if (views[v].map && views[v].at == at) {
        int fd = views[v].fd;
        if (fd >= 0 && views[v].write) {
            long was = lseek(fd, 0, SEEK_CUR);
            if (lseek(fd, views[v].off, SEEK_SET) < 0 || write(fd, AT(at), views[v].len) < 0) return fail(5, 0);
            lseek(fd, was, SEEK_SET);
        }
        if (fd >= 0) close(fd);
        views[v].map = 0;
        if (views[v].chosen) { give(at, views[v].cap); views[v].cap = 0; views[v].chosen = 0; }   /* LINK maps a grown .ilk at the same place */
        return 1;
    }
    return fail(487, 0);
}

/* a program that exits with views still mapped has its writes kept, as Windows would */
static void unmap_all(void) { int v; for (v = 0; v < 128; v++) if (views[v].map) unmap_view(views[v].at); }

/* CL hands flags to the passes it starts through the environment, so changes to it have to stick. */
static void set_env(const char *name, const char *value) {
    static char out[0x10000]; const char *e = str(ENVA); size_t n = 0, len = strlen(name), k;
    for (; *e; e += strlen(e) + 1) {
        for (k = 0; k < len && toupper((unsigned char)e[k]) == toupper((unsigned char)name[k]); k++) ;
        if (k == len && e[len] == '=') continue;
        if (n + strlen(e) + 2 >= sizeof out) die("environment too large");
        strcpy(out + n, e); n += strlen(e) + 1;
    }
    if (value) {
        if (n + len + strlen(value) + 3 >= sizeof out) die("environment too large");
        n += (size_t)sprintf(out + n, "%s=%s", name, value) + 1;
    }
    out[n++] = 0; memcpy(mem + ENVA, out, n);
}

/* "{xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx}" in UTF-16 to a GUID; the C++ front end loads ole32 for this when it
 * meets __declspec(uuid), which <windows.h> does in C++. */
static uint32_t clsid_from_string(uint32_t text, uint32_t out) {
    static const int order[16] = {3, 2, 1, 0, 5, 4, 7, 6, 8, 9, 10, 11, 12, 13, 14, 15};
    int i, k = 1, d[2], j;
    if (!text) { memset(mem + out, 0, 16); return 0; }
    if (m16(text) != '{') return 0x800401f3u;                  /* CO_E_CLASSSTRING */
    for (i = 0; i < 16; i++) {
        if (i == 4 || i == 6 || i == 8 || i == 10) { if (m16(text + 2 * (uint32_t)k++) != '-') return 0x800401f3u; }
        for (j = 0; j < 2; j++) {
            int c = (int)m16(text + 2 * (uint32_t)k++);
            if (c > 127 || !isxdigit(c)) return 0x800401f3u;
            d[j] = isdigit(c) ? c - '0' : tolower(c) - 'a' + 10;
        }
        mem[(out + (uint32_t)order[i]) & MASK] = (uint8_t)(d[0] * 16 + d[1]);
    }
    if (m16(text + 2 * (uint32_t)k) != '}' || m16(text + 2 * (uint32_t)k + 2)) return 0x800401f3u;
    return 0;
}

/* The file calls only the linker and MSPDB make. Temporary files go in the current directory. */
static uint32_t copy_file(const char *from, const char *to, uint32_t keep) {
    char src[600], dst[600], buf[65536]; FILE *in, *out; size_t n; int ok = 1;
    host_path(from, src, sizeof src); host_path(to, dst, sizeof dst);
    if (keep && (out = fopen(dst, "rb"))) { fclose(out); return fail(80, 0); }
    if (!(in = fopen(src, "rb"))) return fail(2, 0);
    if (host_same_file(src, dst)) { fclose(in); return fail(32, 0); }     /* opening it to write would empty it */
    if (!(out = fopen(dst, "wb"))) { fclose(in); return fail(5, 0); }
    while ((n = fread(buf, 1, sizeof buf, in))) if (fwrite(buf, 1, n, out) != n) ok = 0;
    if (ferror(in)) ok = 0;
    fclose(in); if (fclose(out)) ok = 0;
    return ok ? 1 : fail(112, 0);
}
static uint32_t temp_file_name(uint32_t dir, uint32_t prefix, uint32_t unique, uint32_t out) {
    char name[300], host[600]; const char *d = str(dir); size_t n = strlen(d); uint32_t k = unique ? unique : 0x1000; int fd;     /* four digits, as Windows gives nearly always: LINK 7.10 stores the name */
    for (;;) {
        snprintf(name, sizeof name, "%.200s%s%.3s%x.tmp", d, n && d[n - 1] != '\\' && d[n - 1] != '/' ? "\\" : "", prefix ? str(prefix) : "", (unsigned)(k & 0xffff));
        if (unique) break;
        host_path(name, host, sizeof host);
        /* O_EXCL makes the check and the creation one step: two compiles in one directory never get the same name. */
        fd = open(host, O_WRONLY | O_CREAT | O_EXCL | O_BINARY, 0644);
        if (fd < 0) { if (errno == EEXIST) { if (++k > 0xffff) return fail(80, 0); continue; } return fail(5, 0); }
        close(fd); break;
    }
    strcpy(str(out), name); return k;
}
static uint32_t search_path(const uint32_t *a) {              /* (path, name, extension, size, buffer, file part) */
    char name[600], host[600]; const char *base = str(a[1]); FILE *f; size_t n;
    snprintf(name, sizeof name, "%s%s", base, a[2] && !strchr(base, '.') ? str(a[2]) : "");
    host_path(name, host, sizeof host);
    f = fopen(host, "rb");
    if (!f && !a[0] && !strpbrk(name, "\\/:") && getenv("TOOL_SYSTEM_DLLS")) {        /* then the system folder, as Windows does */
        char bare[600]; snprintf(bare, sizeof bare, "%s", name); snprintf(name, sizeof name, "C:\\WINDOWS\\SYSTEM32\\%.500s", bare);
        host_path(name, host, sizeof host); f = fopen(host, "rb");
    }
    if (!f) return fail(2, 0);
    fclose(f); n = strlen(name);
    if (n + 1 > a[3]) return (uint32_t)n + 1;
    memcpy(str(a[4]), name, n + 1);
    if (a[5]) { size_t k = n; while (k && name[k - 1] != '\\' && name[k - 1] != '/') k--; w32(a[5], a[4] + (uint32_t)k); }
    return (uint32_t)n;
}

/* USER32's wsprintfA, which RCDLL formats with: %[flags][width][.precision][h|l]c, d, i, u, x, X, s and %%. The
 * arguments follow the format on the guest stack. */
static uint32_t wsprintf_a(uint32_t out, uint32_t fmt, uint32_t args) {
    const char *f = str(fmt); char *o = str(out); size_t n = 0;
    while (*f && n < 1023) {
        char spec[24], piece[1100]; size_t k = 0; int wide = 0;
        if (*f != '%') { o[n++] = *f++; continue; }
        spec[k++] = *f++;
        while (*f && strchr("-#0123456789.", *f) && k < 16) spec[k++] = *f++;
        while (*f == 'l' || *f == 'h' || *f == 'w') wide |= *f++ != 'h';
        if (!*f) break;
        spec[k++] = *f; spec[k] = 0;
        if (*f == '%') snprintf(piece, sizeof piece, "%%");
        else if (*f == 's' && wide) {                         /* %ws, %ls: UTF-16, the low bytes */
            uint32_t p = r32(args); char t[512]; size_t j = 0; args += 4;
            while (p && j < 511 && m16(p + 2 * (uint32_t)j)) { t[j] = (char)m16(p + 2 * (uint32_t)j); j++; }
            t[j] = 0; snprintf(piece, sizeof piece, spec, p ? t : "(null)");
        }
        else if (*f == 's') { uint32_t p = r32(args); args += 4; snprintf(piece, sizeof piece, spec, p ? str(p) : "(null)"); }
        else if (strchr("cdiuxX", *f)) { snprintf(piece, sizeof piece, spec, (int)r32(args)); args += 4; }
        else die("wsprintf: unsupported format %s", spec);
        f++;
        for (k = 0; piece[k] && n < 1023; k++) o[n++] = piece[k];
    }
    o[n] = 0; return (uint32_t)n;
}

/* FormatMessageA from a module's message table, which RC takes its banner and progress lines from. Handles %n, %0,
 * %% and the inserts %1 to %99 with an optional !printf format! of s or a number. */
static uint32_t format_message(const uint32_t *a) {             /* flags, source, id, language, buffer, size, arguments */
    uint32_t flags = a[0], base, dir, k, count, text = 0, out, cap; int i = -1, m, level, wide = 0; char *o; size_t n = 0, end = 0;
    for (m = 0; m < nmodules; m++) if (md[m].size && md[m].base == a[1]) i = m;
    if (flags & 0x400) { text = a[1]; end = strlen(str(a[1])); }    /* FROM_STRING */
    else {
    if (!(flags & 0x800) || i < 0 || !md[i].rsrc) return fail(317, 0);      /* ERROR_MR_MID_NOT_FOUND */
    base = md[i].base + md[i].rsrc; dir = base;
    for (level = 0; level < 3; level++) {                       /* type 11 (message table), first name, first language */
        uint32_t cnt = (uint32_t)m16(dir + 12) + m16(dir + 14), found = 0;
        for (k = 0; k < cnt; k++) {
            uint32_t id = r32(dir + 16 + 8 * k), to = r32(dir + 20 + 8 * k);
            if (level == 0 && id != 11) continue;
            dir = base + (to & 0x7fffffffu); found = 1; break;
        }
        if (!found) return fail(317, 0);
    }
    dir = md[i].base + r32(dir);                                /* the data entry gives an RVA */
    count = r32(dir);
    for (k = 0; k < count && !text; k++) {
        uint32_t lo = r32(dir + 4 + 12 * k), hi = r32(dir + 8 + 12 * k), at = dir + r32(dir + 12 + 12 * k), id;
        if (a[2] < lo || a[2] > hi) continue;
        for (id = lo; id < a[2]; id++) at += m16(at);
        wide = m16(at + 2) & 1; text = at + 4; end = m16(at) - 4u;
    }
    }
    if (!text) return fail(317, 0);
    if (flags & 0x100) { cap = 4096; if (!(out = heap_alloc(cap))) return 0; w32(a[4], out); }     /* ALLOCATE_BUFFER */
    else { out = a[4]; cap = a[5]; }
    if (!cap) return fail(122, 0);
    o = str(out);
#define CH(at) (wide ? (int)m16(text + 2 * (uint32_t)(at)) : mem[(text + (uint32_t)(at)) & MASK])
#define PUT(c) do { if (n + 1 < cap) o[n++] = (char)(c); } while (0)
    if (wide) end /= 2;
    for (k = 0; k < end && CH(k); k++) {
        int c = CH(k), d;
        if (c != '%' || (flags & 0x200)) { PUT(c); continue; }   /* IGNORE_INSERTS */
        d = CH(k + 1); k++;
        if (d == '0') break;
        if (d == 'n') { PUT('\r'); PUT('\n'); }
        else if (d >= '1' && d <= '9') {
            int num = d - '0', numeric = 0, wstr = 0; uint32_t list, v;
            if (isdigit(CH(k + 1))) num = num * 10 + CH(++k) - '0';
            if (CH(k + 1) == '!') { for (k += 2; CH(k) && CH(k) != '!'; k++) { if (strchr("diuxX", CH(k))) numeric = 1; if (CH(k) == 'w' || CH(k) == 'l' || CH(k) == 'S') wstr = 1; } }
            if (!a[6]) continue;
            list = flags & 0x2000 ? a[6] : r32(a[6]);           /* ARGUMENT_ARRAY, else a va_list pointer */
            v = r32(list + 4 * (uint32_t)(num - 1));
            if (numeric) { char t[16]; int j; snprintf(t, sizeof t, "%d", (int)v); for (j = 0; t[j]; j++) PUT(t[j]); }
            else if (wstr) { for (; m16(v); v += 2) PUT(m16(v)); }
            else { const char *t = str(v); while (*t) PUT(*t++); }
        } else PUT(d);
    }
    o[n] = 0; return (uint32_t)n;
#undef CH
#undef PUT
}

/* CT_CTYPE1 of a byte of code page 1252, as GetStringTypeA reports it: LINK /dump prints accented letters as text */
static uint16_t ctype_1252(int ch) {
    if (ch == 9) return 0x68;
    if (ch < 128 && isalpha(ch) && isxdigit(ch)) return isupper(ch) ? 0x181 : 0x182;
    if (ch == 0x88) return 0x100;                               /* a letter to the run-time: VC5 keeps it in symbol names */
    if (ch == 0xaa || ch == 0xb5 || ch == 0xba) return 0x112;
    if (ch == 0xad) return 0x30;
    if (ch < 128) return (uint16_t)(isupper(ch) ? 0x101 : islower(ch) ? 0x102 : isdigit(ch) ? 0x84 : ch == ' ' ? 0x48 :
                                    isspace(ch) ? 0x28 : iscntrl(ch) ? 0x20 : ispunct(ch) ? 0x10 : 0);
    if (ch == 0x81 || ch == 0x8d || ch == 0x8f || ch == 0x90 || ch == 0x9d) return 0x20;
    if (ch == 0x8a || ch == 0x8c || ch == 0x8e || ch == 0x9f || (ch >= 0xc0 && ch <= 0xde && ch != 0xd7)) return 0x101;
    if (ch == 0x83 || ch == 0x9a || ch == 0x9c || ch == 0x9e || ch == 0xaa || ch == 0xb5 || ch == 0xba || (ch >= 0xdf && ch != 0xf7)) return 0x102;
    if (ch == 0xa0) return 0x48;
    if (ch == 0x80 || ch == 0x98 || ch == 0x99) return 0;      /* not printable to the original run-time */
    if (ch == 0xb2 || ch == 0xb3 || ch == 0xb9) return 0x14;
    return 0x10;
}

/* What Visual C++ 5 and 6 and their C run-time ask for beyond what the single-image passes did (or ask for
 * differently: they are told they run on Windows NT). 0 when the name is left to api(). */
static uint32_t wide_out(const char *s, uint32_t out, uint32_t cap) {   /* what the W path functions return */
    uint32_t k, n = (uint32_t)strlen(s);
    if (n + 1 > cap) return n + 1;
    for (k = 0; k <= n; k++) w16(out + 2 * k, (uint8_t)s[k]);
    return n;
}
typedef struct { int used; Md5 md5; } Hash;
static Hash *hashes; static uint32_t nhashes;    /* CryptCreateHash: MD5 only. CL never destroys one, so the table grows */
#ifdef WORD_SORT
/* CompareStringA without NORM_IGNORECASE, for letters, digits and the underscore: symbols come before digits and digits
 * before letters, letters by the alphabet whatever their case. Only strings equal that far are told apart by case, lower
 * case first. 1 less, 2 equal, 3 greater. */
static uint32_t word_sort(const uint8_t *x, int nx, const uint8_t *y, int ny) {
    int j, u, v;
    for (j = 0; j < nx && j < ny; j++) {
        u = isalpha(x[j]) ? 512 + tolower(x[j]) : isdigit(x[j]) ? 256 + x[j] : x[j];
        v = isalpha(y[j]) ? 512 + tolower(y[j]) : isdigit(y[j]) ? 256 + y[j] : y[j];
        if (u != v) return u < v ? 1 : 3;
    }
    if (nx != ny) return nx < ny ? 1 : 3;
    for (j = 0; j < nx; j++) if (x[j] != y[j]) return islower(x[j]) ? 1 : 3;
    return 2;
}
#endif

static int runtime_api(const char *name, const uint32_t *a, uint32_t *eax) {
    int j, n;
#define IS(s) (!strncmp(name, "_" s "@", sizeof s + 1))
    {   /* W calls that only take a file name: the 8-bit call, with the name narrowed below the stack */
        static const char *const w[][2] = {{"_CreateFileW@28", "_CreateFileA@28"}, {"_GetFileAttributesW@4", "_GetFileAttributesA@4"},
            {"_SetFileAttributesW@8", "_SetFileAttributesA@8"}, {"_DeleteFileW@4", "_DeleteFileA@4"}, {"_GetDriveTypeW@4", "_GetDriveTypeA@4"},
            {"_CreateFileMappingW@24", "_CreateFileMappingA@24"}};
        for (j = 0; j < (int)(sizeof w / sizeof *w); j++) if (!strcmp(name, w[j][0])) {
            uint32_t sp = cpu.g.r[4], t = sp - 0x3000u, b[10]; int named = strncmp(name, "_CreateFileM", 12) != 0;
            if (named && a[0]) { snprintf(str(t), 1000, "%s", narrow(a[0])); w32(sp + 4, t); }
            memcpy(b, a, sizeof b); if (named && a[0]) b[0] = t;
            if (!runtime_api(w[j][1], b, eax)) *eax = api(w[j][1], sp);
            return 1;
        }
    }
    if (IS("GetTempPathW")) { *eax = wide_out("D:\\", a[1], a[0]); return 1; }       /* as GetTempPathA */
    if (IS("GetTempFileNameW")) {                               /* (folder, prefix, unique, 260 characters): made in 8 bits, widened */
        uint32_t t = cpu.g.r[4] - 0x3000u;
        snprintf(str(t), 700, "%s", narrow(a[0])); snprintf(str(t + 0x400), 16, "%s", narrow(a[1]));
        *eax = temp_file_name(t, a[1] ? t + 0x400 : 0, a[2], t + 0x800);
        if (*eax) wide_out(str(t + 0x800), a[3], 260);
        return 1;
    }
    if (IS("CopyFileW")) {
        char from[700]; snprintf(from, sizeof from, "%s", narrow(a[0]));
        *eax = copy_file(from, narrow(a[1]), a[2]); return 1;
    }
    if (IS("SetEnvironmentVariableW")) {
        char name[700]; snprintf(name, sizeof name, "%s", narrow(a[0]));
        set_env(name, a[1] ? narrow(a[1]) : NULL); *eax = 1; return 1;
    }
    if (IS("CreateProcessW")) {          /* (program, command line, ..., flags, environment, folder, startup, process): the A call on narrowed copies */
        uint32_t sp = cpu.g.r[4], text[3] = {0, 0, 0}, save[10], k, n;
        for (k = 0; k < 10; k++) save[k] = r32(sp + 4 + 4 * k);
        for (j = 0; j < 2; j++) if (a[j]) {
            for (n = 0; m16(a[j] + 2 * n); n++) ;
            if (!(text[j] = heap_alloc(n + 1))) die("out of memory for a command line");
            for (k = 0; k <= n; k++) mem[(text[j] + k) & MASK] = (uint8_t)m16(a[j] + 2 * k);
            w32(sp + 4 + 4 * (uint32_t)j, text[j]);
        }
        if (a[6] && (a[5] & 0x400)) {                             /* CREATE_UNICODE_ENVIRONMENT */
            for (n = 0; m16(a[6] + 2 * n) || m16(a[6] + 2 * n + 2); n++) ;
            if (!(text[2] = heap_alloc(n + 2))) die("out of memory for an environment");
            for (k = 0; k < n + 2; k++) mem[(text[2] + k) & MASK] = (uint8_t)m16(a[6] + 2 * k);
            w32(sp + 28, text[2]);
        } else if (!a[6]) w32(sp + 28, ENVA);                     /* no block: the child gets ours */
        *eax = api("_CreateProcessA@40", sp);
        for (k = 0; k < 10; k++) w32(sp + 4 + 4 * k, save[k]);
        for (j = 0; j < 3; j++) if (text[j]) heap_free(text[j]);
        return 1;
    }
    if (IS("CreateMutexW")) { *eax = 0x00700000u; return 1; }  /* one thread: never contended */
    if (IS("RegQueryValueExW")) { *eax = 2; return 1; }        /* no registry */
    if (IS("GetFileAttributesExA") || IS("GetFileAttributesExW")) {   /* (name, level, attributes, three times, size) */
        char path[700]; struct stat st; int k;
        host_path(IS("GetFileAttributesExW") ? narrow(a[0]) : str(a[0]), path, sizeof path);
        if (stat(path, &st)) { *eax = fail(2, 0); return 1; }
        w32(a[2], S_ISDIR(st.st_mode) ? 0x10 : 0x20);
        for (k = 0; k < 3; k++) file_time(a[2] + 4 + 8 * (uint32_t)k, &st, path, -1);
        w32(a[2] + 28, (uint32_t)((uint64_t)st.st_size >> 32)); w32(a[2] + 32, (uint32_t)st.st_size); *eax = 1; return 1;
    }
    if (IS("GetLongPathNameW") || IS("GetShortPathNameW")) {    /* the name as it is on the disk, each part in its own case (none is shortened) */
        char want[700], path[700]; struct stat st; char *w, *p;
        snprintf(want, sizeof want, "%s", narrow(a[0])); host_path(want, path, sizeof path);
        if (stat(path, &st)) { *eax = fail(2, 0); return 1; }
        w = want + strlen(want); p = path + strlen(path);
        if (w > want + 3 && (w[-1] == '\\' || w[-1] == '/')) w--;                            /* a folder named with its separator */
        while (w > want && p > path && w[-1] != ':' && toupper((unsigned char)w[-1] == '/' ? '\\' : (unsigned char)w[-1]) == toupper(p[-1] == '/' ? '\\' : (unsigned char)p[-1])) {
            --w; --p; if (*p != '/') *w = *p;
        }
        *eax = wide_out(want, a[1], a[2]); return 1;
    }
    if (IS("GetFullPathNameW") || IS("GetCurrentDirectoryW")) {
        uint32_t sp = cpu.g.r[4], t = sp - 0x3000u, save[4]; int full = IS("GetFullPathNameW");
        for (j = 0; j < 4; j++) save[j] = r32(sp + 4 + 4 * (uint32_t)j);
        if (full) { snprintf(str(t), 1000, "%s", narrow(a[0])); w32(sp + 4, t); w32(sp + 8, 1000); w32(sp + 12, t + 0x400); w32(sp + 16, 0); api("_GetFullPathNameA@16", sp); }
        else { w32(sp + 4, 1000); w32(sp + 8, t + 0x400); api("_GetCurrentDirectoryA@8", sp); }
        for (j = 0; j < 4; j++) w32(sp + 4 + 4 * (uint32_t)j, save[j]);
        *eax = wide_out(str(t + 0x400), full ? a[2] : a[1], full ? a[1] : a[0]);
        if (full && a[3] && *eax < a[1]) { const char *q = str(t + 0x400), *b = base_name(q); w32(a[3], *b ? a[2] + 2 * (uint32_t)(b - q) : 0); }
        return 1;
    }
    /* The W calls that Visual C++ 8.0 makes under Wine (docs/vc8-spike.md). Each runs its A twin on narrowed names. */
    if (IS("InterlockedCompareExchange")) {                     /* (destination, exchange, comparand): the old value */
        uint32_t old = r32(a[0]); if (old == a[2]) w32(a[0], a[1]); *eax = old; return 1;
    }
    if (IS("GetUserDefaultUILanguage")) { *eax = 0x0409; return 1; }     /* en-US: the messages are in folder 1033 */
    if (IS("CryptCreateHash")) {                                  /* (provider, algorithm, key, flags, hash) */
        uint32_t k; if (a[1] != 0x8003u) die("CryptCreateHash: algorithm %x is not MD5", (unsigned)a[1]);
        for (k = 0; k < nhashes && hashes[k].used; k++) ;
        if (k == nhashes) {
            if (nhashes == 0x10000u || !(hashes = realloc(hashes, (nhashes + 16) * sizeof *hashes))) die("too many hashes open");
            memset(hashes + nhashes, 0, 16 * sizeof *hashes); nhashes += 16;
        }
        hashes[k].used = 1; md5_init(&hashes[k].md5); w32(a[4], HASHH + k); *eax = 1; return 1;
    }
    if (IS("CryptHashData") || IS("CryptGetHashParam") || IS("CryptDestroyHash")) {
        uint32_t k = a[0] - HASHH; uint8_t sum[16];
        if (k >= nhashes || !hashes[k].used) { *eax = fail(6, 0); return 1; }
        *eax = 1;
        if (IS("CryptDestroyHash")) hashes[k].used = 0;
        else if (IS("CryptHashData")) {
            if (a[2] > MASK + 1u - (a[1] & MASK)) *eax = fail(87, 0); else md5_add(&hashes[k].md5, mem + (a[1] & MASK), a[2]);
        }
        else if (a[1] == 4) { if (a[2]) w32(a[2], 16); w32(a[3], 4); }                  /* HP_HASHSIZE */
        else if (a[1] != 2) die("CryptGetHashParam: parameter %x", (unsigned)a[1]);   /* HP_HASHVAL */
        else if (!a[2]) w32(a[3], 16);
        else if (r32(a[3]) < 16) { w32(a[3], 16); *eax = fail(234, 0); }
        else { md5_final(&hashes[k].md5, sum); memcpy(mem + (a[2] & MASK), sum, 16); w32(a[3], 16); }
        return 1;
    }
    if (IS("CryptAcquireContextW")) { w32(a[0], 1); *eax = 1; return 1; }  /* as CryptAcquireContextA: one provider, names ignored */
    if (IS("GetDiskFreeSpaceExW")) return runtime_api("_GetDiskFreeSpaceExA@16", a, eax);   /* the name is not read */
    if (IS("RegOpenKeyExW")) { *eax = 2; return 1; }            /* no registry, as RegOpenKeyExA */
    if (IS("GetSystemDirectoryW")) { *eax = wide_out("C:\\WINDOWS\\SYSTEM32", a[0], a[1]); return 1; }
    if (IS("GetEnvironmentVariableW")) {                         /* the value is read in 8 bits, then widened into the buffer */
        uint32_t sp = cpu.g.r[4], t = sp - 0x3000u, cap = a[2] < 0x1000u ? a[2] : 0x1000u, r;
        snprintf(str(t), 1000, "%s", narrow(a[0])); w32(sp + 4, t); w32(sp + 8, t + 0x1000u); w32(sp + 12, cap);
        r = api("_GetEnvironmentVariableA@12", sp);
        if (!r) *eax = 0;
        else if (r < a[2] && r < cap) *eax = wide_out(str(t + 0x1000u), a[1], a[2]);
        else *eax = r;
        return 1;
    }
    if (IS("lstrcmpiW")) {                                       /* ASCII case folding, as lstrcmpiA */
        uint32_t p = a[0], q = a[1]; int c1, c2, d = 0;
        for (;;) {
            c1 = (int)m16(p); c2 = (int)m16(q);
            if (c1 < 128) c1 = tolower(c1);
            if (c2 < 128) c2 = tolower(c2);
            if (c1 != c2 || !c1) { d = c1 - c2; break; }
            p += 2; q += 2;
        }
        *eax = d < 0 ? BAD : d > 0; return 1;
    }
    if (IS("FindFirstFileW") || IS("FindNextFileW")) {           /* the A record, widened: the names are 260 and 14 characters */
        uint32_t sp = cpu.g.r[4], t = sp - 0x3000u, out = a[1], k, r;
        if (IS("FindFirstFileW")) { snprintf(str(t), 1000, "%s", narrow(a[0])); w32(sp + 4, t); }
        else { w32(sp + 4, a[0]); }
        w32(sp + 8, t + 0x1000u);
        r = api(IS("FindFirstFileW") ? "_FindFirstFileA@8" : "_FindNextFileA@8", sp);
        if (r != BAD) {
            memcpy(mem + (out & MASK), mem + ((t + 0x1000u) & MASK), 0x2cu);
            for (k = 0; k < 260; k++) w16(out + 0x2cu + 2 * k, mem[(t + 0x1000u + 0x2cu + k) & MASK]);
            for (k = 0; k < 14; k++) w16(out + 0x234u + 2 * k, mem[(t + 0x1000u + 0x130u + k) & MASK]);
        }
        *eax = r; return 1;
    }
    if (IS("GetVersion")) *eax = WINDOWS;
    else if (IS("HeapCreate")) *eax = 0x300;
    else if (IS("GetTickCount")) *eax = (uint32_t)(time(NULL) * 1000u);
    else if (IS("CopyFileA")) *eax = copy_file(str(a[0]), str(a[1]), a[2]);
    else if (IS("GetTempPathA")) { if (a[0] > 3) { memcpy(str(a[1]), "D:\\", 4); *eax = 3; } else *eax = 4; }
    else if (IS("GetTempFileNameA")) *eax = temp_file_name(a[0], a[1], a[2], a[3]);
    else if (IS("SearchPathA")) *eax = search_path(a);
    else if (IS("CharNextA")) *eax = a[0] + (mem[a[0] & MASK] != 0);
    else if (IS("wsprintfA")) *eax = wsprintf_a(a[0], a[1], cpu.g.r[4] + 12);
    else if (IS("SendMessageA")) *eax = 0;                      /* progress reports to an IDE that is not there */
    else if (IS("FormatMessageA")) *eax = format_message(a);
    else if (IS("CLSIDFromString")) *eax = clsid_from_string(a[0], a[1]);
    else if (IS("HeapAlloc")) *eax = heap_alloc(a[2]);
    else if (IS("HeapFree")) { heap_free(a[2]); *eax = 1; }
    else if (IS("HeapSize")) *eax = r32(a[2] - 8);
    else if (IS("HeapReAlloc")) {                              /* (heap, flags, block, size); flag 0x10: in place only */
        uint32_t old = a[2] ? r32(a[2] - 8) : 0;
        if (!a[2]) *eax = 0;
        else if (a[3] + 8 <= r32(a[2] - 4)) { if (a[3] > old) memset(mem + a[2] + old, 0, a[3] - old); w32(a[2] - 8, a[3]); *eax = a[2]; }
        else if (a[1] & 0x10) *eax = fail(8, 0);
        else if ((*eax = heap_alloc(a[3]))) { memcpy(mem + *eax, mem + a[2], old); heap_free(a[2]); }
    }
    else if (IS("LocalAlloc")) *eax = heap_alloc(a[1]);
    else if (IS("LocalFree")) { heap_free(a[0]); *eax = 0; }
    else if (IS("VirtualAlloc")) {
        *eax = virtual_alloc(a[0], a[1], a[2]);
        if (getenv("MSC7_TRACE")) fprintf(stderr, "VirtualAlloc(%08x, %x, %x) = %08x\n", (unsigned)a[0], (unsigned)a[1], (unsigned)a[2], (unsigned)*eax);
    }
    else if (IS("VirtualFree")) *eax = virtual_free(a[0], a[1], a[2]);
    else if (IS("SetEnvironmentVariableA")) { set_env(str(a[0]), a[1] ? str(a[1]) : NULL); *eax = 1; }
    else if (IS("CreateFileMappingA")) *eax = map_create(a);
    else if (IS("MapViewOfFileEx")) *eax = map_view(a);
    else if (IS("MapViewOfFile")) { uint32_t v[6]; memcpy(v, a, 5 * sizeof *v); v[5] = 0; *eax = map_view(v); }   /* no sixth argument to read */
    else if (IS("UnmapViewOfFile")) *eax = unmap_view(a[0]);
    else if (IS("CloseHandle") && a[0] - MAPH < 64) {           /* views stay valid until unmapped; the file stays open for them */
        maps[a[0] - MAPH].used = 0; if (maps[a[0] - MAPH].fd >= 0) close(maps[a[0] - MAPH].fd);
        *eax = 1;
    } else if (IS("CreateSemaphoreA") || IS("CreateMutexA")) *eax = 0x00700000u;   /* one thread: never contended */
    else if (IS("ReleaseMutex") || IS("SetEvent") || IS("InitializeCriticalSectionAndSpinCount") || IS("SetProcessWorkingSetSize") ||
             IS("CryptReleaseContext") || IS("LockFile") || IS("UnlockFile")) *eax = 1;
    else if (IS("CryptAcquireContextA")) { w32(a[0], 1); *eax = 1; }
    else if (IS("CryptGenRandom")) {       /* fixed, so that runs agree. Each call differs: Visual C++ 8.0 names a temporary file this way and asks again while it exists */
        static uint32_t calls; uint32_t k;
        for (k = 0; k < a[1]; k++) mem[(a[2] + k) & MASK] = (uint8_t)(k < 4 ? calls >> 8 * k : 0);
        calls++; *eax = 1;
    }
    else if (IS("OpenEventA") || IS("OpenFileMappingA")) *eax = fail(2, 0);   /* no IDE and no other build around */
    else if (IS("WaitForMultipleObjects") || IS("HeapCompact")) *eax = 0;
    else if (IS("GetConsoleCP") || IS("GetConsoleOutputCP")) *eax = 437;
    else if (IS("QueryPerformanceCounter")) { w32(a[0], 0x12345678u); w32(a[0] + 4, 0); *eax = 1; }
    else if (IS("GetComputerNameA")) { memcpy(str(a[0]), "HOST", 5); w32(a[1], 4); *eax = 1; }
    else if (IS("GetDiskFreeSpaceExA")) { for (j = 1; j < 4; j++) if (a[j]) { w32(a[j], 0x80000000u); w32(a[j] + 4, 0); } *eax = 1; }
    else if (IS("UuidCreate")) { for (j = 0; j < 16; j++) mem[(a[0] + (uint32_t)j) & MASK] = (uint8_t)(0x11 * (j & 7) + 0x40); *eax = 0; }   /* the id of a PDB: random in the original, fixed here */
    else if (IS("VirtualQuery")) {                      /* free ranges as they are: ILINK32 looks for a gap this way. The rest counts as committed */
        uint32_t page = a[0] & ~0xfffu, f[7], next = SPACE_END; int k;
        if (a[0] >= 0x7fff0000u) return *eax = fail(87, 0), 1;
        if (!spans) take(0x1000, 0x1000);
        for (k = 0; k < nspans && spans[k].at + spans[k].len <= page; k++) ;
        if (page - 0x40000000u < 0x10000u) { f[0] = page; f[1] = 0x40000000u; f[2] = 1; f[3] = 0x40010000u - page; f[4] = 0x2000; f[5] = 0; f[6] = 0x20000; }     /* see take_at */
        else if (k < nspans && spans[k].at <= page) {
            next = spans[k].at + spans[k].len; if (page < 0x40000000u && next > 0x40000000u) next = 0x40000000u;
            f[0] = page; f[1] = f[2] = 0; f[3] = next - page; f[4] = 0x10000; f[5] = 1; f[6] = 0;
        } else {
            int in = module_at(page);
            if (k < nspans) next = spans[k].at;
            f[0] = page; f[1] = in >= 0 ? md[in].base : page; f[2] = 4; f[3] = next > page ? ((next + 0xfffu) & ~0xfffu) - page : 0x1000; f[4] = 0x1000; f[5] = 4; f[6] = 0x20000;
        }
        memcpy(str(a[1]), f, sizeof f); *eax = sizeof f;
    }
    /* 16-bit style memory: a handle is the block itself */
    else if (IS("GlobalAlloc")) { *eax = heap_alloc(a[1]); }
    else if (IS("GlobalLock") || IS("GlobalHandle")) *eax = a[0];
    else if (IS("GlobalUnlock") || IS("GlobalFlags")) *eax = 0;
    else if (IS("GlobalFree")) { heap_free(a[0]); *eax = 0; }
    else if (IS("GlobalSize")) *eax = a[0] ? r32(a[0] - 8) : 0;
    else if (IS("GlobalReAlloc")) {
        uint32_t old = r32(a[0] - 8);
        if ((*eax = heap_alloc(a[1]))) { memcpy(str(*eax), str(a[0]), old < a[1] ? old : a[1]); heap_free(a[0]); }
    }
    else if (IS("_lopen") || IS("_lcreat")) {
        char path[700]; int fd, make = IS("_lcreat"); host_path(str(a[0]), path, sizeof path);
        fd = open(path, (make ? O_RDWR | O_CREAT | O_TRUNC : (a[1] & 3) == 1 ? O_WRONLY : (a[1] & 3) == 2 ? O_RDWR : O_RDONLY) | O_BINARY, 0666);
        *eax = fd < 0 ? fail(2, BAD) : newh(fd);
    }
    else if (IS("_lread")) { int n_ = (int)read(fd_of(a[0]), str(a[1]), a[2]); *eax = n_ < 0 ? fail(6, BAD) : (uint32_t)n_; }
    else if (IS("_llseek")) { long at_ = (long)lseek(fd_of(a[0]), (int32_t)a[1], a[2] == 1 ? SEEK_CUR : a[2] == 2 ? SEEK_END : SEEK_SET); *eax = at_ < 0 ? fail(6, BAD) : (uint32_t)at_; }
    else if (IS("_lclose")) { int fd = fd_of(a[0]); if (a[0] < 1024) files[a[0]] = 0; if (fd > 2) close(fd); *eax = fd < 0 ? BAD : 0; }
    else if (IS("lstrcatA")) { strcat(str(a[0]), str(a[1])); *eax = a[0]; }
    else if (IS("lstrcmpA")) { int d = strcmp(str(a[0]), str(a[1])); *eax = d < 0 ? BAD : d > 0; }
    else if (IS("IsCharAlphaA")) *eax = isalpha((int)(a[0] & 0xff)) != 0;
    else if (IS("IsCharAlphaNumericA")) *eax = isalnum((int)(a[0] & 0xff)) != 0;
    else if (IS("CharLowerBuffA")) { for (j = 0; j < (int)a[1]; j++) mem[(a[0] + (uint32_t)j) & MASK] = (uint8_t)tolower(mem[(a[0] + (uint32_t)j) & MASK]); *eax = a[1]; }
    else if (IS("GetKeyboardType")) *eax = a[0] == 0 ? 4 : a[0] == 2 ? 12 : 0;        /* Delphi asks whether it is a Japanese one */
    else if (IS("CreateEventA")) *eax = 0x7ff10000u;                                  /* one thread: nobody waits on it */
    else if (IS("EnumCalendarInfoA") || IS("DestroyWindow")) *eax = 1;
    else if (IS("FreeResource")) *eax = 0;
    else if (IS("LocalFileTimeToFileTime")) { memcpy(str(a[1]), str(a[0]), 8); *eax = 1; }
    else if (IS("DosDateTimeToFileTime")) {
        struct tm t; long y, era, yoe, doy, doe, mo; uint64_t v; memset(&t, 0, sizeof t);
        y = 1980 + (long)((a[0] >> 9) & 127); mo = (long)((a[0] >> 5) & 15); y -= mo <= 2; era = y / 400; yoe = y - era * 400;
        doy = (153 * (mo + (mo > 2 ? -3 : 9)) + 2) / 5 + (long)(a[0] & 31) - 1; doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
        v = (uint64_t)((long long)(era * 146097 + doe - 719468) * 86400 + (long long)((a[1] >> 11) & 31) * 3600 + ((a[1] >> 5) & 63) * 60 + (a[1] & 31) * 2 + 11644473600ll) * 10000000ull;
        w32(a[2], (uint32_t)v); w32(a[2] + 4, (uint32_t)(v >> 32)); *eax = 1;
    }
    else if (IS("SysStringLen")) *eax = a[0] ? r32(a[0] - 4) / 2 : 0;
    else if (IS("SysAllocStringLen") || IS("SysReAllocStringLen")) {
        int again = IS("SysReAllocStringLen"); uint32_t from = a[again], n_ = a[again + 1], at = heap_alloc(2 * n_ + 6);
        if (at) { w32(at, 2 * n_); if (from) memcpy(str(at + 4), str(from), 2 * n_); w16(at + 4 + 2 * n_, 0); at += 4; }
        if (again) { if (r32(a[0])) heap_free(r32(a[0]) - 4); w32(a[0], at); *eax = at != 0; } else *eax = at;
    }
    else if (IS("VariantClear")) { memset(str(a[0]), 0, 16); *eax = 0; }
    else if (IS("SysFreeString")) { if (a[0]) heap_free(a[0] - 4); *eax = 0; }        /* a length in bytes, then the text */
    else if (IS("SysAllocString")) {
        uint32_t n = 0, at;
        if (a[0]) { while (m16(a[0] + 2 * n)) n++; at = heap_alloc(2 * n + 6); if (at) { w32(at, 2 * n); memcpy(str(at + 4), str(a[0]), 2 * n + 2); } *eax = at ? at + 4 : 0; } else *eax = 0;
    }
    else if (IS("CheckSumMappedFile")) {                /* IMAGEHLP: the 16-bit sum of the file without its checksum field, plus the length */
        uint32_t base = a[0], len = a[1], h = base + r32(base + 0x3c), old = r32(h + 88), k, sum = 0;
        for (k = 0; k + 1 < len; k += 2) { sum += m16(base + k); sum = (sum & 0xffff) + (sum >> 16); }
        if (len & 1) { sum += mem[(base + len - 1) & MASK]; sum = (sum & 0xffff) + (sum >> 16); }
        for (k = 0; k < 2; k++) { uint32_t part = k ? old >> 16 : old & 0xffff; sum = sum >= part ? sum - part : sum - part - 1; sum = (sum & 0xffff); }
        w32(a[2], old); w32(a[3], sum + len); *eax = h;
    }
    else if (IS("StringFromGUID2")) {
        const uint8_t *g = (const uint8_t *)str(a[0]); char text[40];
        snprintf(text, sizeof text, "{%08X-%04X-%04X-%02X%02X-%02X%02X%02X%02X%02X%02X}", (unsigned)r32(a[0]), (unsigned)m16(a[0] + 4), (unsigned)m16(a[0] + 6),
                 g[8], g[9], g[10], g[11], g[12], g[13], g[14], g[15]);
        if (a[2] < 39) *eax = 0; else { for (j = 0; j < 39; j++) w16(a[1] + 2 * (uint32_t)j, (uint16_t)text[j]); *eax = 39; }
    }
    else if (IS("GetErrorInfo")) { if (a[1]) w32(a[1], 0); *eax = 1; }                /* S_FALSE: there is none */
    else if (IS("LockResource")) *eax = a[0];
    else if (IS("IsDBCSLeadByte")) *eax = 0;
    else if (IS("lstrcpynA")) { for (j = 0; j + 1 < (int)a[2] && str(a[1])[j]; j++) str(a[0])[j] = str(a[1])[j]; if (a[2]) str(a[0])[j] = 0; *eax = a[0]; }
    else if (IS("lstrlenW")) { for (j = 0; m16(a[0] + 2 * (uint32_t)j); j++) ; *eax = (uint32_t)j; }
    else if (IS("ReleaseSemaphore") || IS("SetThreadPriority") || IS("SetFileTime")) *eax = 1;
    else if (IS("Sleep") || IS("DebugBreak") || IS("GetConsoleScreenBufferInfo") ||
             IS("CoInitialize") || IS("CoUninitialize")) *eax = 0;
    else if (IS("SystemTimeToFileTime")) {
        struct tm t; memset(&t, 0, sizeof t);
        t.tm_year = (int)m16(a[0]) - 1900; t.tm_mon = (int)m16(a[0] + 2) - 1; t.tm_mday = (int)m16(a[0] + 6);
        {   int y = t.tm_year + 1900, mo = t.tm_mon + 1; y -= mo <= 2;           /* days since 1970, no time zone */
            { long era = y / 400, yoe = y - era * 400, doy = (153 * (mo + (mo > 2 ? -3 : 9)) + 2) / 5 + t.tm_mday - 1;
              long days = era * 146097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719468;
              filetime(a[1], (time_t)(days * 86400 + (long)m16(a[0] + 8) * 3600 + (long)m16(a[0] + 10) * 60 + (long)m16(a[0] + 12))); } }
        *eax = 1;
    }
    else if (IS("GetDiskFreeSpaceA")) {                         /* 2 GB free on a 4 GB volume, fixed so runs agree */
        static const uint32_t v[4] = {8, 512, 0x80000, 0x100000};
        for (j = 0; j < 4; j++) if (a[1 + j]) w32(a[1 + j], v[j]);
        *eax = 1;
    }
    else if (IS("GetCommandLineW")) {
        for (j = 0; str(CMD)[j] && j < 0x1fff; j++) w16(CMDW + 2 * j, (uint8_t)str(CMD)[j]);
        w16(CMDW + 2 * j, 0); *eax = CMDW;
    }
    else if (IS("HeapDestroy") || IS("HeapValidate") || IS("DisableThreadLibraryCalls") || IS("DeleteCriticalSection") ||
             IS("FreeEnvironmentStringsA") || IS("FreeEnvironmentStringsW") || IS("IsValidLocale") || IS("IsValidCodePage")) *eax = 1;
    else if (IS("InterlockedIncrement") || IS("InterlockedDecrement")) { *eax = r32(a[0]) + (IS("InterlockedIncrement") ? 1u : BAD); w32(a[0], *eax); }
    else if (IS("InterlockedExchange")) { *eax = r32(a[0]); w32(a[0], a[1]); }
    else if (IS("SetErrorMode") || IS("SetUnhandledExceptionFilter") || IS("IsBadReadPtr") || IS("IsBadWritePtr") || IS("IsBadCodePtr")) *eax = 0;
    else if (IS("SetLastError")) { lasterr = a[0]; *eax = 0; }
    else if (IS("GetEnvironmentStringsW")) { lasterr = 120; *eax = 0; }   /* the run-time then uses the 8-bit one */
    else if (IS("GetUserDefaultLCID")) *eax = 0x409;
    else if (IS("GetCurrentThread")) *eax = BAD - 1;
#ifdef HOST_STARTUPINFO_SIZE                      /* spec key startupinfo_size */
    else if (IS("GetStartupInfoA")) { memset(str(a[0]), 0, HOST_STARTUPINFO_SIZE); w32(a[0], HOST_STARTUPINFO_SIZE); *eax = 0; }
#else
    else if (IS("GetStartupInfoA")) { memset(str(a[0]), 0, 68); w32(a[0], 68); *eax = 0; }
#endif
    else if (IS("GetFileType")) {
        struct stat st; int fd = fd_of(a[0]);
        if (fd < 0 || fstat(fd, &st)) *eax = 0;
        else *eax = S_ISCHR(st.st_mode) ? 2 : S_ISREG(st.st_mode) ? 1 : 3;
    } else if (IS("GetStringTypeA")) {                          /* (locale, type, text, length, out) */
        n = (int32_t)a[3] < 0 ? (int)strlen(str(a[2])) + 1 : (int)a[3];
        for (j = 0; j < n; j++) { int ch = mem[(a[2] + j) & MASK];
            w16(a[4] + 2 * j, ctype_1252(ch)); }
        *eax = 1;
    } else if (IS("GetStringTypeW") && a[0] == 1) {             /* (type, text, length, out): the run-time's ctype table */
        n = (int32_t)a[2];
        if (n < 0) { for (n = 0; m16(a[1] + 2 * (uint32_t)n); n++) ; n++; }
        for (j = 0; j < n; j++) { int ch = (int)m16(a[1] + 2 * (uint32_t)j); int b = cp1252_byte(ch); w16(a[3] + 2 * (uint32_t)j, b >= 0 ? ctype_1252(b) : 0x10); }
        *eax = 1;
    } else if (IS("CompareStringA") || IS("CompareStringW")) {   /* (locale, flags, s1, n1, s2, n2): 1 less, 2 equal, 3 greater */
        int wide = IS("CompareStringW"), step = wide ? 2 : 1, len[2], k, x = 0, y = 0;
        for (k = 0; k < 2; k++) {
            uint32_t q = a[2 + 2 * k]; n = (int32_t)a[3 + 2 * k];
            if (n < 0) for (n = 0; mem[(q + step * n) & MASK] || (wide && mem[(q + step * n + 1) & MASK]); n++) ;
            len[k] = n;
        }
#ifdef WORD_SORT      /* MIDL 3.01's symbol tables. Only its spec asks: every other tool is built as before */
        if (!wide && !(a[1] & 1) && (a[1] & 0x30000) == 0x30000) {
            *eax = word_sort(mem + (a[2] & MASK), len[0], mem + (a[4] & MASK), len[1]); return 1;
        }
#endif
        for (j = 0; j < len[0] || j < len[1]; j++) {
            x = j < len[0] ? (wide ? (int)m16(a[2] + 2 * j) : mem[(a[2] + j) & MASK]) : -1;
            y = j < len[1] ? (wide ? (int)m16(a[4] + 2 * j) : mem[(a[4] + j) & MASK]) : -1;
            if (a[1] & 1) { if (x >= 0 && x < 128) x = tolower(x); if (y >= 0 && y < 128) y = tolower(y); }
            if (x != y) break;
        }
        *eax = x < y ? 1 : x > y ? 3 : 2;
    } else if (IS("LCMapStringA") || IS("LCMapStringW")) {      /* (locale, flags, in, inlen, out, outlen): case only */
        int wide = IS("LCMapStringW"), step = wide ? 2 : 1; n = (int32_t)a[3];
        if (n < 0) { for (n = 0; mem[(a[2] + step * n) & MASK] || (wide && mem[(a[2] + step * n + 1) & MASK]); n++) ; n++; }
        if (a[5]) {
            if (n > (int)a[5]) { lasterr = 122; *eax = 0; return 1; }
            for (j = 0; j < n; j++) {
                int ch = wide ? (int)m16(a[2] + 2 * j) : mem[(a[2] + j) & MASK];
                if (ch < 128) ch = a[1] & 0x100 ? tolower(ch) : a[1] & 0x200 ? toupper(ch) : ch;
                if (wide) w16(a[4] + 2 * j, (uint16_t)ch); else mem[(a[4] + j) & MASK] = (uint8_t)ch;
            }
        }
        *eax = (uint32_t)n;
    } else return 0;
#undef IS
    return 1;
}

/* FindResource: the data entry of (type, name) in a module, in whichever language comes first. Names and types are numbers
 * or text; only numbers and plain text names are looked up. */
static uint32_t find_resource(int m, uint32_t name, uint32_t type, int wide) {
    uint32_t root = md[m].base + md[m].rsrc, dir = root, want[2], level, k;
    if (!md[m].rsrc) return fail(1812, 0);
    want[0] = type; want[1] = name;
    for (level = 0; level < 3; level++) {
        uint32_t cnt = (uint32_t)m16(dir + 12) + m16(dir + 14), to = 0;
        for (k = 0; k < cnt && !to; k++) {
            uint32_t id = r32(dir + 16 + 8 * k), off = r32(dir + 20 + 8 * k);
            if (level == 2) to = off;
            else if (want[level] >> 16 == 0) { if (id == want[level]) to = off; }
            else if (id >> 31) {
                uint32_t t = root + (id & 0x7fffffffu), n = m16(t), j;
                for (j = 0; j < n; j++) {
                    int c = wide ? (int)m16(want[level] + 2 * j) : mem[(want[level] + j) & MASK];
                    if (toupper(c) != toupper((int)m16(t + 2 + 2 * j))) break;
                }
                if (j == n && !(wide ? (int)m16(want[level] + 2 * n) : mem[(want[level] + n) & MASK])) to = off;
            }
        }
        if (!to) return fail(level ? 1814 : 1813, 0);
        dir = root + (to & 0x7fffffffu);
    }
    return dir;
}

/* LoadLibraryEx with LOAD_LIBRARY_AS_DATAFILE on a DLL with no code (the message DLLs of Visual C++ 8.0): the sections
 * are copied into the guest heap at their RVAs, and the handle is the base. Nothing is run and nothing is relocated, so
 * the image is used only for its resources. 0 when there is no such file or no room in md[]. */
static uint32_t load_resource_dll(const char *guest) {
    char path[700]; FILE *f; long n; unsigned char *d; uint32_t h, size, hdrsize, base, so, k; uint16_t nsec, optsz;
    int i;
    host_path(guest, path, sizeof path);
    for (i = 0; i < ndyn; i++) if (!strcmp(dyn_path[i], path)) return md[nmodules + i].base;
    if (nmodules + ndyn == MAXMOD || strlen(path) >= sizeof dyn_path[0]) return 0;
    if (!(f = fopen(path, "rb"))) return 0;
    /* a folder, an empty file and one that could not fit the guest are not images (ftell gives -1 or LONG_MAX) */
    if (fseek(f, 0, SEEK_END) || (n = ftell(f)) < 64 || (unsigned long)n > SPACE_END || fseek(f, 0, SEEK_SET)) { fclose(f); lasterr = 193; return 0; }
    d = malloc((size_t)n);
    if (!d || fread(d, 1, (size_t)n, f) != (size_t)n) { free(d); fclose(f); lasterr = 193; return 0; }
    fclose(f);
#define U32(o) ({ uint32_t v_; memcpy(&v_, d + (o), 4); v_; })
#define BADEXE do { free(d); lasterr = 193; return 0; } while (0)       /* ERROR_BAD_EXE_FORMAT */
    /* every offset is checked by subtracting from what is left, so that no sum can wrap */
    h = U32(0x3c);
    if (h > (uint32_t)n || (uint32_t)n - h < 24 + 96 + 24 || memcmp(d + h, "PE\0\0", 4)) BADEXE;
    memcpy(&nsec, d + h + 6, 2); memcpy(&optsz, d + h + 20, 2);
    size = U32(h + 24 + 56); hdrsize = U32(h + 24 + 60); so = h + 24 + optsz;
    if (hdrsize > (uint32_t)n) hdrsize = (uint32_t)n;
    if (!size || size > 0x0f000000u || hdrsize > size || so > (uint32_t)n || nsec > ((uint32_t)n - so) / 40) BADEXE;
    for (k = 0; k < nsec; k++) {
        uint32_t rva = U32(so + 40 * k + 12), rs = U32(so + 40 * k + 16), off = U32(so + 40 * k + 20);
        if (off && rs && (off > (uint32_t)n || rs > (uint32_t)n - off || rva >= size)) BADEXE;
    }
    base = heap_alloc(size);
    if (!base) die("no room for %s", path);
    memset(mem + (base & MASK), 0, size);
    memcpy(mem + (base & MASK), d, hdrsize);
    for (k = 0; k < nsec; k++) {
        uint32_t vs = U32(so + 40 * k + 8), rva = U32(so + 40 * k + 12), rs = U32(so + 40 * k + 16), off = U32(so + 40 * k + 20), c;
        if (!off || !rs) continue;
        c = vs && vs < rs ? vs : rs; if (c > size - rva) c = size - rva;
        memcpy(mem + ((base + rva) & MASK), d + off, c);
    }
    i = nmodules + ndyn++;
    md[i].base = base; md[i].size = size; md[i].entry = 0; md[i].dll = 1; md[i].started = 1;
    md[i].expdir = 0; md[i].expsize = 0; md[i].tls = 0; md[i].rsrc = U32(h + 24 + 96 + 16);
    snprintf(dyn_path[i - nmodules], sizeof dyn_path[0], "%s", path);
    free(d);
#undef U32
#undef BADEXE
    return base;
}

/* the calls that are about modules; 0 when the name is an ordinary one */
static int module_api(const char *name, uint32_t sp, uint32_t ret) {
    uint32_t a0 = r32(sp + 4), a1 = r32(sp + 8), a2 = r32(sp + 12), eax; int i;
#define IS(s) (!strncmp(name, "_" s "@", sizeof s + 1))
    if (IS("LoadLibraryExW")) {                                  /* the name narrowed below the stack, then the A form */
        uint32_t t = sp - 0x3000u;
        if (a0) { snprintf(str(t), 1000, "%s", narrow(a0)); w32(sp + 4, t); }
        return module_api("_LoadLibraryExA@12", sp, ret);
    }
    if (IS("LoadLibraryExA")) {                                  /* flag 2 (LOAD_LIBRARY_AS_DATAFILE): the resources of a DLL */
        const char *s = a0 ? str(a0) : NULL;
        lasterr = 126;
        eax = s && (a2 & 2) ? load_resource_dll(s) : 0;          /* a file that is no image leaves 193 */
        cpu.g.r[4] = sp + 16;
    } else if (IS("LoadLibraryW") || IS("GetModuleHandleW")) {         /* the name narrowed below the stack, then the A path */
        uint32_t t = sp - 0x3000u; int is_load = IS("LoadLibraryW");
        if (a0) { snprintf(str(t), 1000, "%s", narrow(a0)); w32(sp + 4, t); }     /* NULL names the program itself */
        return module_api(is_load ? "_LoadLibraryA@4" : "_GetModuleHandleA@4", sp, ret);
    }
    else if (IS("LoadLibraryA") || IS("GetModuleHandleA")) {
        const char *s = a0 ? str(a0) : NULL, *b = s ? base_name(s) : NULL;
        i = s ? find_module(s) : me;
        if (i >= 0) eax = md[i].base;
        else if (IS("GetModuleHandleA") && toupper((unsigned char)b[0]) == 'K') eax = K32;
        else if (b && (!strncasecmp(b, "ole32", 5) || !strncasecmp(b, "user32", 6) || !strncasecmp(b, "kernel32", 8) || !strncasecmp(b, "rpcrt4", 6) || !strncasecmp(b, "advapi32", 8) || !strncasecmp(b, "oleaut32", 8) || !strncasecmp(b, "imagehlp", 8))) eax = K32;   /* LoadStringA */
        else { eax = 0; lasterr = 126; }
        cpu.g.r[4] = sp + 8;
        if (IS("LoadLibraryA") && i >= 0 && md[i].dll && !md[i].started && md[i].entry) { start_dll(i, ret, eax); start_imports(i); return 1; }
    } else if (IS("GetProcAddress")) {
        i = module_of_handle(a0);
        if (a0 == K32) {                            /* only OLEAUT32's functions are asked for by number */
            const char *want = a1 >> 16 ? str(a1) : a1 == 2 ? "SysAllocString" : a1 == 6 ? "SysFreeString" : a1 == 200 ? "GetErrorInfo" : "?"; int k;
            eax = 0; for (k = 0; k < nhostfns; k++) if (!strcmp(hostfns[k].name, want)) eax = stub_for(want);
        }
        else eax = i < 0 ? 0 : export_of(i, a1 >> 16 ? str(a1) : NULL, a1);
        if (!eax) lasterr = 127;
        cpu.g.r[4] = sp + 12;
    } else if (IS("GetModuleFileNameA") || IS("GetModuleFileNameW")) {
        char full[200]; size_t n, k; int wide = IS("GetModuleFileNameW");
        if ((i = module_of_handle(a0)) < 0) { eax = 0; lasterr = 126; }
        else {
            snprintf(full, sizeof full, "C:\\%s", modules[i].file);
            { char *q; for (q = full; *q; q++) if (*q == '/') *q = '\\'; }
            n = strlen(full);
            eax = n >= a2 ? a2 : (uint32_t)n;
            if (n >= a2) n = a2 ? a2 - 1 : 0;
            full[n] = 0;
            if (a2) for (k = 0; k <= n; k++) { if (wide) w16(a1 + 2 * (uint32_t)k, (uint8_t)full[k]); else mem[(a1 + (uint32_t)k) & MASK] = (uint8_t)full[k]; }
        }
        cpu.g.r[4] = sp + 16;
    } else if (IS("FindResourceA") || IS("FindResourceW")) {    /* (module, name, type) */
        if ((i = module_of_handle(a0)) < 0) eax = fail(6, 0); else eax = find_resource(i, a1, a2, IS("FindResourceW"));
        cpu.g.r[4] = sp + 16;
    } else if (IS("LoadResource") || IS("SizeofResource")) {    /* (module, data entry) */
        if ((i = module_of_handle(a0)) < 0 || !a1) eax = 0; else eax = IS("LoadResource") ? md[i].base + r32(a1) : r32(a1 + 4);
        cpu.g.r[4] = sp + 12;
    } else if (IS("LoadStringA") || IS("LoadStringW")) {                             /* strings come from the module asked about */
        if ((i = module_of_handle(a0)) < 0) return 0;
        image_base = md[i].base; rsrc_rva = md[i].rsrc; return 0;
    } else return 0;
#undef IS
    cpu.g.r[0] = eax; cpu.eip = ret; return 1;
}

/* Structured exception handling as Windows does it on x86: the frames hang from fs:[0], each {next, handler}, and the
 * handler is a cdecl function (record, frame, context, dispatcher). The C run-time's handlers do the rest: a handler
 * that takes the exception unwinds with RtlUnwind and jumps to its own code, so it never returns here. */
static const int CTXREG[8] = {0xb0, 0xac, 0xa8, 0xa4, 0xc4, 0xb4, 0xa0, 0x9c};   /* eax..edi in a CONTEXT */

/* The handlers running, outermost first: the stack each was called on and what it was given. Windows keeps both itself,
 * so a handler may pop its arguments (Borland's do) or write over them, and it need not return at all. */
typedef struct { uint32_t sp, rec, frame, ctx; } Handling;
static Handling handling[64]; static int nhandling;

static void call_handler(uint32_t sp, uint32_t rec, uint32_t frame, uint32_t ctx, uint32_t tramp) {
    while (nhandling && handling[nhandling - 1].sp <= sp) nhandling--;              /* left by a jump */
    if (nhandling == 64) memmove(handling, handling + 1, (size_t)--nhandling * sizeof *handling);
    handling[nhandling].sp = sp; handling[nhandling].rec = rec; handling[nhandling].frame = frame; handling[nhandling].ctx = ctx; nhandling++;
    cpu.g.r[4] = sp;
    push32(&cpu, ctx + 0x2d0); push32(&cpu, ctx); push32(&cpu, frame); push32(&cpu, rec); push32(&cpu, tramp);
    cpu.eip = r32(frame + 4); cpu.flags &= ~(uint32_t)DF;
}
/* A handler returned: the innermost one whose stack is not below where this return left the stack pointer. */
static Handling handled(void) {
    while (nhandling && handling[nhandling - 1].sp < cpu.g.r[4]) nhandling--;
    if (!nhandling) die("an exception handler returned with a stack it was not given");
    return handling[--nhandling];
}
static void unhandled(uint32_t rec) { die("the compiler raised Win32 exception %08x", (unsigned)r32(rec)); }

static void raise_exception(uint32_t sp) {
    uint32_t code = r32(sp + 4), flags = r32(sp + 8), n = r32(sp + 12), args = r32(sp + 16), ret = r32(sp);
    uint32_t rec = sp - 0x400, ctx = rec + 0x60, frame = r32(TEB); int k;
    if (n > 15) n = 15;
    memset(str(rec), 0, 0x3e0);
    w32(rec, code); w32(rec + 4, flags & 1); w32(rec + 12, ret); w32(rec + 16, args ? n : 0);
    for (k = 0; args && k < (int)n; k++) w32(rec + 20 + 4 * k, r32(args + 4 * (uint32_t)k));
    w32(ctx, 0x10007);
    for (k = 0; k < 8; k++) w32(ctx + CTXREG[k], cpu.g.r[k]);
    w32(ctx + 0xc4, sp + 20); w32(ctx + 0xb8, ret); w32(ctx + 0xc0, cpu.flags);
    if (frame == BAD) unhandled(rec);
    call_handler(rec - 0x20, rec, frame, ctx, SEH_TRAMP);
}

/* An access below 64 KB, as the exception Windows raises for it. The registers are those the recompiled code had stored
 * by then: the handler finds its own frame through fs:[0], and the stack above the record is left alone. */
static void raise_fault(uint32_t at, int writes) {
    uint32_t sp = (cpu.g.r[4] - 0x100) & ~3u;
    w32(sp, cpu.eip); w32(sp + 4, 0xc0000005u); w32(sp + 8, 0); w32(sp + 12, 2); w32(sp + 16, sp + 20);
    w32(sp + 20, (uint32_t)writes); w32(sp + 24, at);
    if (getenv("MSC7_TRACE")) fprintf(stderr, "access to %08x near %08x\n", (unsigned)at, (unsigned)cpu.eip);
    raise_exception(sp);
}
static void seh_returned(void) {
    Handling h = handled(); uint32_t rec = h.rec, frame = h.frame, ctx = h.ctx, verdict = cpu.g.r[0]; int k;
    if (verdict == 0) {                                         /* ExceptionContinueExecution */
        for (k = 0; k < 8; k++) cpu.g.r[k] = r32(ctx + CTXREG[k]);
        cpu.flags = r32(ctx + 0xc0); cpu.eip = r32(ctx + 0xb8); return;
    }
    frame = r32(frame);
    if (frame == BAD) unhandled(rec);
    call_handler(rec - 0x20, rec, frame, ctx, SEH_TRAMP);
}

/* The state of an unwind sits on the guest stack above the handler's arguments: target, value, return address, stack. */
static void unwind_step(uint32_t state, uint32_t rec, uint32_t ctx) {
    uint32_t target = r32(state), frame = r32(TEB);
    if (frame == target || frame == BAD) {
        cpu.g.r[0] = r32(state + 4); cpu.eip = r32(state + 8); cpu.g.r[4] = r32(state + 12) + 20; return;
    }
    call_handler(state, rec, frame, ctx, UNWIND_TRAMP);
}
static void rtl_unwind(uint32_t sp) {
    uint32_t target = r32(sp + 4), rec = r32(sp + 12), val = r32(sp + 16), ret = r32(sp);
    uint32_t ctx = sp - 0x400, state = ctx - 0x80;
    memset(str(ctx), 0, 0x3e0);
    if (!rec) { rec = state + 0x10; memset(str(rec), 0, 20); w32(rec, 0xc0000027u); }
    w32(rec + 4, r32(rec + 4) | (target ? 2u : 6u));            /* EXCEPTION_UNWINDING, and EXIT_UNWIND to the top */
    w32(state, target ? target : BAD); w32(state + 4, val); w32(state + 8, ret); w32(state + 12, sp);
    unwind_step(state, rec, ctx);
}
static void unwind_returned(void) {
    Handling h = handled();
    w32(TEB, r32(h.frame));
    unwind_step(h.sp, h.rec, h.ctx);
}

/* Thread-local variables declared in the image (Borland's run-time uses them): fs:[0x2c] leads to one block a module.
 * There is one thread, so each block is made once. */
static void make_tls(void) {
    int i; uint32_t next = 0, list = TEB + 0x300;
    for (i = 0; i < nmodules; i++) if (md[i].size && md[i].tls) {
        uint32_t dir = md[i].base + md[i].tls, from = r32(dir), len = r32(dir + 4) - from, block = heap_alloc(len + r32(dir + 16));
        if (!block) die("out of memory");
        memcpy(str(block), str(from), len); w32(r32(dir + 8), next); w32(list + 4 * next, block); next++;
    }
    if (next) w32(TEB + 0x2c, list);
}

static int run_modules(const char *program, const char *cmdline) {
    int i, stats = getenv("STATS") != NULL, interp_only = getenv("MSC7_INTERP") != NULL, trace = getenv("MSC7_TRACE") != NULL, status = -1;
    unsigned long long native = 0, fallback = 0; int *profiled;
    uint32_t came[8] = {0}; unsigned ncame = 0;                 /* the last places it ran, for the message when it goes wrong */
    const char *hex = getenv("HOSTENV");
    if (!(mem = calloc((size_t)SIZE + 4096, 1))) die("out of memory");
    mem = (uint8_t *)(((uintptr_t)mem + 4095) & ~(uintptr_t)4095);
    cpu.mem = mem;                       /* r32 reads through it, from here on */
    for (me = 0; me < nmodules; me++) if (is_program(me) && find_name(me, program)) break;
    if (me == nmodules) die("%s was not built into this program", program);
    for (i = 0; i < nmodules; i++) if (i == me || !is_program(i)) map_module(i);
    for (i = 0; i < nmodules; i++) if (md[i].size) bind_module(i);
    std_layout = 1; host_new_case = 1; host_keep_case = 1; image_base = md[me].base; rsrc_rva = md[me].rsrc;
    snprintf(str(CMD), 0x1000, "%s", cmdline);
    if (hex) env_from_hex(hex, mem + ENVA, 0xffff); else default_env(mem + ENVA, 0xffff);
    snprintf(str(MODN), 0x1000, "C:\\%s", modules[me].file);
    { char *q; for (q = str(MODN); *q; q++) if (*q == '/') *q = '\\'; }
    w32(TEB, BAD); w32(TEB + 0x18, TEB); w32(TEB + 4, STACK); w32(TEB + 8, STACK - 0x100000);
    make_tls();
    files[1] = 1; files[2] = 2; files[3] = 3;
    cpu.g.r[4] = STACK - 16; cpu.eip = md[me].entry; cpu.flags = 0x202;
    /* the DLLs the program imports statically start first. A module marked dll but loaded by name starts, after its own
       imports, at its LoadLibrary. */
    start_imports(me);
    fault_guard(mem, FAULT_LOW);
    if (__builtin_setjmp(fault_jmp)) raise_fault(fault_at, fault_write);
    while (exited < 0) {
        if (cpu.eip >= STUB) {
            uint32_t sp = cpu.g.r[4], ret, pop; const char *fn, *at; int k;
            if (cpu.eip == SEH_TRAMP) { seh_returned(); continue; }
            if (cpu.eip == UNWIND_TRAMP) { unwind_returned(); continue; }
            if (cpu.eip == TRAMP) { if (!npend) die("stray DllMain return"); npend--; cpu.eip = pend[npend].ret; cpu.g.r[0] = pend[npend].val; if (nattached < MAXMOD) attached[nattached++] = pend[npend].module; continue; }
            /* a process that exits tells its DLLs, the last attached first: the C run-time flushes its streams then */
            if (cpu.eip == DETACH_TRAMP) { if (!next_detach()) exited = status; continue; }
            k = (int)((cpu.eip - STUB) / 4);
            if (k >= nstubs) {
                for (k = 0; k < 8; k++) fprintf(stderr, "msc7: before that %08x\n", (unsigned)came[(ncame + k) & 7]);
                for (k = 0; k < 8; k++) fprintf(stderr, "msc7: register %d %08x\n", k, (unsigned)cpu.g.r[k]);
                for (k = 0; k < 8; k++) fprintf(stderr, "msc7: stack %08x\n", (unsigned)r32(sp + 4 * (uint32_t)k));
                die("jump to unknown address %08x", (unsigned)cpu.eip);
            }
            ret = r32(sp); fn = stubs[k];
            if (fn[0] == '?') die("unimplemented import %s", fn + 1);
#ifdef HOST_CALLER_CLEANS                         /* spec key caller_cleans_imports: every import is caller-cleans */
            (void)at; pop = 0;
#else
            pop = (at = strchr(fn, '@')) ? (uint32_t)atoi(at + 1) : 0;
#endif
            if (trace) fprintf(stderr, "call %s from %08x\n", fn, (unsigned)ret);
            if (!strncmp(fn, "_RaiseException@", 16)) { raise_exception(sp); continue; }
            if (!strncmp(fn, "_RtlUnwind@", 11)) { rtl_unwind(sp); continue; }
#ifdef HOST_NTDLL_CRT                             /* spec key ntdll_crt */
            /* C run-time jumps: the buffer is only ever read by the pair below, so its layout is our own. Caller-cleans. */
            if (!strncmp(fn, "_setjmp@", 8)) { uint32_t b = r32(sp + 4); w32(b, cpu.g.r[5]); w32(b + 4, cpu.g.r[3]); w32(b + 8, cpu.g.r[7]); w32(b + 12, cpu.g.r[6]); w32(b + 16, sp + 4); w32(b + 20, ret); cpu.g.r[0] = 0; cpu.g.r[4] = sp + 4; cpu.eip = ret; continue; }
            if (!strncmp(fn, "_longjmp@", 9)) { uint32_t b = r32(sp + 4), v = r32(sp + 8); cpu.g.r[5] = r32(b); cpu.g.r[3] = r32(b + 4); cpu.g.r[7] = r32(b + 8); cpu.g.r[6] = r32(b + 12); cpu.g.r[4] = r32(b + 16); cpu.eip = r32(b + 20); cpu.g.r[0] = v ? v : 1; continue; }
#endif
            if (module_api(fn, sp, ret)) continue;
            if (!strncmp(fn, "_CreateProcessA@", 16) && !r32(sp + 28)) w32(sp + 28, ENVA);   /* no block: the child gets ours */
            {   uint32_t a[10]; int j;
                for (j = 0; j < 10; j++) a[j] = r32(sp + 4 + 4 * (uint32_t)j);
                if (!runtime_api(fn, a, &cpu.g.r[0])) cpu.g.r[0] = api(fn, sp);
                if (trace) fprintf(stderr, "answer %s %08x from %08x\n", fn, (unsigned)cpu.g.r[0], (unsigned)ret);
            } cpu.g.r[4] = sp + 4 + pop; cpu.eip = ret;
            if (exited >= 0 && status < 0 && !strncmp(fn, "_ExitProcess@", 13)) {       /* a second exit, from a DllMain, ends it */
                status = exited; if (next_detach()) exited = -1;
            }
        } else {
            int m = module_at(cpu.eip);
            came[ncame++ & 7] = cpu.eip;
            if (!interp_only && m >= 0 && (modules[m].hot(&cpu) || modules[m].cold(&cpu))) native++;
            else {
                if (getenv("MSC7_PROFILE") && m >= 0) note_interpreted(cpu.eip);
                interpret_one(); fallback++;
            }
        }
    }
    unmap_all();
    if ((profiled = calloc((size_t)nmodules, sizeof *profiled))) {
        const char *dir = getenv("MSC7_PROFILE"); size_t k;
        for (k = 0; dir && k < nseen; k++) {
            char path[900], nm[64]; FILE *f; int m = module_at(seen_addr[k]);
            if (m < 0) continue;
            snprintf(nm, sizeof nm, "%s", base_name(modules[m].file)); if (strchr(nm, '.')) *strchr(nm, '.') = 0;
            snprintf(path, sizeof path, "%s/%s.addr", dir, nm);
            if ((f = fopen(path, "a"))) { fprintf(f, "%x\n", (unsigned)seen_addr[k]); fclose(f); }
        }
        free(profiled);
    }
    if (stats) fprintf(stderr, "%s: native %llu, interpreted %llu\n", modules[me].file, native, fallback);
    return exited & 0xff;
}
