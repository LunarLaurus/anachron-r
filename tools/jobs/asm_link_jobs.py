#!/usr/bin/env python3
"""Jobs for TLINK32 from Turbo Assembler objects: seeded flat-model modules assembled by the recompiled TASM32 and
linked as console and GUI programs and DLLs, with and without map and debug information, plus error cases.
    asm_link_jobs.py OUT TASM32 INSTALL LIBDIR [--count N] [--seed S]
TASM32 is the native build and INSTALL the folder it was built from. LIBDIR holds IMPORT32.LIB: the jobs name it as C:\\LIB, so
the folder given to TLINK32 needs a copy of it in LIB."""
import argparse, os, random, shutil, subprocess, sys, tempfile

a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('tasm'); a.add_argument('install'); a.add_argument('libdir'); a.add_argument('--count', type=int, default=40); a.add_argument('--seed', type=int, default=1)
o = a.parse_args()
tasm, out = os.path.abspath(o.tasm), os.path.abspath(o.out)
imp = next(f for f in os.listdir(o.libdir) if f.upper() == 'IMPORT32.LIB')
toolset = os.path.abspath(o.install)

def module(rng, k, count, entry):
    """module k of count: its own procedures and data, calls and references into the others"""
    L = ['.386', '.model flat', 'locals @@', 'extrn ExitProcess:near', 'extrn MessageBoxA:near', 'extrn GetTickCount:near']
    others = [j for j in range(count) if j != k]
    for j in others: L += [f'extrn f{j}:near', f'extrn v{j}:dword']
    L += [f'public f{k}', f'public v{k}', '.data', f'v{k} dd {rng.randrange(1 << 32)}']
    for n in range(rng.randint(0, 6)):
        L.append(rng.choice([f'd{n} db {rng.randint(1, 3000)} dup ({rng.randrange(256)})', f'd{n} dd offset v{k}, offset f{k}', f'd{n} db "text {n}",0', f'd{n} dq 1.5']))
    for j in others[:2]: L.append(f'p{j} dd offset f{j}, offset v{j}')
    if rng.random() < 0.5: L += ['.data?', f'b{k} db {rng.randint(1, 9000)} dup (?)']
    if rng.random() < 0.3: L += ['.const', f'c{k} dd {k}']
    L += ['.code']
    if entry: L.append('start:')
    L.append(f'f{k} proc')
    for _ in range(rng.randint(1, 30)):
        L.append(' ' + rng.choice([f'mov eax,v{k}', f'add eax,{rng.randrange(1000)}', f'mov v{k},eax', 'call GetTickCount', 'push eax', 'pop ecx',
                                   f'mov edx,offset v{k}', 'xor eax,eax', *[f'call f{j}' for j in others], *[f'add eax,v{j}' for j in others]]))
    if entry: L += [' push 0', ' call ExitProcess']
    L += [' ret', f'f{k} endp']
    L.append('end start' if entry else 'end')
    return L

jobs = 0
for n in range(o.count):
    rng = random.Random(f'link/{o.seed}/{n}')
    count = rng.choice([1, 2, 2, 3, 5])
    dll = n % 5 == 4
    debug = rng.choice(['', '', '/zi', '/zd'])
    src = tempfile.mkdtemp()
    for k in range(count):
        with open(f'{src}/M{k}.ASM', 'w', newline='\r\n') as f: f.write('\n'.join(module(rng, k, count, k == 0)) + '\n')
        r = subprocess.run([tasm, f'/ml {debug} M{k}'], cwd=src, env=dict(os.environ, TOOLSET=toolset, BORLAND=toolset), capture_output=True, timeout=300)
        if r.returncode: sys.exit(f'job {n}: TASM32 failed: {r.stdout.decode(errors="replace")}')
    d = f'{out}/L{n:04d}'; os.makedirs(d); jobs += 1
    objs = sorted(f for f in os.listdir(src) if f.lower().endswith('.obj'))
    for f in objs: shutil.copy(f'{src}/{f}', d)
    names = '+'.join(objs)
    opts = ('-Tpd' if dll else rng.choice(['-Tpe -ap', '-Tpe -aa'])) + rng.choice(['', ' -m', ' -s', ' -x', ' -A:4096', ' -B:0x10000000', ' -c', ' -S:20000'])
    if debug: opts += ' -v'
    lib = f'C:\\LIB\\{imp}'
    if n % 13 == 6: names, lib = objs[0], lib if count > 1 else ''           # unresolved externals
    if n % 17 == 8: names += '+NOSUCH.obj'
    target = f'{{}}.{"dll" if dll else "exe"}'.format(f'L{n:04d}')
    deff = ''
    if dll and rng.random() < 0.5:
        with open(f'{d}/D.def', 'w', newline='\r\n') as f: f.write('LIBRARY T\nEXPORTS\n' + ''.join(f'  f{k} @{k + 3}\n' for k in range(count)))
        deff = ',D.def'
    with open(f'{d}/ARGS', 'w') as f: f.write(f'-c {opts} {names},{target},L{n:04d}.map,{lib}{deff}\n')
    shutil.rmtree(src)
print(f'{jobs} jobs in {out}')
