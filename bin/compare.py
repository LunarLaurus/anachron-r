#!/usr/bin/env python3
"""Compare two binaries (OBJ, EXE, OVL...) byte for byte, reporting differing ranges.

Usage: compare.py A B [--ignore START:END ...] [--max-ranges N]

--ignore masks a byte range (hex or decimal) in both files before comparing,
for example a timestamp field. Exit status is 0 when equal after masking, else 1.
"""
import argparse, hashlib, sys

def parse_range(s):
    a, _, b = s.partition(':')
    return int(a, 0), int(b, 0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('a'); ap.add_argument('b')
    ap.add_argument('--ignore', action='append', default=[], type=parse_range)
    ap.add_argument('--max-ranges', type=int, default=20)
    args = ap.parse_args()
    A = bytearray(open(args.a, 'rb').read())
    B = bytearray(open(args.b, 'rb').read())
    for s, e in args.ignore:
        for buf in (A, B):
            buf[s:e] = b'\0' * (min(e, len(buf)) - s)
    print("sizes: %d vs %d" % (len(A), len(B)))
    print("sha256 A (masked): " + hashlib.sha256(A).hexdigest())
    print("sha256 B (masked): " + hashlib.sha256(B).hexdigest())
    if A == B:
        print("IDENTICAL (after masking)"); return 0
    # Collect differing runs over the common length, plus any length difference.
    n = min(len(A), len(B)); runs = []; i = 0
    while i < n:
        if A[i] != B[i]:
            j = i
            while j < n and A[j] != B[j]: j += 1
            runs.append((i, j)); i = j
        else:
            i += 1
    total = sum(e - s for s, e in runs)
    print("differing bytes in common range: %d in %d runs" % (total, len(runs)))
    for s, e in runs[:args.max_ranges]:
        print("  0x%06X..0x%06X (%d bytes)  A=%s  B=%s" % (s, e, e - s,
              A[s:min(e, s+8)].hex(), B[s:min(e, s+8)].hex()))
    if len(A) != len(B):
        print("length differs by %d bytes" % (len(A) - len(B)))
    return 1

if __name__ == '__main__':
    sys.exit(main())
