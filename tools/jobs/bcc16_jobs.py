#!/usr/bin/env python3
"""Jobs for Borland C++ 3.1's 16-bit BCC, compile only unless --link: seeded C programs over the memory models and code options, the
C and C++ examples of your install, and sources with mistakes. usage: bcc16_jobs.py OUT BC31 [--random N] [--seed S] [--link]
--link leaves out -c, so that BCC starts TLINK (the install then holds TLINK.EXE and LIB), and adds programs in two files.
(BC31 holds examples; the install the jobs run against holds BIN/BCC.EXE, DPMILOAD.EXE, DPMI16BI.OVL and INCLUDE)"""
import argparse, os, random, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/../../recomp')
from msc6_progen import program

a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('bc'); a.add_argument('--random', type=int, default=30); a.add_argument('--seed', type=int, default=1); a.add_argument('--link', action='store_true')
o = a.parse_args()
r = random.Random(o.seed)
BASE = '-IC:\\INCLUDE -LC:\\LIB' if o.link else '-c -IC:\\INCLUDE'
OPTS = ['-ms', '-mm -O2', '-mc -v', '-ml -1 -G', '-mh -d', '-ms -S', '-mm -a -f287', '-ml -y -N', '-mt -O1 -Z', '-ms -2 -r-',
        '-ml -3 -O -k-', '-mc -p -K', '-ms -w -b-', '-mm -S -v']
jobs = []                                       # (source name, text or a file to copy, options, headers)
for k in range(o.random):
    jobs.append((f'P{k}.C', program(random.Random(o.seed * 1000 + k)) + ('int main() { return 0; }\n' if o.link else ''), OPTS[(k + o.seed) % len(OPTS)], []))
examples = []
for base, _, files in os.walk(o.bc):
    if 'examples' in base.lower().split(os.sep): examples += [os.path.join(base, f) for f in files if f.upper().endswith(('.C', '.CPP'))]
for path in r.sample(sorted(examples), min(len(examples), o.random)):
    near = [os.path.join(os.path.dirname(path), f) for f in os.listdir(os.path.dirname(path)) if f.upper().endswith(('.H', '.HPP', '.RH'))]
    jobs.append((os.path.basename(path).upper(), path, r.choice(['-ms', '-ml -v', '-mm -O2', '-ml -W', '-ms -S']) + ' -I.', near))
# mistakes, and command lines that compile nothing
jobs.append(('E0.C', 'int main() { return x; }\n', '-ms', []))
jobs.append(('E1.C', 'int f( { ;\n#error stop here\n', '-ml', []))
jobs.append(('E2.CPP', 'class A { private: int x; }; int f(A &a) { return a.x; }\n', '-ms', []))
jobs.append(('E3.C', '#include <nosuch.h>\n', '-ms', []))
jobs.append(('E4.C', 'int f(int a) { int unused; if (a = 1) return; }\n', '-mm -w', []))

if o.link:                                      # the second source rides along as a header, and is named on the command line
    for k in range(max(2, o.random // 5)):
        x, y = r.randrange(1000), r.randrange(1, 100)
        other = f'int scale(int v) {{ return v * {y} + {x}; }}\nlong total(int n) {{ long s = 0; while (n--) s += scale(n); return s; }}\n'
        main = f'#include <stdio.h>\nlong total(int);\nint main() {{ printf("%ld\\n", total({r.randrange(1, 50)})); return 0; }}\n'
        jobs.append((f'M{k}.C', main, r.choice(['-ms', '-ml -M', '-mm -eOUT', '-mc -v -M', '-mh', '-mt -lt']) + ' OTHER.C', {'OTHER.C': other}))
    jobs.append(('U.C', 'int missing(int); int main() { return missing(1); }\n', '-ms', []))

for n, (name, text, opts, headers) in enumerate(jobs):
    job = f'{o.out}/C{n:03d}'; os.makedirs(job)
    if os.path.exists(text) and len(text) < 500 and '\n' not in text: shutil.copy(text, f'{job}/{name}')
    else: open(f'{job}/{name}', 'w', newline='\r\n').write(text)
    if isinstance(headers, dict):                       # sources made here rather than copied
        for h, body in headers.items(): open(f'{job}/{h}', 'w', newline='\r\n').write(body)
    else:
        for h in headers: shutil.copy(h, f'{job}/{os.path.basename(h).upper()}')
    if o.link and ' OTHER.C' in opts: opts, last = opts[:-len(' OTHER.C')], f'{name} OTHER.C'
    else: last = name
    open(f'{job}/ARGS', 'w').write(f'{BASE} {opts} {last}\n')
print(f'{len(jobs)} jobs in {o.out}')
