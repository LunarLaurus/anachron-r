#!/usr/bin/env python3
"""One command for the checks: build each chosen tool, compare it with its original, and write what happened to
docs/status-checks.md. Only checks whose inputs changed since they last passed are run.

usage: tools/check.py [NAME...] [--tier smoke|full] [--config FILE] [--force] [--list]
  smoke  a few minutes, for every change: a few jobs of each check (the config's "smoke" list when no NAME is given)
  full   before a merge: every job and the extra checks
--force runs a check although nothing changed, and every job again (RERUN=1: verify otherwise counts a job this very
build already matched on without running it). Originals are still cached: NO_REF_CACHE=1 runs those too. --list says what would run and runs nothing.

Where your installs and job folders are is in tools/checks/local.json (ANACHRON_CHECKS or --config name another file).
It belongs to one machine and is not committed: start from tools/checks/local.example.json. Do not set UC in its "env"
when a check has a Windows "target": UC names the unicorn library of one target only.

"Inputs" are the check's config entry, the tool's spec, the files of its install and jobs folders and of every path its
commands name, the lifter, host and checking sources, and the versions of gcc, Wine, DOSBox and capstone. The record of
interpreted instructions is left out: it grows with every run and changes speed, not output. The exit status is 1 when a
check failed or could not start."""
import argparse, datetime, glob, hashlib, json, os, re, shutil, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/tools', ROOT + '/tools/checks']
import recompile as r
import regress, results, wineprefix

TIERS = ('smoke', 'full')
QUICK = 6                                   # jobs of each check in the smoke tier, unless the config says otherwise
CODE = ('tools/recompile.py', 'tools/results.py', 'tools/wineprefix.py', 'tools/ram64.c', 'tools/checks/*.py', 'tools/jobs/*.py',
        'recomp/*.py', 'recomp/*.h', 'native/*.c', 'native/*.h', 'native/*.py')

def load_config(path):
    if not os.path.exists(path):
        sys.exit(f'check: no {path}: copy tools/checks/local.example.json there and put your own folders in it')
    with open(path) as f: cfg = json.load(f)
    if not cfg.get('tools'): sys.exit(f'check: {path} has no "tools"')
    unknown = [n for n in cfg.get('smoke', []) if n not in cfg['tools']]
    if unknown: sys.exit(f'check: "smoke" names checks that are not in "tools": {", ".join(unknown)}')
    return cfg

def select(cfg, names, tier):
    unknown = [n for n in names if n not in cfg['tools']]
    if unknown: sys.exit(f'check: not in the config: {", ".join(unknown)}')
    if names: return names
    if tier == 'smoke' and 'smoke' in cfg: return cfg['smoke']
    return list(cfg['tools'])

# ---------------------------------------------------------------- inputs
def add_path(h, path):
    """the content of a file or folder, or the fact that it is not there"""
    if os.path.isdir(path): h.update(b'folder'); r.tree_hash(h, path)
    elif os.path.isfile(path):
        h.update(b'file')
        with open(path, 'rb') as f:
            while block := f.read(1 << 20): h.update(block)
    else: h.update(b'missing')

def code_hash(root=ROOT):
    h = hashlib.sha256()
    for pattern in CODE:
        for path in sorted(glob.glob(f'{root}/{pattern}')):
            h.update(os.path.relpath(path, root).encode()); add_path(h, path)
    return h.hexdigest()

def versions():
    out = []
    for cmd in ('gcc', 'x86_64-w64-mingw32-gcc', 'i686-w64-mingw32-gcc', 'wine', os.environ.get('DOSBOX') or 'dosbox'):
        path = shutil.which(cmd)
        if path: st = os.stat(path); out.append((os.path.realpath(path), st.st_size, st.st_mtime_ns))
    try: import capstone; out.append(capstone.__version__)
    except ImportError: pass
    return repr((out, os.environ.get('UC')))

def commands(entry):
    """every argument list of an entry"""
    out = [entry.get('make', []), entry.get('train', {}).get('make', []), *entry.get('extra', [])]
    return out + list(entry.get('command', {}).values())

def inputs_key(name, entry, code):
    h = hashlib.sha256(json.dumps([name, entry], sort_keys=True).encode() + code.encode() + versions().encode())
    paths = [entry[k] for k in ('install', 'jobs') if k in entry] + entry.get('inputs', [])
    if 'jobs' in entry.get('train', {}): paths.append(entry['train']['jobs'])
    paths += [a for cmd in commands(entry) for a in cmd if os.sep in a and os.path.exists(os.path.join(ROOT, a))]
    if 'command' not in entry:
        tool = entry.get('tool', name)
        paths.append(tool if tool.endswith('.json') else f'tools/{tool}.json')
    for p in paths:
        h.update(p.encode() + b'\0'); add_path(h, os.path.join(ROOT, p))
    return h.hexdigest()

def up_to_date(state, name, tier, key, quick):
    """a full pass covers the smoke tier too; a smoke pass says nothing about the full one"""
    for t in ('full',) if tier == 'full' else ('full', 'smoke'):
        s = state.get(name, {}).get(t)
        if s and s['ok'] and s['key'] == key and (t == 'full' or s.get('quick', 0) >= quick): return True
    return False

# ---------------------------------------------------------------- running
def summary(counts):
    return ', '.join(f'{n} {k}' for k, n in counts.items()) if counts else '-'

def reason(why, log):
    """a short line for the evidence file: job names and counts, never the tool's own messages"""
    if why.startswith('build failed'): return 'build failed'
    if why.startswith('verify did not finish'): return 'verify did not finish'
    if why.startswith('cannot make jobs') or why.startswith('no jobs'): return 'no jobs'
    m = re.match(r'(\d+) differ', why)
    if m:
        jobs = re.findall(r'^(\S+) \[.*?\] differs in ', '\n'.join(log), re.M)
        return f'{m[1]} differ: {", ".join(jobs[:8])}' + (' ...' if len(jobs) > 8 else '')
    return why.split('\n')[0]

def run_one(name, entry, tier, jobs_root):
    """(reason it failed or None, job counts, whole output)"""
    log = []
    def script(args):
        p = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)
        log.append('$ ' + ' '.join(args) + '\n' + p.stdout + p.stderr)
        return p.returncode
    if 'command' in entry:
        rc = script(entry['command'][tier])
        return (f'exit status {rc}' if rc else None), {}, '\n'.join(log)
    info = {'log': log}
    c = dict(entry, name=name, tool=entry.get('tool', name))
    quick = entry.get('quick', QUICK) if tier == 'smoke' else 0
    why = regress.check(c, jobs_root, quick, info)
    if why: return reason(why, log), info.get('counts', {}), '\n'.join(log + [why])
    if tier == 'full' and entry.get('extra'):
        jobs = regress.made(name, entry, jobs_root)
        with r.tempfile.TemporaryDirectory() as tmp:
            for cmd in entry['extra']:
                args = [a.replace('{tool}', c['tool']).replace('{install}', entry['install']).replace('{jobs}', jobs).replace('{tmp}', tmp) for a in cmd]
                if script(args): return f'extra check {os.path.basename(cmd[0] if cmd[0] != "-I" else cmd[1])} failed', info['counts'], '\n'.join(log)
    return None, info['counts'], '\n'.join(log)

# ---------------------------------------------------------------- evidence
HEAD = """<!-- Generated by tools/check.py. Do not edit: the next run rewrites this file. Hand-written status is in status.md. -->
# Results of tools/check.py

One row for the last run of each check and tier on the maintainer's machine. A check is not run again, and its row stays,
while its inputs are unchanged. "+" after a commit means the tree had uncommitted changes. smoke compares a few jobs only.

| Check | Tier | Result | Jobs | Commit | Date (UTC) | Seconds |
|---|---|---|---|---|---|---|
"""
ROW = re.compile(r'^\| `([^`]+)` \| (smoke|full) \|.*\|$')

def cell(x): return str(x).replace('|', '/').replace('\n', ' ')

def write_evidence(path, new):
    """new: {(check, tier): [result, jobs, commit, date, seconds]}; rows of other checks stay as they are"""
    rows = {}
    if os.path.exists(path):
        with open(path) as f:
            old = f.read()
        if old and not old.startswith(HEAD.split('\n')[0]): sys.exit(f'check: {path} was not written by check.py: not overwriting it')
        for line in old.split('\n'):
            m = ROW.match(line)
            if m: rows[m[1], m[2]] = line
    for (name, tier), values in new.items():
        rows[name, tier] = f'| `{name}` | {tier} | ' + ' | '.join(cell(v) for v in values) + ' |'
    tmp = f'{path}.{os.getpid()}'
    with open(tmp, 'w') as f: f.write(HEAD + ''.join(rows[k] + '\n' for k in sorted(rows)))
    os.replace(tmp, path)

def commit_of(root, evidence):
    def git(*a): return subprocess.run(['git', '-C', root, *a], capture_output=True, text=True)
    head = git('rev-parse', '--short', 'HEAD')
    if head.returncode: return '-'
    changed = git('status', '--porcelain', '--', '.', f':!{os.path.relpath(evidence, root)}',
                  f':!{os.path.relpath(os.path.join(os.path.dirname(evidence), "results.json"), root)}', ':!README.md')
    return head.stdout.strip() + ('+' if changed.stdout.strip() else '')

def read_state(path):
    try:
        with open(path) as f: return json.load(f)
    except (OSError, ValueError): return {}

def record(state_path, evidence, name, tier, result, row, stamp=None):
    """one check's result, at once, so an interrupted run keeps what it finished; parallel runs take turns"""
    os.makedirs(os.path.dirname(state_path), exist_ok=True)
    with wineprefix.locked(state_path + '.lock'):
        state = read_state(state_path)
        state.setdefault(name, {})[tier] = result
        with open(state_path + '.new', 'w') as f: json.dump(state, f, indent=1)
        os.replace(state_path + '.new', state_path)
        write_evidence(evidence, {(name, tier): row})
        if tier == 'full':                                  # only a full run stamps the status table
            results.store(os.path.join(os.path.dirname(evidence), 'results.json'), name, *stamp)

def run(cfg, names, tier, force=False, listing=False, runner=run_one):
    """returns the names of the checks that failed"""
    at = lambda key, default: os.path.join(ROOT, cfg.get(key, default))
    evidence, state_path = at('evidence', 'docs/status-checks.md'), at('state', '.deps/check-state.json')
    jobs_root, logs = at('jobs_root', '.deps/check-jobs'), at('logs', '.deps/check-logs')
    code, commit, failed, ran, skipped = code_hash(), commit_of(ROOT, evidence), [], 0, 0
    runtime = results.runtime_hash()                        # as it was when the run began
    for name in select(cfg, names, tier):
        entry = cfg['tools'][name]
        missing = [p for p in [entry.get('install'), entry.get('jobs'), *entry.get('inputs', [])] if p and not os.path.exists(os.path.join(ROOT, p))]
        if 'command' in entry and tier not in entry['command']: print(f'none {name}: no {tier} command'); continue
        if 'command' not in entry and ('install' not in entry or not ('jobs' in entry or 'make' in entry)):
            missing.append('"install" and "jobs" or "make" in the config')
        if missing: print(f'FAIL {name}: missing {", ".join(missing)}', flush=True); failed.append(name); continue
        quick = entry.get('quick', QUICK) if tier == 'smoke' else 0
        key = inputs_key(name, entry, code)
        if not force and up_to_date(read_state(state_path), name, tier, key, quick):
            skipped += 1; print(f'skip {name}: nothing changed since it passed'); continue
        if listing: print(f'run  {name}'); continue
        os.makedirs(jobs_root, exist_ok=True); os.makedirs(logs, exist_ok=True)
        start = time.time()
        try: why, counts, log = runner(name, entry, tier, jobs_root)
        except (Exception, SystemExit) as e: why, counts, log = f'the check itself failed ({type(e).__name__})', {}, repr(e)
        seconds = round(time.time() - start, 1); ran += 1
        with open(f'{logs}/{name}.{tier}.log', 'w') as f: f.write(log + '\n')
        record(state_path, evidence, name, tier, {'ok': why is None, 'key': key, 'quick': quick},
               ['pass' if why is None else f'FAIL: {why}', summary(counts), commit,
                datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M'), seconds],
               (entry.get('target') or ('windows-x64' if sys.platform == 'win32' else 'linux-x64'),
                None if why else {'commit': commit, 'date': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d'),
                                  'jobs': summary(counts), 'runtime': runtime}))
        print(f'{"ok  " if why is None else "FAIL"} {name} ({seconds} s)' + ('' if why is None else f': {why}; see {os.path.relpath(logs, ROOT)}/{name}.{tier}.log'), flush=True)
        if why: failed.append(name)
    if not listing: print(f'{tier}: {ran} run, {skipped} unchanged, {len(failed)} failed')
    return failed

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('names', nargs='*'); a.add_argument('--tier', choices=TIERS, default='smoke')
    a.add_argument('--config', default=os.environ.get('ANACHRON_CHECKS') or ROOT + '/tools/checks/local.json')
    a.add_argument('--force', action='store_true'); a.add_argument('--list', action='store_true')
    o = a.parse_args()
    cfg = load_config(o.config)
    os.environ.update(cfg.get('env', {}))
    if o.force: os.environ['RERUN'] = '1'
    sys.exit(1 if run(cfg, o.names, o.tier, o.force, o.list) else 0)

if __name__ == '__main__': main()
