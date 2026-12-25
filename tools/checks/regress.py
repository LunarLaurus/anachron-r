#!/usr/bin/env python3
"""Builds and compares a list of tools against their originals, on your own copies. Exits 1 if anything differs.
usage: tools/checks/regress.py CONFIG.json [NAME...]
CONFIG: {"jobs_root": "DIR", "checks": [{"name": "...", "tool": "link", "install": "DIR",
         "make": ["tools/jobs/link_jobs.py", "{jobs}", "CC", "TOOLSET", "--seed", "9090"],   # or "jobs": "DIR"
         "train": {"make": [..., "--seed", "11"]},   # dos16: record and compile the hot code from OTHER jobs first
         "allow": "linkdiff"}]}    # differences only in bytes a 32-bit linker never sets still pass
See tools/checks/example.json. Generated jobs are kept under jobs_root and reused while their "make" line is the same."""
import ast, hashlib, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def run(cmd):
    p = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr

def jobs_dir(name, part, jobs_root):
    """(folder, command that fills it or None); a changed command gets a new folder"""
    if 'jobs' in part: return part['jobs'], None
    jobs = os.path.join(jobs_root, f'{name}-{hashlib.sha256(json.dumps(part["make"]).encode()).hexdigest()[:8]}')
    return jobs, [x.replace('{jobs}', jobs) for x in part['make']]

def made(name, part, jobs_root):
    jobs, cmd = jobs_dir(name, part, jobs_root)
    if cmd and not os.path.isdir(jobs):
        rc, out, err = run(cmd)
        if rc: raise RuntimeError(f'cannot make jobs: {(out + err)[-300:]}')
    if not os.path.isdir(jobs) or not os.listdir(jobs): raise RuntimeError(f'no jobs in {jobs}')
    return jobs

def only_padding(out, different, keep):
    """True when every differing job differs only in .EXE and .PDB files the original also made. linkdiff.py reads
    just those: an exit code, console output or an extra file must never get as far as it."""
    lines = re.findall(r'^(\S+) \[.*?\] differs in ([^:\n]*):', out, re.M)
    if len(lines) != different: return False
    return all(n.upper().endswith(('.EXE', '.PDB')) and os.path.exists(f'{keep}/original/{job}/{n}')
               for job, names in lines for n in names.split(', '))

def check(c, jobs_root):
    try:
        jobs = made(c['name'], c, jobs_root)
        train = made(c['name'] + '-train', c['train'], jobs_root) if 'train' in c else None
    except RuntimeError as e: return str(e)
    if train and os.path.realpath(train) == os.path.realpath(jobs): return 'the training jobs are the jobs being checked'
    rc, out, err = run(['tools/recompile.py', 'aot' if train else 'build', c['tool'], c['install'], *([train] if train else [])])
    if rc: return f'build failed: {(out + err)[-300:]}'
    with tempfile.TemporaryDirectory() as tmp:
        rc, out, err = run(['tools/recompile.py', 'verify', c['tool'], c['install'], jobs, '--keep', tmp + '/keep'])
        summary = next((l for l in reversed(out.splitlines()) if l.startswith('{')), None)
        if not summary: return f'verify did not finish: {(out + err)[-300:]}'
        count = ast.literal_eval(summary)
        print(f'  {c["name"]}: {count}')
        if count.get('original hung'): return 'the original did not finish some jobs'
        if not count.get('DIFFERENT'): return None
        if c.get('allow') == 'linkdiff' and only_padding(out, count['DIFFERENT'], tmp + '/keep'):
            _, sorted_, _ = run(['-I', 'tools/checks/linkdiff.py', tmp + '/keep'])
            if 'unexplained: 0 ' in sorted_: return None
        return f'{count["DIFFERENT"]} differ:\n' + '\n'.join(l for l in out.splitlines() if 'differs' in l)[-1500:]

def main():
    cfg = json.load(open(sys.argv[1])); wanted = sys.argv[2:]
    checks = [c for c in cfg['checks'] if not wanted or c['name'] in wanted]
    if not checks: sys.exit('nothing to check')
    jobs_root = os.path.abspath(cfg.get('jobs_root', os.path.join(ROOT, '.deps', 'regress-jobs')))
    os.makedirs(jobs_root, exist_ok=True)
    failed = []
    for c in checks:
        why = check(c, jobs_root)
        print(f'{"ok  " if why is None else "FAIL"} {c["name"]}' + ('' if why is None else f': {why}'), flush=True)
        if why: failed.append(c['name'])
    sys.exit(f'{len(failed)} of {len(checks)} failed: {", ".join(failed)}' if failed else 0)

if __name__ == '__main__': main()
