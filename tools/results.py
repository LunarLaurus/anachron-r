#!/usr/bin/env python3
"""The results file behind the status table (docs/results.json) and the stamp that makes a result stale.
It holds counts, commits and dates only: nothing produced by or from an original tool."""
import glob, hashlib, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Everything that can change a verdict or a built program. Test files are left out: they change neither.
RUNTIME = ('native/*.c', 'native/*.h', 'native/*.py', 'recomp/*.py', 'recomp/*.h', 'recomp/*.c', 'recomp/*.sh',
           'tools/*.py', 'tools/*.json', 'tools/checks/*.py', 'tools/jobs/*.py', 'validate/*.py', '*.sh')

def runtime_hash(root=ROOT):
    """changes when shared runtime code changes; the same with either kind of line ending"""
    h = hashlib.sha256()
    for pattern in RUNTIME:
        for path in sorted(glob.glob(f'{root}/{pattern}')):
            if os.path.basename(path).startswith(('test_', 'selftest')): continue
            with open(path, 'rb') as f: h.update(os.path.relpath(path, root).replace(os.sep, '/').encode() + b'\0' + f.read().replace(b'\r\n', b'\n') + b'\0')
    return h.hexdigest()[:16]

def load(path):
    if not os.path.exists(path): return {}
    with open(path, encoding='utf-8') as f: return json.load(f)     # a damaged file is an error, not an empty one

def store(path, name, platform, entry):
    """entry None removes the stamp: a failed full run must not leave an older pass standing. The caller holds the lock."""
    data = load(path)
    if entry: data.setdefault(name, {})[platform] = entry
    elif name in data:
        data[name].pop(platform, None)
        if not data[name]: del data[name]
    with open(path + '.new', 'w', encoding='utf-8', newline='\n') as f: json.dump(data, f, indent=1, sort_keys=True); f.write('\n')
    os.replace(path + '.new', path)
