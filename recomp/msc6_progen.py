"""Seeded random C programs for differential testing. They only need to compile: nothing runs them."""

INT = ['char', 'unsigned char', 'int', 'unsigned', 'short', 'long', 'unsigned long']
FLT = ['float', 'double']

class Gen:
    def __init__(self, r):
        self.r = r
        self.vars = {}          # name -> type
        self.funcs = []         # (name, return type, parameter types)

    def pick(self, seq): return self.r.choice(seq)

    def const(self, t):
        r = self.r
        if t in FLT: return self.pick(['0.0', '1.0', '2.5', '3.14159265', '1e10', '0.1', '100.0', '%.6f' % r.uniform(-1000, 1000)])
        v = self.pick([0, 1, 2, 3, 4, 5, 7, 8, 10, 16, 31, 100, 127, 128, 255, 256, 1000, 32767, r.randrange(32768)])
        if t in ('long', 'unsigned long'): return f'{self.pick([v, v * 65537, 100000, 0x7fffffff])}L'
        return str(v)

    def name_of(self, pred):
        c = [n for n, t in self.vars.items() if pred(t)]
        return self.pick(c) if c else None

    def lvalue(self, floating=False):
        kind = self.r.randrange(6)
        if not floating:
            if kind == 0: return f'arr[{self.expr("int", 2)} & 15]'
            if kind == 1: return f'gs.{self.pick(["a", "b", "c"])}'
            if kind == 2: return self.pick(['ps->a', 'ps->b', '*pi', 'pi[3]', 'gs.bits.x', 'gs.bits.y', 'gu.w', 'gu.b[1]', 'fp[2]', 'mat[1][2]'])
        n = self.name_of(lambda t: (t in FLT) == floating)
        return n or ('d0' if floating else 'g0')

    def expr(self, t, depth=0):
        r = self.r
        floating = t in FLT
        if depth > 3 or r.random() < 0.28:
            return self.const(t) if r.random() < 0.4 else self.lvalue(floating)
        k = r.randrange(10)
        a = lambda ty=t: self.expr(ty, depth + 1)
        if k == 0: return f'({a()} {self.pick("+-*")} {a()})'
        if k == 1:
            if floating: return f'({a()} / ({a()} + 1.5))'
            return f'({a()} {self.pick("/%")} ({a()} | 1))'
        if k == 2 and not floating: return f'({a()} {self.pick("&|^")} {a()})'
        if k == 3 and not floating: return f'({a()} {self.pick(["<<", ">>"])} {r.randrange(1, 9)})'
        if k == 4: return f'({self.cond(depth + 1)} ? {a()} : {a()})'
        if k == 5: return f'({self.pick(["-", "~", "!"] if not floating else ["-"])} {a()})'
        if k == 6: return f'(({t}){self.expr(self.pick(INT + FLT), depth + 1)})'
        if k == 7 and self.funcs:
            name, rt, params = self.pick(self.funcs)
            return f'(({t}){name}({", ".join(self.expr(p, depth + 2) for p in params)}))'
        if k == 8 and not floating: return self.pick([f'strlen(text)', f'abs({a("int")})', f'(int)sizeof(struct S)', f'text[{a("int")} & 7]'])
        return f'({a()} + {a()})'

    def cond(self, depth=0):
        t = self.pick(['int', 'int', 'long', 'unsigned', 'char', 'double'])
        c = f'{self.expr(t, depth + 1)} {self.pick(["<", ">", "<=", ">=", "==", "!="])} {self.expr(t, depth + 1)}'
        if depth < 2 and self.r.random() < 0.25: c = f'{c} {self.pick(["&&", "||"])} {self.cond(depth + 1)}'
        return c

    def stmt(self, ind, depth, loop):
        r = self.r
        p = '    ' * ind
        k = r.randrange(12 if depth < 3 else 4)
        if k == 0:
            f = r.random() < 0.2
            return f'{p}{self.lvalue(f)} = {self.expr(self.pick(FLT if f else INT))};\n'
        if k == 1:
            return f'{p}{self.lvalue()} {self.pick(["+=", "-=", "*=", "&=", "|=", "^=", "<<=", ">>="])} {self.expr(self.pick(INT))};\n'
        if k == 2: return f'{p}{self.lvalue()}{self.pick(["++", "--"])};\n'
        if k == 3 and self.funcs:
            name, _, params = self.pick(self.funcs)
            return f'{p}{name}({", ".join(self.expr(x, 2) for x in params)});\n'
        body = lambda lp=loop: ''.join(self.stmt(ind + 1, depth + 1, lp) for _ in range(r.randrange(1, 4)))
        if k == 4: return f'{p}if ({self.cond()}) {{\n{body()}{p}}}' + (f' else {{\n{body()}{p}}}\n' if r.random() < 0.5 else '\n')
        i = f'i{depth}'
        if k == 5: return f'{p}for ({i} = 0; {i} < {r.randrange(1, 40)}; {i}++) {{\n{body(True)}{p}}}\n'
        if k == 6: return f'{p}{i} = {r.randrange(1, 9)};\n{p}while ({i}-- > 0) {{\n{body(True)}{p}}}\n'
        if k == 7: return f'{p}{i} = 0;\n{p}do {{\n{body(True)}{p}}} while (++{i} < {r.randrange(2, 9)});\n'
        if k == 8:
            step = self.pick([1, 1, 1, 3, 100])
            cases = ''.join(f'{p}case {c * step}:\n{body()}' + ('' if r.random() < 0.2 else f'{p}    break;\n')
                            for c in sorted(r.sample(range(16), r.randrange(2, 10))))
            return f'{p}switch ({self.expr("int")}) {{\n{cases}{p}default:\n{body()}{p}    break;\n{p}}}\n'
        if k == 9 and loop: return f'{p}if ({self.cond()}) {self.pick(["break", "continue"])};\n'
        if k == 10: return f'{p}{self.pick(["memcpy(buf, text, 8)", "memset(arr, 0, sizeof arr)", "strcpy(buf, text)", "gs2 = gs", "memcpy(&gs2, ps, sizeof gs2)"])};\n'
        if k == 11: return f'{p}pi = &arr[{self.expr("int", 2)} & 7];\n'
        return f'{p}{self.lvalue()} = {self.expr("int")};\n'

def program(r):
    g = Gen(r)
    out = ['#include <string.h>\n#include <stdlib.h>\n\n',
           'struct S { int a; long b; char c; struct { unsigned x : 3; unsigned y : 5; } bits; char name[6]; };\n'
           'union U { unsigned w; unsigned char b[2]; long l; };\nenum E { E0, E1 = 5, E2 };\n'
           'struct S gs, gs2, *ps = &gs;\nunion U gu;\nint arr[16], mat[4][4], *pi = arr;\nchar buf[32];\n'
           'static char *text = "differential";\nint far *fp;\n']
    for i in range(r.randrange(3, 8)):
        t = g.pick(INT); g.vars[f'g{i}'] = t
        out.append(f'{g.pick(["", "", "static ", "volatile "])}{t} {g.pick(["", "", "near ", "far "])}g{i} = {g.const(t)};\n')
    for i in range(3):
        t = g.pick(FLT); g.vars[f'd{i}'] = t
        out.append(f'{t} d{i} = {g.const(t)};\n')
    for fn in range(r.randrange(2, 6)):
        rt = g.pick(INT + FLT)
        params = [g.pick(INT + FLT) for _ in range(r.randrange(0, 5))]
        saved = dict(g.vars)
        head = ', '.join(f'{t} a{i}' for i, t in enumerate(params)) or 'void'
        for i, t in enumerate(params): g.vars[f'a{i}'] = t
        locs = ''
        for i in range(r.randrange(0, 6)):
            t = g.pick(INT + FLT); n = f'v{i}'
            locs += f'    {g.pick(["", "", "register ", "static "])}{t} {n} = {g.const(t)};\n'
            g.vars[n] = t
        body = ''.join(g.stmt(1, 0, False) for _ in range(r.randrange(2, 12)))
        conv = g.pick(['', '', '', 'static ', 'far ', 'near ', 'pascal ', 'cdecl ', '_fastcall '])
        lead = conv if conv == 'static ' else ''
        mid = '' if conv == 'static ' else conv
        out.append(f'\n{lead}{rt} {mid}f{fn}({head})\n{{\n    int i0 = 0, i1 = 0, i2 = 0, i3 = 0;\n{locs}{body}    return {g.expr(rt)};\n}}\n')
        g.vars = saved
        g.funcs.append((f'f{fn}', rt, params))
    return ''.join(out)
