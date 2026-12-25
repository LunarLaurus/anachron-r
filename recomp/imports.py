#!/usr/bin/env python3
"""Recover a pass's imports from its thunks (call/jmp dword ptr [slot]). usage: imports.py PASS.EXE"""
import sys, re, struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from earlype import load, descend

def imports(path):
    d, entry, base, secs, img = load(path)
    h = struct.unpack_from('<I', d, 0x3c)[0]
    lo, vs = next((r, v) for r, v, *_ in secs if r <= entry < r+v)
    code = bytes(img[lo:lo+vs])
    slots = {}
    for m in re.finditer(rb'\xff[\x15\x25](....)', code, re.S):
        t = struct.unpack('<I', m.group(1))[0]
        for r in (t-base, t):
            if 0 <= r < len(img)-4: slots.setdefault(r, 0); slots[r] += 1; break
    def name_at(v):
        # entry may be an RVA of (hint, name); try image- and header-relative
        for buf, off in ((img, v), (img, v-base), (d, h+v), (d, v)):
            if 0 <= off < len(buf)-4:
                m = re.match(rb'(..)?(_[A-Za-z]+(@\d+)?)\0', bytes(buf[off:off+64]), re.S)
                if m: return m.group(2).decode()
    out = []
    for s in sorted(slots):
        v = struct.unpack_from('<I', img, s)[0]
        out.append((s, v, slots[s], name_at(v)))
    return d, h, secs, out

def export_names(dll):
    """Early-layout export table: N u16 ordinals, module name, then N names (layout inferred)."""
    d = open(dll, 'rb').read()
    start = d.index(b'MS32KRNL\0_')
    names, p = [], start + 9
    while True:
        m = re.compile(rb'[A-Za-z_][A-Za-z0-9_@]*\0').match(d, p)
        if not m: break
        names.append(m.group()[:-1].decode()); p = m.end()
    ords = struct.unpack_from(f'<{len(names)}H', d, start - 2*len(names))
    return dict(zip(ords, names)), len(names), len(set(ords))

def by_ordinal(path, dll):
    ex = export_names(dll)[0]
    return [(s, v & 0xffff, ex.get(v & 0xffff)) for s, v, *_ in imports(path)[3] if v >> 31]

if __name__ == '__main__' and len(sys.argv) > 2:
    got = by_ordinal(sys.argv[1], sys.argv[2])
    print(sys.argv[1].split('/')[-1], 'imports', len(got), 'resolved', sum(1 for g in got if g[2]))
    print('  ' + ' '.join(g[2] or f'#{g[1]}' for g in got))
elif __name__ == '__main__':
    d, h, secs, out = imports(sys.argv[1])
    print('thunk slots', len(out), 'named', sum(1 for x in out if x[3]))
    for s, v, n, nm in out[:60]: print(f'  slot {s:#x} holds {v:#x} used {n}x {nm or ""}')
    names = [(m.start(), m.group().decode()) for m in re.finditer(rb'_[A-Z][A-Za-z]+@\d+', d)]
    print('name strings in file:', len(names), [(hex(a), n) for a, n in names[:6]])
