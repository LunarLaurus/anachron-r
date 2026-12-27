#!/usr/bin/env python3
"""ILINK32's incremental state files, checked by using them: link, change one object, link again, four ways.
usage: tools/checks/relink_ilink.py SPEC INSTALL JOBS KEEP [TARGET]
JOBS are those of tlink_jobs.py --ilink --relink: NAME.NEW is the changed NAME.OBJ. The four ways are: the original twice
(the reference), the recompiled linker twice, the recompiled linker then the original, and the other way round. The second
link's program, map and debug files, console and exit code are compared with the reference. The state files it leaves are
compared too: .ILC and .ILD byte for byte, .ILF and .ILS with ilink_state.py's rule for heap addresses.
Outputs alone do not show that a second link used the state: a linker that rejects it links afresh and writes the same.
So the work of each second link is measured against a fresh one: compiled and interpreted instructions of the recompiled
linker, and calls to KERNEL32 (Wine's relay trace) of the original. Under half counts as incremental."""
import collections, glob, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp', ROOT + '/tools/checks']
import recompile as r
from ilink_state import unexplained, moved, padded, PADS
from relink_verdict import failures

t = r.Tool(sys.argv[1], sys.argv[5] if len(sys.argv) > 5 else 'linux-x64')
install, jobs, keep = (os.path.abspath(x) for x in sys.argv[2:5])
install = t.install(install)
chosen = [j for j in r.jobs_in(jobs) if glob.glob(j + '/*.NEW')]
shutil.rmtree(keep, ignore_errors=True); os.makedirs(keep)
env0, d = r.wine_prefix(t, install, keep)
cmd, env1 = r.native_env(t, keep, TOOLSET=install)
STATE = ('.ILC', '.ILD', '.ILF', '.ILS')

def change(folder):
    for new in glob.glob(folder + '/*.NEW'):
        obj = next(f for f in glob.glob(folder + '/*') if f.lower() == new[:-4].lower() + '.obj')
        shutil.copy(new, obj); when = r.INPUT_CLOCK + 3600
        os.utime(obj, (when, when))                        # the linker goes by the date to see what changed

def link(side, folder, args):
    """exit code, console and how much work it was"""
    if side == 'original':
        p = r.run_wine(t, dict(env0, WINEDEBUG='+relay'), folder, args)
        work = len(re.findall(rb'Call KERNEL32\.\w+\([^\n]*ret=004[0-9a-f]{5}', p.stderr))
    else:
        p = subprocess.run([*cmd, *args.split()], cwd=folder, env=dict(env1, STATS='1'), capture_output=True, timeout=300)
        work = sum(int(a) + int(b) for a, b in re.findall(rb'native (\d+), interpreted (\d+)', p.stderr))
    return p.returncode, r.console(t, p.stdout), work

def outputs(folder):
    return {n.upper(): r.mask(t, data, r.time.time()) for n, data in r.snapshot(folder).items()
            if not n.upper().endswith(STATE + ('.NEW', '.OBJ', '.DEF'))}

def chain(job, first, second, args):
    """links the job with `first`, changes an object, links with `second`. The original always works in D:\\"""
    shutil.rmtree(d, ignore_errors=True); r.copy_job(job, d)
    work = f'{keep}/work'; shutil.rmtree(work, ignore_errors=True)
    where = lambda side: d if side == 'original' else work
    if where(first) == work: shutil.copytree(d, work)
    one = link(first, where(first), args)
    state = any(f.upper().endswith(STATE) for f in os.listdir(where(first)))
    if where(second) != where(first):
        shutil.rmtree(where(second), ignore_errors=True); shutil.copytree(where(first), where(second))
    change(where(second))
    two = link(second, where(second), args)
    left = {n.upper(): data for n, data in r.snapshot(where(second)).items() if n.upper().endswith(STATE)}
    return one, two, outputs(where(second)), state, left

WAYS = [('recompiled twice', 'native', 'native'), ('original from recompiled state', 'native', 'original'),
        ('recompiled from original state', 'original', 'native')]
count = collections.Counter()
for job in chosen:
    name, args = os.path.basename(job), r.args_of(job)
    ref = chain(job, 'original', 'original', args)
    plain, runs = env0, []
    for pad in PADS:                                       # the same with the original's heap moved
        env0 = padded(plain, pad); runs.append(chain(job, 'original', 'original', args)[4])
    env0 = plain
    fresh = {}
    for side in ('original', 'native'):
        folder = d if side == 'original' else f'{keep}/work'
        shutil.rmtree(folder, ignore_errors=True); r.copy_job(job, folder); change(folder)
        fresh[side] = link(side, folder, args)
    incremental = lambda side, got: got[2] * 2 < fresh[side][2]
    count['jobs'] += 1; count['state files written'] += ref[3]
    count['original twice: incremental'] += incremental('original', ref[1])
    for label, first, second in WAYS:
        got = chain(job, first, second, args)
        why = []
        count[label + ': incremental'] += incremental(second, got[1])
        print(f'  {name} {label}: work {got[1][2]}, a fresh link {fresh[second][2]}', flush=True)
        if (got[0][0], got[1][0]) != (ref[0][0], ref[1][0]): why.append(f'exit codes {ref[0][0]},{ref[1][0]}/{got[0][0]},{got[1][0]}')
        if got[1][1] != ref[1][1]: why.append(f'console {ref[1][1][-150:]!r} / {got[1][1][-150:]!r}')
        for f in sorted(set(ref[2]) | set(got[2])):
            a, b = ref[2].get(f), got[2].get(f)
            if a != b:
                n = sum(x != y for x, y in zip(a or b'', b or b''))
                why.append(f'{f}: sizes {len(a or b"")}/{len(b or b"")}, {n} bytes differ')
                for side, data in (('reference', a), (label.replace(' ', '-'), b)):
                    os.makedirs(f'{keep}/{side}/{name}', exist_ok=True); open(f'{keep}/{side}/{name}/{f}', 'wb').write(data or b'')
        for f in sorted(set(ref[4]) | set(got[4])):
            a, b = ref[4].get(f, b''), got[4].get(f, b'')
            heap = f.endswith(('.ILF', '.ILS'))
            bad = unexplained(a, b, moved(a, [run.get(f, b'') for run in runs])) if heap else [] if a == b else [0]
            count[label + ': state files compared'] += 1
            count[label + ': state files with heap addresses only'] += bool(heap and a != b and not bad)
            if bad: why.append(f'{f}: {len(bad)} words differ in another way, first at {bad[0]:#x}')
        if why: print(f'{name} [{args}] {label}: ' + '; '.join(why), flush=True)
        else: count[label + ': same'] += 1
print(dict(count))
shutil.rmtree(keep + '/prefix', ignore_errors=True)
r.drop_native_prefix(keep, env1)
why = failures(count, [label for label, *_ in WAYS])
for line in why: print('FAIL:', line)
sys.exit(bool(why))
