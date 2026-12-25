#!/usr/bin/env python3
"""What still runs in the interpreter, by instruction, for one tool and one or more recorded profiles.
usage: interp_report.py TOOL.EXE profile.addr...   (profiles come from running a build with MSC7_PROFILE=dir)"""
import os, sys, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recomp'))
from earlype import load
from gen32 import lift, No
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
d, entry, base, secs, img = load(sys.argv[1])
md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
addrs = sorted({int(x, 16) for p in sys.argv[2:] for x in open(p).read().split()})
cannot, can = collections.Counter(), 0
for a in addrs:
    i = next(md.disasm(bytes(img[a - base:a - base + 16]), a, 1), None)
    try:
        lift(i); can += 1
    except (No, Exception):
        cannot[f'{i.mnemonic} {i.op_str.split(",")[0][:24]}'.split(' ')[0] if i else '?'] += 1
print(f'{len(addrs)} addresses were recorded from the interpreter: {can} are compiled ahead of time by the next build, {sum(cannot.values())} stay interpreted')
if cannot: print('  not liftable:', ', '.join(f'{m} x{n}' for m, n in cannot.most_common()))
