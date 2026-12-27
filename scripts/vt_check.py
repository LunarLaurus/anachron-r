#!/usr/bin/env python3
"""Look up the SHA-256 of install media, and of every program inside them, on VirusTotal. Only hashes are sent.
usage: python3 -I scripts/vt_check.py [--list | --known] [--out REPORT.json] PATH...
The key of a free account goes in the VT_API_KEY environment variable. --list sends nothing and needs no key.
--known needs no key either: it asks CIRCL hashlookup, which includes NIST's NSRL, whether each hash is of known
software. That is not a virus scan. It exits 3 if any hash is not listed.
The free API allows 4 lookups a minute and 500 a day and is for non-commercial use. A report file is read back, so a
later run only looks up what is missing. Exits 1 if anything was flagged, 3 if anything is still unknown, not analysed or not opened."""
import argparse, hashlib, json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request

PACKED = ('.zip', '.7z', '.rar', '.iso', '.img', '.ima', '.cab', '.pak', '.arj', '.lzh', '.z', '_')
PROGRAMS = ('.exe', '.dll', '.com', '.sys', '.ovl', '.vxd', '.drv', '.386', '.386_')
API = 'https://www.virustotal.com/api/v3/files/'
CIRCL = 'https://hashlookup.circl.lu/lookup/sha256/'

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''): h.update(block)
    return h.hexdigest()

LIMIT, RATIO = 8 << 30, 200        # an archive may unpack to this many bytes, and to this many times its own size

def seven(*args):
    """runs 7z; without 7z no archive can be opened, so the run ends with 3, the code of a check that could not finish"""
    try: return subprocess.run(['7z', *args], capture_output=True)
    except FileNotFoundError:
        print('7z is not installed (p7zip-full, or 7-Zip on Windows): archives cannot be opened', file=sys.stderr)
        sys.exit(3)

def too_big(path, budget=None):
    """why an archive is not to be unpacked, from its own listing, or None; budget is [bytes left] for an archive and
    everything nested in it, and is reduced by what this one unpacks to"""
    p = seven('l', '-slt', '-p-', os.path.abspath(path))
    total = sum(int(l[7:]) for l in p.stdout.decode('latin1').splitlines() if l.startswith('Size = ') and l[7:].strip().isdigit())
    left = LIMIT if budget is None else budget[0]
    if total > left or total > max(os.path.getsize(path) * RATIO, 64 << 20): return f'would unpack to {total} bytes'
    if budget is not None: budget[0] -= total

def analysed(stats):
    """all zeros means VirusTotal has the file but has not analysed it"""
    return bool(stats) and any(stats.values())

def walk(path, label, found, notes, depth=0, budget=None):
    """found gets {sha256: name} for every archive and program; notes gets what could not be opened. What is unpacked at
    once (an archive and the archives nested in it) is at most LIMIT bytes; an archive's share is given back when its
    temporary folder is removed, so siblings do not count against each other."""
    if budget is None: budget = [LIMIT]
    if os.path.islink(path): return
    if os.path.isdir(path):
        for n in sorted(os.listdir(path)): walk(os.path.join(path, n), f'{label}/{n}', found, notes, depth, budget)
        return
    low = path.lower()
    with open(path, 'rb') as f: magic = f.read(2)
    packed = low.endswith(PACKED)
    if not (packed or magic == b'MZ' or low.endswith(PROGRAMS)): return
    found.setdefault(sha256(path), label)
    if not packed: return
    if depth >= 4: notes.append(f'{label}: nested too deep, not opened'); return
    before = budget[0]
    why = too_big(path, budget)
    if why: notes.append(f'{label}: {why}, not opened'); return
    share = before - budget[0]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            p = seven('x', '-y', '-p-', f'-o{tmp}', os.path.abspath(path))
            if p.returncode: notes.append(f'{label}: 7z could not open all of it')
            walk(tmp, label + '!', found, notes, depth + 1, budget)
    finally:
        budget[0] += share                                       # its folder is gone

def lookup(digest, key):
    """counts of the last analysis, or None when VirusTotal has never seen the file"""
    req = urllib.request.Request(API + digest, headers={'x-apikey': key})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)['data']['attributes']['last_analysis_stats']
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise

def known(digest):
    """True when CIRCL hashlookup lists the file"""
    try:
        with urllib.request.urlopen(CIRCL + digest, timeout=60): return True
    except urllib.error.HTTPError as e:
        if e.code == 404: return False
        raise

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('paths', nargs='+'); ap.add_argument('--list', action='store_true'); ap.add_argument('--known', action='store_true'); ap.add_argument('--out', default='vt-report.json')
    a = ap.parse_args()
    found, notes = {}, []
    for p in a.paths:
        if not os.path.exists(p): sys.exit(f'{p}: no such file')
        walk(p, os.path.basename(os.path.abspath(p)), found, notes)
    for n in notes: print('note:', n)
    if a.list:
        for digest, name in sorted(found.items(), key=lambda x: x[1]): print(digest, name)
        print(f'{len(found)} hashes'); sys.exit(3 if notes else 0)
    if a.known:
        unlisted = []
        for digest, name in sorted(found.items(), key=lambda x: x[1]):
            if not known(digest): unlisted.append((digest, name))
            time.sleep(0.3)
        for digest, name in unlisted: print('  not listed', digest, name)
        print(f'{len(found)} hashes, {len(found) - len(unlisted)} known software, {len(unlisted)} not listed')
        sys.exit(3 if unlisted or notes else 0)
    key = os.environ.get('VT_API_KEY') or sys.exit('set VT_API_KEY, or use --list')
    report = {}
    if os.path.exists(a.out):
        with open(a.out) as f: report = json.load(f)
    todo = [d for d in found if not analysed((report.get(d) or {}).get('stats'))]
    for i, digest in enumerate(todo):
        if i: time.sleep(15.5)
        try: stats = lookup(digest, key)
        except (urllib.error.URLError, OSError) as e:
            print(f'stopped after {i} of {len(todo)}: {e}. Run again later.'); break
        report[digest] = {'name': found[digest], 'stats': stats}
        print(f'{i + 1}/{len(todo)} {found[digest]}: {stats}', flush=True)
        with open(a.out, 'w') as f: json.dump(report, f, indent=1)
    flagged, unknown = [], []
    for digest, name in found.items():
        stats = (report.get(digest) or {}).get('stats')
        if not analysed(stats): unknown.append(name)
        elif stats.get('malicious') or stats.get('suspicious'):
            flagged.append(f'{name}: {stats.get("malicious", 0)} malicious, {stats.get("suspicious", 0)} suspicious')
    print(f'{len(found)} hashes, {len(flagged)} flagged, {len(unknown)} unknown to VirusTotal or not looked up')
    for x in flagged: print('  flagged', x)
    for x in unknown: print('  unknown', x)
    for x in notes: print('  not opened', x)
    sys.exit(1 if flagged else 3 if unknown or notes else 0)

if __name__ == '__main__': main()
