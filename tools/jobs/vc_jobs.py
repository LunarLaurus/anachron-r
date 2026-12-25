#!/usr/bin/env python3
"""Compile jobs for the 32-bit Microsoft compilers: seeded C programs with the 16-bit keywords taken out, and seeded C++
(classes, virtual and multiple inheritance, templates, exceptions, floating point, STL), over many option sets.
usage: vc_jobs.py OUT SEED COUNT [EXTRA_OPTION_SET ...]
Nearly every job has to make an object: verify counts those that do not apart ("same, no new file")."""
import os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/../../recomp')
from msc6_progen import program
KEYWORDS = re.compile(r'\b(__far|__near|__huge|_far|_near|_huge|__pascal|_pascal|far|near|huge|pascal|cdecl|_cdecl|_fastcall|__interrupt|__export|_export|__loadds|_loadds)\b')
OPTIONS = ['/Od', '/O1', '/O2', '/Ox', '/O2 /Oy-', '/O1 /Gy /Gz', '/Ox /G6 /Gr', '/O2 /Zp1 /J', '/Od /GZ', '/O2 /Ob2 /Op', '/G5 /Og /Oi', '/Gf /Gy /Os']

def cpp(rng):
    n = rng.randint(2, 5); out = ['#include <stdio.h>']
    if rng.random() < .4: out += ['#include <vector>', '#include <string>', '#include <map>']
    stl = len(out) > 1
    for k in range(n):
        base = [f'virtual public C{j}' if rng.random() < .3 else f'public C{j}' for j in range(k) if rng.random() < .5]
        t = rng.choice(['int', 'short', 'double', 'float', 'unsigned char', '__int64'])
        out.append(f'''struct C{k}{" : " + ", ".join(base) if base else ""} {{
    {t} m{k}[{rng.randint(1, 6)}]; int n{k};
    C{k}(int a = {rng.randint(0, 99)}) : n{k}(a) {{ for (int i = 0; i < (int)(sizeof m{k} / sizeof *m{k}); i++) m{k}[i] = ({t})(a * i + {rng.randint(1, 9)}); }}
    virtual ~C{k}() {{ n{k} = -{rng.randint(1, 9)}; }}
    virtual int f{rng.randint(0, 1)}(int x) {{ return x * n{k} {rng.choice("+-^|&")} (int)m{k}[0]; }}
}};''')
    out.append('template <class T> T pick(T a, T b, bool c) { return c ? a : b; }')
    for k in range(rng.randint(3, 8)):
        c = rng.randrange(n); body = [f'C{c} o(p); int r = o.n{c};']
        for _ in range(rng.randint(2, 6)):
            body.append(rng.choice([
                f'for (int i = 0; i < q; i++) r {rng.choice(["+", "-", "^"])}= i * {rng.randint(2, 77)};',
                f'switch (p & 7) {{ case 0: r++; break; case 1: r -= q; break; case 3: r *= {rng.randint(3, 9)}; case 5: r ^= p; break; default: r = q; }}',
                f'if (r > {rng.randint(0, 500)}) throw r;', f'r += (int)pick<double>(p * {rng.randint(1, 9)}.{rng.randint(0, 99)}, q / 3.0, p < q);',
                f'try {{ if (p == {rng.randint(0, 9)}) throw "x"; r += p / (q ? q : 1); }} catch (const char *s) {{ r = s[0]; }} catch (...) {{ throw; }}',
                f'r += pick((__int64)p << {rng.randint(1, 40)}, (__int64)q * r, r != 0) > 5;', f'C{c} *h = new C{c}[{rng.randint(1, 4)}]; r += h->n{c}; delete[] h;',
                f'printf("%d %f\\n", r, (double)p / {rng.randint(2, 9)});']))
        if stl and rng.random() < .6:
            body.append(rng.choice(['std::vector<int> v; for (int j = 0; j < q; j++) v.push_back(j ^ p); r += (int)v.size();',
                                    'std::string s("ab"); s += (char)p; r += s.length();', 'std::map<int, int> m; m[p] = q; r += m[q];']))
        out.append(f'int g{k}(int p, int q) {{\n    ' + '\n    '.join('{ ' + b + ' }' if i else b for i, b in enumerate(body)) + '\n    return r;\n}')
    return '\n'.join(out) + '\n'

def main():
    out, seed, count, extra = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    for i in range(count):
        rng = random.Random(seed * 1000 + i); d = f'{out}/{i:04d}'; os.makedirs(d); plus = i % 2
        text = cpp(rng) if plus else KEYWORDS.sub('', program(rng))
        name = 't.cpp' if plus else 't.c'
        with open(f'{d}/{name}', 'w', newline='\r\n') as f: f.write(text)
        opt = (OPTIONS + extra)[i // 2 % len(OPTIONS + extra)]
        with open(d + '/ARGS', 'w') as f: f.write(f'/nologo /c {opt}{" " + rng.choice(["/GX", "/GX /GR"]) if plus else ""} {name}')
if __name__ == '__main__': main()
