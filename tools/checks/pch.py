#!/usr/bin/env python3
"""Precompiled headers, checked the way they are used: one compile makes the .PCH (/Yc), a second one uses it (/Yu), and
the two objects are compared. The .PCH itself holds memory addresses, so it only has to agree in size and front part.
usage: tools/checks/pch.py SPEC INSTALL JOBS [TARGET]    JOBS are those of vc_jobs.py; every run adds its own header."""
import os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp']
import recompile as r

t = r.Tool(sys.argv[1], sys.argv[4] if len(sys.argv) > 4 else 'linux-x64')
install, jobs = (os.path.abspath(x) for x in sys.argv[2:4]); install = t.install(install)
keep = tempfile.mkdtemp(prefix='pch'); env0, d = r.wine_prefix(t, install, keep)
cmd, env1 = r.native_env(t, keep, TOOLSET=install)
HEADER = '#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\nstruct Shared { int a; double b[3]; const char *name; };\nextern struct Shared shared;\n#define TWICE(x) ((x) + (x))\n'
DEBUG = ['', '/Zi', '/Z7']
bad = objects = 0
for n, job in enumerate(r.jobs_in(jobs)):
    name, args = os.path.basename(job), r.args_of(job)
    src = next(f for f in args.split() if f.startswith('t.c')); ext = src[1:]
    if '/GL' in args: continue
    base = args.replace(src, '').strip() + ' ' + DEBUG[n % 3]
    steps = [f'{base} /Ycall.h all{ext}', f'{base} /Yuall.h {src}']
    sides = {}
    for side in ('original', 'native'):
        folder = d if side == 'original' else f'{keep}/work'
        if os.path.isdir(folder): shutil.rmtree(folder)
        r.copy_job(job, folder)
        open(f'{folder}/all.h', 'w').write(HEADER)
        open(f'{folder}/all{ext}', 'w').write('#include "all.h"\nstruct Shared shared = { TWICE(2) };\nint first(void) { return shared.a; }\n')
        text = open(f'{folder}/{src}').read(); open(f'{folder}/{src}', 'w').write('#include "all.h"\n' + text + '\nint uses(void) { return TWICE(shared.a); }\n')
        for f in ('all.h', 'all' + ext, src): os.utime(f'{folder}/{f}', (r.INPUT_CLOCK, r.INPUT_CLOCK))
        out = []
        for a in steps:
            p = r.run_wine(t, env0, folder, a) if side == 'original' else subprocess.run([*cmd, a], cwd=folder, env=env1, capture_output=True, timeout=300)
            out.append((p.returncode, r.console(t, p.stdout)))
        sides[side] = out, {f: r.mask(t, v, None) for f, v in r.snapshot(folder).items() if f != 'ARGS'}
    a, b = sides['original'], sides['native']
    why = [f for f in sorted(set(a[1]) | set(b[1])) if a[1].get(f) != b[1].get(f)]
    for f in list(why):                                          # where they part
        x, y = a[1].get(f, b''), b[1].get(f, b''); at = [i for i in range(min(len(x), len(y))) if x[i] != y[i]]
        why.append(f'({f}: {len(x)}/{len(y)} bytes, {len(at)} differ' + ''.join(f'; 0x{i:x} {x[max(0, i - 24):i + 24].hex()}/{y[max(0, i - 8):i + 8].hex()}' for i in [i for i in at if i - 1 not in at][:6]) + ')')
    if a[0] != b[0]: why.append(f'console or exit code {a[0]} / {b[0]}'[:600])
    if why: bad += 1; print(name, steps, 'differs in', *why)
    objects += 'T.OBJ' in a[1]
print(f'{bad} differ; the second compile made an object in {objects}')
shutil.rmtree(keep, ignore_errors=True)
r.drop_native_prefix(keep, env1)
sys.exit(bad > 0 or not objects)
