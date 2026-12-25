#!/usr/bin/env python3
"""Reference OBJs from the original MSC 6 under DOSBox, for msc6_test.py's REF_OBJ_DIR.
usage: msc6_ref.py outdir [option-set ...]     env: TOOLSET, DOSBOX"""
import glob, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.abspath(os.environ['TOOLSET']); DOSBOX = os.environ['DOSBOX']
DEFS = '/D__far=_far /D__huge=_huge /D__pascal=_pascal'      # C 6.0 spells these with one underscore
out = os.path.abspath(sys.argv[1])
for opt in sys.argv[2:] or ['/Od']:
    w = tempfile.mkdtemp(prefix='msc6r')
    srcs = sorted(glob.glob(os.path.join(HERE, 'corpus', '*.c')))
    lines = []
    for s in srcs:
        n = os.path.basename(s); shutil.copy(s, os.path.join(w, n.upper()))
        lines.append(f'C:\\BIN\\CL.EXE /c {opt} {DEFS} {n.upper()} > {n[:-2].upper()}.LOG')
    open(os.path.join(w, 'RUN.BAT'), 'w', newline='\r\n').write('\n'.join(['set PATH=C:\\BIN', 'set INCLUDE=C:\\INCLUDE'] + lines) + '\n')
    conf = os.path.join(w, 'ref.conf')
    open(conf, 'w').write(f'[cpu]\ncore=normal\ncycles=max\n[autoexec]\nmount c {TOOL}\nmount d {w}\nd:\ncall RUN.BAT\nexit\n')
    subprocess.run([DOSBOX, '-conf', conf], env=dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'),
                   capture_output=True, timeout=900)
    dest = os.path.join(out, opt.replace('/', '').replace(' ', '_')); os.makedirs(dest, exist_ok=True)
    for s in srcs:
        n = os.path.basename(s)[:-2].upper()
        for ext in ('.OBJ', '.LOG'):
            if os.path.exists(os.path.join(w, n + ext)): shutil.copy(os.path.join(w, n + ext), dest)
        print(opt, n, 'obj' if os.path.exists(os.path.join(dest, n + '.OBJ')) else 'NO OBJ')
    shutil.rmtree(w)
