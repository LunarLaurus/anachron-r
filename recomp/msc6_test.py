#!/usr/bin/env python3
"""MSC 6.00 comparison test: compile each corpus file with the Python DOS host and check the OBJ.
usage: msc6_test.py [option-set ...]     env: TOOLSET (MSC 6 toolset), REF_OBJ_DIR (optional, OBJs from the
original compiler under DOSBox; when given, each OBJ must match byte for byte)."""
import glob, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.environ.get('TOOLSET', os.path.join(HERE, '..', 'toolset'))
REF = os.environ.get('REF_OBJ_DIR')
opts = sys.argv[1:] or ['/Od', '/Ox']
DEFS = '/D__far=_far /D__huge=_huge /D__pascal=_pascal'      # C 6.0 spells these with one underscore
bad = 0; total = 0
for opt in opts:
    for src in sorted(glob.glob(os.path.join(HERE, 'corpus', '*.c'))):
        name = os.path.basename(src)
        w = tempfile.mkdtemp(prefix='msc6t')
        shutil.copy(src, os.path.join(w, name.upper()))
        native = os.environ.get('NATIVE')                  # the built msc6; default is the Python DOS host
        cmd = [os.path.abspath(native), '/c', *opt.split(), *DEFS.split(), name.upper()] if native else \
              [sys.executable, '-I', os.path.join(HERE, 'dos16.py'), w, os.path.join(TOOL, 'BIN', 'CL.EXE'), f'/c {opt} {DEFS} {name.upper()}']
        p = subprocess.run(cmd, cwd=w, env=dict(os.environ, TOOLSET=TOOL), capture_output=True, text=True, timeout=1800)
        obj = os.path.join(w, os.path.splitext(name)[0].upper() + '.OBJ')
        total += 1
        if p.returncode != 0 or not os.path.exists(obj):
            bad += 1; print(f'FAIL {opt} {name}: rc={p.returncode} {(p.stderr or p.stdout).strip().splitlines()[-1:]}'); continue
        if REF:
            ref = os.path.join(REF, opt.replace('/', '').replace(' ', '_'), os.path.splitext(name)[0].upper() + '.OBJ')
            if not os.path.exists(ref) or open(ref, 'rb').read() != open(obj, 'rb').read():
                bad += 1; print(f'DIFF {opt} {name}'); continue
        print(f'ok   {opt} {name}')
        shutil.rmtree(w, ignore_errors=True)
print(f'{total - bad} of {total} ok')
sys.exit(1 if bad else 0)
