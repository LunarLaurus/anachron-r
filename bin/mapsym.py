#!/usr/bin/env python3
"""Read a Microsoft MAPSYM (.SYM) file: yields (segment number, offset, segment name, symbol)."""
import struct, sys

def symbols(path):
    d = open(path, 'rb').read()
    w = lambda o: struct.unpack_from('<H', d, o)[0]
    count, seg = w(10), w(12) * 16
    for _ in range(count):
        nxt, n, table, num = w(seg), w(seg+2), w(seg+4), w(seg+6)
        segname = d[seg+21:seg+21+d[seg+20]].decode('latin1')
        for k in range(n):
            p = seg + w(seg + table + 2*k)
            yield num, w(p), segname, d[p+3:p+3+d[p+2]].decode('latin1')
        seg = nxt * 16
        if not seg: break

if __name__ == '__main__':
    for s, o, sn, name in sorted(symbols(sys.argv[1])): print(f'seg{s}:{o:04x} {sn:14} {name}')
