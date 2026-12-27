#!/usr/bin/env python3
"""Are the differences in ILINK32 5.02's .ILF and .ILS files heap addresses and nothing else?
usage: tools/checks/ilink_state.py KEEP SPEC INSTALL JOBS   (KEEP from `recompile.py verify ... --keep KEEP`)
The files are images of the linker's memory. A difference is accepted only as a word on a word boundary that is, on both
sides, an address in the first 1.3 MB of the linker's heap, with the same tag in its top two bits, and only at a place
where the original itself changes when its heap is moved by a longer environment. It masks nothing: verify still reports
these files. Whether the addresses matter is tools/checks/relink_ilink.py's question."""
import collections, os, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HEAP = range(0x00bd0000, 0x00d00000)

PADS = (100, 3000, 20000)                                    # lengths of an unused environment variable

def padded(env, pad):
    return dict(env, ANACHRON_HEAP_PAD='x' * pad)

def moved(base, others):
    """offsets of the words of `base` that another run of the original holds differently"""
    return {at for other in others if len(other) == len(base) for at in range(0, len(base), 4) if base[at:at + 4] != other[at:at + 4]}

def unexplained(a, b, places):
    """offsets of the words that differ in any other way (the whole length, if that differs)"""
    if len(a) != len(b): return [min(len(a), len(b))]
    bad = []
    for at in range(0, len(a), 4):
        x, y = a[at:at + 4], b[at:at + 4]
        if x == y: continue
        x, y = int.from_bytes(x, 'little'), int.from_bytes(y, 'little')
        if not (at in places and x >> 30 == y >> 30 and x & 0x3fffffff in HEAP and y & 0x3fffffff in HEAP): bad.append(at)
    return bad

def main(keep, spec, install, jobs):
    sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp']
    import recompile as r
    t = r.Tool(spec, 'linux-x64'); install = t.install(os.path.abspath(install)); count = collections.Counter()
    scratch = tempfile.mkdtemp(prefix='ilink-state'); env, d = r.wine_prefix(t, install, scratch)
    for job in sorted(os.listdir(keep + '/original')):
        folder = f'{keep}/original/{job}'                    # holds only the files that differed, and console output
        if not os.path.isdir(folder): continue
        ours = {n.upper(): n for n in os.listdir(f'{keep}/native/{job}')}
        runs = []
        for pad in PADS:
            shutil.rmtree(d, ignore_errors=True); r.copy_job(f'{os.path.abspath(jobs)}/{job}', d)
            r.run_wine(t, padded(env, pad), d, r.args_of(f'{os.path.abspath(jobs)}/{job}'))
            runs.append({n.upper(): data for n, data in r.snapshot(d).items()})
        for name in sorted(os.listdir(folder)):
            if not name.upper().endswith(('.ILF', '.ILS')): count['other files'] += 1; print(f'{job}/{name}: not a state file'); continue
            if name.upper() not in ours: count['missing'] += 1; print(f'{job}/{name}: the native build wrote no such file'); continue
            with open(f'{folder}/{name}', 'rb') as f: a = f.read()
            with open(f'{keep}/native/{job}/{ours[name.upper()]}', 'rb') as f: b = f.read()
            bad = unexplained(a, b, moved(a, [run.get(name.upper(), b'') for run in runs]))
            count['state files'] += 1
            count['words'] += sum(a[i:i + 4] != b[i:i + 4] for i in range(0, len(a), 4))
            count['unexplained'] += len(bad)
            if bad: print(f'{job}/{name}: unexplained at ' + ', '.join(hex(i) for i in bad[:8]))
    shutil.rmtree(scratch, ignore_errors=True)
    print(dict(count))
    if not count['state files']: print('no state file was compared: the check proves nothing')
    return verdict(count)

def verdict(count):
    """0 only when at least one state file was compared and every difference was a heap address"""
    return 1 if count['unexplained'] or count['other files'] or count['missing'] or not count['state files'] else 0

if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:5]))
