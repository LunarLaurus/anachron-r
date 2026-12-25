#!/usr/bin/env python3
"""Read Intel/Microsoft OMF object (.OBJ) files: records, translator, segments, names.

Usage: omf.py FILE.OBJ [--records]

Reports the translator COMENT (the compiler or assembler identity), module name,
LNAMES, SEGDEF, EXTDEF and PUBDEF counts, and a record-type histogram. Works on
one file at a time and does not execute anything.
"""
import struct, sys, collections

RTYPES = {
    0x80: "THEADR", 0x82: "LHEADR", 0x88: "COMENT", 0x8A: "MODEND", 0x8B: "MODEND32",
    0x8C: "EXTDEF", 0x8E: "TYPDEF", 0x90: "PUBDEF", 0x91: "PUBDEF32", 0x94: "LINNUM",
    0x96: "LNAMES", 0x98: "SEGDEF", 0x99: "SEGDEF32", 0x9A: "GRPDEF", 0x9C: "FIXUPP",
    0xA0: "LEDATA", 0xA1: "LEDATA32", 0xA2: "LIDATA", 0xA3: "LIDATA32",
    0xB0: "COMDEF", 0xB2: "BAKPAT", 0xB4: "LEXTDEF", 0xB6: "LPUBDEF", 0xB8: "LCOMDEF",
    0xBC: "CEXTDEF", 0xC2: "COMDAT", 0xC3: "COMDAT32", 0xC4: "LINSYM", 0xC6: "ALIAS",
    0xC8: "NAMEDEF",
}

def records(data):
    """Yield (type, payload) for each OMF record. Payload excludes the checksum byte."""
    i = 0
    while i + 3 <= len(data):
        rtype = data[i]
        length = struct.unpack_from('<H', data, i + 1)[0]
        body = data[i + 3:i + 3 + length]
        if len(body) != length:
            raise ValueError("truncated record at 0x%X" % i)
        yield rtype, body[:-1]  # last byte is the checksum
        i += 3 + length

def pstr(b, off):
    n = b[off]
    return b[off + 1:off + 1 + n].decode('latin-1', 'replace'), off + 1 + n

def main(path, show_records=False):
    data = open(path, 'rb').read()
    hist = collections.Counter()
    translators, comments, module, lnames, segs, exts, pubs = [], [], None, [], [], 0, 0
    print("file:", path, "size:", len(data))
    for rtype, body in records(data):
        name = RTYPES.get(rtype, "0x%02X" % rtype)
        hist[name] += 1
        if show_records:
            print("  %-8s %5d bytes" % (name, len(body)))
        if rtype in (0x80, 0x82):
            module, _ = pstr(body, 0)
        elif rtype == 0x88:  # COMENT: attr byte, class byte, then text
            attr, cls = body[0], body[1]
            text = body[2:]
            if cls == 0x00:   # translator comment
                translators.append(text.decode('latin-1', 'replace').rstrip('\x00'))
            comments.append((cls, text.decode('latin-1', 'replace')))
        elif rtype == 0x96:  # LNAMES
            off = 0
            while off < len(body):
                s, off = pstr(body, off)
                lnames.append(s)
        elif rtype in (0x98, 0x99):  # SEGDEF
            segs.append(body[:8].hex())
        elif rtype == 0x8C:  # EXTDEF
            off = 0
            while off < len(body):
                s, off = pstr(body, off)
                off += 1  # type index
                exts += 1
        elif rtype == 0x90:  # PUBDEF
            pubs += 1
    print("module:", module)
    print("translator COMENT:", translators or "(none found)")
    print("LNAMES:", len(lnames), "  SEGDEF:", len(segs), "  EXTDEF names:", exts, "  PUBDEF records:", pubs)
    print("record histogram:", dict(hist))
    if show_records:
        for cls, text in comments:
            printable = ''.join(c if 32 <= ord(c) < 127 else '.' for c in text)
            print("  COMENT class 0x%02X: %s" % (cls, printable))

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    main(sys.argv[1], "--records" in sys.argv)
