#!/usr/bin/env python3
"""Matching workbench for 16-bit NE programs and the recompiled compiler.

  match.py list [--leaf] [--max BYTES] [--grep TEXT]   functions from the .SYM file
  match.py show NAME                                   annotated disassembly of one function
  match.py try  NAME FILE.C [--fn CNAME] [--opts "..."]...
        FILE.C may contain choices written {{a||b||c}}; every combination is compiled
        with every option set, scored, and the best one is shown side by side.

Environment: PROGRAM, SYM, TOOLSET, OUTDIR (recompiled passes), JOBS.
"""
import argparse, difflib, hashlib, itertools, os, re, shutil, struct, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from capstone import Cs, CS_ARCH_X86, CS_MODE_16

BIN = os.path.dirname(os.path.abspath(__file__)); RECOMP = BIN + '/../recomp'
sys.path.insert(0, BIN)
from mapsym import symbols
from funcmatch import functions

PROGRAM = os.path.abspath(os.environ.get('PROGRAM', 'SIMANTW.EXE'))
SYM = os.environ.get('SYM', os.path.splitext(PROGRAM)[0] + '.SYM')
ENV = dict(os.environ)
ENV.setdefault('TOOLSET', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..') + '/toolset')
ENV.setdefault('OUTDIR', RECOMP + '/out-retail')
CACHE = os.environ.get('MATCHCACHE', '/tmp/matchcache')
DEFAULT_OPTS = ['/AM /G2 /Ox /Gs']
md = Cs(CS_ARCH_X86, CS_MODE_16)

class NE:
    def __init__(self):
        d = open(PROGRAM, 'rb').read(); ne = struct.unpack_from('<I', d, 0x3c)[0]
        w = lambda o: struct.unpack_from('<H', d, o)[0]
        count, table, shift = w(ne+0x1c), ne + w(ne+0x22), w(ne+0x32)
        self.seg, self.code, self.rel = {}, set(), {}
        for k in range(count):
            sec, ln, flags = w(table+8*k), w(table+8*k+2) or 65536, w(table+8*k+4)
            base = sec << shift; n = k+1
            self.seg[n] = d[base:base+ln]
            if not flags & 1: self.code.add(n)
            if flags & 0x100:
                p = base + ln
                for e in range(w(p)):
                    st, fl, off = d[p+2+8*e], d[p+3+8*e], w(p+4+8*e)
                    tseg, toff = d[p+6+8*e], w(p+8+8*e)
                    if fl & 3: continue                      # imports are left unnamed
                    for _ in range(2000):                    # follow the source chain
                        self.rel[(n, off)] = (st, tseg, toff)
                        if fl & 4 or off+2 > ln: break
                        off = w(base+off)
                        if off == 0xffff: break
        self.names = {(s, o): nm for s, o, _, nm in symbols(SYM)} if os.path.exists(SYM) else {}
        self.order = {}
        for s, o in sorted(self.names): self.order.setdefault(s, []).append(o)

    def locate(self, what):
        if ':' in what:
            s, o = what.replace('seg', '').split(':'); return int(s), int(o, 16)
        hits = [k for k, v in self.names.items() if v in (what, '_' + what) and k[0] in self.code]
        if not hits: sys.exit(f'no function called {what}')
        return hits[0]

    def body(self, s, o):
        later = [x for x in self.order.get(s, []) if x > o]
        b = self.seg[s][o:later[0] if later else len(self.seg[s])]
        while b and b[-1] in (0x90, 0): b = b[:-1]
        return b

    def note(self, s, ins):
        out = []
        for k in range(ins.size):
            r = self.rel.get((s, ins.address+k))
            if r:
                st, ts, to = r
                if st == 2: out.append(f'segment {ts}')
                else: out.append(self.names.get((ts, to), f'seg{ts}:{to:04x}'))
        dg = max((x for x in self.seg if x not in self.code), default=None)
        for m in re.finditer(r'(es:)?\[(?:\w\w \+ )?(0x[0-9a-f]+)\]', ins.op_str):
            off = int(m.group(2), 16)
            if not m.group(1) and (dg, off) in self.names: out.append(self.names[(dg, off)])
            if m.group(1):
                c = [f'{self.names[(x, off)]}@{x}' for x in self.seg if x not in self.code and x != dg and (x, off) in self.names]
                if c: out.append('far: ' + '/'.join(c))
        return ', '.join(out)

def insns(b, base=0):
    out, pos = [], 0
    for i in md.disasm(bytes(b), base): out.append(i); pos += i.size
    return out

def score(target, ours, mask):
    """Return (fraction of bytes reproduced, rows for display)."""
    a, b = insns(target), insns(ours)
    key = lambda i: (i.mnemonic, re.sub(r'0x[0-9a-f]+|\b\d+\b', 'N', i.op_str))
    good, rows = 0, []
    def same(x, y):
        return x.size == y.size and x.address == y.address and all(
            y.address+k in mask or x.bytes[k] == y.bytes[k] for k in range(x.size))
    def equalish(x, y):
        return x.size == y.size and all(y.address+k in mask or x.bytes[k] == y.bytes[k] for k in range(x.size))
    sm = difflib.SequenceMatcher(None, [key(i) for i in a], [key(i) for i in b], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        for k in range(max(i2-i1, j2-j1)):
            x = a[i1+k] if i1+k < i2 else None; y = b[j1+k] if j1+k < j2 else None
            if x and y and equalish(x, y): mark = '=' ; good += x.size
            elif x and y: mark = '~'
            else: mark = '<' if x else '>'
            rows.append((mark, x, y))
    frac = good / max(len(target), len(ours), 1)
    exact = len(target) == len(ours) and all(k in mask or target[k] == ours[k] for k in range(len(target)))
    return (1.0 if exact else min(frac, 0.999)), rows

def expand(text):
    parts = re.split(r'\{\{(.*?)\}\}', text, flags=re.S)
    choices = [p.split('||') for p in parts[1::2]]
    for pick in itertools.product(*[range(len(c)) for c in choices]):
        out = parts[0]
        for k, p in enumerate(pick): out += choices[k][p] + parts[2*k+2]
        yield pick, out

def compile_one(text, opts):
    """Compile one source text; returns (path of OBJ or None, compiler output). Results are cached."""
    exe = os.environ.get('MSC7') or BIN + '/../build/msc7-r'
    try: st = os.stat(exe); who = f'{os.path.abspath(exe)}:{st.st_size}:{st.st_mtime_ns}'     # a rebuilt compiler is a new one
    except OSError: who = 'python-host'
    h = hashlib.sha1((who + '\0' + ENV['TOOLSET'] + '\0' + opts + '\0' + text).encode()).hexdigest()[:20]
    d = f'{CACHE}/{h}'
    if not os.path.exists(d + '/done'):
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        open(d + '/T.C', 'w').write(text.replace('\r', '').replace('\n', '\r\n'))
        try:
            cmd = [exe, '/c', *opts.split(), 'T.C'] if os.path.exists(exe) else [sys.executable, RECOMP + '/host.py', 'CL', d, f'C:\\BIN\\CL.EXE /c {opts} T.C']
            p = subprocess.run(cmd, cwd=d, env=ENV, capture_output=True, text=True, errors='replace', timeout=300)
            log = p.stdout + p.stderr
        except subprocess.TimeoutExpired: log = 'timeout'
        open(d + '/log', 'w').write(log); open(d + '/done', 'w').close()
    objs = [f for f in os.listdir(d) if f.upper().endswith('.OBJ')]
    return (f'{d}/{objs[0]}' if objs else None), open(d + '/log', errors='replace').read()

def attempt(ne, name, source, fn=None, opts=None, limit=200):
    s, o = ne.locate(name); target = ne.body(s, o)
    text = open(source).read()
    jobs = [(pick, src, op) for pick, src in expand(text) for op in (opts or DEFAULT_OPTS)]
    if len(jobs) > limit: sys.exit(f'{len(jobs)} combinations; raise --limit to run them')
    want = fn or name.lstrip('_')
    def run(job):
        pick, src, op = job
        obj, log = compile_one(src, op)
        if not obj: return (-1, pick, op, src, None, log)
        for nm, body, mask in functions(obj):
            if nm.lstrip('_').lower() == want.lstrip('_').lower():
                frac, rows = score(target, body, mask)
                return (frac, pick, op, src, rows, len(body))
        return (-1, pick, op, src, None, f'function {want} not in object')
    with ThreadPoolExecutor(int(os.environ.get('JOBS', os.cpu_count() or 2))) as ex:
        results = list(ex.map(run, jobs))
    results.sort(key=lambda r: -r[0])
    return s, o, target, results

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('list'); p.add_argument('--leaf', action='store_true'); p.add_argument('--max', type=int, default=10**6); p.add_argument('--grep', default='')
    p = sub.add_parser('show'); p.add_argument('name')
    p = sub.add_parser('try'); p.add_argument('name'); p.add_argument('source'); p.add_argument('--fn'); p.add_argument('--opts', action='append'); p.add_argument('--limit', type=int, default=200)
    a = ap.parse_args()
    ne = NE()
    if a.cmd == 'list':
        for (s, o), nm in sorted(ne.names.items()):
            if s not in ne.code or a.grep.lower() not in nm.lower(): continue
            b = ne.body(s, o)
            calls = any(i.mnemonic in ('call', 'lcall') for i in insns(b))
            if len(b) <= a.max and not (a.leaf and calls): print(f'seg{s}:{o:04x} {len(b):5} {"    " if calls else "leaf"} {nm}')
    elif a.cmd == 'show':
        s, o = ne.locate(a.name); b = ne.body(s, o)
        print(f'{ne.names.get((s, o), "?")}  seg{s}:{o:04x}  {len(b)} bytes')
        for i in insns(b, o): print(f'  {i.address:04x} {i.bytes.hex():14} {i.mnemonic:7} {i.op_str:30} {ne.note(s, i)}')
    else:
        s, o, target, res = attempt(ne, a.name, a.source, a.fn, a.opts, a.limit)
        for frac, pick, op, _, rows, extra in res[:8]:
            if frac < 0: print(f'  failed  choice {pick} {op}: {[l for l in extra.splitlines() if "error" in l][:2] or extra[-200:]}')
            else: print(f'  {100*frac:5.1f}%  choice {pick}  {op}  ({extra} bytes, target {len(target)})')
        frac, pick, op, src, rows, _ = res[0]
        if frac < 0: return 1
        if frac == 1.0:
            print(f'MATCH with {op}'); print(src); return 0
        print(f'closest: {op}\n     {"target":38} ours')
        for mark, x, y in rows:
            t = f'{x.mnemonic} {x.op_str}' if x else ''; u = f'{y.mnemonic} {y.op_str}' if y else ''
            print(f'  {mark}  {t:38} {u:30} {ne.note(s, md.disasm(bytes(x.bytes), o+x.address).__next__()) if x and mark != "=" else ""}')
        return 1

if __name__ == '__main__':
    sys.exit(main())
