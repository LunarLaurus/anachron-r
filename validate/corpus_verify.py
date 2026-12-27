#!/usr/bin/env python3
"""Compare a recompiled tool with the original on the regress, link or asm groups of the corpus.
usage: corpus_verify.py GROUP TOOL INSTALL [--tool CL] [--cc NATIVE_CL] [--toolset DIR] [--keep DIR]
    GROUP    regress, link or asm
    TOOL     a name under tools/ (the recompiled tool, built with tools/recompile.py build first)
    INSTALL  the original's install folder (BIN, INCLUDE, LIB). Without one the run is SKIPPED, never passed.
    --tool   regress: the tool whose jobs to run, as the first word of each job: line (CL, BCC32, RC, ...)
    --cc     link: the native compiler that makes the objects for the LINK jobs
Exit status: 0 every job matched, 1 a job differed or the driver failed, 2 bad arguments, 3 SKIPPED (no original or no jobs).
REF_CACHE and NO_REF_CACHE are read by tools/recompile.py, so they apply here unchanged."""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'jobs'))
import corpus_jobs

def opt(name):
    if name not in sys.argv: return None
    i = sys.argv.index(name)
    if i + 1 >= len(sys.argv): sys.exit(__doc__)
    v = sys.argv[i + 1]; del sys.argv[i:i + 2]; return v

def skipped(why):
    print(f'SKIPPED: {why}'); sys.exit(3)

def passed(code, output):
    """verify exits 0 when an original hung: that job was not compared, so it does not count as matched"""
    return code == 0 and "'original hung'" not in output

def main():
    keep = opt('--keep'); tool_filter = opt('--tool'); cc = opt('--cc'); toolset = opt('--toolset')
    if len(sys.argv) != 4 or sys.argv[1] not in ('regress', 'link', 'asm'): sys.exit(__doc__)
    group, tool, install = sys.argv[1], sys.argv[2], sys.argv[3]
    if not os.path.isdir(install): skipped(f'no original install at {install}; nothing was compared')
    if not os.path.exists(os.path.join(ROOT, 'tools', tool + '.json')): sys.exit(f'no tools/{tool}.json: build the tool first')
    work = keep or tempfile.mkdtemp(prefix='corpus-jobs')
    try:
        if group == 'regress': jobs, why = corpus_jobs.regress(work, tool_filter)
        elif group == 'link':
            if not cc: sys.exit('link needs --cc, the native compiler that makes the objects')
            jobs, why = corpus_jobs.link(work, cc, toolset)
        else: jobs, why = corpus_jobs.asm(work)
        for name, reason in why: print(f'skipped {name}: {reason}')
        if not jobs: skipped(f'{group} has no jobs for this tool; {len(why)} cases were not runnable as jobs')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'recompile.py'), 'verify', tool, install, work], stdout=subprocess.PIPE, text=True, errors='replace')
        print(r.stdout, end='')
        print(f'{len(jobs)} jobs run, {len(why)} cases skipped (see above)')
        sys.exit(0 if passed(r.returncode, r.stdout) else 1)
    finally:
        if not keep: shutil.rmtree(work, ignore_errors=True)

if __name__ == '__main__': main()
