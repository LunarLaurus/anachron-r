#!/usr/bin/env python3
"""Differential validation: the original compiler (32-bit DOSBox, real x87) against a recompiled build.

For every case the two must produce the same files (OBJ, listing, preprocessor output), byte for byte, the
same stdout diagnostics and the same exit code. Reference results are cached, so only new cases start DOSBox.

usage: validate.py --native "path/to/msc7-r" [--native "wine path/to/msc7-r.exe" ...] [--suite a,b] [--programs N]
env: REF_CACHE (default validate/work/refcache), TOOLSET (default ../toolset), DOSBOX (32-bit x87 build, default ../.deps/dosbox-x87),
     SAMPLES (unpacked install disks, default ../.deps/msc7/un). HDPMI32.EXE must be in TOOLSET/BIN.
"""
import argparse, concurrent.futures, glob, hashlib, json, os, random, shlex, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import progen

TOOL = os.path.abspath(os.environ.get('TOOLSET', os.path.join(ROOT, 'toolset')))
DOSBOX = os.path.abspath(os.environ.get('DOSBOX', os.path.join(ROOT, '.deps', 'dosbox-x87')))
SAMPLES = os.path.abspath(os.environ.get('SAMPLES', os.path.join(ROOT, '.deps', 'msc7', 'un')))
WORK = os.path.join(HERE, 'work')
# where reference results are kept: REF_CACHE shares them between worktrees (entries are keyed by content)
REFCACHE = os.path.abspath(os.environ.get('REF_CACHE') or os.path.join(WORK, 'refcache'))
# Timeouts, in seconds. A shared CI runner at a low CPU share can take several times as long as an idle machine, so these
# leave room: a native compile, and a DOSBox reference batch (a fixed start plus a share per case).
NATIVE_TIMEOUT = 600
REFERENCE_TIMEOUT_BASE, REFERENCE_TIMEOUT_PER_CASE = 300, 100

# Every code generation switch family: optimisation, memory model, CPU, floating point, debug info, packing.
OPTSETS = ['/Od', '/Ox', '/O1', '/O2', '/Os', '/Ot', '/Oa /Ow', '/Oi /Ol', '/AS /Ox', '/AM /Ox', '/AC /Ox',
           '/AL /Ox', '/AH /Ox', '/G0 /Ox', '/G1 /Ox', '/G2 /Ox', '/G3 /Ox', '/Gs /Od', '/Gw /Ox', '/GA /Ox',
           '/Gr /Ox', '/Gy /O2', '/FPi /Ox', '/FPc /Od', '/FPa /Ox', '/FPi87 /Ox', '/Zi /Od', '/Z7 /Od',
           '/Zd /Ox', '/Zp1 /Ox', '/J /W4 /Ox', '/AM /G2 /Ox /Gs', '/AL /Od /Zi', '/Za /Od', '/Ox /Fa',
           '/Od /Fc', '/E', '/EP', '/P', '/Zg', '/Zs',
           '/FoALT.OBJ /Od', '/FoALT.OBJ /Ox /Fa', '/FaLST.ASM /Ox', '/FcMIX.COD /Od', '/Fc /Ox /Gs',
           '/P /Fi', '/EP /AL', '/Fo', '/Ox /Oc', '/Ox /Gy', '/FPi87 /AM /Od', '/Od /Zi /Zd']

# A fast subset for validate/all.sh: every family once or twice.
QUICK = ['/Od', '/Ox', '/AM /Ox', '/AL /Od /Zi', '/G2 /Ox /Gs', '/Fa /Ox', '/Fc /Od', '/FPa /Ox']

# Option sets for the tricks suite: the SimAnt set, the Windows prologue set, and sets that enable /Oi, /Zp1,
# /FPi, /FPc and /Gr so every trick case reaches its code generator.
TRICKS_OPTSETS = ['/AM /G2 /Ox /Gs', '/AL /Ox', '/AS /Od', '/AM /G2 /Ox /Gs /Gw', '/AL /Oi /Ox /Zp1',
                  '/AM /FPi /Od /Gr', '/AS /FPc /Oi /Ox']

# Programs the compiler must reject or warn about: diagnostics and exit codes have to agree too.
ERRORS = [
    'int main(void){ return NOPE; }\n', 'int main(void){ int a; return a }\n', 'int f(void){ char *p = 5; return p; }\n',
    '#include <nothere.h>\n', '#error stop here\n', 'int x = ;\n', 'struct s { struct s a; };\n',
    'void f(void){ break; }\n', 'int f(int a){ int a; return a; }\n', 'int main(void){ 1 = 2; return 0; }\n',
    'int f(void){ int u; return u; }\n', 'int f(int x){ if (x = 1) return 1; }\n', 'void f(void){ g(1,2); }\n',
    'char c = 1000; int d = 100000;\n', 'int a[-1];\n', 'int f(){ return 1/0; }\n', '/* never closed\n',
    'char *s = "never closed;\n', '#if 1\nint a;\n', 'int f(void){ goto L; }\n', 'int f(){\n', '}\n',
    '#define A(x) x\nint v = A(1,2);\n', 'enum e { a, a };\n', 'int f(void); long f(void){ return 0; }\n',
    'typedef int T; T T;\n', 'int f(int n){ switch(n){ case 1: case 1: return 1; } return 0; }\n', '\n', ';\n',
    'void f(void){ __asm { mov ax, 1 \n int 21h } }\n', 'int f(void){ __asm mov ax, bogus\n return 0; }\n',
]

def sha(*parts):
    h = hashlib.sha256()
    for p in parts: h.update(p if isinstance(p, bytes) else str(p).encode()); h.update(b'\0')
    return h.hexdigest()[:24]

class Case:
    def __init__(self, suite, label, data, opts, ext='C', headers=(), native_opts=None):
        self.suite, self.label, self.data, self.opts, self.ext, self.headers = suite, label, data, opts, ext, headers
        # native_opts: the options the recompiled build is given on its command line, when they differ from the
        # reference (a DOSBox batch line cannot hold a 125 character command line, so the reference gets a response file)
        self.native_opts = native_opts or opts
        self.hkey = sha(*[x for n, b in headers for x in (n, b)])

def read(p):
    with open(p, 'rb') as f: return f.read()

def toolset_key():
    """what a cached reference depends on besides the case: the compiler's programs and DLLs, its headers and the DOSBox"""
    files = sorted(glob.glob(TOOL + '/BIN/*.EXE') + glob.glob(TOOL + '/BIN/*.DLL') + glob.glob(TOOL + '/INCLUDE/**/*', recursive=True))
    box = shutil.which(DOSBOX)
    return sha(*[x for p in files if os.path.isfile(p) for x in (os.path.relpath(p, TOOL), read(p))], read(box) if box else b'')

def case_name(c): return f'V{int(sha(c.data, c.opts, c.ext), 16) % 10**7:07d}'

def build_cases(suites, nprog, seed):
    cases = []
    corpus = sorted(glob.glob(os.path.join(ROOT, 'recomp', 'corpus', '*.[cC]')))
    if 'corpus' in suites:
        cases += [Case('corpus', os.path.basename(p), read(p), o) for p in corpus for o in OPTSETS]
    tricks = sorted(glob.glob(os.path.join(HERE, 'tricks', '*.[cC]')))
    if 'tricks' in suites:
        cases += [Case('tricks', os.path.basename(p), read(p), o) for p in tricks for o in TRICKS_OPTSETS]
    if 'errors' in suites:
        cases += [Case('errors', f'error{i:02d}', s.encode(), o) for i, s in enumerate(ERRORS) for o in ('/W4', '/Ox')]
    if 'random' in suites:
        for i in range(nprog):
            r = random.Random(seed * 100003 + i)
            src = progen.program(r).encode()
            plain = [o for o in OPTSETS if o not in ('/E', '/EP', '/P', '/Zg', '/Zs', '/Za /Od')]
            for o in r.sample(plain, 3): cases.append(Case('random', f'seed{seed}.{i}', src, o))
    if 'rsp' in suites:
        # response files: the reference reads @R.RSP; the recompiled build gets the same tail (quoted by the harness)
        prog = b'#define K 7\nint v = K;\nint f(int a) { return a * K; }\n'
        rsps = [b'/Ox /Fa\r\n', b'/Od /Zi\r\n\r\n/AL\r\n', b'/AM /G2 /Ox\n/Gs /FPi\n',
                b'/Ox /Fo' + b'R.OBJ\r\n', b'/D_DOS\r\n/W4 /Ox\r\n']
        for i, r in enumerate(rsps):
            cases.append(Case('rsp', f'rsp{i}', prog, '@R.RSP', headers=(('R.RSP', r),)))
        cases.append(Case('rsp', 'rspmissing', prog, '@NOPE.RSP'))
        cases.append(Case('rsp', 'rspnested', prog, '@R.RSP', headers=(('R.RSP', b'@R2.RSP\r\n'), ('R2.RSP', b'/Od\r\n'))))
    if 'cmdline' in suites:
        # a command line close to the DOS limit of 125 characters after the program name
        prog = b'#define M00 1\nint v = M00 + MAC00;\n'
        for n, tail_len in ((0, 125), (1, 118), (2, 100)):
            macros = []
            k = 0
            while True:
                m = f'/DMAC{k:02d}={k}'
                if len(' '.join(macros + [m]) + ' /Od') > tail_len - 14: break
                macros.append(m); k += 1
            long_opts = ' '.join(['/Od'] + macros)
            cases.append(Case('cmdline', f'cmd{n}', prog, '@R.RSP', headers=(('R.RSP', long_opts.encode() + b'\r\n'),),
                              native_opts=long_opts))
    if 'samples' in suites or 'mfc' in suites:
        if not os.path.isdir(SAMPLES): print('no sample sources at', SAMPLES, '(samples and mfc skipped)')
        for d, _, files in os.walk(SAMPLES):
            mfc = 'MFC' in d.upper().split(os.sep)
            headers = tuple((f.upper(), read(os.path.join(d, f))) for f in sorted(files)
                            if f.rsplit('.', 1)[-1].upper() in ('H', 'INL', 'HXX', 'DEF', 'INC'))
            for f in sorted(files):
                ext = f.rsplit('.', 1)[-1].upper()
                if ext not in ('C', 'CPP'): continue
                suite = 'mfc' if mfc else 'samples'
                if suite not in suites: continue
                opts = ('/AM /Ox /G2 /GA /D_WINDOWS', '/AL /Od /Zi /D_DOS', '/AL /Od /Zi /GA /D_WINDOWS') if mfc else ('/Od /Zi', '/Ox', '/AL /Os /G2 /W3', '/Gw /AS /W4')
                label = os.path.relpath(os.path.join(d, f), SAMPLES)
                cases += [Case(suite, label, read(os.path.join(d, f)), o, ext, headers) for o in opts]
    return cases

def write_case_dir(d, c, name):
    for n, b in c.headers: open(os.path.join(d, n), 'wb').write(b)
    open(os.path.join(d, f'{name}.{c.ext}'), 'wb').write(c.data)

def collect(d, c, name):
    """Files the compiler made: everything in the directory that was not an input."""
    skip = {f'{name}.{c.ext}', f'{name}.LOG', f'{name}.RC'} | {n for n, _ in c.headers}
    return {f.upper(): read(os.path.join(d, f)) for f in sorted(os.listdir(d))
            if f.upper() not in skip and os.path.isfile(os.path.join(d, f))}

def normal(log): return log.replace(b'\r\n', b'\n').rstrip(b'\n')

def refdir(c, name, cl): return os.path.join(REFCACHE, sha(cl, c.data, c.opts, c.ext, c.hkey, name))

def reference(batch, cl):
    """Run one DOSBox session over a batch of uncached cases, each in its own directory."""
    os.makedirs(WORK, exist_ok=True)                    # test_parity.py calls this without main()
    tmp = tempfile.mkdtemp(prefix='ref', dir=WORK)
    lines = []                              # in a batch file: DOSBox truncates a long [autoexec]
    for i, (c, name) in enumerate(batch):
        d = os.path.join(tmp, f'D{i:04d}'); os.mkdir(d); write_case_dir(d, c, name)
        # every case is drive D:, so paths match what the recompiled build sees
        lines += [f'Z:\\MOUNT.COM d {d}', 'd:', f'set TMP=D:\\', f'C:\\BIN\\CL.EXE /c {c.opts} {name}.{c.ext} > {name}.LOG']
        lines += [f'if errorlevel {n} echo {n} >> {name}.RC' for n in (1, 2, 4, 250)]
        lines += ['c:', 'Z:\\MOUNT.COM -u d']
    lines.append('echo done > E:\\DONE')
    open(os.path.join(tmp, 'RUN.BAT'), 'w', newline='\r\n').write('\n'.join(lines) + '\n')
    conf = os.path.join(tmp, 'ref.conf')
    open(conf, 'w').write('\n'.join(['[sdl]', 'output=surface', '[cpu]', 'core=normal', 'cycles=max', '[autoexec]',
        f'mount c {TOOL}', f'mount e {tmp}', 'set PATH=C:\\BIN', 'set INCLUDE=C:\\INCLUDE', 'set LIB=C:\\LIB',
        'C:\\BIN\\HDPMI32.EXE -r', 'call E:\\RUN.BAT', 'exit']) + '\n')
    try:
        limit = REFERENCE_TIMEOUT_BASE + REFERENCE_TIMEOUT_PER_CASE * len(batch)
        subprocess.run([DOSBOX, '-conf', conf, '-exit'], capture_output=True, timeout=limit,
                       env=dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'))
    except subprocess.TimeoutExpired: pass
    for i, (c, name) in enumerate(batch):
        d = os.path.join(tmp, f'D{i:04d}')
        logp, rcp = os.path.join(d, f'{name}.LOG'), os.path.join(d, f'{name}.RC')
        next_started = (os.path.exists(os.path.join(tmp, 'DONE')) if i + 1 == len(batch)
                        else os.path.exists(os.path.join(tmp, f'D{i+1:04d}', f'{batch[i+1][1]}.LOG')))
        if not os.path.exists(logp) or not next_started: continue          # hung or unfinished: no reference
        rc = max([int(x) for x in read(rcp).split()] or [0]) if os.path.exists(rcp) else 0
        os.makedirs(REFCACHE, exist_ok=True)
        new = tempfile.mkdtemp(prefix='.new', dir=REFCACHE); os.mkdir(new + '/files')
        for f, b in collect(d, c, name).items(): open(f'{new}/files/{f}', 'wb').write(b)
        open(new + '/log', 'wb').write(read(logp))
        open(new + '/rc', 'w').write(str(rc))
        try: os.rename(new, refdir(c, name, cl))              # whole or not at all: others may share the folder
        except OSError: shutil.rmtree(new)                     # another run stored it first
    if not os.environ.get("KEEPREF"): shutil.rmtree(tmp, ignore_errors=True)

def unstamp(files):
    """VC 1.5 /Zi writes the time, as a signature, at offset 0x30 of the .PDB and in the object's type-server record
    (length, leaf 0x16, signature, age, counted .pdb path). Only those two places are blanked: the same four bytes
    anywhere else still count."""
    stamp = files['MSVC.PDB'][0x30:0x34]
    out = dict(files)
    if len(stamp) != 4: return out
    for f, data in files.items():
        b = bytearray(data)
        if f.endswith('.PDB'):
            if b[0x30:0x34] == stamp: b[0x30:0x34] = bytes(4)
        elif f.endswith('.OBJ'):
            i = data.find(stamp)
            while i >= 0:
                name = data[i + 9:i + 9 + data[i + 8]] if i + 8 < len(data) else b''
                length, used = int.from_bytes(data[i - 4:i - 2], 'little'), 11 + len(name)      # leaf, signature, age, name
                if data[i - 2:i] == b'\x16\x00' and used <= length < used + 4 and name.lower().endswith(b'.pdb'): b[i:i + 4] = bytes(4)
                i = data.find(stamp, i + 1)
        out[f] = bytes(b)
    return out

def native(cmd, c, name, cl):
    ref = refdir(c, name, cl)
    if not os.path.exists(ref + '/rc'): return 'no-reference', ''
    d = tempfile.mkdtemp(prefix='nat', dir=WORK)
    try:
        write_case_dir(d, c, name)
        try:
            p = subprocess.run(cmd + ['/c', *c.native_opts.split(), f'{name}.{c.ext}'], cwd=d, capture_output=True, timeout=NATIVE_TIMEOUT,
                               env=dict(os.environ, TOOLSET=TOOL))
        except subprocess.TimeoutExpired: return 'timeout', ''
        got = collect(d, c, name)
        want = {f: read(f'{ref}/files/{f}') for f in os.listdir(ref + '/files')}
        rrc = int(open(ref + '/rc').read())
        out = p.stdout
        bad = []
        if sorted(got) != sorted(want): bad.append(f'files {sorted(got)} want {sorted(want)}')
        if 'MSVC.PDB' in got and 'MSVC.PDB' in want: got, want = unstamp(got), unstamp(want)
        for f in set(got) & set(want):
            a, b = got[f], want[f]
            if f.endswith(('.ASM', '.COD', '.I')): a, b = normal(a), normal(b)
            if a != b: bad.append(f'{f} differs')
        if normal(out) != normal(read(ref + '/log')):
            bad.append(f'stdout {normal(out)[-160:]!r} want {normal(read(ref + "/log"))[-160:]!r}')
        if (p.returncode & 255) != rrc and not (rrc == 4 and p.returncode == 4): bad.append(f'exit {p.returncode} want {rrc}')
        if bad: return 'DIFFERENT', '; '.join(bad) + ' | ' + p.stderr.decode('latin1')[-200:]
        return ('same' if any(f.endswith('.OBJ') for f in want) else 'same-no-obj'), ''
    finally: shutil.rmtree(d, ignore_errors=True)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--native', action='append', required=True)
    ap.add_argument('--suite', default='corpus,tricks,errors,random,rsp,cmdline,samples,mfc')
    ap.add_argument('--programs', type=int, default=300)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--jobs', type=int, default=os.cpu_count() or 2)
    ap.add_argument('--batch', type=int, default=25)
    ap.add_argument('--quick', action='store_true', help='only the QUICK option sets (corpus and errors)')
    a = ap.parse_args()
    global OPTSETS
    if a.quick: OPTSETS = QUICK
    os.makedirs(REFCACHE, exist_ok=True)
    cl = toolset_key()
    cases = build_cases(a.suite.split(','), a.programs, a.seed)
    named = [(c, case_name(c)) for c in cases]
    todo = [(c, n) for c, n in named if not os.path.exists(refdir(c, n, cl) + '/rc')]
    print(f'{len(cases)} cases, {len(todo)} need a reference run', flush=True)
    t = time.time()
    batches = [todo[i:i + a.batch] for i in range(0, len(todo), a.batch)]
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
        for k, _ in enumerate(ex.map(lambda b: reference(b, cl), batches)):
            if k % 10 == 9: print(f'  reference {k + 1}/{len(batches)} batches, {time.time() - t:.0f}s', flush=True)
    failed = 0
    for n_i, spec in enumerate(a.native):
        cmd = shlex.split(spec)
        cmd = [os.path.abspath(x) if os.path.exists(x) else x for x in cmd]
        t = time.time(); count = {}; rows = []
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
            for (c, name), (st, why) in zip(named, ex.map(lambda x: native(cmd, x[0], x[1], cl), named)):
                count[(c.suite, st)] = count.get((c.suite, st), 0) + 1
                if st not in ('same', 'same-no-obj'):
                    rows.append({'suite': c.suite, 'case': c.label, 'opts': c.opts, 'status': st, 'detail': why})
                    if st != 'no-reference': failed += 1; print(f'{st} {c.suite} {c.label} {c.opts}: {why[:400]}', flush=True)
        print(f'== {spec}  ({time.time() - t:.0f}s)')
        for suite in sorted({s for s, _ in count}):
            print(f'  {suite:8}', '  '.join(f'{st}={v}' for (s, st), v in sorted(count.items()) if s == suite))
        json.dump(rows, open(os.path.join(WORK, f'report{n_i}.json'), 'w'), indent=1)
    sys.exit(1 if failed else 0)

if __name__ == '__main__': main()
