#!/usr/bin/env python3
"""Match DOSBox protected-mode coverage to a pass. Prints and returns executed RVAs.
usage: covermap.py PASS.EXE cover.txt"""
import sys
from collections import Counter
from earlype import load

def executed(path, cover):
    _, entry, base, secs, img = load(path)
    lo, vs = next((r, v) for r, v, *_ in secs if r <= entry < r+v)
    code = bytes(img[lo:lo+vs])
    rows = [(int(a, 16), bytes.fromhex(b)) for t, _, a, b in (l.split() for l in open(cover) if l.startswith('P '))]
    votes = Counter()
    for eip, b in rows:                       # find the load delta from uniquely located byte strings
        i = code.find(b)
        if i >= 0 and code.find(b, i+1) < 0: votes[eip - (lo+i)] += 1
    if not votes: return None, set()
    delta, n = votes.most_common(1)[0]
    if n < 20: return None, set()
    # 5 bytes of agreement: relocated operands later in the window may legitimately differ
    return delta, {eip-delta for eip, b in rows if lo <= eip-delta < lo+vs and img[eip-delta:eip-delta+5] == b[:5]}

if __name__ == '__main__':
    d, hits = executed(*sys.argv[1:3])
    print(sys.argv[1].split('/')[-1], 'load delta', d if d is None else hex(d), 'executed instructions matched', len(hits))
