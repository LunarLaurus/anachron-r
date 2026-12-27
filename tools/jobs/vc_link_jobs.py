#!/usr/bin/env python3
"""Link jobs for the 32-bit Microsoft linkers: seeded C files compiled with a recompiled cl, linked with varied options.
usage: vc_link_jobs.py OUT SEED COUNT CL TOOLSET [debug]    (CL: a built ms-vc-*-r; TOOLSET: the folder with its BIN and INCLUDE)
For Visual C++ 8.0 no link writes a .PDB (that needs a second program, docs/vc8-spike.md): those kinds use /LTCG, /MD,
a .res file and more options instead. With "debug" the objects are made with /Zi or /Z7 and every link that is not
/lib gets /DEBUG, the second ten of each twenty with /INCREMENTAL:NO as well."""
import os, random, shutil, subprocess, sys
out, seed, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
R, TOOLSET = os.path.abspath(sys.argv[4]), os.path.abspath(sys.argv[5])
env = dict(os.environ, TOOLSET=TOOLSET)
rng = random.Random(seed)
vc8 = '8.0' in os.path.basename(R)
debug = sys.argv[6:] == ['debug']
def cl(d, *a):
    r = subprocess.run([R, ' '.join(['/nologo', '/c', *a])], cwd=d, env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stdout + r.stderr)
for i in range(n):
    d = f'{out}/{i:04d}'; os.makedirs(d); kind = i % 10
    k = rng.randint(2, 6); names = [f'm{j}' for j in range(k)]
    for j, m in enumerate(names):
        fn = ''.join(f'int {m}_f{q}(int x) {{ static int s[{rng.randint(1,40)}]; s[0] += x * {rng.randint(1,99)}; return s[0] ^ {rng.randint(0,999)}; }}\nconst char *{m}_s{q} = "text {rng.randint(0,9999)} {m}";\n' for q in range(rng.randint(1, 8)))
        open(f'{d}/{m}.c', 'w').write(fn)
    main = '#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n' + ''.join(f'int {m}_f0(int);\n' for m in names)
    main += 'int main(int c, char **v) { int t = atoi(c > 1 ? v[1] : "3");\n' + ''.join(f' t += {m}_f0(t);\n' for m in names) + f' printf("%d %f\\n", t, t / {rng.randint(2,9)}.0); return (int)strlen(v[0]); }}\n'
    open(f'{d}/main.c', 'w').write(main)
    opt = rng.choice(['/Od', '/O1', '/O2', '/Ox']); extra = ['/Z7'] if kind in (3, 4) else []
    if kind in (5,): extra.append('/Gy')
    if vc8:
        extra = {3: ['/GL'], 4: ['/MD']}.get(kind, ['/Z7'] if kind == 1 else extra)
    if debug: extra = ['/Zi'] if kind in (1, 3, 8) else ['/Z7']
    for m in names + ['main']: cl(d, opt, *extra, f'{m}.c')
    for f in os.listdir(d):
        if f.endswith('.c'): os.remove(f'{d}/{f}')
    objs = ' '.join(f'{m}.obj' for m in ['main'] + names)
    args = {0: f'{objs} /OUT:t.exe', 1: f'{objs} /OUT:t.exe /MAP', 2: f'{objs} /OUT:t.exe /MAP:t.map /OPT:REF /OPT:ICF /SUBSYSTEM:CONSOLE',
            3: f'{objs} /OUT:t.exe /DEBUG', 4: f'{objs} /OUT:t.exe /DEBUG /DEBUGTYPE:BOTH /PDB:t.pdb /MAP',
            5: f'{objs} /OUT:t.exe /OPT:REF /VERBOSE:LIB /INCREMENTAL:NO /FIXED:NO', 6: f'/lib {objs} /OUT:t.lib',
            7: '/DLL /OUT:t.dll ' + objs.replace('main.obj ', '') + ' ' + ' '.join(f'/EXPORT:{m}_f0' for m in names),
            8: f'@link.rsp', 9: f'main.obj /OUT:t.exe'}[kind]
    if vc8 and not debug and kind == 3: args = f'{objs} /OUT:t.exe /LTCG /MAP'
    if vc8 and not debug and kind == 4: args = f'{objs} /OUT:t.exe /MANIFEST /MAP /MAPINFO:EXPORTS /RELEASE'
    if vc8 and kind == 9:
        shutil.copy(f'{TOOLSET}/LIB/libsmanifest.res', d)
        args = f'{objs} libsmanifest.res /OUT:t.exe /MERGE:.CRT=.rdata'
    if debug and vc8: args = args.replace('/DEBUGTYPE:BOTH', '/DEBUGTYPE:CV')     # 8.00 has no COFF symbols to write
    if debug and kind != 6:
        args = ('@link.rsp' if kind == 8 else args) + ' /DEBUG' + (' /INCREMENTAL:NO' if i // 10 % 2 else '')
    if kind == 8: open(f'{d}/link.rsp', 'w').write(f'{objs}\n/OUT:t.exe\n/MERGE:.rdata=.text /ALIGN:4096 /BASE:0x10000000 /STACK:0x20000\n')
    open(f'{d}/ARGS', 'w').write('/nologo ' + args if kind != 6 else args + ' /nologo')
