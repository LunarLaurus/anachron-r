#!/usr/bin/env python3
"""The shared test programs (validate/programs) as compile jobs for tools/recompile.py verify.
usage: program_jobs.py OUT FAMILY [GROUP ...]     FAMILY: vc5, vc6, vc71, bcc4, bcc5
Every program goes in with several option sets. The header of its main file says what it needs, so that a compiler only
gets the programs of its own time. Other checks import programs()."""
import glob, os, re, shutil, sys
HOME = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'validate', 'programs')

def programs(needs, bits, groups=()):
    """(name, folder, sources) of every program a compiler with these abilities can take"""
    for folder in sorted(glob.glob(HOME + '/*/*/')):
        name = '/'.join(folder.rstrip('/').split('/')[-2:])
        sources = sorted(f for f in os.listdir(folder) if f.endswith(('.c', '.cpp')))
        main = open(folder + ('main.c' if 'main.c' in sources else 'main.cpp')).read()
        need, widths = re.search(r'needs:\s*(\S+)', main)[1], re.search(r'bits:\s*([0-9 ]+)', main)[1].split()
        if need in needs and str(bits) in widths and (not groups or name.split('/')[0] in groups): yield name, folder, sources

FAMILIES = {                                    # dialects, options for C, options for C++, how the sources are named
    'vc5': (('c89', 'cxx-early', 'cxx98'), ['/Od /Zi', '/O2', '/O1 /Gy', '/Ox /G5 /Oa'], ['/Od /Zi', '/O2', '/O1 /Gy', '/Ox /Ob2']),
    'vc6': (('c89', 'cxx-early', 'cxx98'), ['/Od /Zi', '/O2', '/O1 /Gy', '/Ox /G6 /Oa', '/O2 /Oy- /Gr'], ['/Od /Zi /GZ', '/O2', '/O1 /Gy', '/Ox /Ob2']),
    'vc71': (('c89', 'cxx-early', 'cxx98'), ['/Od /Zi /RTC1', '/O2', '/O1 /Gy', '/Ox /G7 /arch:SSE2', '/O2 /GS /Gr'], ['/Od /Zi /RTC1', '/O2', '/O1 /Gy', '/Ox /GL']),
    'bcc4': (('c89', 'cxx-early'), ['-3 -Od', '-O2 -5', '-O1 -4 -v', '-Ox -d -pr'], ['-3 -Od', '-O2 -5 -Vs', '-O1 -4 -v', '-Ox -vi']),
    'bcc5': (('c89', 'cxx-early', 'cxx98'), ['-3 -Od', '-O2 -5', '-O1 -4 -v', '-O2 -d -pr'], ['-3 -Od', '-O2 -5 -Vs', '-O1 -4 -v', '-O2 -vi'])}

def main():
    out, family, groups = sys.argv[1], sys.argv[2], sys.argv[3:]
    needs, c, cxx = FAMILIES[family]; n = 0
    for name, folder, sources in programs(needs, 32, groups):
        plus = sources[0].endswith('.cpp')
        for opts in cxx if plus else c:
            d = f'{out}/{n:04d}'; os.makedirs(d); n += 1
            for f in os.listdir(folder):
                if f != 'expected.txt': shutil.copy(folder + f, d)
            if family.startswith('vc'): args = f'/nologo /c {opts}' + (' /GX /GR' if plus else '')
            else: args = f'-c -IC:\\INCLUDE {opts}'
            open(d + '/ARGS', 'w').write(f'{args} {" ".join(sources)}\n')
    print(n, 'jobs')

if __name__ == '__main__': main()
