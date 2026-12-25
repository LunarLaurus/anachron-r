#!/usr/bin/env python3
"""Jobs for the linker: seeded C programs in three memory models, several objects, Windows NE with a .DEF, /CO and the
error cases. usage: link_jobs.py OUT CC TOOLSET [--random N] [--seed S]   (CC: this toolkit's native msc7)"""
import argparse, os, random, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/../../recomp')
from msc6_progen import program
a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('cc'); a.add_argument('toolset'); a.add_argument('--random', type=int, default=8); a.add_argument('--seed', type=int, default=1)
o = a.parse_args()
out, cc, tool = (os.path.abspath(x) for x in (o.out, o.cc, o.toolset))
src = tempfile.mkdtemp(); env = dict(os.environ, TOOLSET=tool)
def compile_(name, text, flags):
    open(f'{src}/{name}.C', 'w', newline='\r\n').write(text)
    r = subprocess.run([cc, '/c', *flags.split(), f'{name}.C'], cwd=src, env=env, capture_output=True, timeout=600)
    if not os.path.exists(f'{src}/{name}.OBJ'): sys.exit(f'cannot compile {name}: {r.stdout[-400:]!r}')

LIBS = {'S': 'SLIBCR+SLIBFP+LIBH+EM', 'M': 'MLIBCR+MLIBFP+LIBH+EM', 'L': 'LLIBCR+LLIBFP+LIBH+EM'}
cases = []                                                    # (name, response-file text)
def case(objs, libs, opts='', deffile=''):
    n = f'C{len(cases):03d}'
    cases.append((n, f'{objs} {opts}\r\n{n}.EXE\r\n{n}.MAP\r\n{libs}\r\n{deffile};\r\n'))

# DOS programs: each memory model, the usual switches
for m in 'SML':
    for k in range(o.random):
        name = f'{m}{k}'
        text = program(random.Random(o.seed * 1000 + k))
        if 'main(' not in text: text += 'int main() { return 0; }\n'
        compile_(name, text, f'/A{m}' + (' /Zi' if k % 4 == 3 else ''))
        opts = ['/NOD', '/NOD /MAP', '/NOD /MAP /LI', '/NOD /EXEPACK', '/NOD /ST:8192 /MAP', '/NOD /PACKC /F', '/NOD /SEG:256 /CO', '/NOD /INF'][k % 8]
        case(name, LIBS[m], opts)
# several objects, near and far calls between them
for m in 'SML':
    compile_(f'{m}MAIN', 'int sum(int*,int);int fib(int);\nstatic int v[50];\nint main(){int i;for(i=0;i<50;i++)v[i]=fib(i%12);return sum(v,50);}\n', f'/A{m}')
    compile_(f'{m}SUM', 'int sum(int*p,int n){int s=0;while(n--)s+=*p++;return s;}\n', f'/A{m} /Ox')
    compile_(f'{m}FIB', 'int fib(int n){return n<2?n:fib(n-1)+fib(n-2);}\n', f'/A{m} /Os')
    for opts in ('/NOD /MAP', '/NOD /MAP /FAR /PACKC', '/NOD /NOE /MAP:FULL'): case(f'{m}MAIN+{m}SUM+{m}FIB', LIBS[m], opts)
# segmented (Windows) executables from a module definition file
compile_('WMAIN', 'int __far __pascal other(int);\nint __far __pascal WndProc(int a){return other(a)+1;}\nint __pascal WinMain(int a,int b,char __far*c,int d){return WndProc(a);}\n', '/AM /Gw')
compile_('WOTHER', 'static char table[300]={1,2,3};\nint __far __pascal other(int a){return table[a]+a;}\n', '/AM /Gw /NT SEG2')
DEFS = {'W1': 'NAME TEST\r\nEXETYPE WINDOWS 3.0\r\nCODE PRELOAD MOVEABLE DISCARDABLE\r\nDATA PRELOAD MOVEABLE MULTIPLE\r\nHEAPSIZE 4096\r\nSTACKSIZE 8192\r\nEXPORTS\r\n WndProc @1\r\n',
        'W2': "LIBRARY TEST\r\nDESCRIPTION 'x'\r\nEXETYPE WINDOWS 3.1\r\nPROTMODE\r\nSEGMENTS\r\n SEG2 MOVEABLE LOADONCALL\r\nEXPORTS\r\n OTHER @2 RESIDENTNAME\r\n"}
for n, text in DEFS.items():
    open(f'{src}/{n}.DEF', 'wb').write(text.encode())
    for opts in ('/NOD /MAP', '/NOD /MAP /AL:16 /PACKC /F', '/NOD /CO'): case('WMAIN+WOTHER', 'MLIBCW', opts, f'{n}.DEF')
# errors
case('SMAIN+SSUM', '', '/NOD /MAP'); case('SMAIN+NOSUCH', LIBS['S'], '/NOD'); case('SSUM', '', '/NOD'); case('SMAIN', 'NOSUCH', '/BATCH')

for n, text in cases:
    job = f'{out}/{n}'; os.makedirs(job, exist_ok=True)
    lines = text.split('\r\n')
    for name in lines[0].split(' ')[0].split('+') + [lines[4].rstrip(';').replace('.DEF', '')]:
        for ext in ('.OBJ', '.DEF'):
            if os.path.exists(f'{src}/{name}{ext}'): shutil.copy(f'{src}/{name}{ext}', job)
    open(f'{job}/{n}.LNK', 'wb').write(text.encode())
    open(f'{job}/ARGS', 'w').write(f'@{n}.LNK\n')
shutil.rmtree(src)
print(f'{len(cases)} jobs in {out}')
