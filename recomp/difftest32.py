#!/usr/bin/env python3
"""Per-instruction differential test: generated C vs Unicorn. usage: difftest32.py PASS.EXE lib.so lib.c.tab [trials]"""
import sys, ctypes as C, random
from unicorn import *
from unicorn.x86_const import *
from earlype import load
import flat

path, lib, tab = sys.argv[1:4]; trials = int(sys.argv[4]) if len(sys.argv) > 4 else 3
_, entry, base, secs, img = load(path)
SIZE = 0x4000000
class CPU(C.Structure):
    _fields_ = [('r', C.c_uint32*8), ('eip', C.c_uint32), ('flags', C.c_uint32), ('mem', C.c_void_p),
                ('wlog', C.c_uint32*16), ('nw', C.c_int)]
so = C.CDLL(lib); so.step.argtypes = [C.POINTER(CPU)]
mine = (C.c_uint8*SIZE)(); uc = Uc(UC_ARCH_X86, UC_MODE_32); uc.mem_map(0, SIZE); flat.setup(uc, 0x1000)
random.seed(1)
DATA, DLEN = 0x800000, 0x100000
noise = random.randbytes(DLEN)
for dst in (base, DATA):
    blob = bytes(img) if dst == base else noise
    C.memmove(C.addressof(mine)+dst, blob, len(blob)); uc.mem_write(dst, blob)
REGS = [UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_ESP, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI]
writes = []
uc.hook_add(UC_HOOK_MEM_WRITE, lambda u, t, a, s, v, d: writes.extend(range(a, a+s)))
done, seen = {}, set()
tested = fails = faults = 0; failed_ops = {}
for line in open(tab):
    addr, hexb, mn = line.split(' ', 2); addr = int(addr, 16); mn = mn.strip()
    if (hexb, mn) in seen: continue       # each distinct encoding once
    seen.add((hexb, mn))
    for t in range(trials):
        regs = [DATA + random.randrange(0x100, DLEN//2, 4) if (k in (3,4,5,6,7) or random.random() < .5) else random.getrandbits(32) for k in range(8)]
        fl = random.getrandbits(12) & 0x8d5
        cpu = CPU(); cpu.r[:] = regs; cpu.eip = addr; cpu.flags = fl; cpu.mem = C.addressof(mine)
        for r, v in zip(REGS, regs): uc.reg_write(r, v)
        uc.reg_write(UC_X86_REG_EFLAGS, fl | 2); writes.clear()
        try: uc.emu_start(addr, 0, count=1)
        except UcError:
            for a in writes:
                if a < SIZE: uc.mem_write(a, bytes([mine[a]]))
            faults += 1; continue
        if any(a < DATA or a >= DATA+DLEN for a in writes):   # keep the image pristine
            for a in writes: uc.mem_write(a, bytes([mine[a]]))
            faults += 1; continue
        if so.step(C.byref(cpu)) != 1: raise SystemExit(f'not lifted at {addr:#x}')
        got_fl = cpu.flags; want_fl = uc.reg_read(UC_X86_REG_EFLAGS)
        mask = 0x8c5  # CF PF ZF SF OF
        op = mn.split()[0]
        if op in ('shl','shr','sar'): mask &= ~0x800 if not mn else 0xffffffff
        if op in ('shl','shr','sar'): mask = 0xc5      # OF undefined for counts above 1
        if op == 'imul': mask = 0x801                  # only CF and OF defined
        want = [uc.reg_read(r) for r in REGS]; weip = uc.reg_read(UC_X86_REG_EIP)
        memdiff = any(mine[a] != uc.mem_read(a, 1)[0] for a in set(writes) | set(cpu.wlog[:cpu.nw]))
        tested += 1
        if list(cpu.r) != want or cpu.eip != weip or (got_fl ^ want_fl) & mask or memdiff:
            fails += 1
            failed_ops.setdefault(op, []).append((hexb, [f'{a:x}/{b:x}' for a, b in zip(cpu.r, want) if a != b], hex((got_fl ^ want_fl) & mask), memdiff))
        for a in set(writes) | set(cpu.wlog[:cpu.nw]):        # restore both memories
            orig = noise[a-DATA] if DATA <= a < DATA+DLEN else 0
            mine[a] = orig; uc.mem_write(a, bytes([orig]))
print(f'encodings {len(seen)}; trials compared {tested}, failed {fails}, skipped (faults) {faults}')
for k, v in failed_ops.items(): print(' ', k, len(v), v[0])
