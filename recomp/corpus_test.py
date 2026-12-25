#!/usr/bin/env python3
"""Compile every corpus file with the original compiler (DOSBox) and the recompiled one; compare OBJs.
usage: corpus_test.py [option-set ...]   e.g. "/Ox" "/AL /Ox /G2" """
import glob, os, shutil, subprocess, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
DOSBOX = os.environ.get('DOSBOX', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..') + '/.deps/dosbox-x87')  # 32-bit build: real 80-bit x87
TOOL = os.environ.get('TOOLSET', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..') + '/toolset')
opts = sys.argv[1:] or ['/Ox']
srcs = sorted(glob.glob(HERE + '/corpus/*.[cC]'))
results = []
for n, opt in enumerate(opts):
    names = []
    ref, nat = f'/tmp/ct/ref{n}', f'/tmp/ct/nat{n}'
    for d in (ref, nat): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for k, s in enumerate(srcs):
        nm = f'T{k:02d}'; names.append((nm, os.path.basename(s)))
        for d in (ref, nat): shutil.copy(s, f'{d}/{nm}.C')
    lines = ['[sdl]', 'output=surface', '[cpu]', 'core=normal', 'cycles=max', '[autoexec]', f'mount c {TOOL}', f'mount d {ref}', 'd:',
             'set PATH=C:\\BIN', 'set INCLUDE=C:\\INCLUDE', 'C:\\BIN\\HDPMI32.EXE -r']
    lines += [f'C:\\BIN\\CL.EXE /c {opt} {nm}.C > {nm}.LOG' for nm, _ in names] + ['exit']
    open('/tmp/ct/ref.conf', 'w').write('\n'.join(lines) + '\n')
    subprocess.run([DOSBOX, '-conf', '/tmp/ct/ref.conf', '-exit'], env=dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'), capture_output=True, timeout=600)
    for nm, src in names:
        try:
            exe = os.environ.get('NATIVE')      # a built msc7 binary; otherwise the Python host
            cmd = exe.split() + ['/c', *opt.split(), f'{nm}.C'] if exe else [sys.executable, HERE + '/host.py', 'CL', nat, f'C:\\BIN\\CL.EXE /c {opt} {nm}.C']
            p = subprocess.run(cmd, cwd=nat, env=dict(os.environ, TOOLSET=TOOL), capture_output=True, text=True, timeout=300)
            err = [l for l in (p.stdout + p.stderr).splitlines() if 'unimpl' in l or 'crash' in l or 'wild' in l or 'Error' in l or 'error' in l]
        except subprocess.TimeoutExpired: err = ['timeout']
        a, b = f'{ref}/{nm}.OBJ', f'{nat}/{nm}.OBJ'
        if not os.path.exists(a): st = 'no-reference'
        elif not os.path.exists(b): st = 'native-failed'
        else: st = 'identical' if open(a, 'rb').read() == open(b, 'rb').read() else 'DIFFERENT'
        results.append({'opt': opt, 'src': src, 'status': st, 'size': os.path.getsize(a) if os.path.exists(a) else 0, 'detail': err[:2]})
        print(f'{st:14} {opt:14} {src:14} {results[-1]["size"]:6} {err[:1] if st != "identical" else ""}', flush=True)
print(sum(r['status'] == 'identical' for r in results), 'of', len(results), 'identical')
json.dump(results, open(HERE + '/corpus-results.json', 'w'), indent=1)
