#!/usr/bin/env python3
"""Differential test of a recompiled BCC32 against your original one: same source, same switches, same paths.
usage: borland_validate.py BORLAND_DIR NATIVE [--work DIR] [--limit N] [--random N] [--seed S] [--flags "..."]...
Sources are every .c and .cpp under BORLAND_DIR/EXAMPLES (if present), validate/tricks and N random programs. The
random ones are 16-bit C, which BCC32 often rejects: give --sources a folder of files from tools/jobs/vc_jobs.py for
more that compile.
On Linux the original runs under Wine in a private prefix with BIN, INCLUDE and LIB on C: and the test folder as D:,
so both compilers see identical file names. On Windows it runs directly in the test folder.
A case is SAME when exit code, messages and object bytes all match."""
import argparse, atexit, glob, hashlib, os, pickle, random, shutil, subprocess, sys, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/tools')
from recompile import INPUT_CLOCK, date_inputs
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from msc6_progen import program

a = argparse.ArgumentParser()
a.add_argument('borland'); a.add_argument('native'); a.add_argument('--work', default='/tmp/bcval')
a.add_argument('--limit', type=int, default=0); a.add_argument('--random', type=int, default=50); a.add_argument('--seed', type=int, default=1)
a.add_argument('--flags', action='append'); a.add_argument('--programs', help='c89, cxx-early or cxx98: every shared program (validate/programs) up to that dialect'); a.add_argument('--sources', help='a folder of .c and .cpp files to use in place of the examples')
o = a.parse_args()
bc, native, work = os.path.abspath(o.borland), os.path.abspath(o.native), os.path.abspath(o.work)
flagsets = o.flags or ['-3', '-3 -O2 -r-', '-5 -O2 -v']
win = os.name == 'nt'
d = os.path.join(work, 'd'); os.makedirs(d, exist_ok=True)
env = dict(os.environ, BORLAND=bc)
if not win:
    pfx = os.path.join(work, 'prefix')
    wenv = {'HOME': os.environ.get('HOME', '/root'), 'USER': os.environ.get('USER', 'root'), 'PATH': '/usr/bin:/bin', 'WINEPREFIX': pfx, 'WINEDEBUG': '-all'}
    if not os.path.isdir(pfx + '/dosdevices'):
        subprocess.run(['wineboot', '-i'], env=wenv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        subprocess.run(['wineserver', '-w'], env=wenv)
    # C: stays Wine's own drive (it holds Windows); BORLAND_DIR's folders are linked into its root
    for name in ('BIN', 'INCLUDE', 'LIB'):
        p = f'{pfx}/drive_c/{name}'
        if os.path.lexists(p): os.remove(p)
        os.symlink(f'{bc}/{name}', p)
    if os.path.lexists(f'{pfx}/dosdevices/d:'): os.remove(f'{pfx}/dosdevices/d:')
    os.symlink(d, f'{pfx}/dosdevices/d:')
    subprocess.Popen(['wineserver', '-p60'], env=wenv).wait()
    atexit.register(subprocess.run, ['wineserver', '-k'], env=wenv, capture_output=True)   # else it holds a caller's pipe open

def run(cmd, e):
    for f in glob.glob(d + '/*'):
        if f.lower().endswith('.obj'): os.remove(f)
    try: r = subprocess.run(cmd, cwd=d, env=e, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired: return 'timeout', b'', None
    obj = [f for f in glob.glob(d + '/*') if f.lower().endswith('.obj')]
    return r.returncode, r.stdout.replace(b'\r', b''), open(obj[0], 'rb').read() if obj else None

def sources():
    ex = sorted(p for p in glob.glob(bc + '/EXAMPLES/**/*', recursive=True) if p.lower().endswith(('.c', '.cpp')))
    ex += sorted(glob.glob(HERE + '/../validate/tricks/*.C'))
    if o.limit: random.Random(o.seed).shuffle(ex); ex = ex[:o.limit]
    if o.programs:
        sys.path.insert(0, HERE + '/../tools/jobs'); from program_jobs import programs
        kinds = ('c89', 'cxx-early', 'cxx98'); ex = [folder + f for _, folder, files in programs(kinds[:kinds.index(o.programs) + 1], 32) for f in files]
    if o.sources: ex = sorted(p for p in glob.glob(os.path.abspath(o.sources) + '/*') if p.lower().endswith(('.c', '.cpp')))
    for p in ex: yield os.path.relpath(p, bc if p.startswith(bc) else HERE + '/..'), p, None
    for k in range(o.random): yield f'random-{o.seed + k}', None, program(random.Random(o.seed + k))

# What the original produced is kept until the compiler's folder, Wine, the command line or a file of the case changes.
# NO_REF_CACHE=1 runs the original again. Only matching cases are kept.
CACHE = os.environ.get('REF_CACHE') or os.path.join(HERE, '..', '.deps', 'refcache-bcc')

def digest(h, root):
    for base, dirs, files in os.walk(root, followlinks=True):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(base, f); h.update(f'{os.path.relpath(p, root)}\0{os.path.getsize(p)}\0'.encode())
            with open(p, 'rb') as o: h.update(o.read())
    return h

tool = hashlib.sha256()
for name in ('BIN', 'INCLUDE', 'LIB'): digest(tool, f'{bc}/{name}')
if not win: tool.update(subprocess.run(['wine', '--version'], capture_output=True).stdout)

def original(args):
    path = f'{CACHE}/{digest(hashlib.sha256(tool.digest() + repr((args, INPUT_CLOCK)).encode()), d).hexdigest()}'
    if not os.environ.get('NO_REF_CACHE') and os.path.exists(path):
        with open(path, 'rb') as f: return pickle.load(f), None
    return (run([bc + '/BIN/BCC32.EXE', *args], env) if win else run(['wine', 'C:\\BIN\\BCC32.EXE', *args], wenv)), path

count, bad = collections.Counter(), []
for name, path, text in sources():
    for f in os.listdir(d): os.remove(os.path.join(d, f)) if os.path.isfile(os.path.join(d, f)) else None
    if path:
        ext = os.path.splitext(path)[1].lower(); shutil.copy2(path, d + '/T' + ext.upper())
        for h in glob.glob(os.path.dirname(path) + '/*'):
            if h.lower().endswith(('.h', '.hpp', '.rh', '.inc')): shutil.copy2(h, d + '/' + os.path.basename(h))
    else:
        ext = '.c'; open(d + '/T.C', 'w').write(text)
    date_inputs(d)                                   # BCC puts source dates in the object
    for flags in flagsets:
        args = ['-c', '-W', '-IC:\\INCLUDE', *flags.split(), 'T' + ext.upper()]
        for f in glob.glob(d + '/*'):
            if f.lower().endswith('.obj'): os.remove(f)          # not part of the case
        orig, keep = original(args)
        ours = run([native, *args], env)
        if not win and orig[1].find(b'Borland') < 0: sys.exit(f'the original compiler did not start (rc={orig[0]}): check Wine')
        if orig == ours:
            count['same' if orig[2] is not None else 'same, no object'] += 1
            if keep and orig[0] != 'timeout':
                os.makedirs(CACHE, exist_ok=True)
                with open(keep, 'wb') as f: pickle.dump(orig, f)
        else:
            count['DIFFERENT'] += 1
            what = [w for w, x, y in zip(('exit', 'output', 'object'), orig, ours) if x != y]
            bad.append(f'{name} [{flags}] differs in {",".join(what)}: original rc={orig[0]} native rc={ours[0]} {ours[1][-200:]!r}')
            print(bad[-1], flush=True)
print(dict(count))
sys.exit(1 if bad else 0)
