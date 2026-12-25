#!/usr/bin/env python3
"""Identify a DOS MZ, Win16 NE or Win32 PE image and print its header facts.

Usage: exeinfo.py FILE

Read-only. Prints the format, linker version, segments or sections, and imports
where the format exposes them. Linker versions are per-linker-build stamps: the
same major.minor can appear in several toolchain releases, so treat them as
evidence, not proof.
"""
import struct, sys, time

def u16(d, o): return struct.unpack_from('<H', d, o)[0]
def u32(d, o): return struct.unpack_from('<I', d, o)[0]

def cstr(d, off):
    n = d[off]; return d[off+1:off+1+n].decode('latin-1', 'replace')

def mz(d):
    cp = u16(d, 4); cblp = u16(d, 2); relocs = u16(d, 6); hdr = u16(d, 8)
    ne = u32(d, 0x3C)
    ovl = u16(d, 0x1A)
    print("format: MZ (DOS)  pages=%d last_bytes=%d relocs=%d hdr_paras=%d overlay_num=%d" % (cp, cblp, relocs, hdr, ovl))
    if ne + 2 <= len(d) and d[ne:ne+2] in (b'NE', b'PE'):
        return ne
    return None

def ne(d, o):
    print("format: NE (Win16/OS2)  at 0x%X" % o)
    maj, mnr = d[o+2], d[o+3]
    segcount, modrefs = u16(d, o+0x1C), u16(d, o+0x1E)
    segtab, modreftab, impnametab = u16(d, o+0x22), u16(d, o+0x28), u16(d, o+0x2A)
    align = u16(d, o+0x32); ostarget = d[o+0x36]
    print("linker version: %d.%02d   target_os=%d (1=OS/2, 2=Windows)" % (maj, mnr, ostarget))
    print("segments=%d  module_refs=%d" % (segcount, modrefs))
    for i in range(segcount):
        sector, length, flags, minalloc = struct.unpack_from('<HHHH', d, o+segtab+i*8)
        fo = (sector << align) if sector else 0
        print("  seg %2d  file=0x%06X len=%6d flags=0x%04X %s%s" % (
              i+1, fo, length, flags, 'DATA' if flags & 1 else 'CODE',
              ' relocs' if flags & 0x0100 else ''))
    mods = [cstr(d, o+impnametab+u16(d, o+modreftab+i*2)) for i in range(modrefs)]
    print("imported modules:", ', '.join(mods) if mods else '(none)')

def pe(d, o):
    print("format: PE (Win32)  at 0x%X" % o)
    machine, nsec, ts = struct.unpack_from('<HHI', d, o+4)
    optsz = u16(d, o+20)
    lmaj, lmin = d[o+24+2], d[o+24+3]
    print("machine=0x%04X sections=%d linker=%d.%d built=%s" % (machine, nsec, lmaj, lmin,
          time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(ts))))
    sec = o + 24 + optsz
    for i in range(nsec):
        name, vsz, vaddr, rawsz, rawptr = struct.unpack_from('<8sIIII', d, sec+i*40)
        print("  %-8s vsize=0x%06X vaddr=0x%06X raw=0x%06X" % (name.rstrip(b'\0').decode('latin-1'), vsz, vaddr, rawsz))

def main(path):
    d = open(path, 'rb').read()
    print("file:", path, "size:", len(d))
    if d[:2] != b'MZ':
        print("not an MZ-family image"); return 1
    o = mz(d)
    if o is None:
        print("plain MZ (no NE/PE header)")
    elif d[o:o+2] == b'NE':
        ne(d, o)
    elif d[o:o+2] == b'PE':
        pe(d, o)
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
