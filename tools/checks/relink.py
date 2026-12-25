#!/usr/bin/env python3
"""Incremental linking, checked the way it is used: link, change one object, link again against the .ILK, on the
original and the recompiled linker alike.
usage: tools/checks/relink.py SPEC INSTALL JOBS KEEP [TARGET]
JOBS are those of vc_link_jobs.py. Each job that links with /DEBUG gets the m0.obj of the next such job for its second
link. Outputs of the second link go to KEEP/original and KEEP/native for linkdiff.py.
Two more things are checked: that the second link was incremental (its executable is not the one a fresh link of the
same objects makes) and that the original can relink from the recompiled linker's .ILK."""
import os, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp']
import recompile as r

t = r.Tool(sys.argv[1], sys.argv[5] if len(sys.argv) > 5 else 'linux-x64')
install, jobs, keep = (os.path.abspath(x) for x in sys.argv[2:5])
install = t.install(install)
chosen = [j for j in r.jobs_in(jobs) if '/DEBUG' in r.args_of(j) and '/INCREMENTAL:NO' not in r.args_of(j)]
shutil.rmtree(keep, ignore_errors=True); os.makedirs(keep)
env0, d = r.wine_prefix(t, install, keep)
cmd, env1 = r.native_env(t, keep, TOOLSET=install)

def swap(folder, donor):
    shutil.copy(donor, folder + '/m0.obj'); when = r.INPUT_CLOCK + 3600
    os.utime(folder + '/m0.obj', (when, when))             # LINK goes by the date to see what changed

bad = relinked = incremental = crossed = 0
for n, job in enumerate(chosen):
    name, args, donor = os.path.basename(job), r.args_of(job), chosen[(n + 1) % len(chosen)] + '/m0.obj'
    work = f'{keep}/work/{name}'
    sides = {}
    for side in ('original', 'native'):
        folder = d if side == 'original' else work
        if os.path.isdir(folder): shutil.rmtree(folder)
        r.copy_job(job, folder)
        run = (lambda: r.run_wine(t, env0, folder, args)) if side == 'original' else \
              (lambda: subprocess.run([*cmd, args], cwd=folder, env=env1, capture_output=True, timeout=300))
        first = run(); full = r.snapshot(folder).get('T.EXE')
        swap(folder, donor); second = run()
        files = r.snapshot(folder)
        sides[side] = (first.returncode, second.returncode, r.console(t, second.stdout), files, full)
        os.makedirs(f'{keep}/{side}/{name}', exist_ok=True)
        for f in ('T.EXE', 'T.ILK', 'T.PDB'):
            if f in files:
                with open(f'{keep}/{side}/{name}/{f}', 'wb') as o: o.write(files[f])
    a, b = sides['original'], sides['native']
    why = []
    if a[:2] != b[:2]: why.append(f'exit codes {a[:2]}/{b[:2]}')
    if a[2] != b[2]: why.append(f'console {a[2][-150:]!r} / {b[2][-150:]!r}')
    if sorted(a[3]) != sorted(b[3]): why.append(f'files {sorted(a[3])}/{sorted(b[3])}')
    if why: bad += 1; print(name, '; '.join(why))
    relinked += 'T.ILK' in a[3] and a[3].get('T.EXE') != a[4]
    if 'T.ILK' not in a[3]: continue
    exe = lambda files: r.mask(t, files['T.EXE'], r.time.time()) if 'T.EXE' in files else None
    # a fresh full link of the swapped objects, by the original
    shutil.rmtree(d); r.copy_job(job, d); swap(d, donor); r.run_wine(t, env0, d, args)
    incremental += exe(r.snapshot(d)) != exe(a[3])
    # first link by the recompiled linker, second by the original
    shutil.rmtree(work); r.copy_job(job, work); subprocess.run([*cmd, args], cwd=work, env=env1, capture_output=True, timeout=300)
    shutil.rmtree(d); shutil.copytree(work, d); swap(d, donor); p = r.run_wine(t, env0, d, args)
    ok = r.console(t, p.stdout) == a[2] and p.returncode == a[1] and exe(r.snapshot(d)) == exe(a[3])
    crossed += ok
    if not ok: print(name, 'original relinking from our .ILK:', p.returncode, p.stdout[-200:])
print(f'{len(chosen)} relinks; {bad} differ in exit code, console or file list; the executable changed in {relinked}; '
      f'incremental (unlike a fresh link) in {incremental}; original relinked from our .ILK like its own in {crossed}')
sys.stdout.flush()
subprocess.run([sys.executable, '-I', ROOT + '/tools/checks/linkdiff.py', keep])
shutil.rmtree(keep + '/prefix', ignore_errors=True)
r.drop_native_prefix(keep, env1)
sys.exit(bad > 0 or crossed < relinked)
