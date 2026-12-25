#!/usr/bin/env python3
"""The shared test programs built by the recompiled compiler and linker alone, then run: each has to print what it should.
usage: run_programs.py COMPILER_SPEC LINKER_SPEC INSTALL ["OPTIONS"] ...     e.g. ms-vc-7.1-r ms-vc-link-7.1-r /path/to/tree "/O2 /GX /GR"
INSTALL may be two folders joined by a comma when the compiler and the linker come from different ones.
This needs no original program: Wine only runs the result (on Windows it runs directly)."""
import os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp', ROOT + '/tools/jobs']
import recompile as r
from program_jobs import programs
cl, link = r.Tool(sys.argv[1]), r.Tool(sys.argv[2]); trees = [os.path.abspath(x) for x in sys.argv[3].split(',')]
options = sys.argv[4:] or ['/O2 /GX /GR']
needs = ('c89', 'cxx-early', 'cxx98')
work = tempfile.mkdtemp(prefix='runprog'); wine = []; env = dict(os.environ)
if sys.platform != 'win32':
    env = {'HOME': os.environ.get('HOME', '/root'), 'PATH': '/usr/bin:/bin', 'WINEPREFIX': work + '/prefix', 'WINEDEBUG': '-all'}; wine = ['wine']
    subprocess.run(['wineboot', '-i'], env=env, capture_output=True, check=True); subprocess.Popen(['wineserver', '-p60'], env=env).wait(); r.stop_wine_at_exit(env)
bad = good = 0
for opts in options:
    for name, folder, sources in programs(needs, 32):
        d = work + '/p'; shutil.rmtree(d, ignore_errors=True); shutil.copytree(folder, d)
        def step(tool, tree, args): return subprocess.run([tool.exe, args], cwd=d, env=dict(os.environ, TOOLSET=tree), capture_output=True, text=True, errors='replace')
        o = opts if sources[0].endswith('.cpp') else opts.replace('/GX', '').replace('/GR', '')
        a = step(cl, trees[0], f'/nologo /c {o} ' + ' '.join(sources)); why = a.stdout[-600:] + a.stderr[-300:] if a.returncode else ''
        if not why:
            a = step(link, trees[-1], '/nologo /OUT:prog.exe ' + ' '.join(os.path.splitext(f)[0] + '.obj' for f in sources)); why = a.stdout[-600:] + a.stderr[-300:] if a.returncode else ''
        if not why:
            exe = next(f for f in os.listdir(d) if f.lower() == 'prog.exe')
            try: p = subprocess.run([*wine, d + '/' + exe], cwd=d, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=300)
            except subprocess.TimeoutExpired: bad += 1; print(name, f'[{o}] did not end'); continue
            want = open(folder + 'expected.txt', 'rb').read().replace(b'\r', b''); got = p.stdout.replace(b'\r', b'')
            if p.returncode or got != want: why = f'ran with exit code {p.returncode}, output {"right" if got == want else "wrong: " + repr(got[-300:])}'
        if why: bad += 1; print(name, f'[{o}]', why.strip())
        else: good += 1
print(f'{good} right, {bad} wrong')
if wine: subprocess.run(['wineserver', '-k'], env=env, capture_output=True)
shutil.rmtree(work, ignore_errors=True)
sys.exit(bad > 0)
