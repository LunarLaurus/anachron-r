#!/usr/bin/env python3
"""Jobs for LINK /edit (EDITBIN), /bind and /rebase among them: a program and two DLLs it imports from, then one edit.
usage: editbin_jobs.py OUT SEED COUNT CL LINK TOOLSET [bind]    (bind: every job is /bind with no path= on a program
that imports system DLLs, see docs/quirks.md; CL, LINK: built ms-vc-*-r and ms-vc-link-*-r; TOOLSET: the
folder with BIN, INCLUDE and LIB)"""
import os, random, shutil, subprocess, sys, tempfile
out, seed, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
CL, LINK, TOOLSET = (os.path.abspath(x) for x in sys.argv[4:7])
env = dict(os.environ, TOOLSET=TOOLSET)
rng = random.Random(seed)

def tool(exe, d, args):
    r = subprocess.run([exe, args], cwd=d, env=env, capture_output=True, timeout=600)
    if r.returncode: sys.exit(f'{args}: {(r.stdout + r.stderr).decode("latin1")[-600:]}')

for i in range(n):
    d = f'{out}/{i:04d}'; os.makedirs(d); src = tempfile.mkdtemp(); kind = i % 10
    # Without the C run-time only our own DLLs are imported. /bind with no path looks where the machine keeps its DLLs, so a
    # program that imports KERNEL32 would be bound to whatever copy the reference run has.
    bind = sys.argv[7:] == ['bind']
    crt = bind or kind not in (1, 2, 3)
    na, nb = rng.randint(1, 12), rng.randint(1, 12)
    def source(name, text):
        with open(f'{src}/{name}.c', 'w') as f: f.write(text)
        tool(CL, src, f'/nologo /c /O{rng.choice("12d")} {name}.c')
    source('b', ''.join(f'int b{k}(int x) {{ return x * {rng.randint(2, 99)} + {k}; }}\n' for k in range(nb)) + f'int bdata = {rng.randint(1, 999)};\n')
    used = rng.sample(range(nb), rng.randint(1, nb))
    source('a', ''.join(f'int b{k}(int);\n' for k in used) + ''.join(f'int a{k}(int x) {{ return b{rng.choice(used)}(x) + {rng.randint(1, 99)}; }}\n' for k in range(na)))
    calls = ''.join(f' t += a{k}(t);\n' for k in rng.sample(range(na), rng.randint(1, na))) + ''.join(f' t += b{k}(t);\n' for k in rng.sample(range(nb), rng.randint(1, nb)))
    decl = ''.join(f'int a{k}(int);\n' for k in range(na)) + ''.join(f'int b{k}(int);\n' for k in range(nb))
    if crt: source('t', '#include <stdio.h>\n' + decl + f'int main(void) {{ int t = {rng.randint(1, 99)};\n{calls} printf("%d\\n", t); return 0; }}\n')
    else: source('t', decl + f'int start(void) {{ int t = {rng.randint(1, 99)};\n{calls} return t; }}\n')
    base = 0x10000000 + rng.randrange(0, 64) * 0x10000
    tool(LINK, src, f'/nologo /DLL /NOENTRY /NODEFAULTLIB /BASE:{base:#x} /OUT:b.dll b.obj ' + ' '.join(f'/EXPORT:b{k}' for k in range(nb)) + ' /EXPORT:bdata,DATA')
    tool(LINK, src, f'/nologo /DLL /NOENTRY /NODEFAULTLIB /OUT:a.dll a.obj b.lib ' + ' '.join(f'/EXPORT:a{k}' for k in range(na)))
    tool(LINK, src, '/nologo /OUT:t.exe t.obj a.lib b.lib' + ('' if crt else ' /NODEFAULTLIB /ENTRY:start /SUBSYSTEM:CONSOLE') + (' /RELEASE' if i % 3 == 0 else ''))
    for f in ('a.dll', 'b.dll', 't.exe'):
        shutil.copy(f'{src}/{f}', d); os.utime(f'{d}/{f}', (946684800, 946684800))
    shutil.rmtree(src)
    where = f'{rng.randrange(0x200, 0x600) * 0x100000:#x}'
    args = ['/edit /bind:path=. t.exe', '/edit /bind:path=. t.exe', '/edit /bind t.exe', '/edit /bind:path=. a.dll',
            '/edit /bind:path=. t.exe a.dll', f'/edit /rebase:base={where} a.dll b.dll', '/edit /release t.exe a.dll',
            f'/edit /stack:{rng.randrange(1, 64) * 0x10000:#x},0x2000 /heap:{rng.randrange(1, 64) * 0x10000:#x} t.exe',
            '/edit /section:.data,rws /swaprun:net,cd /largeaddressaware t.exe', '/edit /bind:path=. t.exe'][kind]
    if bind: args, kind = '/edit /bind t.exe', 0
    if kind == 9: os.remove(f'{d}/b.dll')                # one of the DLLs to bind against is missing
    with open(f'{d}/ARGS', 'w') as f: f.write(args)
