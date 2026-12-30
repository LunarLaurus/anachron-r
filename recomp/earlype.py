#!/usr/bin/env python3
"""Loader for the pre-release 'PE' layout used by the MS C 7.0 DOSX32 passes.
Layout inferred from the files themselves, not from documentation:
  hdr+0x24 entry RVA, hdr+0x28 image base, hdr+0x2c image size,
  hdr+0xc4 section records of 6 dwords: rva, vsize, file offset, file size, flags, 0"""
import struct, sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

def load(path, at=None):
    """Returns (file bytes, entry RVA, image base, [(rva, vsize, file off, file size, flags)], image bytes).
    Two layouts: the pre-release DOSX32 layout (no optional header) and a standard PE32 image (0xe0 optional header)."""
    d = open(path, 'rb').read()
    h = struct.unpack_from('<I', d, 0x3c)[0]
    assert d[h:h+4] == b'PE\0\0'
    if _standard(d, h):
        d, entry, base, secs, img = _load_standard(d, h)
        if at is not None and at != base: rebase(d, base, at, img); base = at
        return d, entry, base, secs, img
    entry, base, size = struct.unpack_from('<3I', d, h + 0x24)
    secs, p = [], h + 0xc4
    while True:
        rva, vsize, off, rsize, flags, _ = struct.unpack_from('<6I', d, p)
        if not (rva and off and rsize and rva < size and off + rsize <= len(d) and flags & 0x2000): break  # 0x28 record is not a section
        secs.append((rva, vsize, off, rsize, flags)); p += 24
    img = bytearray(size)
    for rva, vsize, off, rsize, _ in secs:
        n = min(rsize, size - rva); img[rva:rva+n] = d[off:off+n]
    return d, entry, base, secs, img

def _standard(d, h):
    """A standard PE32 optional header: 0xe0 bytes, or the 0xa8 bytes of the December 1991 linker."""
    optsz = struct.unpack_from('<H', d, h + 20)[0]
    return struct.unpack_from('<H', d, h + 24)[0] == 0x10b and optsz >= 0xa8

def _load_standard(d, h):
    """Standard PE32: AddressOfEntryPoint, ImageBase and SizeOfImage in the optional header; section table after it."""
    entry, base, size = struct.unpack_from('<I', d, h + 24 + 16)[0], struct.unpack_from('<I', d, h + 24 + 28)[0], struct.unpack_from('<I', d, h + 24 + 56)[0]
    nsec, = struct.unpack_from('<H', d, h + 6)
    so, secs = h + 24 + struct.unpack_from('<H', d, h + 20)[0], []      # usually 0xe0; some are longer
    for i in range(nsec):
        vsize, rva, rsize, off = struct.unpack_from('<4I', d, so + 40 * i + 8)
        flags = struct.unpack_from('<I', d, so + 40 * i + 36)[0]
        secs.append((rva, vsize or rsize, off, rsize, flags))     # Borland 4.0's linker leaves the size in memory 0
    img = bytearray(size)
    for rva, vsize, off, rsize, _ in secs:
        n = min(rsize, vsize or rsize, size - rva)
        if n and off: img[rva:rva+n] = d[off:off+n]        # raw pointer 0 is uninitialised data
    return d, entry, base, secs, img

def rebase(d, base, at, img):
    """apply the relocation table so that the image runs at `at` (the host does the same when it loads the module)"""
    h = struct.unpack_from('<I', d, 0x3c)[0]
    p, size = struct.unpack_from('<2I', d, h + 24 + 96 + 40)
    if not p: raise ValueError('image has no relocations: it cannot be moved')
    end = p + size
    while p + 8 <= end:
        page, n = struct.unpack_from('<2I', img, p)
        if n < 8: break
        for (e,) in struct.iter_unpack('<H', bytes(img[p+8:p+n])):
            if e >> 12 == 3:
                a = page + (e & 0xfff)
                struct.pack_into('<I', img, a, (struct.unpack_from('<I', img, a)[0] + at - base) & 0xffffffff)
        p += n

def export_targets(d, img):
    """RVAs of a PE32 image's exports ([] without an export table)"""
    h = struct.unpack_from('<I', d, 0x3c)[0]
    p, size = struct.unpack_from('<2I', d, h + 24 + 96)
    if not p: return []
    n, funcs = struct.unpack_from('<I', img, p + 20)[0], struct.unpack_from('<I', img, p + 28)[0]
    return [r for r in struct.unpack_from(f'<{n}I', img, funcs) if r and not p <= r < p + size]

def is_standard(path):
    """True for a standard PE32 image (0xe0 optional header), False for the pre-release DOSX32 layout."""
    d = open(path, 'rb').read(); h = struct.unpack_from('<I', d, 0x3c)[0]
    return _standard(d, h)

def std_imports(path):
    """Standard PE import directory: [(dll, IAT slot RVA, name)] for each import by name (ordinals as '#n')."""
    d, entry, base, secs, img = load(path)
    h = struct.unpack_from('<I', d, 0x3c)[0]
    p = struct.unpack_from('<I', d, h + 24 + 96 + 8)[0]          # data directory 1 (import table): RVA
    out = []
    while True:
        oril, _, _, nm, ft = struct.unpack_from('<5I', img, p)
        if not (oril or nm or ft): break
        dll = bytes(img[nm:nm+64]).split(b'\0')[0].decode()
        k = 0
        while True:
            v = struct.unpack_from('<I', img, (oril or ft) + 4 * k)[0]
            if not v: break
            name = '#%d' % (v & 0xffff) if v & 0x80000000 else bytes(img[v+2:v+66]).split(b'\0')[0].decode()
            out.append((dll, ft + 4 * k, name)); k += 1
        p += 20
    return out

def relocated_targets(d, base, img):
    """RVAs that relocated dwords point at (standard PE32 only; [] without a relocation table)."""
    h = struct.unpack_from('<I', d, 0x3c)[0]
    if not _standard(d, h): return []
    p, size = struct.unpack_from('<2I', d, h + 24 + 96 + 40)          # data directory 5
    # December 1991: 12-byte (site, target, type) records, and the directory's size is their count
    if struct.unpack_from('<H', d, h + 20)[0] < 0xe0 and p and struct.unpack_from('<I', img, p + 8)[0] == 3:
        records = (struct.unpack_from('<3I', img, p + 12 * k) for k in range(size))
        return [target for _, target, kind in records if kind == 3]      # the target is an RVA already
    end, out = p + size, []
    while p and p + 8 <= end:
        page, n = struct.unpack_from('<2I', img, p)
        if n < 8: break
        for (e,) in struct.iter_unpack('<H', bytes(img[p+8:p+n])):
            if e >> 12 == 3: out.append((struct.unpack_from('<I', img, page + (e & 0xfff))[0] - base) & 0xffffffff)
        p += n
    return out

def descend(entry, secs, img, known=()):
    """Recursive descent over direct control flow only. Stops at addresses in `known`, so that walking from thousands
    of seeds (a DLL with 27000 relocations) stays linear instead of re-reading the program from each one."""
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    lo, vs = next(((r, v) for r, v, *_ in secs if r <= entry < r + v), (0, 0))
    if not vs: return {}, set(), 0, 0, 0                     # a seed in no section: the 1991 passes call into data
    todo, seen, funcs, indirect, bad = [entry], {}, {entry}, 0, 0
    while todo:
        a = todo.pop()
        while lo <= a < lo + vs and a not in seen and a not in known:
            i = next(md.disasm(bytes(img[a:a+16]), a, 1), None)
            if i is None: bad += 1; break
            seen[a] = i.size
            m = i.mnemonic
            if m == 'call' or m.startswith('j') or m.startswith('loop'):
                o = i.operands[0]
                if o.type == 2:
                    todo.append(o.imm)
                    if m == 'call': funcs.add(o.imm)
                else: indirect += 1
            if m in ('jmp', 'ret', 'retf', 'iretd', 'int3'): break
            a += i.size
    return seen, funcs, indirect, bad, vs

if __name__ == '__main__':
    for path in sys.argv[1:]:
        d, entry, base, secs, img = load(path)
        print(path.split('/')[-1], 'base', hex(base), 'entry', hex(entry), 'file', hex(len(d)))
        for r, v, o, rs, f in secs: print(f'   rva {r:#x} vsize {v:#x} off {o:#x} size {rs:#x} flags {f:#x}')
        seen, funcs, ind, bad, vs = descend(entry, secs, img)
        print(f'   reached {len(seen)} instrs, {sum(seen.values())}/{vs} code bytes, {len(funcs)} functions, {ind} indirect, {bad} undecodable')
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        print('   entry:', ' ; '.join(f'{i.mnemonic} {i.op_str}' for i in list(md.disasm(bytes(img[entry:entry+24]), entry))[:5]))
