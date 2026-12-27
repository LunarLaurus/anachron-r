#!/usr/bin/env python3
"""The shared test programs (validate/programs) as compile jobs for tools/recompile.py verify.
usage: program_jobs.py OUT FAMILY [GROUP ...]     FAMILY: msc6, msc7, vc15, vc5, vc6, vc71, vc8, bcc4, bcc5
Every program goes in with several option sets. The header of its main file says what it needs, so that a compiler only
gets the programs of its own time. Other checks import programs().
The 16-bit families (msc6, msc7, vc15) take the 16-bit programs only (bits: 16). Their option sets are the ones in
validate/validate.py (OPTSETS). Each family's numbers are not yet checked against the original compiler."""
import glob, os, re, shutil, sys
HOME = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'validate', 'programs')

def programs(needs, bits, groups=()):
    """(name, folder, sources) of every program a compiler with these abilities can take"""
    for folder in sorted(glob.glob(HOME + '/*/*/')):
        name = '/'.join(folder.rstrip('/').split('/')[-2:])
        sources = sorted(f for f in os.listdir(folder) if f.endswith(('.c', '.cpp')))
        with open(folder + ('main.c' if 'main.c' in sources else 'main.cpp')) as f: main = f.read()
        need, widths = re.search(r'needs:\s*(\S+)', main)[1], re.search(r'bits:\s*([0-9 ]+)', main)[1].split()
        if need in needs and str(bits) in widths and (not groups or name.split('/')[0] in groups): yield name, folder, sources

FAMILIES = {                                    # dialects, options for C, options for C++, how the sources are named
    'vc5': (('c89', 'c89-msasm', 'cxx-early', 'cxx98'), ['/Od /Zi', '/O2', '/O1 /Gy', '/Ox /G5 /Oa'], ['/Od /Zi', '/O2', '/O1 /Gy', '/Ox /Ob2']),
    'vc6': (('c89', 'c89-msasm', 'cxx-early', 'cxx98'), ['/Od /Zi', '/O2', '/O1 /Gy', '/Ox /G6 /Oa', '/O2 /Oy- /Gr'], ['/Od /Zi /GZ', '/O2', '/O1 /Gy', '/Ox /Ob2']),
    'vc71': (('c89', 'c89-msasm', 'cxx-early', 'cxx98'), ['/Od /Zi /RTC1', '/O2', '/O1 /Gy', '/Ox /G7 /arch:SSE2', '/O2 /GS /Gr'], ['/Od /Zi /RTC1', '/O2', '/O1 /Gy', '/Ox /GL']),
    'vc8': (('c89', 'cxx-early', 'cxx98'), ['/Od /Z7 /RTC1', '/O2', '/O1 /Gy', '/Ox /arch:SSE2 /Z7', '/O2 /GS /Gr'], ['/Od /Z7 /RTC1', '/O2', '/O1 /Gy /Z7', '/Ox /GL']),
    'msc6': (('c89', 'c89-msext', 'c89-msasm'), ['/Od', '/AS /Ox', '/AM /G2 /Ox /Gs', '/AL /Od /Zi', '/AH /Ox', '/FPi87 /Ox', '/Gw /AS /W4'], None),
    'msc7': (('c89', 'c89-msext', 'c89-msasm', 'cxx-early'), ['/AS /Od', '/AM /G2 /Ox /Gs', '/AL /Od /Zi', '/FPi87 /Ox', '/AH /Ox'], ['/AL /Od /GX', '/AL /Ox /GX /GR']),
    'vc15': (('c89', 'c89-msext', 'c89-msasm', 'cxx-early'), ['/AS /Od', '/AM /G2 /Ox /Gs', '/AL /Od /Zi', '/FPi87 /Ox', '/Gw /AS /W4'], ['/AL /Od /GX', '/AL /Ox /GX /GR']),
    'bcc4': (('c89', 'cxx-early'), ['-3 -Od', '-O2 -5', '-O1 -4 -v', '-Ox -d -pr'], ['-3 -Od', '-O2 -5 -Vs', '-O1 -4 -v', '-Ox -vi']),
    'bcc5': (('c89', 'cxx-early', 'cxx98'), ['-3 -Od', '-O2 -5', '-O1 -4 -v', '-O2 -d -pr'], ['-3 -Od', '-O2 -5 -Vs', '-O1 -4 -v', '-O2 -vi'])}

BITS = {'msc6': 16, 'msc7': 16, 'vc15': 16}          # every other family takes the 32-bit programs

def main():
    out, family, groups = sys.argv[1], sys.argv[2], sys.argv[3:]
    needs, c, cxx = FAMILIES[family]; n = 0
    for name, folder, sources in programs(needs, BITS.get(family, 32), groups):
        plus = sources[0].endswith('.cpp')
        if plus and cxx is None: continue                # C-only compilers
        for opts in cxx if plus else c:
            d = f'{out}/{n:04d}'; os.makedirs(d); n += 1
            for f in os.listdir(folder):
                if f != 'expected.txt': shutil.copy(folder + f, d)
            if family.startswith(('vc', 'msc')): args = f'/nologo /c {opts}' + ((' /EHsc /GR' if family == 'vc8' else ' /GX /GR') if plus else '')
            else: args = f'-c -IC:\\INCLUDE {opts}'
            with open(d + '/ARGS', 'w') as f: f.write(f'{args} {" ".join(sources)}\n')
    print(n, 'jobs')

if __name__ == '__main__': main()
