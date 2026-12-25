#!/usr/bin/env python3
"""Find which modules of an OMF .LIB appear inside a linked NE or MZ program.

usage: libmatch.py PROGRAM LIB... [--min N] [--list]

Bytes the linker rewrites (FIXUPP locations, and whole far calls, which LINK may
turn into "nop; push cs; call near") are wildcards. A module code segment counts
only if at least N fixed bytes remain (default 24) and it matches exactly.
"""
import argparse, re, struct

SIZES = {0: 1, 1: 2, 2: 2, 3: 4, 4: 1, 5: 2, 9: 4, 11: 6, 13: 4}

def index(b, i):
    if b[i] & 0x80: return (b[i] & 0x7f) << 8 | b[i+1], i+2
    return b[i], i+1

def modules(data):
    page = struct.unpack_from('<H', data, 1)[0] + 3
    i = page
    while i < len(data) and data[i] != 0xF1:
        name, names, segs, last = '?', [''], [None], None
        threads = [0]*4
        while True:
            t, n = data[i], struct.unpack_from('<H', data, i+1)[0]
            b = data[i+3:i+3+n-1]; i += 3+n
            wide = t & 1
            if t == 0x80: name = b[1:1+b[0]].decode('latin1')
            elif t == 0x96:
                j = 0
                while j < len(b): names.append(b[j+1:j+1+b[j]].decode('latin1')); j += 1+b[j]
            elif t in (0x98, 0x99):
                j = 1 + (3 if b[0] >> 5 == 0 else 0)
                size = struct.unpack_from('<I' if wide else '<H', b, j)[0]; j += 4 if wide else 2
                sn, j = index(b, j); cn, j = index(b, j)
                segs.append({'name': names[sn], 'class': names[cn], 'data': bytearray(size), 'have': bytearray(size), 'mask': set(), 'pubs': []})
                last = None
            elif t in (0x90, 0x91, 0xB6, 0xB7):
                _, j = index(b, 0); sg, j = index(b, j)
                if not sg: j += 2
                while j < len(b):
                    pn = b[j+1:j+1+b[j]].decode('latin1'); j += 1+b[j]
                    off = struct.unpack_from('<I' if wide else '<H', b, j)[0]; j += 4 if wide else 2
                    _, j = index(b, j)
                    if sg: segs[sg]['pubs'].append((off, pn))
            elif t in (0xA0, 0xA1):
                s, j = index(b, 0)
                off = struct.unpack_from('<I' if wide else '<H', b, j)[0]; j += 4 if wide else 2
                segs[s]['data'][off:off+len(b)-j] = b[j:]; segs[s]['have'][off:off+len(b)-j] = b'\1'*(len(b)-j)
                last = (s, off)
            elif t in (0x9C, 0x9D):
                j = 0
                while j < len(b):
                    c = b[j]
                    if not c & 0x80:                       # THREAD
                        j += 1
                        method = (c >> 2) & 7
                        if not (c & 0x40): threads[c & 3] = method
                        if method < 3: _, j = index(b, j)
                        continue
                    loc, off = (c >> 2) & 15, (c & 3) << 8 | b[j+1]
                    fix = b[j+2]; j += 3
                    if not fix & 0x80 and (fix >> 4) & 7 < 3: _, j = index(b, j)
                    if not fix & 0x08: _, j = index(b, j)
                    if not fix & 0x04: j += 4 if wide else 2
                    if last:
                        s, base = last; p = base + off; seg = segs[s]
                        span = range(p, p + SIZES.get(loc, 2))
                        if loc == 3 and 0 < p <= len(seg['data']) and seg['data'][p-1] == 0x9A: span = range(p-1, p+4)
                        seg['mask'].update(span)
            elif t in (0x8A, 0x8B): break
        yield name, segs[1:]
        i = (i + page - 1) // page * page

def code_of(path):
    d = open(path, 'rb').read()
    ne = struct.unpack_from('<I', d, 0x3c)[0]
    if d[ne:ne+2] != b'NE': return [(0, d[struct.unpack_from('<H', d, 8)[0]*16:])]
    count = struct.unpack_from('<H', d, ne+0x1c)[0]; table = ne + struct.unpack_from('<H', d, ne+0x22)[0]
    shift = struct.unpack_from('<H', d, ne+0x32)[0]
    out = []
    for k in range(count):
        sec, ln, flags, _ = struct.unpack_from('<4H', d, table+8*k)
        if not flags & 1: out.append((k+1, d[sec << shift:(sec << shift) + (ln or 65536)]))
    return out

def match(code, lib, minimum):
    for name, segs in modules(open(lib, 'rb').read()):
        for s in segs:
            if not s['class'].upper().endswith('CODE'): continue
            fixed = sum(1 for k in range(len(s['data'])) if s['have'][k] and k not in s['mask'])
            if fixed < minimum: continue
            rx = re.compile(b''.join(b'.' if k in s['mask'] or not s['have'][k] else re.escape(bytes([s['data'][k]]))
                                     for k in range(len(s['data']))), re.S)
            hit = None
            for seg, blob in code:
                m = rx.search(blob)
                if m: hit = (seg, m.start()); break
            yield name, s['name'], len(s['data']), fixed, hit

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('program'); ap.add_argument('libs', nargs='+')
    ap.add_argument('--min', type=int, default=24); ap.add_argument('--list', action='store_true')
    a = ap.parse_args()
    code = code_of(a.program)
    for lib in a.libs:
        r = list(match(code, lib, a.min))
        hits = [x for x in r if x[4]]
        print(f'{lib}: {len(hits)} of {len(r)} code modules found, {sum(x[2] for x in hits)} bytes')
        if a.list:
            for name, seg, size, fixed, hit in hits: print(f'   seg{hit[0]}:{hit[1]:04x} {size:5} {name}')
