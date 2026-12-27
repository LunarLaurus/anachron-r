#!/usr/bin/env python3
"""Jobs for the corpus groups that are not shared programs: validate/regress, validate/link and validate/asm.
Each job is a folder with its input files and an ARGS file, the form that tools/recompile.py verify reads.
    corpus_jobs.py regress OUT [--tool CL]      one job per 'job:' line of each case.txt (the tool name is the first word)
    corpus_jobs.py link OUT CC [--toolset DIR]  objects are made by CC (a native compiler), then one LINK job per case
    corpus_jobs.py asm OUT                      one TASM job per .asm file whose takes: line names TASM
Cases that need more than one tool run in turn (a compile, then a link or a librarian step) get no job. They come back
in the skipped list, so nothing is reported as passed that was not run."""
import glob, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.abspath(os.path.join(HERE, '..', '..', 'validate'))
NOT_INPUT = ('case.txt', 'expected.txt')

def read(path):
    with open(path, encoding='utf-8', errors='replace') as f: return f.read()

def write(path, text):
    with open(path, 'w', newline='') as f: f.write(text)

def read_case(folder):
    """every key of a case.txt, as a list of its values (a key may repeat: 'job:' does)"""
    out = {}
    for line in read(os.path.join(folder, 'case.txt')).splitlines():
        if ':' in line and not line.startswith(' '):
            k, v = line.split(':', 1); out.setdefault(k.strip(), []).append(v.strip())
    return out

def first(m, key, default=''):
    return m.get(key, [default])[0]

def inputs(folder, dst):
    """copy the case's own files into a job folder (not its manifest or expected output)"""
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(folder):
        if f not in NOT_INPUT and os.path.isfile(os.path.join(folder, f)): shutil.copy(os.path.join(folder, f), dst)

def cases(group):
    return sorted(f.rstrip('/') for f in glob.glob(os.path.join(CORPUS, group, '*/')))

def regress(out, tool=None):
    """(jobs, skipped): one job per 'job:' line, filtered by the tool named first on it"""
    jobs, skipped = [], []
    for folder in cases('regress'):
        name, m = os.path.basename(folder), read_case(folder)
        if not m.get('job'):
            skipped.append((name, 'needs more than one tool run (no job: line)')); continue
        for i, line in enumerate(m['job']):
            t, _, args = line.partition(' ')
            if tool and t.upper() != tool.upper(): continue
            job = os.path.join(out, f'{name}-{i}'); inputs(folder, job)
            write(os.path.join(job, 'ARGS'), args.strip() + '\n'); jobs.append(job)
    return jobs, skipped

def link(out, cc, toolset=None):
    """(jobs, skipped). cc is the native compiler that makes the objects; it is run in each job's folder"""
    if not cc: raise ValueError('link jobs need the native compiler that makes the objects (CC)')
    env = dict(os.environ, TOOLSET=os.path.abspath(toolset)) if toolset else dict(os.environ)
    jobs, skipped = [], []
    for folder in cases('link'):
        name, m = os.path.basename(folder), read_case(folder)
        srcs = first(m, 'sources').split()
        if m.get('archive'): skipped.append((name, 'links a library that a LIB step makes first')); continue
        if any(s.endswith(('.rc', '.def')) for s in srcs): skipped.append((name, 'needs an RC or IMPLIB step first')); continue
        if not any(s.endswith(('.c', '.cpp')) for s in srcs): skipped.append((name, 'no sources')); continue
        job = os.path.join(out, name); inputs(folder, job)
        objs = []
        for src in srcs:
            r = subprocess.run([cc, '/c', *first(m, 'cc_flags').split(), src], cwd=job, env=env, capture_output=True)
            stem = os.path.splitext(src)[0].upper() + '.OBJ'
            if r.returncode or not os.path.exists(os.path.join(job, stem)):
                raise RuntimeError(f'{name}: {cc} did not make {stem}: {r.stdout[-200:]!r}')
            objs.append(stem[:-4])
        # LINK's prompts, one per line: objects and switches, program, map, libraries, then the module definition file
        switches = first(m, 'link_flags')
        rsp = 'PROG.LNK'
        write(os.path.join(job, rsp), '+'.join(objs) + (f' {switches}' if switches else '') + '\r\nPROG.EXE\r\nPROG.MAP\r\n\r\n;\r\n')
        write(os.path.join(job, 'ARGS'), f'@{rsp}\n'); jobs.append(job)
    return jobs, skipped

def asm(out):
    """(jobs, skipped): TASM in MASM mode (/ML) for each source that names TASM in its takes: line"""
    jobs, skipped = [], []
    for f in sorted(glob.glob(os.path.join(CORPUS, 'asm', '*', '*.asm'))):
        name = os.path.basename(os.path.dirname(f)) + '-' + os.path.splitext(os.path.basename(f))[0]
        takes = [l for l in read(f).splitlines() if l.startswith('; takes:')]
        if not takes or 'TASM' not in takes[0]:
            skipped.append((name, 'no TASM in the takes: line')); continue
        job = os.path.join(out, name); inputs(os.path.dirname(f), job)
        shutil.copy(f, job)
        write(os.path.join(job, 'ARGS'), f'/ML {os.path.basename(f)}\n'); jobs.append(job)
    return jobs, skipped

if __name__ == '__main__':
    group, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    if group == 'regress':
        tool = sys.argv[sys.argv.index('--tool') + 1] if '--tool' in sys.argv else None
        jobs, skipped = regress(out, tool)
    elif group == 'link':
        toolset = sys.argv[sys.argv.index('--toolset') + 1] if '--toolset' in sys.argv else None
        jobs, skipped = link(out, sys.argv[3], toolset)
    elif group == 'asm':
        jobs, skipped = asm(out)
    else: sys.exit(__doc__)
    print(f'{len(jobs)} jobs in {out}')
    for name, why in skipped: print(f'skipped {name}: {why}')
