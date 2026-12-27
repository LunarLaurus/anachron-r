#!/usr/bin/env python3
"""Jobs for Borland C++ 3.1's 16-bit TLINK: seeded C programs in five memory models, C++ and Windows examples of the
install, .COM and overlaid programs, DLLs and the error cases. The objects are made by your own original BCC.EXE under
DOSBox, once. usage: tlink16_jobs.py OUT BC31 [--random N] [--seed S]   (BC31 holds bin, include, lib and examples;
env DOSBOX). The install the jobs run against holds BIN/TLINK.EXE, BIN/DPMILOAD.EXE, BIN/DPMI16BI.OVL and LIB."""
import argparse, os, random, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/../../recomp')
from msc6_progen import program

a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('bc'); a.add_argument('--random', type=int, default=8); a.add_argument('--seed', type=int, default=1)
o = a.parse_args()
out, bc = os.path.abspath(o.out), os.path.abspath(o.bc)
box = os.environ.get('DOSBOX') or shutil.which('dosbox') or sys.exit('set DOSBOX')
src = tempfile.mkdtemp(prefix='tlink16')

def find(folder, name):
    """the file in a folder of the install, whatever its case"""
    for base in os.listdir(bc):
        if base.lower() == folder:
            for f in os.listdir(f'{bc}/{base}'):
                if f.lower() == name.lower(): return f'{bc}/{base}/{f}'
    return None

builds = []                                     # DOS command lines, run in one DOSBox
def source(name, text, flags):
    with open(f'{src}/{name}', 'w', newline='\r\n') as f: f.write(text)
    builds.append(f'C:\\BIN\\BCC.EXE -c -IC:\\INCLUDE {flags} {name} > {name.split(".")[0]}.LOG')

r = random.Random(o.seed)
MODELS = 'smlch'
for m in MODELS:
    for k in range(o.random):
        text = program(random.Random(o.seed * 1000 + MODELS.index(m) * 100 + k)) + '\nint main() { return 0; }\n'
        source(f'{m.upper()}{k}.C', text, f'-m{m}' + (' -v' if k % 4 == 3 else '') + (' -y' if k % 8 == 5 else ''))
# several objects that call each other, sizes chosen by the seed
for m in MODELS:
    n = r.randrange(5, 60)
    source(f'{m.upper()}MAIN.C', f'int sum(int*,int);int fib(int);\nstatic int v[{n}];\nint main(){{int i;for(i=0;i<{n};i++)v[i]=fib(i%12);return sum(v,{n});}}\n', f'-m{m}')
    source(f'{m.upper()}SUM.C', 'int sum(int*p,int n){int s=0;while(n--)s+=*p++;return s;}\n', f'-m{m} -O2')
    source(f'{m.upper()}FIB.C', 'int fib(int n){return n<2?n:fib(n-1)+fib(n-2);}\n', f'-m{m} -v')
# a .COM program, an overlaid one and a DLL
source('TINY.C', f'#include <stdio.h>\nint main(){{printf("%d\\n",{r.randrange(1000)});return 0;}}\n', '-mt')
source('OMAIN.C', 'int far one(int);int far two(int);\nint main(){return one(1)+two(2);}\n', '-mm -Y')
source('OONE.C', f'int far one(int a){{return a*{r.randrange(2, 99)};}}\n', '-mm -Yo')
source('OTWO.C', f'int far two(int a){{return a+{r.randrange(2, 99)};}}\n', '-mm -Yo')
source('DLL.C', f'#include <windows.h>\nint FAR PASCAL LibMain(HINSTANCE h,WORD d,WORD s,LPSTR c){{return 1;}}\n'
                f'int FAR PASCAL _export Add(int a){{return a+{r.randrange(2, 999)};}}\nint FAR PASCAL WEP(int x){{return 1;}}\n', '-ml -WD')
# the install's own examples
examples = []
for name, flags in (('HELLO.C', '-ms'), ('BARCHART.C', '-ml'), ('GETOPT.C', '-mm'), ('GREP2MSG.C', '-ms'), ('RC2MSG.C', '-mc'),
                    ('TASM2MSG.C', '-ml -v'), ('IMPL2MSG.C', '-mh'), ('MYMAIN.CPP', '-ml'), ('MYFUNCS.CPP', '-ml'),
                    ('VPOINT.CPP', '-ms -v'), ('VCIRC.CPP', '-ms -v'), ('LIST2.CPP', '-mm'), ('DEF2.CPP', '-mm')):
    path = find('examples', name)
    if not path: continue
    shutil.copy(path, f'{src}/{name}'); examples.append(name.split('.')[0])
    for h in os.listdir(os.path.dirname(path)):
        if h.upper().endswith(('.H', '.HPP')): shutil.copy(f'{os.path.dirname(path)}/{h}', f'{src}/{h.upper()}')
    builds.append(f'C:\\BIN\\BCC.EXE -c -IC:\\INCLUDE -I. {flags} {name} > {name.split(".")[0]}.LOG')
open(f'{src}/B.BAT', 'w', newline='\r\n').write('@echo off\n' + '\n'.join(builds) + '\necho x > DONE\n')
open(f'{src}/box.conf', 'w').write(f'[sdl]\noutput=surface\n[dosbox]\nmemsize=32\n[cpu]\ncore=normal\ncycles=max\n'
                                   f'[autoexec]\nmount c {bc}\nmount d {src}\nd:\ncall B.BAT\nexit\n')
subprocess.run([box, '-conf', f'{src}/box.conf', '-exit'], env=dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'),
               capture_output=True, timeout=60 + 20 * len(builds))
if not os.path.exists(f'{src}/DONE'): sys.exit('the compiles did not finish')
made = {f[:-4].upper(): f'{src}/{f}' for f in os.listdir(src) if f.upper().endswith('.OBJ')}

cases = []                                      # (files the job needs, response text, plain arguments or None)
def lib(*names): return '+'.join(f'C:\\LIB\\{n}' for n in names)
def case(objs, exe, mapf, libs, opts='', deffile='', extra=(), start=None):
    missing = [x for x in objs if x not in made]
    if missing:
        for x in missing:
            log = f'{src}/{x}.LOG'
            print('no object for', x, [l for l in open(log, errors='replace').read().split('\n') if 'rror' in l][:2] if os.path.exists(log) else '')
        return
    first = f'C:\\LIB\\{start} ' if start else ''
    text = f'{opts} {first}' + '+\r\n'.join(x + '.OBJ' for x in objs) + f'\r\n{exe}\r\n{mapf}\r\n{libs}\r\n{deffile}\r\n'
    cases.append((list(objs), text, None, list(extra)))

def dos(m): return lib(f'EMU.LIB', f'MATH{m.upper()}.LIB', f'C{m.upper()}.LIB')
OPTS = ['/x', '/m', '/s', '/s /l', '/v /m', '/c /m', '/m /d /i', '/l /n /3', '/P /m', '/P=8192 /x', '/C /m', '']
k = o.seed
for m in MODELS:
    for i in range(o.random):
        name = f'{m.upper()}{i}'
        case([name], name + '.EXE', name, dos(m), OPTS[k % len(OPTS)], start=f'C0{m.upper()}.OBJ'); k += 5
    M = m.upper()
    for opts in ('/m', '/s /v', '/l /m /c', '/P /s /d'):
        case([M + 'MAIN', M + 'SUM', M + 'FIB'], M + 'M.EXE', M + 'M', dos(m), opts, start=f'C0{M}.OBJ')
# .COM, /t and /Tdc
for opts in ('/t /m', '/Tdc /s', '/t /x /l'):
    case(['TINY'], 'TINY.COM', 'TINY', lib('CS.LIB'), opts, start='C0T.OBJ')
# overlays
for opts in ('/m', '/s /v', '/l'):
    if all(x in made for x in ('OMAIN', 'OONE', 'OTWO')):
        cases.append((['OMAIN', 'OONE', 'OTWO'], f'{opts} C:\\LIB\\C0M.OBJ OMAIN.OBJ /o OONE.OBJ OTWO.OBJ /o-\r\nOVL.EXE\r\nOVL\r\n'
                      + lib('OVERLAY.LIB', 'EMU.LIB', 'MATHM.LIB', 'CM.LIB') + '\r\n\r\n', None, []))
# Windows DLLs, with and without a module definition file
DEF = 'LIBRARY TEST\r\nEXETYPE WINDOWS\r\nCODE PRELOAD MOVEABLE DISCARDABLE\r\nDATA PRELOAD MOVEABLE SINGLE\r\nHEAPSIZE 1024\r\n'
for opts, deffile in (('/Twd /m', ''), ('/Twd /s /v', 'T.DEF'), ('/Twd /c /n', 'T.DEF'), ('/Twd /m /x /A:16', '')):
    case(['DLL'], 'T.DLL', 'T', lib('IMPORT.LIB', 'MATHWL.LIB', 'CWL.LIB'), opts, deffile, [('T.DEF', DEF)] if deffile else [], start='C0DL.OBJ')
# the examples: C and C++ programs of one or two objects
MODEL_OF = {'HELLO': 's', 'BARCHART': 'l', 'GETOPT': 'm', 'GREP2MSG': 's', 'RC2MSG': 'c', 'TASM2MSG': 'l', 'IMPL2MSG': 'h', 'MYMAIN': 'l',
            'VPOINT': 's', 'VCIRC': 's', 'LIST2': 'm', 'DEF2': 'm'}
GROUPS = [['HELLO'], ['BARCHART'], ['GETOPT'], ['GREP2MSG'], ['RC2MSG'], ['TASM2MSG'], ['IMPL2MSG'], ['MYMAIN', 'MYFUNCS'],
          ['VCIRC', 'VPOINT'], ['LIST2'], ['DEF2']]
for i, group in enumerate(GROUPS):
    m = MODEL_OF[group[0]]
    extra_lib = ('GRAPHICS.LIB',) if group[0] == 'BARCHART' else ()
    case(group, group[0] + '.EXE', group[0], lib(*extra_lib, 'EMU.LIB', f'MATH{m.upper()}.LIB', f'C{m.upper()}.LIB'),
         OPTS[(i + o.seed) % len(OPTS)], start=f'C0{m.upper()}.OBJ')
# errors: a missing object, a missing library, unresolved symbols, mixed models, no stack, a file that is no object
case(['SMAIN'], 'E1.EXE', 'E1', dos('s'), '/m', start='C0S.OBJ')
case(['SMAIN', 'SSUM', 'SFIB'], 'E2.EXE', 'E2', 'NOSUCH.LIB', '', start='C0S.OBJ')
case(['SSUM'], 'E3.EXE', 'E3', '', '/m')
case(['SMAIN', 'LSUM', 'LFIB'], 'E4.EXE', 'E4', dos('s'), '', start='C0S.OBJ')
case(['S0'], 'E5.EXE', 'E5', dos('l'), '/s', start='C0L.OBJ')
cases.append((['SSUM'], 'SSUM.OBJ NOSUCH.OBJ\r\nE6.EXE\r\n\r\n\r\n\r\n', None, []))
cases.append(([], 'JUNK.OBJ\r\nE7.EXE\r\n\r\n\r\n\r\n', None, [('JUNK.OBJ', 'not an object file ' * 20)]))
cases.append((['SSUM'], None, '/q /zz SSUM.OBJ', []))
cases.append(([], None, '', []))

for n, (objs, text, args, extra) in enumerate(cases):
    job = f'{out}/C{n:03d}'; os.makedirs(job)
    for x in objs: shutil.copy(made[x], f'{job}/{x}.OBJ')
    for name, content in extra: open(f'{job}/{name}', 'wb').write(content.encode())
    if args is None: open(f'{job}/R.RSP', 'wb').write(text.encode()); args = '@R.RSP'
    open(f'{job}/ARGS', 'w').write(args + '\n')
shutil.rmtree(src)
print(f'{len(cases)} jobs in {out}')
