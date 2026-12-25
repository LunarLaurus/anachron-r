#!/usr/bin/env python3
"""Job sets for librarians, import librarians and resource compilers.
    side_jobs.py OUT KIND --objs DIR [--libs DIR] [--seed N] [--count N]
KIND: mslib (Microsoft LIB), tlib (Borland TLIB), implib, rc16, rc32, cpp (preprocessor input)"""
import argparse, glob, os, random, shutil

a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('kind', choices=['mslib', 'tlib', 'implib', 'rc16', 'rc32', 'cpp'])
a.add_argument('--objs'); a.add_argument('--libs'); a.add_argument('--seed', type=int, default=1); a.add_argument('--count', type=int, default=30)
o = a.parse_args()
rng = random.Random(o.seed)
objs = sorted(f for f in glob.glob(f'{o.objs}/**/*', recursive=True) if f.lower().endswith('.obj')) if o.objs else []
libs = sorted((f for f in glob.glob(f'{o.libs}/*') if f.lower().endswith('.lib')), key=os.path.getsize)[:6] if o.libs else []
NAMES = ['FOO', 'BarBaz', '_under', 'WEP', 'LibMain', 'x1', 'LongExportedFunctionName', 'Init', 'PAINT', 'q']
WORDS = ['File', 'Edit', 'View', 'Help', 'Open', 'Save', 'Quit', 'About the program', 'x', 'A longer caption with spaces']

def pick(n):
    out = {}
    for f in rng.sample(objs, len(objs)):
        stem = os.path.splitext(os.path.basename(f))[0].upper()[:8]
        out.setdefault(stem, f)
        if len(out) == n: break
    return out

def text(path, lines): open(path, 'w', newline='\r\n').write('\n'.join(lines) + '\n')

def library(d):
    if libs and rng.random() < 0.25:                                    # list or extract from a vendor library
        src = rng.choice(libs); shutil.copy(src, f'{d}/V.LIB')
        return 'V.LIB,v.lst;' if o.kind == 'mslib' else 'V.LIB,v.lst'
    chosen = pick(rng.randint(2, 5))
    for stem, f in chosen.items(): shutil.copy(f, f'{d}/{stem}.OBJ')
    names = list(chosen)
    late, early = names[-1], names[:-1]                                 # one operation per module
    ops = ['+' + n for n in early]
    ops.append(rng.choice(['+' + late, '+' + late, '-+' + late]))
    if rng.random() < 0.5: ops.append(rng.choice(['-', '*']) + rng.choice(early))   # may draw the tool's own error
    if rng.random() < 0.6: ops = [x for x in ops if x[0] == '+'] or ['+' + late]
    if o.kind == 'mslib':
        extra = rng.choice(['', ' /NOI', ' /PAGESIZE:32', ' /PAGESIZE:512', ' /NOE'])
        return f't.lib{extra} {" ".join(ops)},t.lst;'
    extra = rng.choice(['', '/C ', '/E ', '/P32 ', '/0 '])
    return f't.lib {extra}{" ".join(ops)},t.lst'

def implib(d):
    lines = ['LIBRARY ' + rng.choice(['MYDLL', 'util', 'A']), 'EXPORTS']
    for k, n in enumerate(rng.sample(NAMES, rng.randint(1, 6))):
        lines.append('  ' + n + rng.choice(['', f' @{k + 1}', f' @{k + 5} RESIDENTNAME', f'=_{n}']))
    text(f'{d}/t.def', lines)
    return 't.lib t.def'

def resource(d):
    s = lambda: '"' + rng.choice(WORDS) + '"'
    out = []
    for k in range(rng.randint(1, 5)):
        ident = 100 + 10 * k
        what = rng.choice(['rcdata', 'strings', 'menu', 'dialog', 'accel', 'named', 'custom'])
        if what == 'rcdata': out += [f'{ident} RCDATA', 'BEGIN', '  ' + ', '.join(str(rng.randint(0, 65535)) for _ in range(rng.randint(1, 12))) + ', ' + s(), 'END']
        elif what == 'strings': out += ['STRINGTABLE', 'BEGIN'] + [f'  {ident + i}, {s()}' for i in range(rng.randint(1, 9))] + ['END']
        elif what == 'menu': out += [f'{ident} MENU', 'BEGIN', f'  POPUP {s()}', '  BEGIN'] + [f'    MENUITEM {s()}, {ident + i}' for i in range(rng.randint(1, 5))] + ['    MENUITEM SEPARATOR', '  END', 'END']
        elif what == 'dialog': out += [f'{ident} DIALOG {rng.randint(0, 50)}, {rng.randint(0, 50)}, {rng.randint(50, 200)}, {rng.randint(30, 120)}', 'STYLE 0x80C00000L', f'CAPTION {s()}', 'BEGIN', f'  LTEXT {s()}, {ident + 1}, 4, 4, 80, 9', f'  PUSHBUTTON {s()}, 1, 4, 20, 40, 14', 'END']
        elif what == 'accel': out += [f'{ident} ACCELERATORS', 'BEGIN', f'  "^{rng.choice("abcxyz")}", {ident + 1}', f'  {rng.randint(112, 123)}, {ident + 2}, VIRTKEY', 'END']
        elif what == 'named': out += [f'N{ident} RCDATA', 'BEGIN', f'  {s()}', 'END']
        else: out += [f'{ident} MYTYPE', 'BEGIN', f'  {s()}', 'END']
    text(f'{d}/t.rc', out)
    return '/r t.rc' if o.kind == 'rc16' else 't.rc'

def source(d):
    """C for a preprocessor: macros, conditionals, pasting and a local header around a generated program"""
    import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../../validate'); import progen
    k = rng.randint(1, 9)
    text(f'{d}/t.h', [f'#define SCALE {k}', '#define CAT(a, b) a##b', '#define STR(a) #a', '#define ADD(a, b) ((a) + (b))',
                      '#ifndef T_H', '#define T_H', 'int CAT(from_, header);', '#endif'])
    text(f'{d}/t.c', ['#include "t.h"', '#include "t.h"', f'#if SCALE > {rng.randint(1, 9)}', 'int big = ADD(SCALE, __LINE__);',
                      '#elif defined(T_H)', 'const char *s = STR(SCALE hello);', '#endif', f'#define LIMIT ADD(SCALE, {rng.randint(0, 99)})',
                      'int limit = LIMIT;',
                      *[x for x in progen.program(random.Random(rng.random())).split('\n') if not x.startswith('#include <')]])
    return rng.choice(['', '-P- ', '-DEXTRA=2 ']) + 't.c'

for i in range(o.count):
    d = f'{o.out}/{i:04d}'; os.makedirs(d)
    args = {'mslib': library, 'tlib': library, 'implib': implib, 'rc16': resource, 'rc32': resource, 'cpp': source}[o.kind](d)
    open(f'{d}/ARGS', 'w').write(args)
