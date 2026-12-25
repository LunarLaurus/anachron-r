#!/usr/bin/env python3
"""Run a recompiled C 7.0 program. usage: host.py NAME WORKDIR 'command line'
Generated C runs natively; Win32 imports are served here; unlifted code goes to Unicorn."""
import sys, os, struct, time, json, ctypes as C
from unicorn import *
from unicorn.x86_const import *
from earlype import load
from imports import imports
from krnl import exports
import flat

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.environ.get('TOOLSET', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..') + '/toolset')
OUT = os.environ.get('OUTDIR', os.path.dirname(os.path.abspath(__file__)) + '/out')
SIZE, STUB, HEAP, STACK = 0x4000000, 0x3f00000, 0x1000000, 0x3000000
TEB, CMD, ENV, MODN = 0x200000, 0x210000, 0x211000, 0x212000
ENVV = [b'PATH=C:\\BIN', b'INCLUDE=C:\\INCLUDE', b'LIB=C:\\LIB', b'TMP=D:\\']
ENVBLOCK = bytes.fromhex(os.environ['HOSTENV']) if os.environ.get('HOSTENV') else b'\0'.join(ENVV)+b'\0\0'

class CPU(C.Structure):
    _fields_ = [('r', C.c_uint32*8), ('eip', C.c_uint32), ('flags', C.c_uint32), ('mem', C.c_void_p),
                ('wlog', C.c_uint32*16), ('nw', C.c_int)]
class Exit(Exception): pass

def main(name, work, cmdline, trace=False):
    _, entry, base, secs, img = load(f'{TOOL}/BIN/{name}.EXE')
    ex = exports(f'{TOOL}/BIN/MS32KRNL.DLL')
    so = C.CDLL(f'{OUT}/{name}.run.so'); so.run.argtypes = [C.POINTER(CPU), C.c_long, C.POINTER(C.c_long)]
    backing = (C.c_uint8*(SIZE+4096))(); addr_al = (C.addressof(backing)+4095) & ~4095
    def put(a, b): C.memmove(addr_al+a, b, len(b))
    def get(a, n): return C.string_at(addr_al+a, n)
    def u32(a): return struct.unpack('<I', get(a, 4))[0]
    def w32(a, v): put(a, struct.pack('<I', v & 0xffffffff))
    def cstr(a): return C.string_at(addr_al+a).decode('latin1')
    put(base, bytes(img))
    for slot, v, *_ in imports(f'{TOOL}/BIN/{name}.EXE')[3]:
        if v >> 31: w32(base+slot, STUB + 4*(v & 0xffff))
    put(CMD, cmdline.encode()+b'\0'); put(ENV, ENVBLOCK); put(MODN, f'C:\\BIN\\{name}.EXE\0'.encode())
    w32(TEB, 0xffffffff); w32(TEB+0x18, TEB); w32(TEB+4, STACK); w32(TEB+8, STACK-0x100000)

    uc = Uc(UC_ARCH_X86, UC_MODE_32); uc.mem_map_ptr(0, SIZE, UC_PROT_ALL, C.c_void_p(addr_al))
    flat.setup(uc, 0x1f0000, TEB)
    REGS = [UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_ESP, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI]

    def host_path(p):
        p = p.replace('\\', '/')
        if p[1:2] == ':': root, p = (TOOL if p[0].upper() == 'C' else work), p[2:].lstrip('/')
        else: root = work
        for part in [x for x in p.split('/') if x not in ('', '.')]:
            hit = [f for f in os.listdir(root) if f.upper() == part.upper()] if os.path.isdir(root) else []
            root = os.path.join(root, hit[0] if hit else part.upper())
        return root

    files = {1: 0, 2: 1, 3: 2}; std = {-10: 1, -11: 2, -12: 3}
    state = {'next': 16, 'err': 0, 'brk': HEAP}
    def new(fd): h = state['next']; state['next'] += 4; files[h] = fd; return h
    def fail(code, ret=0): state['err'] = code; return ret
    INVALID = 0xffffffff

    def CreateFileA(n, access, share, sa, disp, attr, tmpl):
        p = host_path(cstr(n)); wr = access & 0x40000000; rd = access & 0x80000000
        fl = os.O_RDWR if wr and rd else os.O_WRONLY if wr else os.O_RDONLY
        fl |= {1: os.O_CREAT | os.O_EXCL, 2: os.O_CREAT | os.O_TRUNC, 3: 0, 4: os.O_CREAT, 5: os.O_TRUNC}.get(disp, 0)
        try: return new(os.open(p, fl, 0o644))
        except OSError as e: return fail(80 if disp == 1 and os.path.exists(p) else 2, INVALID)
    def ReadFile(h, buf, n, done, ov):
        if h not in files: return fail(6)
        b = os.read(files[h], n); put(buf, b); done and w32(done, len(b)); return 1
    def WriteFile(h, buf, n, done, ov):
        if h not in files: return fail(6)
        os.write(files[h], get(buf, n)); done and w32(done, n); return 1
    def SetFilePointer(h, lo, hi, how):
        lo = lo - (1 << 32) if lo >> 31 else lo
        try: return os.lseek(files[h], lo, how)
        except (OSError, KeyError): return fail(25, INVALID)
    def SetEndOfFile(h): os.ftruncate(files[h], os.lseek(files[h], 0, 1)); return 1
    def FlushFileBuffers(h): return 1
    def GetStdHandle(n): return std.get(n - (1 << 32) if n >> 31 else n, INVALID)
    def SetStdHandle(n, h): std[n - (1 << 32) if n >> 31 else n] = h; return 1
    def GetFileType(h): return 2 if files.get(h) in (0, 1, 2) else 1
    def GetFileAttributesA(n):
        p = host_path(cstr(n))
        return (0x10 if os.path.isdir(p) else 0x20) if os.path.exists(p) else fail(2, INVALID)
    def DeleteFileA(n):
        if os.environ.get('KEEP') == '1': return 1
        try: os.unlink(host_path(cstr(n))); return 1
        except OSError: return fail(2)
    def CloseHandle(h):
        fd = files.pop(h, None)
        if fd is None: return fail(6)
        if fd > 2: os.close(fd)
        return 1
    def DuplicateHandle(sp, h, tp, out, acc, inh, opt):
        fd = files.get(h)
        if fd is None: return fail(6)
        w32(out, new(os.dup(fd) if fd > 2 else fd)); return 1
    def GetFileTime(h, c, a, m):
        ft = int((os.fstat(files[h]).st_mtime + 11644473600) * 10**7)
        for p in (c, a, m):
            if p: put(p, struct.pack('<Q', ft))
        return 1
    def systime(t, ms=0):
        g = time.gmtime(t); return struct.pack('<8H', g.tm_year, g.tm_mon, (g.tm_wday+1) % 7, g.tm_mday, g.tm_hour, g.tm_min, g.tm_sec, ms)
    FIXED = 725000000            # fixed clock, so output is reproducible
    def GetSystemTime(p): put(p, systime(FIXED)); return 0
    def FileTimeToSystemTime(f, p): put(p, systime(struct.unpack('<Q', get(f, 8))[0]/10**7 - 11644473600)); return 1
    def GetCurrentDirectoryA(n, p): put(p, b'D:\\\0'); return 3
    def GetEnvironmentStrings(): return ENV
    def GetCommandLineA(): return CMD
    def GetLastError(): return state['err']
    def VirtualAlloc(a, n, typ, prot):
        n = (n + 0xffff) & ~0xffff
        if a: return a
        a = state['brk']
        if a + n > STACK - 0x100000: return fail(8)
        state['brk'] += n; return a
    def VirtualFree(a, n, t): return 1
    def GetCurrentProcess(): return INVALID
    def GetCurrentProcessId(): return 0x100
    def RtlUnwind(frame, ip, rec):
        # Early cdecl form (caller pops). Drops SEH records; termination handlers are not run.
        w32(TEB, frame if frame else 0xffffffff); return cpu.r[0]
    def GetConsoleMode(h, p): w32(p, 3); return 1
    def SetConsoleMode(h, m): return 1
    def SetEnvironmentVariableA(n, v): return 1
    finds = {}
    def FindNextFileA(h, p):
        if not finds.get(h): return fail(18)
        f = finds[h].pop(0); st = os.stat(f); ft = int((st.st_mtime+11644473600)*10**7)
        put(p, struct.pack('<I3Q4I', 0x10 if os.path.isdir(f) else 0x20, ft, ft, ft, 0, st.st_size, 0, 0))
        put(p+44, os.path.basename(f).upper().encode()+b'\0'); return 1
    def FindFirstFileA(n, p):
        import fnmatch
        full = host_path(cstr(n)); d, pat = os.path.split(full)
        hits = [os.path.join(d, f) for f in sorted(os.listdir(d)) if fnmatch.fnmatch(f.upper(), pat.upper())] if os.path.isdir(d) else []
        if not hits: return fail(2, INVALID)
        h = new(None); finds[h] = hits; FindNextFileA(h, p); return h
    def FindClose(h): finds.pop(h, None); files.pop(h, None); return 1
    procs = {}
    def CreateProcessA(app, cmd, psa, tsa, inherit, flags, env, cwd, si, pi):
        import subprocess
        line = cstr(cmd) if cmd else cstr(app)
        exe = (cstr(app) if app else line.split()[0]).replace('\\', '/').split('/')[-1].split('.')[0].upper()
        child = dict(os.environ)
        if env:
            a = env
            while get(a, 2) != b'\0\0': a += 1
            child['HOSTENV'] = get(env, a+2-env).hex()
            if os.environ.get('KEEP') == '1': open(f'/tmp/child_{exe}.env', 'w').write(child['HOSTENV'])
        print(f'spawn {exe}: {line}', file=sys.stderr)
        target = f'{TOOL}/BIN/{exe}.EXE'
        head = open(target, 'rb').read() if os.path.exists(target) else b''
        lfa = struct.unpack_from('<I', head, 0x3c)[0] if len(head) > 0x40 else 0
        if head[:2] == b'MZ' and head[lfa:lfa+2] != b'PE':             # 16-bit tool: run it under dos16
            tail = (line.split(None, 1) + [''])[1]
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dos16.py'), work, target, tail], env=child)
        else: r = subprocess.run([sys.executable, __file__, exe, work, line], env=child)
        h = new(None); procs[h] = r.returncode & 0xff
        put(pi, struct.pack('<4I', h, h, 0x200, 0x201)); return 1
    def WaitForSingleObject(h, ms): return 0
    def GetExitCodeProcess(h, p): w32(p, procs.get(h, 1)); return 1
    def ExitProcess(code): raise Exit(code)
    def GetStartupInfoA(p): put(p, struct.pack('<I', 48) + bytes(44)); return 0   # pre-release layout is 48 bytes
    def GetModuleFileNameA(h, p, n): s = cstr(MODN).encode(); put(p, s+b'\0'); return len(s)
    def GetVersion(): return 0x80000a03
    def SetConsoleCtrlHandler(f, add): return 1
    api = {k: v for k, v in locals().items() if callable(v) and k[0].isupper() and k not in ('CPU', 'REGS')}

    lock = os.environ.get('LOCKSTEP') == '1'
    if lock:
        import capstone
        so.one.argtypes = [C.POINTER(CPU)]; md = capstone.Cs(3, 4); undo = {}
        def onw(u, t, a, n, v, d):
            for k in range(a, a+n): undo.setdefault(k, get(k, 1))
        uc.hook_add(UC_HOOK_MEM_WRITE, onw)
    import collections; jumps = collections.deque(maxlen=10)
    cpu = CPU(); cpu.r[4] = STACK-16; cpu.eip = base+entry; cpu.flags = 0x202; cpu.mem = addr_al
    count = C.c_long(0); fallback = 0; calls = {}; prof = {}
    try:
        while True:
            if lock and base <= cpu.eip < STUB:
                at = cpu.eip; fl0 = cpu.flags
                for reg, v in zip(REGS, cpu.r): uc.reg_write(reg, v)
                uc.reg_write(UC_X86_REG_EFLAGS, fl0 | 2); undo.clear()
                uc.emu_start(at, 0, count=1)
                want = [uc.reg_read(r) for r in REGS]; wfl = uc.reg_read(UC_X86_REG_EFLAGS); weip = uc.reg_read(UC_X86_REG_EIP)
                wmem = {k: get(k, 1) for k in undo}
                for k, v in undo.items(): put(k, v)
                count.value += 1
                sz = next(md.disasm(get(at, 16), at, 1), None)
                if sz and weip != at+sz.size: jumps.append((at, f'{sz.mnemonic} {sz.op_str}', weip, [hex(x) for x in want]))
                if weip < base or 0x470000 <= weip < STUB:
                    for j in jumps: print('  jump', hex(j[0]), j[1], '->', hex(j[2]), 'regs', j[3][:4], j[3][6:], file=sys.stderr)
                    raise SystemExit('wild')
                if so.one(C.byref(cpu)):
                    i = next(md.disasm(get(at, 16), at, 1))
                    bad = list(cpu.r) != want or cpu.eip != weip or any(get(k, 1) != v for k, v in wmem.items())
                    mask = 0x8c1
                    if i.mnemonic in ('shl', 'shr', 'sar'): mask = 0xc1
                    if i.mnemonic == 'imul': mask = 0x801
                    if bad or (cpu.flags ^ wfl) & mask:
                        print(f'DIVERGE after {count.value} at {at:#x}: {i.mnemonic} {i.op_str}', file=sys.stderr)
                        print('  C  ', [hex(x) for x in cpu.r], hex(cpu.eip), hex(cpu.flags), {hex(k): get(k, 1).hex() for k in wmem}, file=sys.stderr)
                        print('  ref', [hex(x) for x in want], hex(weip), hex(wfl), {hex(k): v.hex() for k, v in wmem.items()}, file=sys.stderr)
                        print('  in ', [hex(uc.reg_read(r)) for r in REGS], hex(fl0), file=sys.stderr)
                        raise SystemExit(3)
                else:
                    for k, v in wmem.items(): put(k, v)
                    cpu.r[:] = want; cpu.eip = weip; fallback += 1
                cpu.flags = wfl
                continue
            if lock and cpu.eip >= STUB: why = 1
            else: why = so.run(C.byref(cpu), 2000000, C.byref(count))
            if why == 2 and os.environ.get('PROG') == '1':
                ring = (C.c_uint32*64).in_dll(so, 'ring'); n = C.c_uint.in_dll(so, 'ringn').value
                print('  progress', count.value, fallback, 'eips', sorted({hex(ring[k & 63]) for k in range(max(0, n-64), n)})[:16], file=sys.stderr)
            if why == 1:
                o = (cpu.eip - STUB)//4; full = ex[o][1]; fn, _, nb = full.lstrip('_').partition('@')
                if fn not in api: raise SystemExit(f'unimplemented import {full} (ordinal {o})')
                sp = cpu.r[4]; ret = u32(sp); args = [u32(sp+4+4*k) for k in range(3 if fn == 'RtlUnwind' else int(nb or 0)//4)]
                r = api[fn](*args); calls[fn] = calls.get(fn, 0)+1
                if trace: print('  api', fn, [hex(a) for a in args], '->', hex(r), file=sys.stderr)
                cpu.r[0] = r & 0xffffffff; cpu.r[4] = sp+4+int(nb or 0); cpu.eip = ret
            elif why == 3:
                ring = (C.c_uint32*64).in_dll(so, 'ring'); n = C.c_uint.in_dll(so, 'ringn').value
                md = __import__('capstone').Cs(3, 4)
                for k in range(max(0, n-14), n):
                    a = ring[k & 63]; i = next(md.disasm(get(a, 16), a, 1), None)
                    print(f'   {a:#x} {i.mnemonic} {i.op_str}' if i else hex(a), file=sys.stderr)
                raise SystemExit(f'wild jump to {cpu.eip:#x}')
            elif why == 0:
                ring = (C.c_uint32*64).in_dll(so, 'ring'); nn = C.c_uint.in_dll(so, 'ringn'); ring[nn.value & 63] = cpu.eip; nn.value += 1
                e = prof.get(cpu.eip)
                if e is None: e = prof[cpu.eip] = [get(cpu.eip, 15).hex(), 0]
                e[1] += 1
                for reg, v in zip(REGS, cpu.r): uc.reg_write(reg, v)
                uc.reg_write(UC_X86_REG_EFLAGS, cpu.flags | 2)
                if os.environ.get('PROG') == '1':
                    fb = calls.setdefault('fb', {}); m = get(cpu.eip, 3).hex(); fb[m] = fb.get(m, 0)+1
                    if fallback % 100000 == 99999: print('  fallback hot', sorted(fb.items(), key=lambda x: -x[1])[:6], hex(cpu.eip), file=sys.stderr)
                uc.emu_start(cpu.eip, 0, count=1)
                cpu.r[:] = [uc.reg_read(r) for r in REGS]; cpu.flags = uc.reg_read(UC_X86_REG_EFLAGS)
                cpu.eip = uc.reg_read(UC_X86_REG_EIP); fallback += 1
                if fallback > 3000000: raise SystemExit(f'fallback budget at {cpu.eip:#x}')
    except Exit as e: code = e.args[0]
    except (UcError, KeyError) as e: code = f'crash {e!r} at eip {cpu.eip:#x}'
    if os.environ.get('PROFILE'):
        os.makedirs(os.environ['PROFILE'], exist_ok=True); pf = f"{os.environ['PROFILE']}/{name}.json"
        old = json.load(open(pf)) if os.path.exists(pf) else {}
        for a, (b, n) in prof.items():
            k = hex(a); old[k] = [b, n + old.get(k, [b, 0])[1]]
        json.dump(old, open(pf, 'w'))
    print(f'{name}: exit {code}; native instructions {count.value}, fallback {fallback}, api calls {sum(v for k, v in calls.items() if k != 'fb')}', file=sys.stderr)
    return code

if __name__ == '__main__':
    rc = main(sys.argv[1], sys.argv[2], sys.argv[3], trace=os.environ.get('TRACE') == '1')
    sys.exit(rc if isinstance(rc, int) else 250)
