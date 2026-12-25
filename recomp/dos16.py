#!/usr/bin/env python3
"""Run a real-mode DOS MZ program on the host: Unicorn for the CPU, Python for int 21h.

usage: dos16.py WORKDIR PROGRAM.EXE [arguments...]     (TOOLSET is mapped as C:, WORKDIR as D:)
"""
import collections, ctypes as C, os, struct, sys
from unicorn import Uc, UC_ARCH_X86, UC_MODE_16, UC_HOOK_INTR, UcError
from unicorn.x86_const import *

TOOL = os.environ.get('TOOLSET', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..') + '/toolset')
FIXED_DATE, FIXED_TIME = (1992, 12, 23), (0, 2, 5)          # fixed, so output is reproducible

class Exit(Exception): pass

NAMES = 'ax cx dx bx sp bp si di es cs ss ds ip'.split()
REGS = [globals()['UC_X86_REG_' + n.upper()] for n in NAMES]
class CPU16(C.Structure):          # must match CPU in rt.h
    _fields_ = [(n, C.c_uint16) for n in 'ax cx dx bx sp bp si di es cs ss ds ip flags'.split()] + [('mem', C.c_void_p), ('touched', C.c_int)]

def run(work, program, args='', env=None, trace=False, cover=None):
    uc = Uc(UC_ARCH_X86, UC_MODE_16)
    raw = (C.c_uint8 * (0x110000 + 4096))()
    base_addr = (C.addressof(raw) + 4095) & ~4095
    uc.mem_map_ptr(0, 0x110000, 7, C.c_void_p(base_addr))
    w16 = lambda a, v: uc.mem_write(a, struct.pack('<H', v & 0xffff))
    r16 = lambda a: struct.unpack('<H', uc.mem_read(a, 2))[0]
    reg = uc.reg_read
    def put(a, b):
        # Unicorn does not drop translated blocks on a host write; a loaded overlay would run the old code.
        uc.mem_write(a, b)
        if len(b): uc.ctl_remove_cache(a, a + len(b))
    def cstr(a, end=b'\0'):
        out = bytearray()
        while (c := bytes(uc.mem_read(a, 1))) != end: out += c; a += 1
        return out.decode('latin1')
    def host(p):
        p = p.replace('\\', '/'); root = work
        if p[1:2] == ':': root, p = (TOOL if p[0].upper() == 'C' else work), p[2:]
        for part in [x for x in p.split('/') if x not in ('', '.')]:
            hit = [f for f in os.listdir(root) if f.upper() == part.upper()] if os.path.isdir(root) else []
            root = os.path.join(root, hit[0] if hit else part.upper())
        return root

    d = open(program, 'rb').read()
    _, last, pages, nrel, hdr, minalloc, maxalloc, ss, sp, _, ip, cs, relt, _ = struct.unpack_from('<14H', d, 0)
    image = d[hdr*16 : pages*512 - ((512-last) if last else 0)]
    envseg = 0x0188; top = 0x9fff                                        # where DOSBox puts its first program: C2 sizes its pools from free memory
    env = env or ['COMSPEC=Z:\\COMMAND.COM', 'BLASTER=A220 I7 D1 H5 T6', 'PATH=C:\\BIN', 'INCLUDE=C:\\INCLUDE']
    name = 'C:\\BIN\\' + os.path.basename(program).upper()
    psp = envseg + (sum(len(e) + 1 for e in env) + 1 + 83 + 15)//16 + 1; load = psp + 16      # the program follows its environment
    put(envseg*16, b''.join(e.encode('latin1')+b'\0' for e in env) + b'\0\1\0' + name.encode()+b'\0')
    size = min(maxalloc + (len(image)+15)//16 + 16, top - psp)         # DOS: the block, and PSP:2, honour maxalloc
    put(psp*16, b'\xcd\x20' + struct.pack('<H', psp + size)); w16(psp*16+0x2c, envseg)
    tail = (' ' + args).encode('latin1')[:126]; put(psp*16+0x80, bytes([len(tail)]) + tail + b'\r')
    put(load*16, image)
    for k in range(nrel):
        off, seg = struct.unpack_from('<2H', d, relt+4*k); a = (load+seg)*16+off; w16(a, r16(a)+load)
    for r, v in ((UC_X86_REG_DS, psp), (UC_X86_REG_ES, psp), (UC_X86_REG_SS, load+ss), (UC_X86_REG_SP, sp),
                 (UC_X86_REG_CS, load+cs), (UC_X86_REG_AX, 0)): uc.reg_write(r, v)

    files = {0: 0, 1: 1, 2: 2}; blocks = {psp: size}; dta = [psp*16+0x80]; finds = {}
    children = []; me = [psp]; last_rc = [0]                  # EXEC nesting: saved parent contexts
    owner = {psp: psp}                                        # block -> PSP that owns it (freed when it exits)
    seen = collections.Counter(); status = [0]
    def gaps():                                               # free MCBs: (MCB paragraph, usable paragraphs)
        at = psp - 1
        for seg in sorted(blocks):
            yield at, seg - 2 - at
            at = max(at, seg + blocks[seg])
        yield at, top - at - 1
    def alloc(paras):
        return next((at for at, size in gaps() if size >= paras), None)
    def largest():
        return max(max(size for _, size in gaps()), 0)
    def carry(err=None):
        sp_ = reg(UC_X86_REG_EFLAGS); uc.reg_write(UC_X86_REG_EFLAGS, sp_ & ~1 if err is None else sp_ | 1)
        if trace and err is not None: print(f'  ERROR {err} in int21 ax={reg(UC_X86_REG_AX):04x}', file=sys.stderr)
        if err is not None: uc.reg_write(UC_X86_REG_AX, err)
    def fill_dta(path):
        st = os.stat(path); put(dta[0]+21, struct.pack('<BHHI', 0x10 if os.path.isdir(path) else 0x20, 0x10a5, 0x1997, st.st_size) + os.path.basename(path).upper().encode()[:12] + b'\0')

    def load_exe(data, seg):
        _, last, pages, nrel, hdr, minal, _, ss, sp, _, ip, cs, relt, _ = struct.unpack_from('<14H', data, 0)
        image = data[hdr*16 : pages*512 - ((512-last) if last else 0)]
        put(seg*16, image)
        for k in range(nrel):
            off, rs = struct.unpack_from('<2H', data, relt+4*k); a = (seg+rs)*16+off; w16(a, r16(a)+seg)
        return (seg+ss, sp, seg+cs, ip), minal + (len(image)+15)//16 + 16

    def exec_child(pathaddr, pb):
        try: data = open(host(cstr(pathaddr)), 'rb').read()
        except OSError: carry(2); return
        _, last, pages, _, hdr, minal, maxal = struct.unpack_from('<7H', data, 0)
        imgparas = (pages*512 - ((512-last) if last else 0) - hdr*16 + 15)//16
        minneed, maxneed = minal + imgparas + 16, maxal + imgparas + 16     # DOS: largest free block in range
        src = r16(pb) or r16(me[0]*16+0x2c)                                  # parent's environment, copied
        vars_ = bytes(uc.mem_read(src*16, 0x7fff)); vars_ = vars_[:vars_.index(b'\0\0')+2]
        prog = cstr(pathaddr).upper().encode('latin1') + b'\0'
        envbytes = vars_ + b'\x01\x00' + prog                             # environment, then the program's full path
        envparas = (len(vars_) + 83 + 15)//16                               # DOSBox keeps 83 bytes spare for the name
        toff, tseg = r16(pb+2), r16(pb+4)
        tl = uc.mem_read(tseg*16+toff, 1)[0]
        tailraw = bytes(uc.mem_read(tseg*16+toff, min(tl, 126)+2))
        e_at = alloc(envparas)                                             # DOS allocates the environment first
        if e_at is None: carry(8); return
        envseg = e_at+1; blocks[envseg] = envparas
        want = min(maxneed, largest())
        if want < minneed: blocks.pop(envseg); carry(8); return
        at = alloc(want)
        P = at+1; blocks[P] = want; owner[P] = P; owner[envseg] = P
        put(envseg*16, envbytes)
        if trace: print('  exec', prog, 'env', hex(envseg), envbytes, file=sys.stderr)
        saved = {n: reg(r) for n, r in zip(NAMES, REGS)}; saved['flags'] = uc.reg_read(UC_X86_REG_EFLAGS)
        children.append((saved, me[0], dta[0], dict(files)))
        inherit = {h: (fd if h <= 2 else os.dup(fd)) for h, fd in files.items()}   # the child's own handle table
        if trace: print('  handles', sorted(files), 'tail', tailraw, file=sys.stderr)
        files.clear(); files.update(inherit)
        put(P*16, b'\xcd\x20'); w16(P*16+2, P + want); w16(P*16+0x16, me[0]); w16(P*16+0x2c, envseg)
        put(P*16+0x80, tailraw)
        me[0] = P; dta[0] = P*16+0x80
        (ss_, sp_, cs_, ip_), _ = load_exe(data, P+16)
        for r, v in ((UC_X86_REG_DS, P), (UC_X86_REG_ES, P), (UC_X86_REG_SS, ss_), (UC_X86_REG_SP, sp_),
                     (UC_X86_REG_CS, cs_), (UC_X86_REG_IP, ip_), (UC_X86_REG_AX, 0), (UC_X86_REG_BX, 0)): uc.reg_write(r, v)

    def child_exit(rc):
        saved, parent, dtasave, parent_files = children.pop()
        if trace: print(f'  child exit rc={rc} to psp {parent:04x} from {me[0]:04x} at {reg(UC_X86_REG_CS):04x}:{reg(UC_X86_REG_IP):04x}', file=sys.stderr)
        for h, fd in files.items():
            if h > 2: os.close(fd)
        files.clear(); files.update(parent_files)
        for seg in [k for k, v in owner.items() if v == me[0]]: blocks.pop(seg, None); del owner[seg]
        me[0] = parent; dta[0] = dtasave; last_rc[0] = rc
        for n, r in zip(NAMES, REGS): uc.reg_write(r, saved[n] & 0xffff)
        uc.reg_write(UC_X86_REG_EFLAGS, saved['flags'] & ~1)

    def dos():
        ax, bx, cx, dx = (reg(r) for r in (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CX, UC_X86_REG_DX))
        ds, es = reg(UC_X86_REG_DS), reg(UC_X86_REG_ES); ah, al = ax >> 8, ax & 0xff; dsdx = ds*16+dx
        set_ = uc.reg_write; seen[ah] += 1
        if trace: print(f'int21 ax={ax:04x} bx={bx:04x} cx={cx:04x} dx={dx:04x} from {reg(UC_X86_REG_CS):04x}:{reg(UC_X86_REG_IP):04x} ss:sp={reg(UC_X86_REG_SS):04x}:{reg(UC_X86_REG_SP):04x}', file=sys.stderr)
        carry()
        if ah == 0x4c or ah == 0:
            if children: child_exit(al); return
            status[0] = al; raise Exit
        elif ah in (0x02, 0x06): os.write(1, bytes([dx & 0xff]))
        elif ah == 0x09: os.write(1, cstr(dsdx, b'$').encode('latin1'))
        elif ah == 0x30: set_(UC_X86_REG_AX, 0x0005); set_(UC_X86_REG_BX, 0); set_(UC_X86_REG_CX, 0)
        elif ah == 0x25: w16(al*4, dx); w16(al*4+2, ds)
        elif ah == 0x35: set_(UC_X86_REG_BX, r16(al*4)); set_(UC_X86_REG_ES, r16(al*4+2))
        elif ah == 0x1a: dta[0] = dsdx
        elif ah == 0x2f: set_(UC_X86_REG_ES, dta[0] >> 4); set_(UC_X86_REG_BX, dta[0] & 15)
        elif ah == 0x2a: y, m, dd = FIXED_DATE; set_(UC_X86_REG_CX, y); set_(UC_X86_REG_DX, m << 8 | dd); set_(UC_X86_REG_AX, 0x2a03)
        elif ah == 0x2c: h, m, s = FIXED_TIME; set_(UC_X86_REG_CX, h << 8 | m); set_(UC_X86_REG_DX, s << 8)
        elif ah == 0x19: set_(UC_X86_REG_AX, 0x1903)
        elif ah == 0x0e: set_(UC_X86_REG_AX, 0x0e1a)
        elif ah == 0x0b: set_(UC_X86_REG_AX, ax & 0xff00)               # stdin: no input ready
        elif ah == 0x63: set_(UC_X86_REG_DS, 0x0ff0); set_(UC_X86_REG_SI, 0)     # no DBCS lead bytes: empty table
        elif ah == 0x47: put(ds*16+reg(UC_X86_REG_SI), b'\0')
        elif ah in (0x33, 0x37): set_(UC_X86_REG_DX, 0x2f00 if ah == 0x37 else 0); set_(UC_X86_REG_AX, ax & 0xff00)
        elif ah in (0x51, 0x62): set_(UC_X86_REG_BX, me[0])
        elif ah == 0x4d: set_(UC_X86_REG_AX, last_rc[0])
        elif ah == 0x4b:
            if al: carry(1)
            else: exec_child(dsdx, es*16+bx)
        elif ah == 0x29:                                       # parse a filename into the FCB at ES:DI
            t = cstr(dsdx); i = 0
            while i < len(t) and t[i] in ' \t;=': i += 1
            fcb = es*16+reg(UC_X86_REG_DI); drive = 0; name = ''; ext = ''
            if len(t) > i+1 and t[i+1] == ':' and t[i].isalpha(): drive = ord(t[i].upper())-64; i += 2
            while i < len(t) and t[i] not in './\\ ;,=+\t:': name += t[i].upper(); i += 1
            if i < len(t) and t[i] == '.':
                i += 1
                while i < len(t) and t[i] not in ' ;,=+\t:/\\.': ext += t[i].upper(); i += 1
            put(fcb, bytes([drive]) + name[:8].ljust(8).encode('latin1') + ext[:3].ljust(3).encode('latin1'))
            set_(UC_X86_REG_SI, (dsdx - ds*16 + len(t[:i].encode('latin1'))) & 0xffff)
            set_(UC_X86_REG_AX, 1 if any(c in name+ext for c in '*?') else 0)
        elif ah == 0x48:
            at = alloc(bx)
            if at is None: set_(UC_X86_REG_BX, largest()); carry(8)
            else: blocks[at+1] = bx; owner[at+1] = me[0]; set_(UC_X86_REG_AX, at+1)
        elif ah == 0x49: blocks.pop(es, None); owner.pop(es, None)
        elif ah == 0x4a:
            limit = min([s-1 for s in blocks if s > es] + [top])
            if es + bx <= limit: blocks[es] = bx
            else: set_(UC_X86_REG_BX, limit-es); carry(8)
        elif ah in (0x3c, 0x5b, 0x3d):
            p = host(cstr(dsdx))
            if trace: print('  open', p, file=sys.stderr)
            fl = [os.O_RDONLY, os.O_WRONLY, os.O_RDWR][al & 3] if ah == 0x3d else os.O_RDWR | os.O_CREAT | os.O_TRUNC | (os.O_EXCL if ah == 0x5b else 0)
            try:
                h = next(i for i in range(3, 100) if i not in files); files[h] = os.open(p, fl, 0o644); set_(UC_X86_REG_AX, h)
            except OSError: carry(2)
        elif ah in (0x3e, 0x3f, 0x40, 0x42, 0x44, 0x45, 0x46, 0x57, 0x68):
            if bx not in files and ah != 0x44: carry(6)
            elif ah == 0x3e:
                if bx > 2: os.close(files.pop(bx))
            elif ah == 0x3f:
                b = os.read(files[bx], cx); put(dsdx, b); set_(UC_X86_REG_AX, len(b))
                if trace: print(f'  read {bx} want {cx} got {len(b)}', file=sys.stderr)
            elif ah == 0x40:
                if cx: os.write(files[bx], bytes(uc.mem_read(dsdx, cx)))
                elif bx > 2: os.ftruncate(files[bx], os.lseek(files[bx], 0, 1))
                set_(UC_X86_REG_AX, cx)
            elif ah == 0x42:
                off = cx << 16 | dx; off -= (1 << 32) if off >> 31 else 0
                pos = os.lseek(files[bx], off, al) if bx > 2 else 0
                set_(UC_X86_REG_DX, pos >> 16); set_(UC_X86_REG_AX, pos & 0xffff)
            elif ah == 0x44:
                if al == 0: set_(UC_X86_REG_DX, 0x80d3 if bx < 3 and files.get(bx) == bx else 0x0003)   # redirected std handles are files
                elif al in (8, 9, 0x0e): set_(UC_X86_REG_AX, 1 if al == 8 else 0)
            elif ah in (0x45, 0x46):
                h = cx if ah == 0x46 else next(i for i in range(3, 100) if i not in files)
                files[h] = os.dup(files[bx]); set_(UC_X86_REG_AX, h)
            elif ah == 0x57 and al == 0: set_(UC_X86_REG_CX, 0x10a5); set_(UC_X86_REG_DX, 0x1997)
        elif ah == 0x41:
            try: os.remove(host(cstr(dsdx)))
            except OSError: carry(2)
        elif ah == 0x43:
            p = host(cstr(dsdx))
            if os.path.exists(p): set_(UC_X86_REG_CX, 0x10 if os.path.isdir(p) else 0x20)
            else: carry(2)
        elif ah == 0x56:
            try: os.rename(host(cstr(dsdx)), host(cstr(es*16+reg(UC_X86_REG_DI))))
            except OSError: carry(2)
        elif ah == 0x4e:
            import fnmatch
            p = host(cstr(dsdx)); folder, pat = os.path.split(p)
            hits = [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if fnmatch.fnmatch(f.upper(), pat.upper())] if os.path.isdir(folder) else []
            if hits: finds[dta[0]] = hits[1:]; fill_dta(hits[0])
            else: carry(18)
        elif ah == 0x4f:
            if finds.get(dta[0]): fill_dta(finds[dta[0]].pop(0))
            else: carry(18)
        else: raise RuntimeError(f'unimplemented int 21h ah={ah:02x}')

    def interrupt(u, n, _):
        if trace and n != 0x21: print(f'  int {n:02x} at {reg(UC_X86_REG_CS):04x}:{reg(UC_X86_REG_IP):04x}', file=sys.stderr)
        if n == 0x21 and r16(0x84) == 0 and r16(0x86) == 0:
            ah0 = reg(UC_X86_REG_AX) >> 8; dos()
            if trace and ah0 in (0x3c, 0x3d, 0x5b): print('  opened ->', reg(UC_X86_REG_AX), file=sys.stderr)
            return
        vec = r16(n*4), r16(n*4+2)
        if vec != (0, 0):                                   # the program hooked it (FP emulator etc.)
            s, p = reg(UC_X86_REG_SS), reg(UC_X86_REG_SP)
            for v in (reg(UC_X86_REG_EFLAGS), reg(UC_X86_REG_CS), reg(UC_X86_REG_IP)):
                p = (p - 2) & 0xffff; w16(s*16+p, v)
            uc.reg_write(UC_X86_REG_SP, p); uc.reg_write(UC_X86_REG_CS, vec[1]); uc.reg_write(UC_X86_REG_IP, vec[0])
        elif n == 0x21: dos()
        elif n == 0x2f: uc.reg_write(UC_X86_REG_AX, reg(UC_X86_REG_AX) & 0xff00)     # no XMS
        elif n == 0x20:
            if children: child_exit(0)
            else: raise Exit
        elif n == 0x67: uc.reg_write(UC_X86_REG_AX, 0x8400)                           # no EMS
        else: raise RuntimeError(f'unhandled int {n:02x}h')
    uc.hook_add(UC_HOOK_INTR, interrupt)
    pc = (load+cs)*16+ip
    gen = os.environ.get('GENC16'); lock = os.environ.get('LOCKSTEP16') == '1'; counts = [0, 0]
    if gen:
        so = C.CDLL(gen); so.run16.restype = C.c_long
        so.run16.argtypes = [C.POINTER(CPU16), C.c_uint16, C.c_long]; so.one16.argtypes = [C.POINTER(CPU16), C.c_uint16]
        cpu = CPU16(); cpu.mem = base_addr
        def pull():
            for n, r in zip(NAMES, REGS): setattr(cpu, n, reg(r))
            cpu.flags = reg(UC_X86_REG_EFLAGS) & 0xffff
        def push_():
            for n, r in zip(NAMES, REGS): uc.reg_write(r, getattr(cpu, n))
            uc.reg_write(UC_X86_REG_EFLAGS, cpu.flags | 2)
        undo = {}
        if lock:
            from unicorn import UC_HOOK_MEM_WRITE
            def onw(u, t, a, n, v, d):
                for k in range(a, a+n): undo.setdefault(k, raw[base_addr - C.addressof(raw) + k])
            uc.hook_add(UC_HOOK_MEM_WRITE, onw)
        import capstone; md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16)
    try:
        while True:
            if not gen:
                uc.emu_start(pc, 0x10ffff)
            elif lock:
                off = base_addr - C.addressof(raw)
                pull(); before = bytes(uc.mem_read(pc, 15)); ins = next(md.disasm(before, reg(UC_X86_REG_IP)), None)
                start = (reg(UC_X86_REG_CS), reg(UC_X86_REG_IP)); undo.clear()
                uc.emu_start(pc, 0x10ffff, count=1)
                while ins and ins.mnemonic.startswith('rep') and (reg(UC_X86_REG_CS), reg(UC_X86_REG_IP)) == start:
                    uc.emu_start(pc, 0x10ffff, count=1)
                wrote = {k: raw[off+k] for k in undo}
                for k, v in undo.items(): raw[off+k] = v
                if so.one16(C.byref(cpu), load):
                    counts[0] += 1
                    want = {n: reg(r) for n, r in zip(NAMES, REGS)}
                    m = 0x8c5                                        # CF PF ZF SF OF
                    name = ins.mnemonic.split()[-1]
                    if name in ('mul', 'imul', 'div', 'idiv'): m = 0
                    elif name in ('shl', 'shr', 'sar', 'rol', 'ror', 'rcl', 'rcr'): m &= ~0x800
                    bad = [n for n in NAMES if getattr(cpu, n) != want[n]]
                    if (cpu.flags ^ reg(UC_X86_REG_EFLAGS)) & m: bad.append('flags')
                    bad += [f'mem {k:05x}' for k, v in wrote.items() if raw[off+k] != v]
                    if bad:
                        print(f'DIVERGE {start[0]:04x}:{start[1]:04x} {ins.mnemonic} {ins.op_str}: {bad[:6]}', file=sys.stderr); return 251
                else:
                    counts[1] += 1
                    for k, v in wrote.items(): raw[off+k] = v
            else:
                pull(); n = so.run16(C.byref(cpu), load, 1 << 30); counts[0] += n
                if n: push_()
                pc = reg(UC_X86_REG_CS)*16 + reg(UC_X86_REG_IP)
                uc.emu_start(pc, 0x10ffff, count=1); counts[1] += 1
            pc = reg(UC_X86_REG_CS)*16 + reg(UC_X86_REG_IP)
    except Exit:
        if gen: print(f'dos16 {os.path.basename(program)}: exit {status[0]}; native instructions {counts[0]}, fallback {counts[1]}', file=sys.stderr)
        return status[0]
    except (UcError, RuntimeError) as e:
        print(f'dos16: {e} at {reg(UC_X86_REG_CS):04x}:{reg(UC_X86_REG_IP):04x}', file=sys.stderr); return 250

if __name__ == '__main__':
    env = os.environ.get('HOSTENV')
    env = [x for x in bytes.fromhex(env).decode('latin1').split('\0') if x] if env else None
    sys.exit(run(sys.argv[1], sys.argv[2], ' '.join(sys.argv[3:]), env, trace=os.environ.get('TRACE') == '1'))
