#!/usr/bin/env python3
"""Layout tests for the pass loader. Runs without Microsoft files in the repo.
usage: TOOLSET=/path/vc15 TOOLSET_C7=/path/c700 python3 -I recomp/test_pe_layout.py"""
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from earlype import load

VC = os.environ.get('TOOLSET', 'toolset') + '/BIN'
C7 = os.environ.get('TOOLSET_C7')
fails = 0

def check(cond, msg):
    global fails
    print(('ok   ' if cond else 'FAIL ') + msg)
    fails += not cond

def pe_facts(path):
    d = open(path, 'rb').read(); h = struct.unpack_from('<I', d, 0x3c)[0]
    nsec, = struct.unpack_from('<H', d, h + 6); optsz, = struct.unpack_from('<H', d, h + 20)
    magic, = struct.unpack_from('<H', d, h + 24)
    entry, base = struct.unpack_from('<II', d, h + 24 + 16)[0], struct.unpack_from('<I', d, h + 24 + 28)[0]
    return nsec, optsz, magic, entry, base

for n in ('CL', 'C13216', 'C1XX3216', 'C23216', 'C33216'):
    p = f'{VC}/{n}.EXE'
    if not os.path.exists(p): check(False, f'{n}.EXE present in {VC}'); continue
    nsec, optsz, magic, entry, base = pe_facts(p)
    check(optsz == 0xe0 and magic == 0x10b, f'{n}: standard PE32 optional header (size {optsz:#x})')
    _, le, lb, secs, img = load(p)
    check(le == entry and lb == base, f'{n}: entry {entry:#x} and base {base:#x} read from the standard header')
    check(len(secs) == nsec, f'{n}: {nsec} section records read from the section table')
    check(any(r <= entry < r + v for r, v, *_ in secs), f'{n}: entry point lies inside a code section')

# Uninitialised data (.bss, raw pointer 0) must load as zeros, not as file bytes from offset 0
_, _, _, bsecs, bimg = load(f'{VC}/CL.EXE')
bss = [x for x in bsecs if x[2] == 0 and x[1]]
check(bool(bss) and all(not any(bimg[r:r + min(v, rs)]) for r, v, o, rs, f in bss), 'CL: .bss (raw pointer 0) loads as zeros')

# Imports by name (standard PE import directory); counts from the import directories of the five passes
from earlype import std_imports
for n, want in (('CL', 41), ('C13216', 40), ('C1XX3216', 40), ('C23216', 23), ('C33216', 24)):
    got = std_imports(f'{VC}/{n}.EXE')
    check(len(got) == want and all(d.upper().startswith('KERNEL32') for d, _, _ in got), f'{n}: {len(got)} KERNEL32 imports by name (expected {want})')
check(any(nm == 'CreateFileA' for _, _, nm in std_imports(f'{VC}/CL.EXE')), 'CL imports CreateFileA by name')

# Table generator: each standard PE pass gets one import slot per KERNEL32 name, and 51 distinct exports
import subprocess, tempfile
tmp = tempfile.mkdtemp(prefix='tables-')
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'native', 'gen_tables.py'), os.environ.get('TOOLSET', 'toolset'), f'{tmp}/tables.c'], check=True)
tab = open(f'{tmp}/tables.c').read()
check('const int nexports = 52;' in tab, 'gen_tables emits 52 named KERNEL32 exports for the VC passes')
check('step_Q23' in tab, 'VC 1.5 Q23.EXE (standard PE32) is a 32-bit pass in the tables')
check(tab.count('{') > 0 and '_CreateFileA@28' in tab, 'exports carry stdcall decorations (_CreateFileA@28)')

if C7:
    _, e, b, secs, img = load(f'{C7}/BIN/CL.EXE')   # pre-release layout: values recorded before the change
    check((e, b) == (0x15500, 0x400000), f'C 7.0 CL.EXE entry/base unchanged ({e:#x}, {b:#x})')
    check([s[0] for s in secs] == [0x10000, 0x20000], 'C 7.0 CL.EXE section RVAs unchanged')

print('failures:', fails)
sys.exit(1 if fails else 0)
