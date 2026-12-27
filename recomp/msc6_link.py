#!/usr/bin/env python3
"""Differential test of the recompiled C 6.00A driver building programs: CL compiles AND links, the original under
DOSBox being the reference. Every file left in the case's folder (objects, program, map), the console output and the exit
code are compared.

usage: msc6_link.py [--count N] [--seed S] [--keep]
env: TOOLSET  a C 6.00A folder whose BIN also holds LINK.EXE, with INCLUDE and LIB holding {S,M,L}LIBCE.LIB
               (CL asks for those names; an install that only has {S,M,L}LIBC7.LIB needs them copied to these)
     DOSBOX   the x87 build      NATIVE  the msc6-r under test (default build/msc6-linux-x64/msc6-r)
     REF_CACHE  where what the original made is kept (default .deps/refcache-msc6). Only matching cases are kept.
                NO_REF_CACHE=1 runs every original again"""
import argparse, hashlib, os, random, re, shlex, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import msc6_progen

NAMES = ['gs2', 'gs', 'ps', 'gu', 'arr', 'mat', 'pi', 'buf', 'fp'] + [f'g{i}' for i in range(8)] + [f'd{i}' for i in range(3)] + [f'f{i}' for i in range(6)]

def module(r, k, small=False):
    """a random program whose external names carry the module's number, so that several link together"""
    text = msc6_progen.program(r)
    # C 6.00 stops with C1001 on many of the larger random programs, and one such module loses the whole program
    if small: text = min([text] + [msc6_progen.program(random.Random(r.random())) for _ in range(5)], key=len)
    head, body = text.split('struct S {', 1)
    renames = ''.join(f'#define {n} m{k}_{n}\n' for n in NAMES)
    return head + renames + 'struct S {' + body

def sources(rng, n, extra=''):
    """n modules; the first has main, which refers to a function of each of the others"""
    out = {}
    for k in range(n):
        text = module(random.Random(rng.random()), k, n > 1)
        if k == 0:
            decls = ''.join(f'extern int link{j}(void);\n' for j in range(1, n))
            calls = ''.join(f'    t += link{j}();\n' for j in range(1, n))
            text += f'\n{extra}{decls}int main(void)\n{{\n    int t = 0;\n{calls}    return t;\n}}\n'
        else:
            text += f'\nint link{k}(void) {{ return (int)sizeof m{k}_buf + m{k}_arr[{k & 15}]; }}\n'
        out['ABCDEFGHIJKL'[k] + '.C'] = text
    return out

KINDS = ['one', 'two', 'many', 'named', 'mapped', 'debug', 'linkopts', 'stack', 'objects', 'library',
         'large', 'noentry', 'unresolved', 'duplicate', 'syntax', 'missing']

def case(i, seed):
    """(kind, files, [command tails]); each tail is one run of CL"""
    rng = random.Random(seed * 1009 + i)
    kind = KINDS[i % len(KINDS)]
    opt = rng.choice(['/Od', '/Ox', '/Os', '/Ot', '/Oi /Ol', '/G2 /Ox', '/Od /Gs', '/W3 /Ox'])
    mem = rng.choice(['', '/AS ', '/AM ', '/AL ', '/AC '])
    if mem == '/AC ': mem = '/AL '                        # no compact library in the set
    o = mem + opt
    if kind == 'one':
        return kind, sources(rng, 1), [f'{o} A.C']
    if kind == 'two':
        return kind, sources(rng, 2), [f'{o} A.C B.C']
    if kind == 'many':
        n = rng.randint(3, 6); s = sources(rng, n)
        return kind, s, [f'{o} {" ".join(s)}']
    if kind == 'named':
        return kind, sources(rng, 2), [f'{o} /Fe{rng.choice(["OUT", "P1.EXE", "Prog.bin"])} /Fm{rng.choice(["", "M1", "M2.LST"])} A.C B.C']
    if kind == 'mapped':
        return kind, sources(rng, 3), [f'{o} /Fm A.C B.C C.C /link {rng.choice(["/LI", "/MAP", "/NOI /MAP", "/LI /MAP"])}']
    if kind == 'debug':
        return kind, sources(rng, rng.randint(1, 3)), [f'{mem}{rng.choice(["/Od /Zi", "/Zi", "/Od /Zi /Gs", "/Zd"])} ' + 'A.C']
    if kind == 'linkopts':
        return kind, sources(rng, 2), [f'{o} A.C B.C /link ' + rng.choice(['/EXEPACK', '/PACKCODE /FARCALL', '/SEGMENTS:200', '/NOPACKCODE /MAP', '/ALIGN:16', '/DOSSEG /LI /MAP', '/INFORMATION'])]
    if kind == 'stack':
        return kind, sources(rng, 1), [f'{o} /F {rng.choice(["800", "1000", "2000", "4000"])} A.C']
    if kind == 'objects':
        return kind, sources(rng, 3), [f'/c {o} B.C', f'/c {o} C.C', f'{o} A.C B.OBJ C.OBJ']
    if kind == 'library':
        return kind, sources(rng, 2), [f'/nologo {o} A.C B.C {"L" if "/AL" in o else "M" if "/AM" in o else "S"}LIBCE.LIB']
    if kind == 'large':
        s = sources(rng, 9)
        return kind, s, [f'{rng.choice(["/AL ", "/AM "])}{opt} /Fm {" ".join(s)}']
    if kind == 'noentry':
        s = {'A.C': module(random.Random(rng.random()), 0)}
        return kind, s, [f'{o} A.C']
    if kind == 'unresolved':
        return kind, sources(rng, 1, extra='extern int nowhere(int);\nint g(void) { return nowhere(1); }\n'), [f'{o} A.C']
    if kind == 'duplicate':
        s = sources(rng, 2); s['B.C'] += '\nint main(void) { return 1; }\n'
        return kind, s, [f'{o} A.C B.C']
    if kind == 'syntax':
        s = sources(rng, 2); s['B.C'] += '\nint broken(void) { return nothing }\n'
        return kind, s, [f'{o} A.C B.C']
    return kind, sources(rng, 1), [f'{o} A.C NOSUCH.C']

def toolset_digest(tool, box):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(tool):
        dirs.sort()
        for f in sorted(files):
            with open(os.path.join(base, f), 'rb') as o: h.update(f'{os.path.relpath(base, tool)}/{f}\0'.encode() + hashlib.sha256(o.read()).digest())
    with open(shutil.which(box) or box, 'rb') as o: h.update(o.read())
    return h.digest()

def snapshot(d, inputs):
    """what a case made: every file but its inputs and the harness's own"""
    return {f.upper(): open(os.path.join(d, f), 'rb').read() for f in os.listdir(d)
            if f.upper() not in inputs and not re.match(r'(OUT|RC)\d\.REF$', f.upper())}

def main():
    a = argparse.ArgumentParser(); a.add_argument('--count', type=int, default=48); a.add_argument('--seed', type=int, default=1); a.add_argument('--keep', action='store_true')
    o = a.parse_args()
    tool = os.path.abspath(os.environ['TOOLSET']); box = os.environ['DOSBOX']
    native = shlex.split(os.environ.get('NATIVE') or os.path.join(HERE, '..', 'build', 'msc6-linux-x64', 'msc6-r'))
    native[-1] = os.path.abspath(native[-1])
    root = tempfile.mkdtemp(prefix='m6l')
    cases = [case(i, o.seed) for i in range(o.count)]
    cache = os.environ.get('REF_CACHE') or os.path.join(HERE, '..', '.deps', 'refcache-msc6')
    digest = toolset_digest(tool, box)
    kept = [os.path.join(cache, 'link-' + hashlib.sha256(digest + repr((files, tails)).encode()).hexdigest()[:40]) for _, files, tails in cases]
    have = {i for i in range(o.count) if not os.environ.get('NO_REF_CACHE') and os.path.isdir(kept[i])}
    print(f'{o.count} cases, {o.count - len(have)} need the original run', flush=True)
    bat = ['@echo off', 'set PATH=C:\\BIN', 'set INCLUDE=C:\\INCLUDE']
    for i, (kind, files, tails) in enumerate(cases):
        for side in ('ref', 'nat'):
            os.makedirs(f'{root}/{side}/c{i}')
            for name, text in files.items():
                open(f'{root}/{side}/c{i}/{name}', 'w', newline='\r\n').write(text)
        if i in have:
            shutil.copytree(kept[i], f'{root}/ref/c{i}', dirs_exist_ok=True)
            open(f'{root}/ref/DONE{i}', 'w').close(); continue
        bat.append(f'cd \\c{i}')
        for k, tail in enumerate(tails):
            assert len(tail) <= 125, tail
            # the host gives LIB to a command that links, and leaves it out of a compile (native/msc6.c)
            bat.append('set LIB=' if '/c ' in tail else 'set LIB=C:\\LIB')
            bat.append(f'C:\\BIN\\CL.EXE {tail} > OUT{k}.REF')
            bat += [f'if errorlevel {n} echo {n} >> RC{k}.REF' for n in (1, 2, 3, 4, 5, 250)]
        bat.append('echo x > \\DONE%d' % i)
    open(f'{root}/ref/RUN.BAT', 'w', newline='\r\n').write('\n'.join(bat) + '\n')
    open(f'{root}/ref.conf', 'w').write(f'[sdl]\noutput=surface\n[cpu]\ncore=normal\ncycles=max\n[autoexec]\nmount c {tool}\nmount d {root}/ref\nd:\ncall RUN.BAT\nexit\n')
    try:
        if len(have) < o.count: subprocess.run([box, '-conf', f'{root}/ref.conf', '-exit'], env=dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'),
                       capture_output=True, timeout=120 + 40 * o.count)
    except subprocess.TimeoutExpired: print('the original did not finish every case')

    def one(i):
        kind, files, tails = cases[i]
        if not os.path.exists(f'{root}/ref/DONE{i}'): return ['no reference']
        d, r = f'{root}/nat/c{i}', f'{root}/ref/c{i}'; why = []
        for k, tail in enumerate(tails):
            try: p = subprocess.run([*native, *tail.split()], cwd=d, env=dict(os.environ, TOOLSET=tool, MSC6_TOOLSET=tool), capture_output=True, stdin=subprocess.DEVNULL, timeout=900)
            except subprocess.TimeoutExpired: return ['timeout']
            want = open(f'{r}/OUT{k}.REF', 'rb').read()
            rc = max([int(x) for x in open(f'{r}/RC{k}.REF').read().split()] or [0]) if os.path.exists(f'{r}/RC{k}.REF') else 0
            norm = lambda b: b.replace(b'\r\n', b'\n').strip()
            if norm(want) != norm(p.stdout): why.append(f'output of run {k}: {norm(p.stdout)[-200:]!r} want {norm(want)[-200:]!r}')
            if p.returncode != rc: why.append(f'exit {p.returncode} want {rc}')
        inputs = {n.upper() for n in files}
        got, ref = snapshot(d, inputs), snapshot(r, inputs)
        if sorted(got) != sorted(ref): why.append(f'files {sorted(got)} want {sorted(ref)}')
        why += [f'{f} differs' for f in sorted(set(got) & set(ref)) if got[f] != ref[f]]
        return why

    programs = failures = 0; bad = []; kinds = {}
    with ThreadPoolExecutor(os.cpu_count()) as ex:
        for i, why in enumerate(ex.map(one, range(o.count))):
            kind, files, tails = cases[i]
            if why: bad.append((i, kind, tails, why)); continue
            if i not in have and not os.path.isdir(kept[i]):
                os.makedirs(cache, exist_ok=True); new = tempfile.mkdtemp(prefix='.new', dir=cache)
                shutil.copytree(f'{root}/ref/c{i}', new, dirs_exist_ok=True)
                try: os.rename(new, kept[i])
                except OSError: shutil.rmtree(new, ignore_errors=True)
            made = snapshot(f'{root}/ref/c{i}', {n.upper() for n in files})
            exe = any(v[:2] == b'MZ' for v in made.values())
            programs += exe; failures += not exe
            k = kinds.setdefault(kind, [0, 0]); k[0] += exe; k[1] += not exe
    for i, kind, tails, why in bad: print('DIFF', i, kind, tails, why)
    print('by kind (same with a program, same without):', ', '.join(f'{k} {v[0]}/{v[1]}' for k, v in kinds.items()))
    print(f'{o.count} cases: identical with a program {programs}, identical without one {failures}, DIFFERENT {len(bad)}')
    if o.keep or bad: print('kept', root)
    else: shutil.rmtree(root)
    sys.exit(1 if bad else 0)

if __name__ == '__main__': main()
