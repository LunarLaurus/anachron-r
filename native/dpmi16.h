/* A DPMI 0.9 server for 16-bit clients, part of native/dos16.c (included there, built with -DDOS16_DPMI: a spec's
 * "dpmi": true). Borland's DPMI16BI tools run on it with their own loader as ordinary guest code. The client runs in ring 3
 * with its descriptors in one LDT, on Unicorn's own protected mode, so the CPU checks and loads selectors. Protected
 * code is interpreted: nothing is recorded or lifted for it. */

/* What int 2F 1687 asks the client to set aside in conventional memory. The server is the host's own and needs none:
 * the figure is calibrated so that BCC 3.1 reports the "Available memory" it does under Borland's DPMI16BI. */
#define PRIVATE_PARAS 1577
#define EXCSTACK 0x130000u                    /* the stack exception handlers run on */
#define EXCSTACKSIZE 0x2000u
#define EXTBASE 0x200000u                     /* extended memory handed out by int 31h 0501 */
#define GDTAT 0x110000u
#define LDTAT 0x120000u
#define STUB 0xf100u                          /* segment of the host's trap stubs */
#define STUBAT (STUB * 16u)
enum { S_ENTRY = 0, S_LOAD = 0x10, S_VARS = 0x40, S_VEC = 0x100, S_EXCRET = 0x900, S_RAW = 0x920, S_EXC = 0x940, S_RMRET = 0x980, S_2F = 0x990,
       RMSTACK = 0x2000 };
enum { V_DS = S_VARS, V_ES = S_VARS + 2, V_SS = S_VARS + 4, V_SP = S_VARS + 6, V_IP = S_VARS + 8, V_CS = S_VARS + 10 };

static int pm;                                /* the client is in protected mode */
static uint8_t ldt_used[8192];
static uint16_t stubsel, pspsel, envsel, excsel;
static struct { uint16_t sel, off; } pmvec[256], excvec[32];
static uint16_t dtasel, dtaoff;
static uc_context *realmode;                  /* the CPU as it was before the switch, to go back to when the client ends */
static uc_context *pristine;                  /* protected mode before any fault: see clear_fault */
static int pm_depth;                          /* which program made the switch: 0 is the first one */

static uint8_t *ldt_entry(unsigned sel) { return mem + LDTAT + (sel & ~7u); }
static unsigned sel_of(int i) { return (unsigned)i * 8 + 7; }        /* LDT, ring 3 */
static int sel_ok(unsigned sel) { return (sel & 4) && (sel >> 3) < 8192 && ldt_used[sel >> 3]; }
static uint32_t desc_base(unsigned sel) {
    const uint8_t *d = ldt_entry(sel);
    return (uint32_t)d[2] | (uint32_t)d[3] << 8 | (uint32_t)d[4] << 16 | (uint32_t)d[7] << 24;
}
static void desc_setbase(unsigned sel, uint32_t b) {
    uint8_t *d = ldt_entry(sel);
    d[2] = (uint8_t)b; d[3] = (uint8_t)(b >> 8); d[4] = (uint8_t)(b >> 16); d[7] = (uint8_t)(b >> 24);
}
static void desc_setlimit(unsigned sel, uint32_t lim) {
    uint8_t *d = ldt_entry(sel); int g = lim > 0xfffff;
    if (g) lim >>= 12;
    d[0] = (uint8_t)lim; d[1] = (uint8_t)(lim >> 8); d[6] = (uint8_t)((d[6] & 0x70) | (g ? 0x80 : 0) | ((lim >> 16) & 15));
}
static unsigned desc_alloc(int n) {           /* n neighbouring descriptors, data, base 0, limit 0 */
    int i, k;
    for (i = 16; i + n <= 8192; i++) {
        for (k = 0; k < n && !ldt_used[i + k]; k++) ;
        if (k < n) continue;
        for (k = 0; k < n; k++) { ldt_used[i + k] = 1; memset(mem + LDTAT + (i + k) * 8, 0, 8); mem[LDTAT + (i + k) * 8 + 5] = 0xf2; }
        return sel_of(i);
    }
    return 0;
}
static unsigned desc_make(uint32_t base, uint32_t limit, int access) {
    unsigned s = desc_alloc(1);
    if (!s) die("unhandled DPMI: out of descriptors");
    desc_setbase(s, base); desc_setlimit(s, limit); ldt_entry(s)[5] = (uint8_t)access;
    return s;
}
/* the bytes a descriptor leaves from `off` on, within memory: 0 when off is outside the segment or memory */
static uint32_t desc_room(unsigned sel, uint32_t off) {
    const uint8_t *d = ldt_entry(sel);
    uint32_t limit = (uint32_t)d[0] | (uint32_t)d[1] << 8 | (uint32_t)(d[6] & 15) << 16, left;
    uint64_t at = (uint64_t)desc_base(sel) + off;
    if (d[6] & 0x80) limit = limit << 12 | 0xfff;
    if ((d[5] & 0x0c) == 0x04) { if (off <= limit || off > 0xffff) return 0; left = 0x10000 - off; }    /* expand-down data */
    else { if (off > limit) return 0; left = limit - off < MEMTOP ? limit - off + 1 : MEMTOP; }
    if (at >= MEMTOP) return 0;
    return left < MEMTOP - at ? left : (uint32_t)(MEMTOP - at);
}
static uint32_t room(unsigned seg, unsigned off) {
    if (pm && !sim) return sel_ok(seg) ? desc_room(seg, off) : 0;
    return MEMTOP - (seg * 16u + off);
}
/* a transfer area set from protected mode has to hold what a search writes there */
static void check_dta(void) {
    if (client && sel_ok(dtasel) && dta == desc_base(dtasel) + dtaoff && desc_room(dtasel, dtaoff) < 43) outside(dta);
}
/* the linear address of segment:offset, as the running program means it */
static uint32_t lin_of(unsigned seg, unsigned off) {
    if (pm && !sim) {
        if (!sel_ok(seg)) die("unhandled DPMI: host call with a bad selector %04x at %04x:%04x", seg, reg(UC_X86_REG_CS), reg(UC_X86_REG_IP));
        return desc_base(seg) + off;
    }
    return seg * 16u + off;
}
static struct { uint32_t at, size; } ext[1024]; static int next_;
/* one selector per real-mode segment, as int 31h 0002 gives out */
static struct { uint16_t seg, sel; } segs[512]; static int nsegs;
static unsigned seg_sel(unsigned seg) {
    int k;
    for (k = 0; k < nsegs; k++) if (segs[k].seg == seg) return segs[k].sel;
    if (nsegs >= 512) die("unhandled DPMI: too many real-mode segments mapped");
    segs[nsegs].seg = (uint16_t)seg; segs[nsegs].sel = (uint16_t)desc_make(seg * 16u, 0xffff, 0xf2);
    return segs[nsegs++].sel;
}

/* Unicorn's register write does not load a descriptor into DS, ES or SS, so changes are made by guest instructions:
 * the new values go into the stub's variables and the program resumes through code that loads them. */
static int pending; static uint16_t pend[3];  /* ds, es, ss */
static void pm_resume(void) {
    p16(STUBAT + V_DS, pend[0]); p16(STUBAT + V_ES, pend[1]); p16(STUBAT + V_SS, pend[2]);
    p16(STUBAT + V_SP, reg(UC_X86_REG_SP)); p16(STUBAT + V_IP, reg(UC_X86_REG_IP)); p16(STUBAT + V_CS, reg(UC_X86_REG_CS));
    setreg(UC_X86_REG_CS, stubsel); setreg(UC_X86_REG_IP, S_LOAD);
    pending = 0;
}

static void write_stubs(void) {
    static const uint8_t load[] = {0x2e,0x8e,0x1e,V_DS,0, 0x2e,0x8e,0x06,V_ES,0, 0x2e,0x8e,0x16,V_SS,0, 0x2e,0x8b,0x26,V_SP,0, 0x2e,0xff,0x2e,V_IP,0};
    int n;
    mem[STUBAT + S_ENTRY] = 0xcd; mem[STUBAT + S_ENTRY + 1] = 0xfe; mem[STUBAT + S_ENTRY + 2] = 0xcb;
    memcpy(mem + STUBAT + S_LOAD, load, sizeof load);
    for (n = 0; n < 256; n++) {               /* default vectors: the service, then back with its flags */
        static const uint8_t v[] = {0xcd,0xfe, 0xfb, 0xca,0x02,0x00};
        memcpy(mem + STUBAT + S_VEC + n * 8, v, sizeof v);
    }
    mem[STUBAT + S_EXCRET] = 0xcd; mem[STUBAT + S_EXCRET + 1] = 0xfe;
    mem[STUBAT + S_RAW] = 0xcd; mem[STUBAT + S_RAW + 1] = 0xfe;      /* raw mode switch: nothing has used it yet */
    mem[STUBAT + S_RAW + 4] = 0xcb;                                    /* 0305 save and restore state: nothing to keep */
    mem[STUBAT + S_RMRET] = 0xcd; mem[STUBAT + S_RMRET + 1] = 0xfe;
    for (n = 0; n < 32; n++) { mem[STUBAT + S_EXC + n * 2] = 0xcd; mem[STUBAT + S_EXC + n * 2 + 1] = 0xfe; }
    /* DOS has a handler for int 2F before any program hooks it, and a hook passes on to it: Borland's loader does */
    mem[STUBAT + S_2F] = 0xcd; mem[STUBAT + S_2F + 1] = 0xfd; mem[STUBAT + S_2F + 2] = 0xcf;
    p16(0x2f * 4, S_2F); p16(0x2f * 4 + 2, STUB);
}

/* the selector of a program's PSP, 256 bytes */
static struct { uint16_t seg, sel; } psps[16]; static int npsps;
static unsigned psp_sel(unsigned seg) {
    int k;
    for (k = 0; k < npsps; k++) if (psps[k].seg == seg) return psps[k].sel;
    if (npsps >= 16) die("unhandled DPMI: too many programs' PSPs mapped");
    psps[npsps].seg = (uint16_t)seg; psps[npsps].sel = (uint16_t)desc_make(seg * 16u, 0xff, 0xf2);
    return psps[npsps++].sel;
}

/* Into protected mode from real mode, running on a real-mode stack: descriptor tables, then a far return to ring 3,
 * where the stub loads the registers. */
static void to_ring3(unsigned ds, unsigned es, unsigned ss, unsigned sp, unsigned cs, unsigned ip) {
    static const uint8_t l[8] = {0xff, 0xff, LDTAT & 0xff, (LDTAT >> 8) & 0xff, (LDTAT >> 16) & 0xff, 0x82, 0, 0};
    unsigned rss = reg(UC_X86_REG_SS), tmp = (reg(UC_X86_REG_SP) - 8) & 0xffff;
    uc_x86_mmr gdtr, ldtr; uint32_t cr0, fl;
    p16(STUBAT + V_DS, ds); p16(STUBAT + V_ES, es); p16(STUBAT + V_SS, ss); p16(STUBAT + V_SP, sp);
    p16(STUBAT + V_IP, ip); p16(STUBAT + V_CS, cs);
    memcpy(mem + GDTAT + 8, l, 8);
    memset(&gdtr, 0, sizeof gdtr); gdtr.base = GDTAT; gdtr.limit = 15;
    memset(&ldtr, 0, sizeof ldtr); ldtr.selector = 8; ldtr.base = LDTAT; ldtr.limit = 0xffff; ldtr.flags = 0x8200;
    uc_reg_write(uc, UC_X86_REG_GDTR, &gdtr); uc_reg_write(uc, UC_X86_REG_LDTR, &ldtr);
    uc_reg_read(uc, UC_X86_REG_CR0, &cr0); cr0 |= 1; uc_reg_write(uc, UC_X86_REG_CR0, &cr0);
    uc_reg_read(uc, UC_X86_REG_EFLAGS, &fl); fl |= 0x3002; uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl);
    p16(rss * 16u + tmp, S_LOAD); p16(rss * 16u + ((tmp + 2) & 0xffff), stubsel);
    p16(rss * 16u + ((tmp + 4) & 0xffff), sp); p16(rss * 16u + ((tmp + 6) & 0xffff), ss);
    setreg(UC_X86_REG_SP, tmp); setreg(UC_X86_REG_IP, S_ENTRY + 2);      /* the retf after the entry's int */
    pm = 1; step = NULL;
}

/* Back to a clean real-mode CPU that keeps the general registers and flags. */
static void to_real(void) {
    static const int G[8] = {UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EFLAGS};
    uint32_t v[8]; int k;
    for (k = 0; k < 8; k++) uc_reg_read(uc, G[k], &v[k]);
    uc_context_restore(uc, realmode); pm = 0; pending = 0;
    for (k = 0; k < 8; k++) uc_reg_write(uc, G[k], &v[k]);
}

/* the raw mode switch of int 31h 0306: AX new DS, CX new ES, DX new SS, BX new SP, SI:DI where to continue */
static void raw_switch(void) {
    unsigned ds = reg(UC_X86_REG_AX), es = reg(UC_X86_REG_CX), ss = reg(UC_X86_REG_DX), sp = reg(UC_X86_REG_BX),
             cs = reg(UC_X86_REG_SI), ip = reg(UC_X86_REG_DI);
    if (getenv("MSC7_TRACE")) fprintf(stderr, "raw switch from %s to %04x:%04x ss %04x:%04x\n", pm ? "pm" : "real", cs, ip, ss, sp);
    if (pm) {
        to_real();
        setreg(UC_X86_REG_DS, ds); setreg(UC_X86_REG_ES, es); setreg(UC_X86_REG_SS, ss); setreg(UC_X86_REG_SP, sp);
        setreg(UC_X86_REG_CS, cs); setreg(UC_X86_REG_IP, ip);
    } else {
        setreg(UC_X86_REG_SS, STUB); setreg(UC_X86_REG_SP, 0x1000); setreg(UC_X86_REG_CS, STUB);
        to_ring3(ds, es, ss, sp, cs, ip);
    }
}

/* the far call to the entry point that int 2F 1687 gave out */
static void dpmi_enter(void) {
    unsigned ss = reg(UC_X86_REG_SS), sp = reg(UC_X86_REG_SP), ds = reg(UC_X86_REG_DS), ax = reg(UC_X86_REG_AX);
    unsigned ip = g16(ss * 16u + sp), cs = g16(ss * 16u + ((sp + 2) & 0xffff)), env = g16(psp * 16u + 0x2c), n;
    unsigned code, data, stack;
    if (ax & 1) die("unhandled DPMI: a 32-bit DPMI client: only 16-bit ones are supported");
    if (client) die("unhandled DPMI: a second switch to protected mode");
    if (!realmode && uc_context_alloc(uc, &realmode)) die("cannot save the CPU state");
    uc_context_save(uc, realmode);
    pm_depth = depth; memset(ldt_used, 0, sizeof ldt_used); ldt_used[0] = 1; next_ = 0; nsegs = 0;
    stubsel = (uint16_t)desc_make(STUBAT, 0xfff, 0xfa);
    excsel = (uint16_t)desc_make(EXCSTACK, EXCSTACKSIZE - 1, 0xf2);
    code = desc_make(cs * 16u, 0xffff, 0xfa); data = desc_make(ds * 16u, 0xffff, 0xf2);
    stack = ss == ds ? data : desc_make(ss * 16u, 0xffff, 0xf2);
    npsps = 0; pspsel = (uint16_t)psp_sel(psp);
    envsel = (uint16_t)desc_make(env * 16u, 0xffff, 0xf2); p16(psp * 16u + 0x2c, envsel);
    for (n = 0; n < 256; n++) { pmvec[n].sel = stubsel; pmvec[n].off = (uint16_t)(S_VEC + n * 8); }
    for (n = 0; n < 32; n++) { excvec[n].sel = stubsel; excvec[n].off = (uint16_t)(S_EXC + n * 2); }
    dtasel = pspsel; dtaoff = 0x80;
    p16(STUBAT + V_DS, data); p16(STUBAT + V_ES, pspsel); p16(STUBAT + V_SS, stack); p16(STUBAT + V_SP, sp + 4);
    p16(STUBAT + V_IP, ip); p16(STUBAT + V_CS, code);
    to_ring3(data, pspsel, stack, sp + 4, code, ip);
    client = 1;
}

/* ---- memory above the first megabyte ---- */
static uint32_t ext_alloc(uint32_t size, uint32_t *largest) {
    uint32_t at = EXTBASE, best = 0, hit = 0;
    for (;;) {
        uint32_t next = MEMTOP; int k, n = -1;
        for (k = 0; k < next_; k++) if (ext[k].at >= at && ext[k].at < next) next = ext[k].at, n = k;
        if (next - at > best) best = next - at;
        if (!hit && size && next - at >= size) hit = at;
        if (n < 0) break;
        at = ext[n].at + ext[n].size;
    }
    if (largest) *largest = best;
    return hit;
}
static int ext_find(uint32_t at) { int k; for (k = 0; k < next_; k++) if (ext[k].at == at) return k; return -1; }

/* A program started from protected mode (int 21h ah=4B) runs as any other, from real mode: its own loader switches to
 * protected mode again if it is a DPMI program, sharing the descriptors and the host's state with its parent. The
 * parent's CPU is kept until the child ends. */
static struct { uc_context *cpu; int on; uint16_t dtasel, dtaoff; } parent[MAXDEPTH];
static void parent_resumes(int d, unsigned ax, int failed) {
    uc_context_restore(uc, parent[d].cpu); pm = 1; pending = 0; step = NULL;
    dtasel = parent[d].dtasel; dtaoff = parent[d].dtaoff; parent[d].on = 0;
    if (failed) setreg(UC_X86_REG_AX, ax);
    setflag_c(failed);
}
static void pm_exec(uint32_t path, uint32_t pb) {
    const uint32_t block = STUBAT + 0xa00, tail = STUBAT + 0xa20;
    int d = depth; unsigned env = g16(pb); 
    if (d >= MAXDEPTH - 1) die("unhandled DPMI: programs started too deeply");
    if (env) env = desc_base(env) >> 4;
    p16(block, env); p16(block + 2, tail - STUBAT); p16(block + 4, STUB);
    {   uint32_t n = mem[g_at(g16(pb + 4), g16(pb + 2), 1)];         /* the tail as exec_child takes it: length, text, end */
        n = (n > 126 ? 126 : n) + 2;
        memcpy(mem + tail, mem + g_at(g16(pb + 4), g16(pb + 2), n), n); }
    if (!parent[d].cpu && uc_context_alloc(uc, &parent[d].cpu)) die("cannot save the CPU state");
    uc_context_save(uc, parent[d].cpu); parent[d].dtasel = dtasel; parent[d].dtaoff = dtaoff; parent[d].on = 1;
    to_real();
    exec_child(path, block);
    if (depth == d) parent_resumes(d, 2, 1);              /* no such program, or no memory for it */
    else write_mcbs();
}

/* a child ending: nonzero if it was started from protected mode, and its parent goes on there */
static int parent_exit(unsigned rc) {
    if (!parent[depth - 1].on) return 0;
    if (pm) to_real();
    child_exit(rc, 0); parent_resumes(depth, 0, 0); return 1;
}

/* the client ended: back to real mode, for its parent */
static void dpmi_leave(void) {
    if (!client || depth != pm_depth) return;
    if (pm) to_real();
    client = 0;
}

/* int 21h ah=31: the program leaves, its memory, vectors and DPMI state stay */
static void dpmi_resident(unsigned rc, unsigned paras) {
    if (!depth) die("unhandled DPMI: the first program asked to stay resident");
    if (pm) to_real();
    if (pm_depth == depth) pm_depth = -1;
    child_exit(rc, paras);
}

/* ---- int 31h ---- */
static void dos(void);
static void bios_int(unsigned n);
/* 0300 to 0302: real-mode code with the registers in a structure at ES:DI. A DOS or BIOS interrupt nobody hooked is
 * served here; anything else runs in real mode and comes back through a stub. */
static const int CALLREG[9] = {UC_X86_REG_DI, UC_X86_REG_SI, UC_X86_REG_BP, UC_X86_REG_BX, UC_X86_REG_DX, UC_X86_REG_CX, UC_X86_REG_AX,
                               UC_X86_REG_ES, UC_X86_REG_DS};
static const int CALLOFF[9] = {0, 4, 8, 16, 20, 24, 28, 34, 36};
static struct Call { uint32_t at, gp[7]; uint16_t ds, es, ss, sp, cs, ip, flags; } calls[8]; static int ncalls;
static void real_call(unsigned kind) {                       /* 0x300, 0x301 or 0x302 */
    static const int G[7] = {UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI};
    unsigned n = reg(UC_X86_REG_BX) & 0xff, words = reg(UC_X86_REG_CX), cs, ip, ss, sp, flags; int k; struct Call *c;
    uint32_t s = g_at(reg(UC_X86_REG_ES), reg(UC_X86_REG_DI), 50), from; uint16_t params[16];
    if (kind == 0x300 && !g16(n * 4) && !g16(n * 4 + 2)) {
        for (k = 0; k < 9; k++) simreg[k] = g16(s + CALLOFF[k]), simid[k] = CALLREG[k];
        simflags = g16(s + 32); sim = 1;
        if (n == 0x21) dos(); else bios_int(n);
        sim = 0;
        for (k = 0; k < 9; k++) p16(s + CALLOFF[k], simreg[k]);
        p16(s + 32, simflags);
        return;
    }
    if (ncalls >= 8 || words > 16) die("unhandled DPMI: int 31h %04x: too deep, or too many stack words", kind);
    from = words ? g_at(reg(UC_X86_REG_SS), reg(UC_X86_REG_SP), 2 * words) : 0;
    for (k = 0; k < (int)words; k++) params[k] = g16(from + 2 * k);
    c = &calls[ncalls++]; c->at = s;
    for (k = 0; k < 7; k++) uc_reg_read(uc, G[k], &c->gp[k]);
    c->ds = pend[0]; c->es = pend[1]; c->ss = pend[2]; c->sp = (uint16_t)reg(UC_X86_REG_SP);
    c->cs = (uint16_t)reg(UC_X86_REG_CS); c->ip = (uint16_t)reg(UC_X86_REG_IP);
    { uint32_t f; uc_reg_read(uc, UC_X86_REG_EFLAGS, &f); c->flags = (uint16_t)f; }
    flags = g16(s + 32); ss = g16(s + 48); sp = g16(s + 46);
    if (!ss && !sp) ss = STUB, sp = RMSTACK - 0x200 * (unsigned)(ncalls - 1);
    cs = kind == 0x300 ? g16(n * 4 + 2) : g16(s + 44); ip = kind == 0x300 ? g16(n * 4) : g16(s + 42);
    to_real();
    for (k = (int)words - 1; k >= 0; k--) sp = (sp - 2) & 0xffff, p16(ss * 16u + sp, params[k]);
    if (kind != 0x301) sp = (sp - 2) & 0xffff, p16(ss * 16u + sp, flags);
    sp = (sp - 2) & 0xffff; p16(ss * 16u + sp, STUB); sp = (sp - 2) & 0xffff; p16(ss * 16u + sp, S_RMRET);
    for (k = 0; k < 9; k++) setreg(CALLREG[k], g16(s + CALLOFF[k]));
    { uint32_t f = (flags & 0x0cd5) | 2; uc_reg_write(uc, UC_X86_REG_EFLAGS, &f); }
    setreg(UC_X86_REG_SS, ss); setreg(UC_X86_REG_SP, sp); setreg(UC_X86_REG_CS, cs); setreg(UC_X86_REG_IP, ip);
}
/* the real-mode code returned: its registers go into the structure, and the protected-mode caller goes on */
static void real_return(void) {
    static const int G[7] = {UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI};
    struct Call *c; int k; uint32_t f;
    if (!ncalls) die("unhandled DPMI: a return to the DPMI host with no real-mode call open");
    c = &calls[--ncalls];
    for (k = 0; k < 9; k++) p16(c->at + CALLOFF[k], reg(CALLREG[k]));
    uc_reg_read(uc, UC_X86_REG_EFLAGS, &f); p16(c->at + 32, f);
    for (k = 0; k < 7; k++) uc_reg_write(uc, G[k], &c->gp[k]);
    f = c->flags & ~1u; uc_reg_write(uc, UC_X86_REG_EFLAGS, &f);
    setreg(UC_X86_REG_SS, STUB); setreg(UC_X86_REG_SP, 0x1000); setreg(UC_X86_REG_CS, STUB);
    to_ring3(c->ds, c->es, c->ss, c->sp, c->cs, c->ip);
}

/* A real host's return reloads the segment registers, so one holding a descriptor that was just changed sees the new one. */
static void stale(unsigned sel) { if (sel == pend[0] || sel == pend[1] || sel == pend[2]) pending = 1; }
static void int31(void) {
    unsigned ax = reg(UC_X86_REG_AX), bx = reg(UC_X86_REG_BX), cx = reg(UC_X86_REG_CX), dx = reg(UC_X86_REG_DX);
    unsigned es = reg(UC_X86_REG_ES), di = reg(UC_X86_REG_DI), s, k; uint32_t at, big;
#define BAD(code) do { setreg(UC_X86_REG_AX, code); setflag_c(1); return; } while (0)
/* A present segment starts within memory (lifted code adds to its base unchecked). One that is not present may hold
 * anything: Borland's loader keeps its own figures in the base. */
#define PRESENT(x) (ldt_entry(x)[5] & 0x80)
#define NEEDSEL(x) do { if (!sel_ok(x)) BAD(0x8022); } while (0)
    setflag_c(0);
    switch (ax) {
    case 0x0000: s = cx ? desc_alloc((int)cx) : 0; if (!s) BAD(0x8011); setreg(UC_X86_REG_AX, s); break;
    case 0x0001:
        NEEDSEL(bx); ldt_used[bx >> 3] = 0; memset(ldt_entry(bx), 0, 8);
        if (reg(UC_X86_REG_DS) == bx) setreg(UC_X86_REG_DS, 0);
        if (reg(UC_X86_REG_ES) == bx) setreg(UC_X86_REG_ES, 0);
        break;
    case 0x0002: setreg(UC_X86_REG_AX, seg_sel(bx)); break;
    case 0x0003: setreg(UC_X86_REG_AX, 8); break;
    case 0x0006: NEEDSEL(bx); at = desc_base(bx); setreg(UC_X86_REG_CX, at >> 16); setreg(UC_X86_REG_DX, at & 0xffff); break;
    case 0x0007: NEEDSEL(bx); if (PRESENT(bx) && cx >= MEMTOP >> 16) BAD(0x8025); desc_setbase(bx, (uint32_t)cx << 16 | dx); stale(bx); break;
    case 0x0008: NEEDSEL(bx); desc_setlimit(bx, (uint32_t)cx << 16 | dx); stale(bx); break;
    case 0x0009:
        NEEDSEL(bx); if (!(cx & 0x10)) BAD(0x8021);
        if (cx & 0x80 && desc_base(bx) >= MEMTOP) BAD(0x8025);
        ldt_entry(bx)[5] = (uint8_t)cx; ldt_entry(bx)[6] = (uint8_t)((ldt_entry(bx)[6] & 0x0f) | ((cx >> 8) & 0xf0)); stale(bx); break;
    case 0x000a:
        NEEDSEL(bx); s = desc_alloc(1); if (!s) BAD(0x8011);
        memcpy(ldt_entry(s), ldt_entry(bx), 8); ldt_entry(s)[5] = (uint8_t)((ldt_entry(s)[5] & 0xf0) | 2); setreg(UC_X86_REG_AX, s); break;
    case 0x000b: NEEDSEL(bx); memcpy(mem + g_at(es, di, 8), ldt_entry(bx), 8); break;
    case 0x000c: NEEDSEL(bx); at = g_at(es, di, 8); if (mem[at + 5] & 0x80 && mem[at + 7]) BAD(0x8025);
        memcpy(ldt_entry(bx), mem + at, 8); stale(bx); break;
    case 0x0100: {
        unsigned largest, seg = alloc_at(bx, &largest), n = (bx + 0xfff) / 0x1000, left = bx * 16u;
        if (!seg) { setreg(UC_X86_REG_BX, largest); BAD(8); }
        s = desc_alloc(n ? (int)n : 1); if (!s) BAD(0x8011);
        for (k = 0; k < (n ? n : 1); k++, left -= left > 0x10000 ? 0x10000 : left) {
            desc_setbase(s + 8 * k, seg * 16u + 0x10000 * k); desc_setlimit(s + 8 * k, left ? (left > 0x10000 ? 0xffff : left - 1) : 0); }
        add_block(seg, bx, psp); write_mcbs();
        setreg(UC_X86_REG_AX, seg); setreg(UC_X86_REG_DX, s); break; }
    case 0x0101:
        NEEDSEL(dx);
        for (k = 0; k < (unsigned)nblocks; k++) if (blocks[k].seg * 16u == desc_base(dx)) {
            unsigned n = (blocks[k].size + 0xfffu) / 0x1000, j;
            for (j = 0; j < (n ? n : 1); j++) { ldt_used[(dx >> 3) + j] = 0; memset(ldt_entry(dx + 8 * j), 0, 8); }
            blocks[k] = blocks[--nblocks]; write_mcbs(); return; }
        BAD(9);
    case 0x0200: setreg(UC_X86_REG_CX, g16((bx & 0xff) * 4 + 2)); setreg(UC_X86_REG_DX, g16((bx & 0xff) * 4)); break;
    case 0x0201: p16((bx & 0xff) * 4, dx); p16((bx & 0xff) * 4 + 2, cx); break;
    case 0x0202: setreg(UC_X86_REG_CX, excvec[bx & 31].sel); setreg(UC_X86_REG_DX, excvec[bx & 31].off); break;
    case 0x0203: excvec[bx & 31].sel = (uint16_t)cx; excvec[bx & 31].off = (uint16_t)dx; break;
    case 0x0204: setreg(UC_X86_REG_CX, pmvec[bx & 0xff].sel); setreg(UC_X86_REG_DX, pmvec[bx & 0xff].off); break;
    case 0x0205: pmvec[bx & 0xff].sel = (uint16_t)cx; pmvec[bx & 0xff].off = (uint16_t)dx; break;
    case 0x0300: case 0x0301: case 0x0302:
        if (getenv("MSC7_TRACE")) { uint32_t a_ = g_at(es, di, 50); fprintf(stderr, "real call %04x int %02x cs:ip %04x:%04x ax %04x\n", ax, bx & 0xff, g16(a_ + 44), g16(a_ + 42), g16(a_ + 28)); }
        real_call(ax); break;
    case 0x0305: setreg(UC_X86_REG_AX, 0); setreg(UC_X86_REG_BX, STUB); setreg(UC_X86_REG_CX, S_RAW + 4); setreg(UC_X86_REG_SI, stubsel); setreg(UC_X86_REG_DI, S_RAW + 4); break;
    case 0x0306: setreg(UC_X86_REG_BX, STUB); setreg(UC_X86_REG_CX, S_RAW); setreg(UC_X86_REG_SI, stubsel); setreg(UC_X86_REG_DI, S_RAW); break;
    case 0x0400: setreg(UC_X86_REG_AX, 0x005a); setreg(UC_X86_REG_BX, 1); setreg(UC_X86_REG_CX, (cx & 0xff00) | 3); setreg(UC_X86_REG_DX, 0x0870); break;
    case 0x0500: {
        uint32_t a = g_at(es, di, 48), v[12]; int j;
        ext_alloc(0, &big);
        for (j = 0; j < 12; j++) v[j] = 0xffffffffu;
        v[0] = big; v[1] = v[2] = big >> 12;
        for (j = 0; j < 12; j++) { p16(a + 4 * j, v[j] & 0xffff); p16(a + 4 * j + 2, v[j] >> 16); }
        break; }
    case 0x0501: case 0x0503: {
        uint32_t size = (uint32_t)bx << 16 | cx, got, old = (uint32_t)reg(UC_X86_REG_SI) << 16 | di; int i = -1;
        if (!size) BAD(0x8021);
        size = (size + 0xfff) & ~0xfffu;
        if (ax == 0x0503) { i = ext_find(old); if (i < 0) BAD(0x8023); }
        if (i >= 0) {                                   /* take the old block out first: it may grow where it is */
            uint32_t osize = ext[i].size; ext[i] = ext[--next_]; got = ext_alloc(size, NULL);
            if (!got) { ext[next_].at = old; ext[next_++].size = osize; BAD(0x8013); }
            if (got != old) memmove(mem + got, mem + old, osize < size ? osize : size);
        } else if (!(got = ext_alloc(size, NULL)) || next_ >= 1024) BAD(0x8013);
        ext[next_].at = got; ext[next_++].size = size;
        setreg(UC_X86_REG_BX, got >> 16); setreg(UC_X86_REG_CX, got & 0xffff);
        setreg(UC_X86_REG_SI, got >> 16); setreg(UC_X86_REG_DI, got & 0xffff); break; }
    case 0x0502: { int i = ext_find((uint32_t)reg(UC_X86_REG_SI) << 16 | di); if (i < 0) BAD(0x8023); ext[i] = ext[--next_]; break; }
    case 0x0600: case 0x0601: case 0x0602: case 0x0603: case 0x0702: case 0x0703: break;   /* nothing is ever paged out */
    case 0x0604: setreg(UC_X86_REG_BX, 0); setreg(UC_X86_REG_CX, 4096); break;
    case 0x0900: case 0x0901: case 0x0902: {
        uint32_t fl; uc_reg_read(uc, UC_X86_REG_EFLAGS, &fl);
        setreg(UC_X86_REG_AX, (ax & 0xff00) | ((fl >> 9) & 1));
        if (ax != 0x0902) { fl = ax == 0x0901 ? fl | 0x200 : fl & ~0x200u; uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl); }
        break; }
    default: die("unimplemented int 31h ax=%04x bx=%04x at %04x:%04x", ax, bx, reg(UC_X86_REG_CS), reg(UC_X86_REG_IP));
    }
#undef BAD
#undef NEEDSEL
#undef PRESENT
}

/* int 21h from protected mode: the services that return or take a segment; the rest read pointers through lin_of */
static int pm_dos(void) {
    unsigned ax = reg(UC_X86_REG_AX), bx = reg(UC_X86_REG_BX), dx = reg(UC_X86_REG_DX), ah = ax >> 8, al = ax & 0xff;
    unsigned ds = reg(UC_X86_REG_DS), es = reg(UC_X86_REG_ES), k;
    switch (ah) {
    case 0x25: setflag_c(0); pmvec[al].sel = (uint16_t)ds; pmvec[al].off = (uint16_t)dx; return 1;
    case 0x35: setflag_c(0); setreg(UC_X86_REG_ES, pmvec[al].sel); setreg(UC_X86_REG_BX, pmvec[al].off); return 1;
    case 0x1a: setflag_c(0); dtasel = (uint16_t)ds; dtaoff = (uint16_t)dx; dta = g_at(ds, dx, 1); return 1;
    case 0x2f: setflag_c(0); setreg(UC_X86_REG_ES, dtasel); setreg(UC_X86_REG_BX, dtaoff); return 1;
    case 0x50: if (!sel_ok(bx)) die("unhandled DPMI: int 21h ah=50 with %04x", bx); setflag_c(0); psp = (uint16_t)(desc_base(bx) >> 4); step = NULL; return 1;
    case 0x51: case 0x62: setflag_c(0); setreg(UC_X86_REG_BX, psp_sel(psp)); return 1;
    case 0x48: {
        unsigned big, at = alloc_at(bx, &big);
        if (!at) { setreg(UC_X86_REG_BX, big); setreg(UC_X86_REG_AX, 8); setflag_c(1); }
        else { add_block(at, bx, psp); write_mcbs(); setflag_c(0); setreg(UC_X86_REG_AX, desc_make(at * 16u, bx ? (bx > 0x1000 ? 0xffff : bx * 16u - 1) : 0, 0xf2)); }
        return 1; }
    case 0x49: case 0x4a:
        for (k = 0; k < (unsigned)nblocks; k++) if (sel_ok(es) && blocks[k].seg * 16u == desc_base(es)) {
            setflag_c(0);
            if (ah == 0x49) { blocks[k] = blocks[--nblocks]; ldt_used[es >> 3] = 0; memset(ldt_entry(es), 0, 8); setreg(UC_X86_REG_ES, 0); }
            else { unsigned limit = TOP, seg = blocks[k].seg, j;
                for (j = 0; j < (unsigned)nblocks; j++) if (blocks[j].seg > seg && blocks[j].seg - 1u < limit) limit = blocks[j].seg - 1u;
                if (seg + bx <= limit) { blocks[k].size = (uint16_t)bx; desc_setlimit(es, bx ? (bx > 0x1000 ? 0xffff : bx * 16u - 1) : 0); }
                else { setreg(UC_X86_REG_BX, limit - seg); setreg(UC_X86_REG_AX, 8); setflag_c(1); } }
            write_mcbs(); return 1; }
        setreg(UC_X86_REG_AX, 9); setflag_c(1); return 1;
    case 0x34: setflag_c(0); setreg(UC_X86_REG_ES, seg_sel(0x50)); setreg(UC_X86_REG_BX, 0); return 1;
    case 0x63: setflag_c(0); setreg(UC_X86_REG_DS, seg_sel(0x50)); setreg(UC_X86_REG_SI, 0); return 1;
    case 0x5d:                                    /* the swappable data area: an idle DOS */
        if (al != 6) return 0;
        setflag_c(0); setreg(UC_X86_REG_DS, seg_sel(0x50)); setreg(UC_X86_REG_SI, 0); setreg(UC_X86_REG_CX, 0x80); setreg(UC_X86_REG_DX, 0x1a); return 1;
    case 0x4b:
        if (al) die("unhandled DPMI: int 21h ax=%04x from protected mode", ax);
        pm_exec(g_str(ds, dx), g_at(es, bx, 6)); return 1;
    case 0x52:
        die("unhandled DPMI: int 21h ah=52 from protected mode");
    }
    return 0;
}

/* int 2Fh, the parts that concern DPMI; returns whether it was one */
static int dpmi_2f(void) {
    unsigned ax = reg(UC_X86_REG_AX);
    if (ax == 0x1687) {
        setreg(UC_X86_REG_AX, 0); setreg(UC_X86_REG_BX, 1); setreg(UC_X86_REG_CX, 3); setreg(UC_X86_REG_DX, 0x005a);
        setreg(UC_X86_REG_SI, PRIVATE_PARAS); setreg(UC_X86_REG_ES, pm ? stubsel : STUB); setreg(UC_X86_REG_DI, S_ENTRY);
        return 1;
    }
    if (ax == 0x1686) { if (pm) setreg(UC_X86_REG_AX, 0); return 1; }
    if (ax >> 8 == 0xfb) return 1;             /* Borland's loader's own functions: nobody there until it hooks them */
    return 0;
}

static void push16(unsigned v) {
    unsigned sp = (reg(UC_X86_REG_SP) - 2) & 0xffff;
    p16(g_at(reg(UC_X86_REG_SS), sp, 2), v); setreg(UC_X86_REG_SP, sp);
}
/* The selector a faulting instruction tried to load, for the error code of a not-present or protection fault. */
static unsigned faulting_selector(unsigned cs, unsigned ip) {
    const uint8_t *p, *most;
    unsigned ss = reg(UC_X86_REG_SS), sp = reg(UC_X86_REG_SP), over = 0, op, mod, rm, off = 0, base, extra;
    if (desc_base(cs) + ip > MEMTOP - 16) return 0;
    p = mem + desc_base(cs) + ip; most = p + 8;
    for (; p < most; p++) {
        if (*p == 0x26) over = reg(UC_X86_REG_ES); else if (*p == 0x2e) over = cs; else if (*p == 0x36) over = ss;
        else if (*p == 0x3e) over = reg(UC_X86_REG_DS); else if (*p != 0xf2 && *p != 0xf3) break;
    }
    op = *p++;
#define WORD_AT(seg, o) (desc_base(seg) + ((o) & 0xffff) > MEMTOP - 2 ? 0 : g16(desc_base(seg) + ((o) & 0xffff)))
    switch (op) {
    case 0x9a: case 0xea: return p[2] | p[3] << 8;
    case 0xca: case 0xcb: case 0xcf: return WORD_AT(ss, sp + 2);
    case 0x07: case 0x17: case 0x1f: return WORD_AT(ss, sp);
    case 0x8e: case 0xc4: case 0xc5: case 0xff: break;
    default: return 0;
    }
    mod = *p >> 6; rm = *p & 7; p++;
    if (mod == 3) {                             /* only mov sreg takes a register */
        static const int R[8] = {UC_X86_REG_AX, UC_X86_REG_CX, UC_X86_REG_DX, UC_X86_REG_BX, UC_X86_REG_SP, UC_X86_REG_BP, UC_X86_REG_SI, UC_X86_REG_DI};
        return op == 0x8e ? reg(R[rm]) : 0;
    }
    base = reg(UC_X86_REG_DS);
    if (rm < 4) off = reg(rm & 2 ? UC_X86_REG_BP : UC_X86_REG_BX) + reg(rm & 1 ? UC_X86_REG_DI : UC_X86_REG_SI);
    else if (rm == 4) off = reg(UC_X86_REG_SI); else if (rm == 5) off = reg(UC_X86_REG_DI);
    else if (rm == 6 && mod) off = reg(UC_X86_REG_BP); else if (rm == 7) off = reg(UC_X86_REG_BX);
    if (rm == 2 || rm == 3 || (rm == 6 && mod)) base = ss;
    if (mod == 1) off += (unsigned)(int8_t)p[0];
    else if (mod == 2 || (mod == 0 && rm == 6)) off += p[0] | p[1] << 8;
    extra = op == 0x8e ? 0 : 2;                 /* les, lds and far call or jump take the second word */
    return WORD_AT(over ? over : base, off + extra);
#undef WORD_AT
}

/* Unicorn reports a second fault as a double fault and then stops for good: put back the CPU saved before the first. */
static void clear_fault(void) {
    static const int G[9] = {UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EFLAGS, UC_X86_REG_ESP};
    uint32_t v[9]; uint16_t cs = (uint16_t)reg(UC_X86_REG_CS), ip = (uint16_t)reg(UC_X86_REG_IP); int k;
    for (k = 0; k < 9; k++) uc_reg_read(uc, G[k], &v[k]);
    uc_context_restore(uc, pristine);
    for (k = 0; k < 9; k++) uc_reg_write(uc, G[k], &v[k]);
    uc_reg_write(uc, UC_X86_REG_CS, &cs); uc_reg_write(uc, UC_X86_REG_IP, &ip);
    pending = 1;                                /* DS, ES and SS have to be loaded again */
}

/* A CPU fault, given to the program's handler with the DPMI 0.9 16-bit frame on the host's own stack. */
static void exception(unsigned n) {
    unsigned cs = reg(UC_X86_REG_CS), ip = reg(UC_X86_REG_IP), ss = reg(UC_X86_REG_SS), sp = reg(UC_X86_REG_SP), sel, err;
    uint32_t fl, at; int k;
    sel = n == 11 || n == 12 || n == 13 ? faulting_selector(cs, ip) : 0;
    err = sel && (!sel_ok(sel) || !(ldt_entry(sel)[5] & 0x80)) ? sel & 0xfffc : 0;
    if (getenv("MSC7_TRACE")) fprintf(stderr, "exception %02x at %04x:%04x error %04x\n", n, cs, ip, err);
    if (excvec[n].sel == stubsel) die("unhandled DPMI: CPU exception %02x at %04x:%04x (error %04x), and the program has no handler for it", n, cs, ip, err);
    clear_fault();
    uc_reg_read(uc, UC_X86_REG_EFLAGS, &fl);
    at = EXCSTACK + (ss == excsel ? sp : EXCSTACKSIZE);
    if (at < EXCSTACK + 64 || at > EXCSTACK + EXCSTACKSIZE) die("unhandled DPMI: exception handlers nested too deeply");
    {   const unsigned frame[8] = {S_EXCRET, stubsel, err, ip, cs, fl & 0xffff, sp, ss};
        for (k = 0; k < 8; k++) p16(at - 16 + 2 * k, frame[k]);
    }
    setreg(UC_X86_REG_SS, excsel); setreg(UC_X86_REG_SP, at - 16 - EXCSTACK);
    setreg(UC_X86_REG_CS, excvec[n].sel); setreg(UC_X86_REG_IP, excvec[n].off);
    fl &= ~0x300u; uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl);
}
/* the handler's far return: the frame may have been changed */
static void exception_return(void) {
    uint32_t at = g_at(reg(UC_X86_REG_SS), reg(UC_X86_REG_SP), 12), fl;
    uc_reg_read(uc, UC_X86_REG_EFLAGS, &fl); fl = (fl & ~0xffffu) | g16(at + 6) | 0x3000; uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl);
    setreg(UC_X86_REG_IP, g16(at + 2)); setreg(UC_X86_REG_CS, g16(at + 4));
    setreg(UC_X86_REG_SP, g16(at + 8)); setreg(UC_X86_REG_SS, g16(at + 10));
}

/* is this the program's own int instruction, or a fault reported with the same number? */
static int is_int(unsigned n) {
    unsigned cs = reg(UC_X86_REG_CS), ip = reg(UC_X86_REG_IP);
    uint32_t at = desc_base(cs) + ip;
    if (at < 2 || at > MEMTOP) return 0;
    if (ip >= 2 && mem[at - 2] == 0xcd && mem[at - 1] == n) return 1;
    return ip >= 1 && ((n == 3 && mem[at - 1] == 0xcc) || (n == 4 && mem[at - 1] == 0xce));
}

static void service(unsigned n) {
    if (getenv("MSC7_TRACE") && (n == 0x31 || n == 0x2f))
        fprintf(stderr, "pm int%02x ax=%04x bx=%04x cx=%04x dx=%04x at %04x:%04x\n", n, reg(UC_X86_REG_AX), reg(UC_X86_REG_BX), reg(UC_X86_REG_CX), reg(UC_X86_REG_DX), reg(UC_X86_REG_CS), reg(UC_X86_REG_IP));
    if (n == 0x31) int31();
    else if (n == 0x21) {
        unsigned ax = reg(UC_X86_REG_AX), bx = reg(UC_X86_REG_BX);
        if (!pm_dos()) dos();
        else if (getenv("MSC7_TRACE")) fprintf(stderr, "pm int21 ax=%04x bx=%04x -> ax=%04x bx=%04x\n", ax, bx, reg(UC_X86_REG_AX), reg(UC_X86_REG_BX));
    }
    else bios_int(n);
}

static void pm_interrupt(unsigned n) {
    if (!pristine) { if (uc_context_alloc(uc, &pristine)) die("cannot save the CPU state"); uc_context_save(uc, pristine); }
    pend[0] = (uint16_t)reg(UC_X86_REG_DS); pend[1] = (uint16_t)reg(UC_X86_REG_ES); pend[2] = (uint16_t)reg(UC_X86_REG_SS);
    if (n == 0xfe && reg(UC_X86_REG_CS) == stubsel && reg(UC_X86_REG_IP) == S_RAW + 2) { raw_switch(); return; }
    if (n == 0xfe && reg(UC_X86_REG_CS) == stubsel && reg(UC_X86_REG_IP) == S_EXCRET + 2) exception_return();
    else if (n == 0xfe && reg(UC_X86_REG_CS) == stubsel && reg(UC_X86_REG_IP) > S_EXC)
        die("unhandled DPMI: an exception handler passed exception %02x on to the DPMI host", (reg(UC_X86_REG_IP) - S_EXC - 2) / 2);
    else if (n == 0xfe && reg(UC_X86_REG_CS) == stubsel) {      /* a default vector, reached by a far jump or call from a hook */
        unsigned off = reg(UC_X86_REG_IP) - 2;
        if (off < S_VEC || off >= S_VEC + 256 * 8) die("unhandled DPMI: unexpected return to the DPMI host at stub %04x", off);
        service((off - S_VEC) / 8);
    } else if (n < 32 && !is_int(n)) exception(n);
    else if (pmvec[n & 0xff].sel != stubsel) {
        uint32_t fl; uc_reg_read(uc, UC_X86_REG_EFLAGS, &fl);
        if (getenv("MSC7_TRACE") && (n == 0x21 || n == 0x31 || n == 0x2f))
            fprintf(stderr, "pm int%02x ax=%04x bx=%04x to the program's handler %04x:%04x\n", n, reg(UC_X86_REG_AX), reg(UC_X86_REG_BX), pmvec[n].sel, pmvec[n].off);
        push16(fl); push16(reg(UC_X86_REG_CS)); push16(reg(UC_X86_REG_IP));
        fl &= ~0x300u; uc_reg_write(uc, UC_X86_REG_EFLAGS, &fl);
        setreg(UC_X86_REG_CS, pmvec[n].sel); setreg(UC_X86_REG_IP, pmvec[n].off);
    } else service(n);
    if (pm && pending && done < 0) pm_resume();
}
