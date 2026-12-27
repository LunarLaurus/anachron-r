#!/usr/bin/env python3
"""Deep differential test of the recompiled MSC 6.00A path against the original under DOSBox:
seeded random programs, several option sets, OBJ bytes, compiler output and exit code all compared.
usage: msc6_validate.py [count [seed0]]     env: TOOLSET, DOSBOX, HOST (command prefix; default dos16.py)"""
import hashlib, os, random, shlex, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import msc6_progen
TOOL = os.path.abspath(os.environ['TOOLSET']); DOSBOX = os.environ['DOSBOX']
HOST = shlex.split(os.environ.get('HOST', f'{sys.executable} -I {os.path.join(HERE, "dos16.py")}'))
OPTS = ['/Od', '/Ox', '/Os', '/Ot', '/AL /Od', '/AL /Ox', '/G2 /Ox', '/Zi /Od', '/W4', '/Oi /Ol']
DEFS = '/D__far=_far /D__huge=_huge /D__pascal=_pascal /D__near=_near'
N = int(sys.argv[1]) if len(sys.argv) > 1 else 200; SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 0
root = tempfile.mkdtemp(prefix='m6v')
cases = []
for i in range(N):
    d = os.path.join(root, f'c{i}'); os.makedirs(d)
    open(os.path.join(d, 'T.C'), 'w', newline='\r\n').write(msc6_progen.program(random.Random(SEED + i)))
    cases.append((d, OPTS[i % len(OPTS)]))
# What DOSBox produced for a case is kept (REF_CACHE, default .deps/refcache-msc6) until the case, the toolset or DOSBox
# changes. Only matching cases are kept. NO_REF_CACHE=1 runs every original again.
KEPT = ('REF.OBJ', 'OUT.REF', 'FAILED.REF')
CACHE = os.environ.get('REF_CACHE') or os.path.join(HERE, '..', '.deps', 'refcache-msc6')
tool = hashlib.sha256()
for base, dirs, files in os.walk(TOOL):
    dirs.sort()
    for f in sorted(files):
        with open(os.path.join(base, f), 'rb') as o: tool.update(f'{os.path.relpath(base, TOOL)}/{f}\0'.encode() + hashlib.sha256(o.read()).digest())
with open(shutil.which(DOSBOX) or DOSBOX, 'rb') as o: tool.update(o.read())
def kept_at(d, o):
    with open(os.path.join(d, 'T.C'), 'rb') as f: return os.path.join(CACHE, hashlib.sha256(tool.digest() + f'{o} {DEFS}\0'.encode() + f.read()).hexdigest()[:40])
todo = []
for i, (d, o) in enumerate(cases):
    at = kept_at(d, o)
    if os.environ.get('NO_REF_CACHE') or not os.path.isdir(at): todo.append((i, o)); continue
    for f in KEPT:
        if os.path.exists(os.path.join(at, f)): shutil.copy(os.path.join(at, f), d)
print(f'{len(cases)} cases, {len(todo)} need the original run', flush=True)

# one DOSBox session builds every missing reference
bat = ['set PATH=C:\\BIN', 'set INCLUDE=C:\\INCLUDE']
for i, o in todo:
    bat += [f'cd \\c{i}', f'C:\\BIN\\CL.EXE /nologo /c {o} {DEFS} T.C > OUT.REF',
            'IF ERRORLEVEL 1 ECHO x > FAILED.REF', 'IF EXIST T.OBJ REN T.OBJ REF.OBJ']
open(os.path.join(root, 'RUN.BAT'), 'w', newline='\r\n').write('\n'.join(bat) + '\n')
conf = os.path.join(root, 'ref.conf')
open(conf, 'w').write(f'[cpu]\ncore=normal\ncycles=max\n[autoexec]\nmount c {TOOL}\nmount d {root}\nd:\ncall RUN.BAT\nexit\n')
if todo: subprocess.run([DOSBOX, '-conf', conf], env=dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'), capture_output=True, timeout=3600)

def read(p):
    return open(p, 'rb').read() if os.path.exists(p) else None

def one(c):
    d, o = c
    try:
        native = os.environ.get('NATIVE')
        cmd = shlex.split(native) + ['/nologo', '/c', *o.split(), *DEFS.split(), 'T.C'] if native else \
              HOST + [d, os.path.join(TOOL, 'BIN', 'CL.EXE'), f'/nologo /c {o} {DEFS} T.C']
        p = subprocess.run(cmd, cwd=d,
                           env=dict(os.environ, TOOLSET=TOOL), capture_output=True, timeout=600)
    except subprocess.TimeoutExpired:
        return d, o, ['timeout']
    ref, got = read(os.path.join(d, 'REF.OBJ')), read(os.path.join(d, 'T.OBJ'))
    norm = lambda b: b.replace(b'\r\n', b'\n').strip()
    why = []
    if not os.path.exists(os.path.join(d, 'OUT.REF')): why.append('no reference')
    if ref != got: why.append('obj')
    if norm(read(os.path.join(d, 'OUT.REF')) or b'') != norm(p.stdout): why.append('output')
    if (p.returncode != 0) != bool(read(os.path.join(d, 'FAILED.REF'))): why.append(f'exit {p.returncode}')
    if not why and not os.path.isdir(kept_at(d, o)):
        os.makedirs(CACHE, exist_ok=True); tmp = tempfile.mkdtemp(dir=CACHE)
        for f in KEPT:
            if os.path.exists(os.path.join(d, f)): shutil.copy(os.path.join(d, f), tmp)
        try: os.rename(tmp, kept_at(d, o))
        except OSError: shutil.rmtree(tmp, ignore_errors=True)
    return d, o, why

same = sameno = 0; bad = []
with ThreadPoolExecutor(os.cpu_count()) as ex:
    for d, o, why in ex.map(one, cases):
        if why: bad.append((d, o, why))
        elif os.path.exists(os.path.join(d, 'T.OBJ')): same += 1
        else: sameno += 1
for d, o, why in bad[:30]: print('DIFF', d, o, why)
print(f'{N} cases: identical OBJ {same}, identical failure {sameno}, DIFFERENT {len(bad)}')
if not bad: shutil.rmtree(root)
sys.exit(1 if bad else 0)
