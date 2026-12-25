#!/usr/bin/env python3
"""Jobs for TLINK32: seeded C programs compiled by the original BCC32 or this toolkit's, linked as console and GUI
executables and DLLs, with and without map and debug information, plus error cases.
usage: tlink_jobs.py OUT BCC32 BORLAND [--random N] [--seed S]   (BCC32: the native bcc32 built from the same install)"""
import argparse, os, random, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../../recomp')
from msc6_progen import program
a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('cc'); a.add_argument('borland'); a.add_argument('--random', type=int, default=8); a.add_argument('--seed', type=int, default=1)
o = a.parse_args()
out, cc, bc = (os.path.abspath(x) for x in (o.out, o.cc, o.borland))
src = tempfile.mkdtemp(); env = dict(os.environ, BORLAND=bc, TOOLSET=bc)
def compile_(name, text, flags=''):
    open(f'{src}/{name}.c', 'w').write(text)
    r = subprocess.run([cc, '-c', '-W', '-IC:\\INCLUDE', *flags.split(), f'{name}.c'], cwd=src, env=env, capture_output=True, timeout=600)
    found = [f for f in os.listdir(src) if f.lower() == name.lower() + '.obj']
    if not found: return None
    return found[0]
def lib(name): return next(f for f in os.listdir(bc + '/LIB') if f.upper() == name)
jobs = []
def job(objs, args_fmt, extra=()):
    n = f'T{len(jobs):03d}'; d = f'{out}/{n}'; os.makedirs(d); jobs.append(n)
    for f in objs: shutil.copy(f'{src}/{f}', d)
    for name, text in extra: open(f'{d}/{name}', 'w', newline='\r\n').write(text)
    open(d + '/ARGS', 'w').write(args_fmt.replace('{n}', n) + '\n')
c0, c0d, imp, rtl = lib('C0X32.OBJ'), lib('C0D32.OBJ'), lib('IMPORT32.LIB'), lib('CW32.LIB')
start = f'-c -LC:\\LIB '
for k in range(o.random):
    text = re.sub(r'\b(__far|__near|__huge|__pascal|far|near|huge|pascal|cdecl|_fastcall)\b', '', program(random.Random(o.seed * 1000 + k)))   # a flat-model compiler
    if 'main(' not in text: text += 'int main() { return 0; }\n'
    obj = compile_(f'R{k}', text, '-v' if k % 4 == 3 else '')
    if not obj: print(f'R{k} does not compile with Borland; skipped'); continue
    opts = ['-Tpe -ap', '-Tpe -ap -m', '-Tpe -ap -s', '-Tpe -aa', '-Tpe -ap -v', '-Tpe -ap -x', '-Tpe -ap -M', '-Tpe -ap -A:4096'][k % 8]
    job([obj], f'{start}{opts} C:\\LIB\\{c0}+{obj},{{n}}.exe,{{n}}.map,{imp}+{rtl}')
m = compile_('MAIN', '#include <stdio.h>\nint sum(int*,int); int fib(int);\nstatic int v[50];\nint main(){int i;for(i=0;i<50;i++)v[i]=fib(i%12);printf("%d\\n",sum(v,50));return 0;}\n')
s1 = compile_('SUM', 'int sum(int*p,int n){int s=0;while(n--)s+=*p++;return s;}\n', '-O2')
f1 = compile_('FIB', 'int fib(int n){return n<2?n:fib(n-1)+fib(n-2);}\n', '-O1')
for opts in ('-Tpe -ap', '-Tpe -ap -s -m', '-Tpe -ap -v -s'): job([m, s1, f1], f'{start}{opts} C:\\LIB\\{c0}+{m}+{s1}+{f1},{{n}}.exe,{{n}}.map,{imp}+{rtl}')
dll = compile_('DLL', '#include <windows.h>\nint __export twice(int a){return a*2;}\nBOOL WINAPI DllEntryPoint(HINSTANCE h,DWORD r,LPVOID p){return 1;}\n')
job([dll], f'{start}-Tpd C:\\LIB\\{c0d}+{dll},{{n}}.dll,{{n}}.map,{imp}+{rtl}')
job([dll], f'{start}-Tpd C:\\LIB\\{c0d}+{dll},{{n}}.dll,{{n}}.map,{imp}+{rtl},D.def', [('D.def', 'LIBRARY T\nEXPORTS\n  _twice @3\n')])
job([m], f'{start}-Tpe C:\\LIB\\{c0}+{m},{{n}}.exe,,{imp}+{rtl}')          # unresolved externals
job([m], f'{start}-Tpe NOSUCH.obj,{{n}}.exe')
if not (m and s1 and f1 and dll): sys.exit('the fixed test sources do not compile: check BCC32 and BORLAND')
shutil.rmtree(src)
print(f'{len(jobs)} jobs in {out}')
