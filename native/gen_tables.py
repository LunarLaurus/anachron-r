#!/usr/bin/env python3
"""Write tables.c: the built passes, their import slots and the export names they call.
usage: gen_tables.py TOOLSET out.c
MS C 7.0 passes import by ordinal from MS32KRNL.DLL. Standard PE passes (VC 1.5) import KERNEL32 by name;
those get synthetic ordinals from VC_BASE up, named with their stdcall decoration (see recomp/kernel32.py)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recomp'))
from imports import imports
from krnl import exports
from earlype import is_standard, std_imports
from kernel32 import decorated

VC_BASE = 0x1000
tool, out = sys.argv[1], sys.argv[2]; names = ['CL', 'C13216', 'C1XX3216', 'C23216', 'C33216']
if os.environ.get('PASS_NAMES'): names = os.environ['PASS_NAMES'].split()     # other vendors' tools, e.g. BCC32
elif os.path.exists(f'{tool}/BIN/Q23.EXE') and is_standard(f'{tool}/BIN/Q23.EXE'): names.append('Q23')   # VC 1.5: 32-bit PE; C 7.0's is 16-bit (dos16)
std = {n: is_standard(f'{tool}/BIN/{n}.EXE') for n in names}
if any(std.values()) and not all(std.values()): sys.exit('mixed pass layouts in one toolset')
vc_names = sorted({nm for n in names for _, _, nm in std_imports(f'{tool}/BIN/{n}.EXE')}) if all(std.values()) else []
vc_ord = {nm: VC_BASE + k for k, nm in enumerate(vc_names)}
ex = {} if all(std.values()) else exports(f'{tool}/BIN/MS32KRNL.DLL'); used = set()
with open(out, 'w') as f:
    f.write('#include "host.h"\n')
    for n in names:
        if std[n]:
            imp = [(slot, vc_ord[nm]) for _, slot, nm in std_imports(f'{tool}/BIN/{n}.EXE')]
        else:
            imp = [(s, v & 0xffff) for s, v, *_ in imports(f'{tool}/BIN/{n}.EXE')[3] if v >> 31]
        used |= {o for _, o in imp}
        f.write(f'int step_{n}(void *); int step_cold_{n}(void *);\nstatic const Import imp_{n}[] = {{' + ','.join(f'{{{s:#x}u,{o}}}' for s, o in imp) + '};\n')
    f.write('const Pass passes[] = {' + ','.join(f'{{"{n}", step_{n}, step_cold_{n}, imp_{n}, (int)(sizeof imp_{n} / sizeof *imp_{n})}}' for n in names) + '};\n')
    f.write(f'const int npasses = {len(names)};\n')
    if all(std.values()):
        used = {vc_ord[nm] for nm in vc_names}
        f.write('const Export exports_[] = {' + ','.join(f'{{{vc_ord[nm]},"{decorated(nm)}"}}' for nm in vc_names) + f'}};\nconst int nexports = {len(used)};\n')
    else:
        f.write('const Export exports_[] = {' + ','.join(f'{{{o},"{ex[o][1]}"}}' for o in sorted(used)) + f'}};\nconst int nexports = {len(used)};\n')
