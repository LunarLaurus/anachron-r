#!/usr/bin/env python3
"""Run a target's test cases through dosbuild.py and record the results.

A target is a JSON file in targets/ that names a toolset, the DOS environment,
and an ordered list of cases. Each case runs in a fresh work folder. A case may
take its input from an earlier case with "src": "@case:<name>".

Each case is checked against its "expect" list. Results go to
results/<target>/<UTC timestamp>.json, so every iteration can be compared with
the one before it.

Statuses per case:
  pass      all expected files exist and are non-empty (and twice-check identical)
  missing   the run finished but expected files were not produced
  timeout   DOSBox-X did not exit before the timeout (a hang)
  error     dosbuild itself failed
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOSBUILD = os.path.join(HERE, 'dosbuild.py')
RUNS = os.path.join(ROOT, 'runs', 'harness')


def run_case(target, case, out_dirs):
    src = case['src']
    if src.startswith('@case:'):
        src = out_dirs[src[len('@case:'):]]
    else:
        src = os.path.join(ROOT, src)
    out = os.path.join(RUNS, target['name'], case['name'])
    args = [sys.executable, '-I', DOSBUILD,
            '--toolset', target['toolset'], '--src', src, '--out', out,
            '--dos-version', target.get('dos_version', '5.0'),
            '--timeout', str(case.get('timeout', 120))]
    for k, v in target.get('env', {}).items():
        args += ['--env', f'{k}={v}']
    for c in target.get('cpu', []):
        args += ['--cpu', c]
    for c in case['cmds']:
        args += ['--cmd', c]
    if case.get('twice'):
        args += ['--twice']

    # A hung DOSBox-X can survive dosbuild's timeout, so clear it before the next case.
    subprocess.run(['pkill', '-f', 'dosbox-x -conf'], capture_output=True)
    try:
        p = subprocess.run(args, capture_output=True, text=True,
                           timeout=case.get('timeout', 120) * 2 + 60)
        log = p.stdout + p.stderr
    except subprocess.TimeoutExpired as e:
        return {'case': case['name'], 'status': 'error', 'detail': 'harness timeout',
                'out': out}

    statuses = re.findall(r'status=(\w+)', log)
    identical = 'IDENTICAL' in log
    differ = 'DIFFER' in log

    result = {'case': case['name'], 'out': out, 'dosbox_status': statuses}
    if p.returncode != 0 and not os.path.isdir(out):
        result.update(status='error', detail=log[-400:])
        return result
    if 'timeout' in statuses:
        result.update(status='timeout', detail='DOSBox-X did not exit')
        return result

    missing = []
    for name in case.get('expect', []):
        f = os.path.join(out, name)
        if not os.path.isfile(f) or os.path.getsize(f) == 0:
            missing.append(name)
    if missing:
        result.update(status='missing', detail='missing or empty: ' + ', '.join(missing))
    elif case.get('twice') and differ:
        result.update(status='fail', detail='two runs differ')
    else:
        result.update(status='pass', detail='identical across two runs' if identical else '')
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('target', help='path to a target JSON file')
    a = ap.parse_args()
    target = json.load(open(a.target))
    out_dirs = {}
    results = []
    for case in target['cases']:
        r = run_case(target, case, out_dirs)
        out_dirs[case['name']] = r.get('out')
        results.append(r)
        print(f"{r['status']:8} {case['name']:24} {r.get('detail', '')}")

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rdir = os.path.join(ROOT, 'results', target['name'])
    os.makedirs(rdir, exist_ok=True)
    rpath = os.path.join(rdir, stamp + '.json')
    with open(rpath, 'w') as fh:
        json.dump({'target': target['name'], 'time': stamp, 'results': results}, fh, indent=2)
    passed = sum(r['status'] == 'pass' for r in results)
    print(f"{passed}/{len(results)} passed; wrote {os.path.relpath(rpath, ROOT)}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
