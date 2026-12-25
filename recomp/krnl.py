#!/usr/bin/env python3
"""Export table of the early-layout MS32KRNL.DLL (layout inferred and cross-checked).
Directory at file 0x200: +0x10 ordinal base, +0x14 slots, +0x18 names,
+0x1c address table, +0x20 name pointers, +0x24 name ordinals (offsets from the directory)."""
import struct, sys
from imports import imports

def exports(path):
    d = open(path, 'rb').read(); D = 0x200
    base, nf, nn, fo, no, oo = struct.unpack_from('<6I', d, D+0x10)
    funcs = struct.unpack_from(f'<{nf}I', d, D+fo)
    idx = struct.unpack_from(f'<{nn}H', d, D+oo)
    ptrs = struct.unpack_from(f'<{nn}I', d, D+no)
    def s(p):
        for off in (D+p, 0x80+p, p):
            e = d.find(b'\0', off); t = d[off:e]
            if d[off-1:off] == b'\0' and t and all(32 < c < 127 for c in t): return t.decode()
    names = {base+i: s(p) for i, p in zip(idx, ptrs)}
    return {base+k: (rva, names.get(base+k)) for k, rva in enumerate(funcs) if rva}

if __name__ == '__main__':
    B = sys.argv[1]; ex = exports(B+'MS32KRNL.DLL')
    print('exports', len(ex), 'named', sum(1 for v in ex.values() if v[1]))
    for n in ('CL', 'C13216', 'C1XX3216', 'C23216', 'C33216'):
        imp = [v & 0xffff for _, v, *_ in imports(B+n+'.EXE')[3] if v >> 31]
        print(f'{n}: {len(imp)} imports, {sum(o in ex for o in imp)} have code, {sum(bool(ex.get(o,(0,None))[1]) for o in imp)} named')
        if n == 'C13216': print('  ', ' '.join(f'{o}:{ex[o][1]}@{ex[o][0]:x}' for o in imp if o in ex))
