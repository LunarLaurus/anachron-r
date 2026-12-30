#!/usr/bin/env python3
"""One driver for recompiling a command-line tool from your own install into a native program.

  inspect  FILE                          what the executable is and which route applies
  imports  FILE                          (Win32) which imported calls the host still lacks
  extract  FILE OUTDIR                   split a DOS-extender bound executable into its parts
  init     NAME INSTALL BIN/TOOL.EXE     write tools/NAME.json
  jobs     OUT SRCDIR --match '*.c' --args '-c {file}' [--with '*.h']     make jobs from your own files
  build    TOOL INSTALL                  lift, compile and link (into .deps/tools/TOOL/build/TARGET)
  run      TOOL INSTALL JOBS             run the native build over every job
  aot      TOOL INSTALL JOBS             build, run, merge what was interpreted, rebuild, until nothing new
  merge    TOOL DIR...                   merge profile folders (for example sent back from another machine)
  verify   TOOL INSTALL JOBS             compare the native build with the original, file by file
  status   TOOL                          what has been recorded

TOOL is a name under tools/ or a path to a .json spec. A jobs folder holds one folder per job: its input files and a
file ARGS with the command line. Profiles: run with DOS16_PROFILE=dir (DOS tools) or MSC7_PROFILE=dir (Win32 tools).
env: DOSBOX (reference for DOS tools; also needed by nothing else), UC (unpacked unicorn wheel for the target).
Builds contain translated code of YOUR copy of the tool: do not publish them or the .deps folder."""
import calendar, concurrent.futures, atexit, argparse, ctypes, fnmatch, glob, hashlib, inspect, json, os, re, shutil, subprocess, sys, collections, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/recomp', ROOT + '/tools']      # python3 -I leaves the script's own folder out
import wineprefix

def die(msg): sys.exit('recompile: ' + msg)

# ---------------------------------------------------------------- executables
def u16(d, a): return d[a] | d[a + 1] << 8 if a + 2 <= len(d) else 0

def mz_parts(d):
    """(offset, end) of each MZ program laid end to end on paragraph boundaries"""
    at, out = 0, []
    while d[at:at + 2] == b'MZ':
        end = at + u16(d, at + 4) * 512 - ((512 - u16(d, at + 2)) % 512)
        out.append((at, end)); at = (end + 15) & ~15
    return out

def carve(d):
    """the program inside a DOSX16 bound executable (what the native host runs), or the file unchanged"""
    return d[mz_parts(d)[-1][0]:] if b'DOSX16' in d[:4096] else d

def describe(d):
    if d[:2] != b'MZ': return None, 'not an MZ executable'
    if b'DOSX16' in d[:4096]:
        return 'dos16', 'bound to the Microsoft 286 DOS extender: parts at ' + ', '.join('0x%x' % a for a, _ in mz_parts(d)) + '; the last one is the program'
    lfa = d[60] | d[61] << 8 | d[62] << 16 | d[63] << 24 if len(d) > 64 and u16(d, 24) >= 0x40 else 0
    sig = d[lfa:lfa + 4] if 0 < lfa < len(d) - 4 else b''
    if sig == b'PE\0\0': return 'pe32', 'Win32 (PE) program'
    if sig[:2] == b'NE' and len(d) > lfa + 0x36 and d[lfa + 0x36] == 1 and lfa > 0x1000:   # OS/2 header behind a DOS loader
        return 'dos16', 'bound family-API program: its DOS stub loads it in real mode'
    if sig[:2] == b'NE': return None, '16-bit NE: Windows is not handled; a DOS program with Borland\'s DPMI loader is, with a dos16 spec that says "dpmi": true'
    if sig[:2] in (b'LE', b'LX'): return None, '32-bit LE (DOS/4G and friends): neither route handles it yet'
    return 'dos16', 'real-mode DOS program'

def imports(path):
    """[(dll, name, host can declare it, host implements it)] for a Win32 tool"""
    from earlype import std_imports
    from kernel32 import ARGBYTES
    host = open(ROOT + '/native/pass.c').read() + open(ROOT + '/native/modules.c').read()
    return [(dll, n, n in ARGBYTES, f'IS("{n}")' in host) for dll, _, n in std_imports(path)]

# ---------------------------------------------------------------- spec, paths
class Tool:
    def __init__(self, name, target='linux-x64'):
        path = name if name.endswith('.json') else f'{ROOT}/tools/{name}.json'
        if not os.path.exists(path): die(f'no spec {path} (make one with: init)')
        self.path = os.path.abspath(path); self.spec = json.load(open(path))
        self.name, self.kind = self.spec['name'], self.spec['kind']
        self.prog = os.path.splitext(os.path.basename(self.spec['exe']))[0].upper()
        self.work = os.path.join(os.environ.get('RECOMP_WORK', ROOT + '/.deps/tools'), self.name)
        self.db, self.target = self.work + '/db', target
        self.build_dir = f'{self.work}/build/{target}'
        self.exe = f'{self.build_dir}/{self.name}' + ('.exe' if target.startswith('windows') else '')
        os.makedirs(self.db, exist_ok=True)
    def install(self, path):
        path = os.path.abspath(path)
        if not os.path.exists(os.path.join(path, self.spec['exe'])): die(f'{path}/{self.spec["exe"]} not found')
        return path
    def profile_var(self): return 'DOS16_PROFILE' if self.kind == 'dos16' else 'MSC7_PROFILE'

# ---------------------------------------------------------------- building
TARGETS = {'linux-x64': (['gcc', '-m64'], 'manylinux2014_x86_64'), 'linux-x86': (['gcc', '-m32'], 'manylinux2014_i686'),
           'windows-x64': (['x86_64-w64-mingw32-gcc'], 'win_amd64'), 'windows-x86': (['i686-w64-mingw32-gcc'], 'win32')}

def unicorn(plat):
    if os.environ.get('UC'): return os.path.abspath(os.environ['UC'])
    d = f'{ROOT}/.deps/unicorn-{plat}'
    if not os.path.isdir(d + '/unicorn'):
        subprocess.run(['pip', 'download', '-q', '--no-deps', '--only-binary=:all:', '--platform', plat, 'unicorn==2.1.4', '-d', d], check=True)
        import zipfile
        for w in glob.glob(d + '/*.whl'): zipfile.ZipFile(w).extractall(d)
    return d

def sh(cmd, env=None):
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    if r.returncode: die('failed: ' + ' '.join(cmd) + '\n' + (r.stdout + r.stderr)[-3000:])
    return r.stdout

def workers():
    """how many compilers or recompiled tools run at once (RECOMP_JOBS, default one per core)"""
    return max(1, int(os.environ.get('RECOMP_JOBS') or os.cpu_count() or 1))

def newer(a, b): return os.path.exists(a) and os.path.getmtime(a) >= os.path.getmtime(b)

def ident(s): return re.sub(r'\W', '_', s)

def lift_key(exe, env):
    """everything the lifted C depends on: the program, the lifter's sources and capstone, and its GEN_ settings"""
    import capstone
    h = hashlib.sha256()
    for f in (exe, *[f'{ROOT}/recomp/{n}.py' for n in ('gen32', 'gen', 'earlype')]):
        with open(f, 'rb') as o: h.update(hashlib.sha256(o.read()).digest())
    h.update(repr((capstone.__version__, sorted((k, v) for k, v in env.items() if k.startswith('GEN_')))).encode())
    return h.hexdigest()

def lift(exe, c, env):
    """gen32.py on exe, into c and c.tab. The result is the same for every target, so it is kept by content and shared.
    A file that has not changed is left alone, with its date."""
    d = f'{ROOT}/.deps/liftcache/{lift_key(exe, env)}'
    if not os.path.isdir(d):
        os.makedirs(os.path.dirname(d), exist_ok=True)
        new = tempfile.mkdtemp(dir=os.path.dirname(d))
        said = sh([sys.executable, 'recomp/gen32.py', exe, new + '/c'], env).strip().split('\n')[-1]
        print(os.path.basename(exe), said)
        try: os.rename(new, d)
        except OSError: shutil.rmtree(new)                     # another build made it first
    for kept, out in (('c', c), ('c.tab', c + '.tab')):
        with open(f'{d}/{kept}', 'rb') as o: data = o.read()
        if os.path.exists(out):
            with open(out, 'rb') as o:
                if o.read() == data: continue
        with open(out, 'wb') as o: o.write(data)

# Spec keys that change how the host answers a pe32 tool, each default off (an absent key builds exactly what it did
# before). A key becomes one -D of the host's own build, so it reaches native/pass.c and native/modules.c on every route.
HOST_KEYS = {
    'reloc_triples': ('bool', 'HOST_RELOC_TRIPLES'),                # images of the 1991 linker 1.x: 12-byte relocation records
    'caller_cleans_imports': ('bool', 'HOST_CALLER_CLEANS'),        # every import leaves its arguments to the caller
    'ntdll_crt': ('bool', 'HOST_NTDLL_CRT'),                        # _setjmp, _longjmp and DbgPrint come from ntdll
    'startupinfo_size': ('size', 'HOST_STARTUPINFO_SIZE'),          # the cb GetStartupInfoA reports, in bytes
}

def host_flags(spec):
    """the -D flags of the spec's host keys; a key of the wrong type is an error, never ignored"""
    out = []
    for key, (kind, define) in HOST_KEYS.items():
        if key not in spec: continue
        if spec.get('kind') != 'pe32': die(f'spec key {key} is for pe32 tools only')
        v = spec[key]
        if kind == 'bool':
            if not isinstance(v, bool): die(f'spec key {key} must be true or false, not {v!r}')
            if v: out.append(f'-D{define}')
        else:
            if isinstance(v, bool) or not isinstance(v, int) or not 4 <= v <= 4096 or v % 4:
                die(f'spec key {key} must be a whole number of bytes from 4 to 4096, a multiple of 4, not {v!r}')
            out.append(f'-D{define}={v}')
    return out

def cflags_for(t):
    """the spec's flags. A 32-bit host cannot hold the 2 GB space incremental linking needs, so it gets 256 MB with the
    .ilk window aliased into it (native/modules.c)"""
    flags = t.spec.get('cflags', []) + host_flags(t.spec)
    if t.target.endswith('x86') and '-DMASK=0x7fffffffu' in flags:
        if any(f.startswith('-DLAST_ADDRESS=') for f in flags):         # LINK 7.10: another address, clear of the stack in 512 MB
            return ['-DMASK=0x1fffffffu' if f == '-DMASK=0x7fffffffu' else f for f in flags] + ['-DILK_WINDOW', '-DILK_WINDOW_7']
        return ['-DMASK=0xfffffffu' if f == '-DMASK=0x7fffffffu' else f for f in flags] + ['-DILK_WINDOW']
    return list(flags)

def build(t, install):
    install = t.install(install)
    cc, plat = TARGETS[t.target]; uc = unicorn(plat)
    if shutil.which('ccache') and not os.environ.get('NO_CCACHE'):
        cc = ['ccache', *cc]; os.environ.setdefault('CCACHE_BASEDIR', ROOT); os.environ.setdefault('CCACHE_NOHASHDIR', '1')
    B = t.build_dir; win = t.target.startswith('windows')
    gained = share_records(t, install)
    if gained: print(f'{gained} recorded instructions or addresses taken from the shared store')
    if t.kind == 'dos16' and not glob.glob(t.db + '/*.db'):
        print(f'warning: {t.name}: nothing recorded in {t.db}, so every instruction will be interpreted (same output, far slower); '
              'run: recompile.py aot', file=sys.stderr)
    os.makedirs(B + '/gen', exist_ok=True)
    cf = cc + ['-std=c99', '-O1', *cflags_for(t), *([] if win else ['-D_GNU_SOURCE']), f'-I{B}', '-Inative', '-Irecomp', f'-I{uc}/unicorn/include']
    objs, running = [], []
    pool = concurrent.futures.ThreadPoolExecutor(workers())       # C is compiled while the next module is lifted
    def compile_(src, obj, extra=(), cache=False):
        # With ccache the compiler is always asked: it knows about headers and flags, a file date does not.
        if not (cache and cc[0] != 'ccache' and all(newer(obj, x) for x in [src, *glob.glob(ROOT + '/recomp/*.h')])):
            running.append(pool.submit(sh, cf + list(extra) + ['-c', src, '-o', obj]))
        objs.append(obj)
    stamp = B + '/install'                      # generated code belongs to one copy of the tool
    key = f'{install}/{t.spec["exe"]} {os.path.getsize(os.path.join(install, t.spec["exe"]))}'
    if os.path.exists(stamp) and open(stamp).read() != key: shutil.rmtree(B); os.makedirs(B + '/gen')
    open(stamp, 'w').write(key)
    hdr = [f'#define TOOL_NAME "{t.prog}"', f'#define TOOL_KEEP_CASE {int(t.spec.get("keep_case", False))}',
           '#define TOOL_ENV "' + ''.join(f'{k}={v}'.replace('\\', '\\\\').replace('"', '\\"') + '\\0' for k, v in t.spec.get('env', {}).items()) + '"']
    open(B + '/tool.h', 'w').write('\n'.join(hdr) + '\n')
    split = bool(t.spec.get('modules'))             # CL starts its own passes: host.c's main and process spawning serve that
    compile_('native/host.c', B + '/host.o', [f'-DMAIN_PROGRAM="{t.prog}"'] if split else ['-DHOST_HELPERS_ONLY'])
    if t.kind == 'dos16':
        import emit16
        progs = sorted({t.prog} | {os.path.basename(p)[:-3] for p in glob.glob(t.db + '/*.db')})
        decl, rows = [], []
        for p in progs:
            c, o, db, fn = f'{B}/gen/{ident(p)}.c', f'{B}/{ident(p)}.rec.o', f'{t.db}/{p}.db', 'step16_' + ident(p)
            if os.path.exists(db):
                if not newer(c, db) or not newer(c, ROOT + '/recomp/emit16.py'):
                    lifted, total, _ = emit16.emit(db, c); print(f'{p}: {lifted} of {total} instructions as C')
                compile_(c, o, ['-w', f'-Dstep16={fn}'], cache=True)
            else:
                open(c, 'w').write('#include "rt.h"\nint step16(CPU*c,uint16_t l){(void)c;(void)l;return 0;}\n')
                compile_(c, o, ['-w', f'-Dstep16={fn}'])
            decl.append(f'int {fn}(CPU *, uint16_t);'); rows.append(f'{{"{p}", {fn}}}')
        if t.spec.get('dpmi'):                                      # the protected-mode code of every program, in one
            c, dbs = f'{B}/gen/protected.c', sorted(glob.glob(t.db + '/*.db'))
            lifted, total, _ = emit16.emit(dbs, c, pm=True); print(f'protected mode: {lifted} of {total} instructions as C')
            compile_(c, f'{B}/protected.rec.o', ['-w', '-Dstep16=step16_pm'], cache=True)
            decl.append('int step16_pm(CPU *, uint16_t);')
        open(B + '/programs.h', 'w').write('\n'.join(decl) + '\nstatic const struct { const char *name; int (*step)(CPU *, uint16_t); } PROGRAMS[] = {' + ', '.join(rows) + '};\n')
        dpmi = ['-DDOS16_DPMI'] if t.spec.get('dpmi') else []      # native/dpmi16.h: the tool is a protected-mode one
        compile_('native/dos16.c', B + '/dos16.o', ['-DDOS16_PROGRAMS_H="programs.h"', *dpmi])
        compile_('native/dostool.c', B + '/main.o')
    elif t.spec.get('modules'):
        build_modules(t, install, B, compile_)
    else:
        env = dict(os.environ, PASS_NAMES=t.prog, **t.spec.get('gen_env', {}))
        exe, c, addr = os.path.join(install, t.spec['exe']), f'{B}/gen/{t.prog}.c', f'{t.db}/{t.prog}.addr'
        lift(exe, c, env)
        if not os.path.exists(addr): open(addr, 'w').close()
        sh([sys.executable, 'recomp/gen32.py', '--overlay', exe, addr, c + '.tab', f'{B}/gen/{t.prog}.cold.c'], env)
        sh([sys.executable, 'native/gen_tables.py', install, B + '/tables.c'], env)
        compile_(c, f'{B}/{t.prog}.rec.o', ['-w', '-O2', f'-Dstep=step_{t.prog}'], cache=True)
        compile_(f'{B}/gen/{t.prog}.cold.c', f'{B}/cold.o', ['-w', f'-Dstep_cold=step_cold_{t.prog}'])
        compile_(B + '/tables.c', B + '/tables.o')
        compile_('native/pass.c', B + '/pass.o'); compile_('native/petool.c', B + '/main.o')
    for f in running: f.result()                                  # the first failure ends the build here
    pool.shutdown()
    libs = [f'{uc}/unicorn/lib/unicorn.dll'] if win else [f'{uc}/unicorn/lib/libunicorn.a', '-lpthread', '-lm']
    sh(cc + ['-static', *(['-Wl,--no-insert-timestamp'] if win else []), '-o', t.exe] + objs + libs)     # the same code gives the same file
    if win: shutil.copy(libs[0], B)
    print('built', t.exe)

def module_tables(path, rows, decls, dos16=True):
    """the tables native/modules.c reads; dos16=False where the program's own driver already has run_dos16"""
    from kernel32 import ARGBYTES
    hosts = ', '.join(f'{{"{k}", {v}}}' for k, v in sorted(ARGBYTES.items()))
    stub = ['int run_dos16(const char *tool, const char *tail) { (void)tail; die("%s is 16-bit: not part of this build", tool); return 250; }'] if dos16 else []
    open(path, 'w').write('\n'.join(['#include "host.h"', '#include "modtab.h"', *decls,
        'const Module modules[] = {' + ', '.join(rows) + '};', f'const int nmodules = {len(rows)};',
        'const HostFn hostfns[] = {' + hosts + '};', f'const int nhostfns = {len(ARGBYTES)};',
        'const Pass passes[] = {{0, 0, 0, 0, 0}}; const int npasses = 0;', 'const Export exports_[] = {{0, 0}}; const int nexports = 0;', *stub]) + '\n')

def build_modules(t, install, B, compile_):
    """a program split into DLLs: each module is lifted for its own base (native/modules.c loads them there)"""
    rows, decls = [], []
    extra = [m for m in t.spec.get('optional_modules', []) if os.path.exists(os.path.join(install, m[0]))]      # parts not every copy of the tool has
    for m in t.spec.get('optional_modules', []):
        if m not in extra: print(f'{t.name}: no {m[0]} in this copy, so the program is built without it')
    for file, base in t.spec['modules'] + extra:
        stem = os.path.splitext(os.path.basename(file))[0].upper(); n = ident(stem); base = int(base, 16)
        exe, c, addr = os.path.join(install, file), f'{B}/gen/{n}.c', f'{t.db}/{stem}.addr'
        if not os.path.exists(exe): die(f'{exe} not found')
        env = dict(os.environ, GEN_BASE=f'{base:x}', **t.spec.get('gen_env', {}))
        lift(exe, c, env)
        if not os.path.exists(addr): open(addr, 'w').close()
        sh([sys.executable, 'recomp/gen32.py', '--overlay', exe, addr, c + '.tab', f'{B}/gen/{n}.cold.c'], env)
        compile_(c, f'{B}/{n}.rec.o', ['-w', f'-Dstep=step_{n}'], cache=True)
        compile_(f'{B}/gen/{n}.cold.c', f'{B}/{n}.cold.o', ['-w', f'-Dstep_cold=step_cold_{n}'])
        decls.append(f'int step_{n}(void *); int step_cold_{n}(void *);')
        rows.append(f'{{"{file}", {base:#x}u, step_{n}, step_cold_{n}}}')
    module_tables(B + '/tables.c', rows, decls)
    compile_(B + '/tables.c', B + '/tables.o')
    compile_('native/pass.c', B + '/pass.o', ['-DPE_MODULES']); compile_('native/fault.c', B + '/fault.o')

# ---------------------------------------------------------------- jobs and running
def jobs_in(path):
    out = sorted(d for d in glob.glob(os.path.abspath(path) + '/*') if os.path.isfile(d + '/ARGS'))
    if not out: die(f'no jobs in {path}: each job is a folder with its files and an ARGS file')
    return out

def args_of(job): return open(job + '/ARGS').read().strip()

def snapshot(d):
    return {f.upper(): open(os.path.join(d, f), 'rb').read() for f in os.listdir(d) if f != 'ARGS' and os.path.isfile(os.path.join(d, f))}

def native_env(t, out, **extra):
    """how to start the native build here: a Windows build runs under Wine on other systems, in a prefix of its own"""
    if not t.target.startswith('windows') or sys.platform == 'win32': return [t.exe], dict(os.environ, **extra)
    if not shutil.which('wine'): die('wine is needed to run a Windows build here')
    env = {'HOME': os.environ.get('HOME', '/root'), 'PATH': '/usr/bin:/bin', 'WINEPREFIX': out + '/native-prefix', 'WINEDEBUG': '-all', **extra}
    wineprefix.clone(env['WINEPREFIX'])
    wineprefix.serve(env); stop_wine_at_exit(env)
    return ['wine', t.exe], env

def drop_native_prefix(out, env):
    """a Windows build's Wine prefix goes even when the outputs are kept"""
    if os.path.isdir(out + '/native-prefix'):
        subprocess.run(['wineserver', '-k'], env=env, capture_output=True)
        shutil.rmtree(out + '/native-prefix', ignore_errors=True)

def stop_wine_at_exit(env):
    "A wineserver left running holds a caller's pipe open, also when this program fails part way."
    atexit.register(subprocess.run, ['wineserver', '-k'], env=env, capture_output=True)

INPUT_CLOCK = 700000000                         # the date every input file gets, for the original and the recompiled tool

def copy_job(job, dst):
    """A tool may store its inputs' dates in its output (LIB does, in every member header). Both sides and every
    later run have to see the same ones. Without that a cached original stops matching."""
    shutil.copytree(job, dst)
    date_inputs(dst)

def date_inputs(folder):
    for base, _, files in os.walk(folder):
        for f in files: os.utime(os.path.join(base, f), (INPUT_CLOCK, INPUT_CLOCK))

def run_native(t, install, job, work, cmd, env):
    copy_job(job, work)
    try: r = subprocess.run([*cmd, args_of(job)], cwd=work, env=env, capture_output=True, timeout=float(os.environ.get('JOB_TIMEOUT', 300)))
    except subprocess.TimeoutExpired: return 'timeout', b'', ''
    return r.returncode, r.stdout, r.stderr.decode(errors='replace')

def run(t, install, jobs, out, profile=None):
    install = t.install(install)
    if not os.path.exists(t.exe): die('not built yet')
    extra = {'TOOLSET': install, 'STATS': '1'}
    if profile: os.makedirs(profile, exist_ok=True); extra[t.profile_var()] = os.path.abspath(profile)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    cmd, env = native_env(t, os.path.abspath(out), **extra)
    native = interp = failed = 0
    for job in jobs_in(jobs):
        rc, _, err = run_native(t, install, job, os.path.join(out, os.path.basename(job)), cmd, env)
        for m in re.finditer(r'native (\d+), interpreted (\d+)', err): native += int(m[1]); interp += int(m[2])
        if rc == 'timeout' or re.search(r'unimplemented|unhandled|unknown import|cannot ', err):
            failed += 1; print(f'  {os.path.basename(job)}: rc={rc} {err.strip()[-200:]}')
    total = native + interp
    print(f'{len(jobs_in(jobs))} jobs, {failed} with host failures' + (f'; {100 * native / total:.2f}% of {total} steps ran as compiled code' if total else ''))
    return failed

# ---------------------------------------------------------------- profiles
def merge(t, dirs, into=None):
    """add profile entries to the database (or to the folder into); returns how many were new"""
    ext = 'db' if t.kind == 'dos16' else 'addr'; new = 0
    files = collections.defaultdict(list)
    for d in dirs:
        for f in glob.glob(f'{d}/*.{ext}'): files[os.path.basename(f)].append(f)
    for name, fs in files.items():
        dst = f'{into or t.db}/{name}'
        if t.kind == 'dos16':
            import emit16
            have = set(emit16.load(dst)) if os.path.exists(dst) else set()
            add = set()
            for f in fs: add |= set(emit16.load(f))
            fresh = add - have
            if fresh: open(dst, 'w').write(''.join(f'{k:08x} {b.hex()}\n' for k, b in sorted(have | add)))
        else:
            have = set(open(dst).read().split('\n')) - {''} if os.path.exists(dst) else set()
            add = set()
            for f in fs: add |= set(open(f).read().split('\n')) - {''}
            fresh = add - have
            if fresh: open(dst, 'w').write(''.join(x + '\n' for x in sorted(have | add)))
        new += len(fresh)
    return new

def record_store(t, install):
    """What was ever interpreted for this very copy of a tool, shared by every clone and worktree on the machine, so it is
    interpreted only once. RECORD_STORE moves it. It is derived from your copy of the tool: keep it private."""
    h = hashlib.sha256()
    for name in [t.spec['exe'], *(m[0] for m in t.spec.get('modules', []) + t.spec.get('optional_modules', []))]:
        if os.path.exists(os.path.join(install, name)):
            with open(os.path.join(install, name), 'rb') as o: h.update(hashlib.sha256(o.read()).digest())
    d = os.path.join(os.environ.get('RECORD_STORE') or os.path.expanduser('~/.cache/anachron-recorded'), t.name, h.hexdigest()[:16])
    os.makedirs(d, exist_ok=True)
    return d

def share_records(t, install):
    """both ways between this clone's database and the shared store; returns how many entries this clone gained"""
    store = record_store(t, install)
    gained = merge(t, [store])
    merge(t, [t.db], into=store)
    return gained

def aot(t, install, jobs, rounds):
    build(t, install)
    for r in range(1, rounds + 1):
        with tempfile.TemporaryDirectory() as tmp:
            run(t, install, jobs, tmp + '/out', tmp + '/prof')
            new = merge(t, [tmp + '/prof'])
        print(f'round {r}: {new} new instructions or addresses')
        if not new: break
        build(t, install)

# ---------------------------------------------------------------- the originals
def reference_dos(t, install, jobs, out):          # jobs: a list of job folders
    box = os.environ.get('DOSBOX') or shutil.which('dosbox') or die('set DOSBOX')
    tree = out + '/tool'; os.makedirs(tree)
    carved = {c.upper() for c in t.spec.get('reference_carve', [])}
    for base, dirs, files in os.walk(install, followlinks=True):
        rel = os.path.relpath(base, install); os.makedirs(os.path.join(tree, rel), exist_ok=True)
        for f in files:
            src, dst = os.path.join(base, f), os.path.join(tree, rel, f)
            if os.path.normpath(os.path.join(rel, f)).upper() in carved: open(dst, 'wb').write(carve(open(src, 'rb').read()))
            else: os.symlink(src, dst)
    todo = []
    for n, job in enumerate(jobs):
        copy_job(job, f'{out}/d/J{n:04d}'); todo.append(n)
    exe = 'C:\\' + t.spec['exe'].replace('/', '\\')
    hung = set()
    while todo:
        # the variables the host gives a program (native/dos16.c): their length decides where DOS loads it
        bat = ['@echo off', 'set PATH=C:\\BIN', 'set INCLUDE=C:\\INCLUDE'] + [f'set {k}={v}' for k, v in t.spec.get('env', {}).items()]
        for n in todo:
            bat += [f'cd \\J{n:04d}', f'{exe} {args_of(out + f"/d/J{n:04d}")} > \\C{n:04d}.OUT', f'echo x > \\D{n:04d}']
        open(out + '/d/RUN.BAT', 'w', newline='\r\n').write('\n'.join(bat) + '\n')
        open(out + '/ref.conf', 'w').write(f'[sdl]\noutput=surface\n[dosbox]\nmemsize=32\n[cpu]\ncore=normal\ncycles=max\n[autoexec]\nmount c {tree}\nmount d {out}/d\nd:\ncall RUN.BAT\nexit\n')
        try: subprocess.run([box, '-conf', out + '/ref.conf', '-exit'], env=dict(os.environ, SDL_VIDEODRIVER='dummy', SDL_AUDIODRIVER='dummy'),
                            capture_output=True, timeout=60 + 15 * len(todo))
        except subprocess.TimeoutExpired: pass
        left = [n for n in todo if not os.path.exists(f'{out}/d/D{n:04d}')]
        if left: hung.add(left[0]); left = left[1:]          # the first unfinished job stopped the batch
        todo = left
    for n, job in enumerate(jobs):
        con = f'{out}/d/C{n:04d}.OUT'
        yield job, None if n in hung else (None, open(con, 'rb').read() if os.path.exists(con) else b'', snapshot(f'{out}/d/J{n:04d}'))

def wine_prefix(t, install, out):
    """a prefix of its own (a clone of the template, wineprefix.py) with the tool's folders on C: and out/d as D:, and the environment that runs the original in it"""
    if not shutil.which('wine'): die('wine is needed to run the original Win32 tool')
    pfx, d = out + '/prefix', out + '/d'
    if 'reference_patch' in t.spec: install = patched_copy(t.spec['reference_patch'], install, out + '/patched')
    env = {'HOME': os.environ.get('HOME', '/root'), 'PATH': '/usr/bin:/bin', 'WINEPREFIX': pfx, 'WINEDEBUG': '-all', **t.spec.get('env', {})}
    # the original must run on the same DLLs that were translated, not on Wine's own versions of them (its qsort
    # orders ties differently from Microsoft's, which changes a linker's import table)
    wineprefix.clone(pfx)
    for name in os.listdir(install):
        if os.path.isdir(f'{install}/{name}') and not os.path.exists(f'{pfx}/drive_c/{name}'): os.symlink(f'{install}/{name}', f'{pfx}/drive_c/{name}')
    if os.path.lexists(pfx + '/dosdevices/d:'): os.remove(pfx + '/dosdevices/d:')
    os.symlink(d, pfx + '/dosdevices/d:'); os.makedirs(d)
    if 'reference_no_aslr' in t.spec: no_aslr()
    wineprefix.serve(env); stop_wine_at_exit(env)
    if 'reference_temp' in t.spec: set_temp(t.spec['reference_temp'], env)
    if 'reference_winsxs' in t.spec: copy_winsxs(pfx, install, t.spec['reference_winsxs'])   # the Microsoft run-time, not Wine's
    if 'reference_server' in t.spec: start_server(t.spec['reference_server'], env)
    return {**env, **dll_overrides(t.spec, install), **ram_shim(t.spec)}, d

def patched_copy(patches, install, tree):
    """The install as links, with copies of the files the original cannot run unchanged under Wine (docs/quirks.md).
    patches: {file: [[offset, old bytes, new bytes], ...]}, hex. Every old byte must be there."""
    for base, dirs, files in os.walk(install, followlinks=True):
        rel = os.path.relpath(base, install); os.makedirs(os.path.join(tree, rel), exist_ok=True)
        for f in files: os.symlink(os.path.join(os.path.abspath(base), f), os.path.join(tree, rel, f))
    for name, changes in patches.items():
        with open(f'{install}/{name}', 'rb') as o: data = bytearray(o.read())
        for at, old, new in changes:
            old, new = bytes.fromhex(old), bytes.fromhex(new)
            if len(old) != len(new) or data[at:at + len(old)] != old: die(f'reference_patch: {name} is not the program it was written for')
            data[at:at + len(new)] = new
        os.remove(f'{tree}/{name}')                       # the link: never write through it
        with open(f'{tree}/{name}', 'wb') as o: o.write(data)
    return tree

def start_server(program, env):
    """A program the original would start itself and leave running (Visual C++ 8.0's PDB server, MSPDBSRV.EXE). Started
    by a run whose output is captured, it would hold that run's pipes open, so it is started first, with none."""
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.Popen(['wine', 'C:\\' + program.replace('/', '\\'), '-start', '-spawn'], env=env, **quiet)
    time.sleep(3)

def no_aslr():
    """Programs started from here on get the same addresses every run, as `setarch -R` gives them. Under Wine the Unix
    heap of a 32-bit program lands somewhere around 0x55000000 to 0x5a000000 when it is placed at random, and Visual C++
    8.0 LINK then finds its .ilk address taken on some runs and not on others (docs/quirks.md). It stays set for this
    thread, so native runs that follow in it have fixed addresses too."""
    libc = ctypes.CDLL(None, use_errno=True); old = libc.personality(0xffffffff)
    if old == -1 or libc.personality(old | 0x40000) == -1: die('cannot turn off address randomisation for the reference run')

def set_temp(folder, env):
    """The temporary folder the original sees: Wine takes it from the registry. The host's is D:\\, and Visual C++ 7.1
    stores the names of its temporary files between the records it later sorts by address (docs/quirks.md)."""
    for name in ('TEMP', 'TMP'):
        subprocess.run(['wine', 'reg', 'add', 'HKCU\\Environment', '/v', name, '/t', 'REG_SZ', '/d', folder, '/f'], env=env, capture_output=True, check=True)

def copy_winsxs(pfx, install, names):
    """Put the Microsoft DLLs named by reference_winsxs over Wine's copies in each side-by-side folder of the prefix. A
    program with a manifest asks for the assembly, not for the DLL beside it, so a native copy beside cl.exe is not used
    (docs/vc8-spike.md, 'The original under Wine')."""
    import glob
    dirs = glob.glob(f'{pfx}/drive_c/windows/winsxs/x86_microsoft.vc80.crt_*')
    if not dirs: die('the prefix has no side-by-side folder for the Visual C++ 8.0 run-time')
    for d in dirs:
        for n in names:
            dst = f'{d}/{os.path.basename(n).lower()}'
            if os.path.lexists(dst): os.remove(dst)     # a clone's DLLs are hard links into the template: never write in place
            shutil.copyfile(f'{install}/{n}', dst)

def reference_source(spec):
    """the code that runs the original, for the cache key: a line that only acts on a key the spec lacks is left out, so
    that adding it does not throw away what is stored for every other tool"""
    text = inspect.getsource(wine_prefix)
    for key, helper in (('reference_patch', patched_copy), ('reference_temp', set_temp), ('reference_winsxs', copy_winsxs), ('reference_server', start_server), ('reference_no_aslr', no_aslr)):
        if key in spec: text += inspect.getsource(helper)
        else: text = ''.join(l for l in text.splitlines(True) if key not in l)
    return text

def ram_shim(spec):
    """LD_PRELOAD that shows the original a machine with reference_ram_mb of memory (tools/ram64.c), or nothing"""
    mb = spec.get('reference_ram_mb')
    if not mb: return {}
    src = ROOT + '/tools/ram64.c'
    with open(src, 'rb') as o: key = hashlib.sha256(o.read() + str(mb).encode()).hexdigest()[:16]
    out = f'{ROOT}/.deps/ramshim/{key}'; libs = []
    for bits in ('32', '64'):
        lib = f'{out}/ram{bits}.so'; libs.append(lib)
        if os.path.exists(lib): continue
        os.makedirs(out, exist_ok=True)
        r = subprocess.run(['gcc', f'-m{bits}', '-shared', '-fPIC', '-O1', f'-DRAM_MB={mb}', src, '-o', lib, '-ldl'], capture_output=True, text=True)
        if r.returncode: die(f'cannot build the memory shim for the reference run (needs gcc-multilib): {r.stderr[-300:]}')
    return {'LD_PRELOAD': ':'.join(libs)}           # the loader skips the one of the other word size

def run_wine(t, env, d, args):
    return subprocess.run(['wine', 'C:\\' + t.spec['exe'].replace('/', '\\'), *args.split()], cwd=d, env=env, capture_output=True, timeout=120)

def reference_wine(t, install, jobs, out):
    env, d = wine_prefix(t, install, out)
    for job in jobs:
        shutil.rmtree(d); copy_job(job, d)
        try: r = run_wine(t, env, d, args_of(job))
        except subprocess.TimeoutExpired: yield job, None; continue
        yield job, (r.returncode, r.stdout, snapshot(d))

def tree_hash(h, root):
    for base, dirs, files in os.walk(root, followlinks=True):
        dirs.sort()
        for f in sorted(files):
            h.update(f'{os.path.relpath(os.path.join(base, f), root)}\0{os.path.getsize(os.path.join(base, f))}\0'.encode())
            with open(os.path.join(base, f), 'rb') as o:
                while block := o.read(1 << 20): h.update(block)

class RefCache:
    """What the original produced for a job, kept until the job, the tool's folder, its spec, DOSBox or Wine, or the way
    the original is run changes. Only jobs that matched are kept. NO_REF_CACHE=1 runs every original again."""
    def __init__(self, t, install, ref):
        self.off = bool(os.environ.get('NO_REF_CACHE'))
        self.root = os.environ.get('REF_CACHE') or os.path.join(ROOT, '.deps', 'refcache')
        if self.off: return
        h = hashlib.sha256(json.dumps(t.spec, sort_keys=True).encode() + (inspect.getsource(ref) + reference_source(t.spec) + inspect.getsource(run_wine) + inspect.getsource(ram_shim) + inspect.getsource(copy_job) + inspect.getsource(date_inputs)).encode())
        h.update(f'{INPUT_CLOCK} {os.environ.get("TZ", "")}'.encode())
        if t.kind == 'dos16':
            box = os.environ.get('DOSBOX') or shutil.which('dosbox') or die('set DOSBOX')
            with open(shutil.which(box) or box, 'rb') as o: h.update(o.read())
        else:
            h.update(subprocess.run(['wine', '--version'], capture_output=True).stdout if shutil.which('wine') else b'')
            h.update(inspect.getsource(wineprefix).encode())                # how the prefix is made and served
        if 'reference_ram_mb' in t.spec:
            with open(ROOT + '/tools/ram64.c', 'rb') as o: h.update(o.read())
        tree_hash(h, install); self.tool = h.hexdigest()

    def path(self, job):
        h = hashlib.sha256(); tree_hash(h, job)
        return os.path.join(self.root, self.tool[:32], h.hexdigest()[:32])

    def get(self, job):
        """(exit code, console output, files, when it ran), or None"""
        if self.off: return None
        d = self.path(job)
        try:
            with open(d + '/meta.json') as o: m = json.load(o)
            def read(f):
                with open(f'{d}/{f}', 'rb') as o: return o.read()
            return m['rc'], read('stdout'), {n: read(i) for i, n in enumerate(m['files'])}, m['when']
        except (OSError, ValueError, KeyError): return None

    def passed(self, job, build):
        """how this very program (see pass_key) counted when it last matched on this job, or None"""
        try:
            with open(f'{self.path(job)}/pass-{build}') as o: return o.read() or None
        except (OSError, AttributeError): return None

    def note_pass(self, job, build, how):
        if self.off or not build: return
        try:
            with open(f'{self.path(job)}/pass-{build}', 'w') as o: o.write(how)
        except OSError: pass

    def put(self, job, orig):
        if self.off: return
        d = self.path(job)
        if os.path.exists(d): return
        os.makedirs(os.path.dirname(d), exist_ok=True)
        tmp = tempfile.mkdtemp(dir=os.path.dirname(d))
        rc, stdout, files, when = orig
        for name, data in [('stdout', stdout)] + [(str(i), v) for i, v in enumerate(files.values())]:
            with open(f'{tmp}/{name}', 'wb') as o: o.write(data)
        with open(tmp + '/meta.json', 'w') as o: json.dump({'rc': rc, 'when': when, 'files': list(files)}, o)
        try: os.rename(tmp, d)
        except OSError: shutil.rmtree(tmp, ignore_errors=True)       # another run stored it first

def originals(t, install, jobs, out, quick=0):
    """(job, result) for every job, running the original only for those not in the cache"""
    ref = reference_dos if t.kind == 'dos16' else reference_wine
    cache = RefCache(t, install, ref)
    have = {job: cache.get(job) for job in sample(jobs_in(jobs), quick)}
    todo = [job for job, r in have.items() if r is None]
    print(f'{len(have)} jobs, {len(todo)} need the original run', flush=True)
    for job, r in have.items():
        if r is not None: yield job, r, cache
    if todo:
        for job, r in ref(t, install, todo, out): yield job, None if r is None else (*r, int(time.time())), cache

def mask_pe_checksum(data):
    """LINK /RELEASE stores a checksum of the whole program, the timestamp included. Blank it only when it is the right
    one for this file, so that a wrong checksum still counts."""
    if data[:2] != b'MZ' or len(data) < 64: return data
    h = int.from_bytes(data[60:64], 'little'); at = h + 88
    if data[h:h + 4] != b'PE\0\0' or at + 4 > len(data): return data
    body = data[:at] + bytes(4) + data[at + 4:] + bytes(len(data) & 1)
    total = sum(int.from_bytes(body[i:i + 2], 'little') for i in range(0, len(body), 2))
    while total >> 16: total = (total & 0xffff) + (total >> 16)
    stored = int.from_bytes(data[at:at + 4], 'little')
    return data[:at] + bytes(4) + data[at + 4:] if stored and stored == total + len(data) else data

DRS = re.compile(rb'DRS ....\xff\xff\xff\xff\0\0\0\0\x0c\0\0\0', re.S)   # any size of record

def idb_records(data):
    """(contents, offset, size, place) of each "DRS " record of a 7.00 program database such as VC80.IDB. The records lie
    one behind another from the start of a stream, or from 0x28 behind a "drs " header; also in pages the file has given
    up. place(k) is where byte k of the contents lies in the file."""
    if not data.startswith(b'Microsoft C/C++ MSF 7.00\r\n'): return
    try:
        page = int.from_bytes(data[32:36], 'little'); streams = msf_streams(data)
        owned = {p for _, pages, _ in streams for p in pages}
        streams += [(data[p:p + page], [p], page) for p in range(0, len(data), page) if p not in owned]
    except (IndexError, ValueError, ZeroDivisionError): return
    for contents, pages, size in streams:
        at = 0x28 if contents[:4] == b'drs ' else 0
        while contents[at:at + 4] == b'DRS ':
            length = int.from_bytes(contents[at + 4:at + 8], 'little')
            if length < 12: break
            yield contents, at, min(length, len(contents) - at), lambda k, pages=pages, size=size: pages[k // size] + k % size
            at += (length + 3) & ~3

def mask_idb_unused(data):
    """The 12 bytes of a "DRS " record in VC80.IDB (/ZI, /Gm) that Visual C++ 8.0 never sets: what the memory held,
    which changes with what the PDB server did before. Blank them, in such a record of a program database only."""
    out = bytearray(data)
    for contents, at, size, place in idb_records(data):
        if DRS.match(contents, at):
            for k in range(at + 20, min(at + 32, at + size)): out[place(k)] = 0
    return bytes(out)

def mask_pe_unused(data):
    """Fields of a program that nothing reads, where ILINK32 5.02 leaves whatever its memory held: the relocation and line
    number fields of each section header, the time stamp and forwarder chain of each import descriptor, and the byte that
    pads an imported name. Blank them."""
    if data[:2] != b'MZ' or len(data) < 64: return data
    num = lambda at, n=4: int.from_bytes(data[at:at + n], 'little')
    h = num(60)
    if data[h:h + 4] != b'PE\0\0': return data
    opt = h + 24; table = opt + num(h + 20, 2); out = bytearray(data); sections = []
    for k in range(num(h + 6, 2)):
        at = table + 40 * k
        if at + 40 > len(data): break
        out[at + 24:at + 36] = bytes(12); sections.append((num(at + 12), num(at + 16), num(at + 20)))
    rva = num(opt + 104)                                    # data directory 1, the imports, of a PE32 header
    for va, size, raw in sections:
        if rva and va <= rva < va + size:
            at = raw + rva - va
            while at + 20 <= len(data) and num(at + 12):
                out[at + 4:at + 12] = bytes(8)
                thunk = raw + (num(at) or num(at + 16)) - va
                while 0 < thunk <= len(data) - 4 and num(thunk):
                    name = num(thunk); thunk += 4
                    if name & 0x80000000 or not va <= name < va + size: continue
                    end = data.find(0, raw + name - va + 2)              # a byte pads the entry to an even length
                    if 0 <= end < len(data) - 1 and (end + 1 - raw - name + va) & 1: out[end + 1] = 0
                at += 20
    return bytes(out)

def differs(t, native, original, when):
    """whether two outputs differ. The original may come from the cache, hours old: blank its clock values against the
    time it ran and the native run's against now. The same bytes are never a difference: a value in a program that happens
    to be a time of one side's window must not be blanked there alone."""
    return native != original and mask(t, native) != mask(t, original, when)

def mask(t, data, when=None):
    """blank the fields a spec declares as depending on the clock, so they do not count as differences"""
    if 'pe-checksum' in t.spec.get('volatile', []): data = mask_pe_checksum(data)          # before anything it sums is blanked
    if 'pe-timestamp' in t.spec.get('volatile', []) and data[:2] == b'MZ' and len(data) > 64:
        h = int.from_bytes(data[60:64], 'little')
        if data[h:h + 4] == b'PE\0\0': data = data[:h + 8] + bytes(4) + data[h + 12:]
    if 'pe-unused' in t.spec.get('volatile', []): data = mask_pe_unused(data)
    if 'coff-timestamp' in t.spec.get('volatile', []) and data[:2] == b'\x4c\x01':     # an i386 object file
        data = data[:4] + bytes(4) + data[8:]
    if 'coff-timestamp' in t.spec.get('volatile', []) and data[:4] == b'\0\0\xff\xff' and data[8:12] == data[0x24:0x28]:   # a /GL object: the time, twice
        data = data[:8] + bytes(4) + data[12:0x24] + bytes(4) + data[0x28:]
    if 'tlib-dictionary-tail' in t.spec.get('volatile', []) and data[:1] == b'\xf0' and data[-4:-2] == b'\xff\xff':
        data = data[:-2] + bytes(2)          # TLIB /E ends the file two bytes after the last list, with leftover memory
    if 'pdb-id' in t.spec.get('volatile', []): data = mask_pdb_id(data)
    if 'pdb-unset' in t.spec.get('volatile', []): data = mask_pdb_unset(data)
    if 'idb-unused' in t.spec.get('volatile', []): data = mask_idb_unused(data)
    if 'link-temp-names' in t.spec.get('volatile', []): data = mask_link_temp(data)
    if 'pdb2-pointers' in t.spec.get('volatile', []): data = mask_pdb2(data)
    if 'pch-image' in t.spec.get('volatile', []): data = mask_pch(data)
    if 'midl-date' in t.spec.get('volatile', []): data = mask_midl_date(data, when)
    if 'link-clock' in t.spec.get('volatile', []): data = mask_clock(data, when)
    if 'dos-clock' in t.spec.get('volatile', []): data = mask_dos_clock(data, when)
    if 'dos-date' in t.spec.get('volatile', []): data = mask_dos_date(data, when)
    if 'tasm-clock' in t.spec.get('volatile', []): data = mask_tasm_clock(data)
    if 'cv-segmap-write' in t.spec.get('volatile', []): data = mask_segmap_write(data)
    return data

MIDL_DATE = re.compile(rb'^(/\* at | \* at )([A-Z][a-z]{2} [A-Z][a-z]{2} [ 0-9]\d \d\d:\d\d:\d\d \d{4})(?=\r?$)', re.M)
def mask_midl_date(data, when=None):
    """MIDL writes the time of the run, as ctime gives it, in the heading of each file and above each interface. Blank
    that text on those lines when it is the host's fixed time or within the hour before the original ran."""
    now = when or int(time.time())
    def blank(m):
        try: parts = time.strptime(m[2].decode(), '%a %b %d %H:%M:%S %Y')
        except ValueError: return m[0]
        ran = int(time.mktime(parts))                        # the original writes local time, the host's clock is UTC
        return m[1] + b'<creation date>' if calendar.timegm(parts) == FIXED_CLOCK or now - 3600 <= ran <= now + 60 else m[0]
    return MIDL_DATE.sub(blank, data)

LINK_TEMP = re.compile(rb'[A-Z]:\\lnk[0-9a-f]{1,4}\.tmp')             # the temporary file LINK makes, as it spells it
LINK_TEMP_WIDE = re.compile(rb'[A-Z]\0:\0\\\0l\0n\0k\0(?:[0-9a-f]\0){1,4}\.\0t\0m\0p\0')
def mask_link_temp(data):
    """LINK's temporary object has a random number in its name. Blank the number where LINK stores that name, and nowhere
    else: in the S_OBJNAME record that starts a module's stream of a 7.00 .PDB, and in the .ILK where the name starts on a
    word and a pointer into LINK itself follows it."""
    plain = lambda name, room: (name[:3] + b'lnk.tmp').ljust(room, b'\0')       # a shorter number leaves more fill
    out = bytearray(data)
    if data.startswith(b'Microsoft Linker Database'):              # LINK 8.00 writes the name in UTF-16
        for pattern, wide in ((LINK_TEMP, 1), (LINK_TEMP_WIDE, 2)):
            for m in pattern.finditer(data):
                end = (m.end() + wide + 3) & ~3
                if m.start() % 4 or any(data[m.end():end]) or data[end + 2:end + 4] != b'\x40\0': continue
                name = plain(m[0][::wide], (end - m.start()) // wide)
                out[m.start():end] = name if wide == 1 else bytes(x for c in name for x in (c, 0))
    elif data.startswith(b'Microsoft C/C++ MSF 7.00'):
        num = lambda x, at, n=4: int.from_bytes(x[at:at + n], 'little')
        try:
            streams = msf_streams(data); dbi = streams[3][0]; at, last = 64, 64 + num(dbi, 24)
            while at < last:                             # one record per module
                stream = num(dbi, at + 34, 2)
                if stream < len(streams):
                    content, pages, size = streams[stream]; end = 6 + num(content, 4, 2)
                    nul = content.find(b'\0', 12, end)
                    if num(content, 6, 2) == 0x1101 and nul >= 0 and LINK_TEMP.fullmatch(content[12:nul]) and not any(content[nul:end]):
                        for k, byte in enumerate(plain(content[12:nul], end - 12), 12): out[pages[k // size] + k % size] = byte
                at = (dbi.index(b'\0', dbi.index(b'\0', at + 64) + 1) + 4) & ~3
        except (IndexError, ValueError, ZeroDivisionError): pass                  # not a whole database: blank nothing more
    return bytes(out)
def plain_names(t, files):
    """a temporary file LINK leaves behind has a random number in its name. Several are told apart by what they hold."""
    if 'link-temp-names' not in t.spec.get('volatile', []): return files
    temps = sorted((f for f in files if re.fullmatch(r'LNK[0-9A-F]{1,4}\.TMP', f)), key=lambda f: (repr(files[f]), f))
    out = {f: v for f, v in files.items() if f not in temps}
    for n, f in enumerate(temps): out[f'LNK{"*" * n}.TMP'] = files[f]
    return out

def blank_msf_tails(data):
    """The rest of a stream's last page in a format 7.00 .PDB is whatever was in memory: blank it."""
    if not data.startswith(b'Microsoft C/C++ MSF 7.00') or len(data) < 56: return data
    num = lambda x, at: int.from_bytes(x[at:at + 4], 'little')
    page, size, where = num(data, 32), num(data, 44), num(data, 52); count = lambda n: (n + page - 1) // page
    if page not in (512, 1024, 2048, 4096) or len(data) % page: return data
    folder = b''.join(data[r * page:(r + 1) * page] for r in (num(data, where * page + 4 * k) for k in range(count(size))))
    streams = num(folder, 0); at = 4 + 4 * streams; out = bytearray(data)
    for k in range(streams):
        long = num(folder, 4 + 4 * k); long = 0 if long == 0xffffffff else long; n = count(long)
        if long % page:
            start = num(folder, at + 4 * (n - 1)) * page
            out[start + long % page:start + page] = bytes(page - long % page)
        at += 4 * n
    return bytes(out)

IDB_PDB_ID = re.compile(rb'DRS ....\xfb\xff\xff\xff\0\0\0\0\x20\0\0\0.{4}\0\0\0\0[\x01-\xff]\0\0\0(.{16})', re.S)
AGE = rb'[\x01-\xff]\0\0\0'

def mask_pdb_id(data):
    """LINK 7.10 gives each new PDB a random id (UuidCreate) and copies it into the program's RSDS record.
    Visual C++ 7.1 does the same under /Zi and names the id in the object. Blank those 16 bytes, each in its own record."""
    if data[:2] == b'MZ': return mask_rsds_id(data)
    if data.startswith(b'Microsoft C/C++ MSF 7.00'): return mask_msf_id(blank_msf_tails(data))
    out = bytearray(data)
    if data[:2] == b'\x4c\x01':                  # an object that names its .PDB: LF_TYPESERVER2 among its types
        for section, at, length, kind in codeview_records(data):
            if section == b'.debug$T' and kind == 0x1515 and re.fullmatch(rb'.{16}' + AGE + rb'[ -~]+\.pdb\0.{0,3}', data[at + 4:at + 2 + length], re.S | re.I):
                out[at + 4:at + 20] = bytes(16)
    elif data[:4] == b'\0\0\xff\xff':           # a /GL one has no sections: the record, behind a byte with its length
        for m in re.finditer(rb'\x15\x15.{16}(?=' + AGE + rb'([ -~]+\.pdb)\0)', data, flags=re.S | re.I):
            if m.start() and data[m.start() - 1] == 2 + 16 + 4 + len(m[1]) + 1: out[m.start() + 2:m.end()] = bytes(16)
    return bytes(out)

def mask_rsds_id(data):
    """the id in the CodeView record of a program: the one its debug directory points at"""
    num = lambda at, n=4: int.from_bytes(data[at:at + n], 'little')
    h = num(60)
    if data[h:h + 4] != b'PE\0\0': return data
    opt = h + 24; table = opt + num(h + 20, 2); out = bytearray(data)
    rva, size = num(opt + 96 + 8 * 6), num(opt + 100 + 8 * 6)               # data directory 6 of a PE32 header
    for k in range(num(h + 6, 2)):
        va, length, raw = (num(table + 40 * k + at) for at in (12, 16, 20))
        if rva and va <= rva < va + length:
            for entry in range(raw + rva - va, min(raw + rva - va + size, len(data) - 27), 28):
                record = num(entry + 24)
                if num(entry + 12) == 2 and data[record:record + 4] == b'RSDS' and re.match(rb'[ -~]+\0', data[record + 24:record + 24 + 512]):
                    out[record + 4:record + 20] = bytes(16)
    return bytes(out)

def mask_msf_id(data):
    """A 7.00 program database holds its own id, with the time, at the start of a page: the first of its stream 1, or one
    that stream had before. VC80.IDB names the .PDB it goes with: in its "DRS " record for that, where the time may stand
    beside another copy, and in the header of another stream, also at a page's start."""
    out = bytearray(data); page = int.from_bytes(data[32:36], 'little'); ids = set()
    if page not in (512, 1024, 2048, 4096): return data
    for contents, at, size, place in idb_records(data):
        m = IDB_PDB_ID.match(contents, at)
        if not m: continue
        ids.add(m[1])
        for k in range(m.start(1), m.end(1)): out[place(k)] = 0
        for copy in re.finditer(rb'(.{4})(' + AGE + rb')' + re.escape(m[1]), contents[m.end():at + size], re.S):
            for k in (*range(*copy.span(1)), *range(copy.end(2), copy.end())): out[place(m.end() + k)] = 0
    for p in range(0, len(data) - 31, page):
        head = data[p:p + 32]
        if head[:4] == b'\x94\x2e\x31\x01' and re.match(AGE, head[8:]): out[p + 4:p + 8] = bytes(4); out[p + 12:p + 28] = bytes(16)
        # an earlier copy of the same block, in a page the file has given up
        elif head[:4] in (b'\4\0\0\0', b'\x08\0\0\0') and re.match(AGE, head[8:]) and data[p + 32:p + 39] == b'/names\0':
            out[p + 4:p + 8] = bytes(4); out[p + 12:p + 28] = bytes(16)
        elif head[:12] == b'\x27\xa6\x31\x01' + bytes(8) and head[12:28] in ids: out[p + 12:p + 28] = bytes(16)
    return bytes(out)

def msf_streams(data):
    """(stream bytes, file offset of each of its pages, page size) for every stream of a 7.00 program database"""
    num = lambda x, at: int.from_bytes(x[at:at + 4], 'little')
    size, length, where = num(data, 32), num(data, 44), num(data, 52); count = lambda n: (n + size - 1) // size
    root = b''.join(data[num(data, where * size + 4 * k) * size:][:size] for k in range(count(length)))[:length]
    lengths = [num(root, 4 + 4 * k) for k in range(num(root, 0))]; at = 4 + 4 * len(lengths); out = []
    for n in lengths:
        n = 0 if n == 0xffffffff else n
        pages = [num(root, at + 4 * k) * size for k in range(count(n))]; at += 4 * len(pages)
        out.append((b''.join(data[p:p + size] for p in pages)[:n], pages, size))
    return out

def pdb_unset(data):
    """(stream, offset, length) of the bytes of a Visual C++ 8.0 linker's .PDB that nothing sets. They are padding and
    unused fields of records built in the PDB server's memory: they differ between two runs of the original alone."""
    streams = msf_streams(data); dbi = streams[3][0]
    num = lambda x, at, n=4: int.from_bytes(x[at:at + n], 'little')
    if num(dbi, 0) != 0xffffffff: return
    def contribution(at): yield 3, at + 2, 2; yield 3, at + 18, 2     # padding behind the section and the module number
    at, end = 64, 64 + num(dbi, 24)
    while at < end:                                 # one record per module
        yield from contribution(at + 4)
        yield 3, at + 52, 4                         # a pointer to the file name offsets, filled in by the reader
        name = dbi.index(b'\0', at + 64); at = (dbi.index(b'\0', name + 1) + 4) & ~3
    for k in range(end + 4, end + num(dbi, 28), 28): yield from contribution(k)
    publics, records = num(dbi, 16, 2), num(dbi, 20, 2)
    if publics < len(streams):
        head = streams[publics][0]
        yield publics, 18, 2                        # padding behind the thunk table's section number
        if num(head, 8) == 0: yield publics, 16, 12   # no thunks: the table's section, place and section count mean nothing
    if records < len(streams):
        symbols = streams[records][0]; at = 0
        while at + 4 <= len(symbols):
            end = at + 2 + num(symbols, at, 2)
            if num(symbols, at + 2, 2) == 0x110e:   # S_PUB32: what follows the name's NUL
                nul = symbols.find(b'\0', at + 14, end)
                if nul >= 0: yield records, nul + 1, end - nul - 1
            at = end

def mask_pdb_unset(data):
    if not data.startswith(b'Microsoft C/C++ MSF 7.00\r\n'): return data
    out = bytearray(data); streams = None
    for stream, at, length in pdb_unset(data):
        streams = streams or msf_streams(data)
        content, pages, size = streams[stream]
        for k in range(at, min(at + length, len(content))): out[pages[k // size] + k % size] = 0
    return bytes(out)

def mask_pdb2(data):
    """Visual C++ 5 and 6 debug databases (format 2.00). The directory keeps a pointer into the compiler's memory beside
    the size of each stream, and the first stream the time the file was made. Blank those: the pointers in the directory's
    own pages and in earlier copies of it, which are pages no stream owns now."""
    if data[:2] == b'\x4c\x01':                 # an object that names its .PDB (LF_TYPESERVER): the same time
        return re.sub(rb'(\0\x16\0).{4}(?=.\0\0\0[\x05-\xff][ -~]+\.pdb)', lambda m: m[1] + bytes(4), data, flags=re.S | re.I)
    if not data.startswith(b'Microsoft C/C++ program database 2.00'): return data
    num = lambda x, at, n: int.from_bytes(x[at:at + n], 'little')
    page, size = num(data, 0x2c, 4), num(data, 0x34, 4); count = lambda n: (n + page - 1) // page
    root = [num(data, 0x3c + 2 * k, 2) for k in range(count(size))]
    where = b''.join(data[r * page:(r + 1) * page] for r in root); streams = num(where, 0, 2); at = 4 + 8 * streams; owned, tails = set(), []
    for k in range(streams):
        long = num(where, 4 + 8 * k, 4); long = 0 if long == 0xffffffff else long; n = count(long)
        if k and long % page: tails.append((num(where, at + 2 * (n - 1), 2) * page, long % page))
        if k: owned |= {num(where, at + 2 * j, 2) for j in range(n)}       # stream 0 is the directory before this one
        at += 2 * n
    out = bytearray(data); out[0x38:0x3c] = bytes(4)
    for start, used in tails: out[start + used:start + page] = bytes(page - used)          # past the end of a stream: whatever was there
    for r in range(1, len(data) // page):
        n = num(data, r * page, 2)
        if r in owned or not n or num(data, r * page + 2, 2) and r not in root: continue
        if r in root[1:]: continue                                # a second page holds page numbers
        for k in range(min(n, page // 8 - 1)): out[r * page + 8 + 8 * k:r * page + 12 + 8 * k] = bytes(4)
    return re.sub(rb'(\x2c\xba\x30\x01|\xf3\x91\x30\x01).{4}(?=.\0\0\0)', lambda m: m[1] + bytes(4), bytes(out), flags=re.S)

def codeview_records(data):
    """(section name, offset, length, type) of each CodeView record of an i386 object: the types in .debug$T and .debug$P,
    the symbols in .debug$S, which from Visual C++ 7 on are in subsections of kind 0xF1"""
    num = lambda at, n=4: int.from_bytes(data[at:at + n], 'little')
    def records(at, end):
        while at + 4 <= end:
            length = num(at, 2)
            if length < 2 or at + 2 + length > end: return
            yield at, length, num(at + 2, 2); at += 2 + length
    for k in range(num(2, 2)):
        head = 20 + num(16, 2) + 40 * k
        name, size, at = data[head:head + 8].rstrip(b'\0'), num(head + 16), num(head + 20)
        if name not in (b'.debug$S', b'.debug$T', b'.debug$P') or not at or size < 8 or at + size > len(data): continue
        end = at + size
        if name == b'.debug$S' and num(at) == 4 and 0xf1 <= num(at + 4) <= 0xfd:
            at += 4
            while at + 8 <= end:
                kind, length = num(at), num(at + 4)
                if kind == 0xf1:
                    for record in records(at + 8, min(at + 8 + length, end)): yield name, *record
                at = (at + 8 + length + 3) & ~3
        else:
            for record in records(at + 4, end): yield name, *record

def mask_pch(data):
    """A Visual C++ precompiled header is a copy of the compiler's memory: its pointers follow the addresses of the
    compiler's DLLs and of its heap. In 5.0 and 6.0 it also holds the .PDB, packed, and the lengths of what follows change
    with those pointers. So only the front of the file and its size in pages can be compared. tools/checks/pch.py
    checks what counts, the objects made with it. The object that belongs to it repeats a signature that is random: blank
    it in the records that hold it, and nowhere else."""
    if data.startswith((b'Microsoft C/C++ MSF 7.00', b'Microsoft C/C++ program database 2.00')): return re.sub(rb'(\.pch\0).{4}(?=\xff\0\0\0|\0{4})', lambda m: m[1] + bytes(4), data, flags=re.S | re.I)
    if data[:5] == b'VCPCH': return data[:0x44] + b' %d' % (len(data) >> 12)
    if data[:2] != b'\x4c\x01': return data
    out = bytearray(data)
    def blank(at, n, end):
        if at + n <= end: out[at:at + n] = bytes(n)
    for section, at, length, kind in codeview_records(data):
        body, end = at + 4, at + 2 + length
        if section == b'.debug$S':
            if kind == 0x1101:                      # S_OBJNAME, and the bytes that fill the record after the name, which nothing sets
                nul = data.find(b'\0', body + 4, end)
                if nul >= 0 and data[body + 4:nul].lower().endswith(b'.obj'):
                    blank(body, 4, end)
                    if 0 < end - nul - 1 < 4: blank(nul + 1, end - nul - 1, end)
            elif kind == 0x09: blank(body, 4, end)                              # its older form
        elif kind == 0x1509: blank(body + 8, 4, end)                            # LF_PRECOMP
        elif kind == 0x14 and length == 6: blank(body, 4, end)                  # LF_ENDPRECOMP
    return bytes(out)

def mask_segmap_write(data):
    """LINK 5.30 /CO leaves the write bit in the entries of the CodeView segment map to memory it never initialised:
    the original alone gives other bits when only its environment changes (docs/quirks.md). Blank that bit, nothing else."""
    if len(data) < 8 or data[-8:-4] not in (b'NB08', b'NB09'): return data
    base = len(data) - int.from_bytes(data[-4:], 'little')
    if base < 0 or data[base:base + 4] != data[-8:-4]: return data
    out = bytearray(data)
    at = base + int.from_bytes(data[base + 4:base + 8], 'little')
    head, size, count = (int.from_bytes(data[at + i:at + j], 'little') for i, j in ((0, 2), (2, 4), (4, 8)))
    for k in range(count):
        entry = data[at + head + size * k:at + head + size * k + 12]
        if len(entry) < 12: break
        if int.from_bytes(entry[:2], 'little') != 0x12d: continue                  # sstSegMap
        table = base + int.from_bytes(entry[4:8], 'little')
        for i in range(int.from_bytes(data[table:table + 2], 'little')):
            flags = table + 4 + 20 * i
            if flags + 20 <= len(out): out[flags] &= ~2 & 0xff
    return bytes(out)

FIXED_CLOCK = 725000000                         # what the host tells a program the time is (native/pass.c)

def mask_clock(data, when=None):
    """A linker writes the time into headers, debug directories, PDBs, archive member names and map files, and runs a
    second time for the import library. Blank every value that is the host's fixed time or a time in the last hour."""
    now = when or int(time.time())
    def clock(v): return v == FIXED_CLOCK or now - 3600 <= v <= now + 60
    data = re.sub(rb'Timestamp is [0-9a-f]{8} \([^)]*\)', b'Timestamp is', data)
    data = re.sub(rb'(?<![0-9])[0-9]{9,10} *', lambda m: b'<clock>     ' if clock(int(m[0])) else m[0], data)
    out = bytearray(data)
    for i in range(len(data) - 3):
        if clock(int.from_bytes(data[i:i + 4], 'little')): out[i:i + 4] = bytes(4)
    return bytes(out)

def resource_directories(data):
    """the offset of each directory table in the resources of a PE32 program"""
    num = lambda at, n=4: int.from_bytes(data[at:at + n], 'little')
    if data[:2] != b'MZ' or data[num(60):num(60) + 4] != b'PE\0\0': return
    h = num(60); opt = h + 24; table = opt + num(h + 20, 2)
    rva = num(opt + 96 + 8 * 2)                                             # data directory 2
    for k in range(num(h + 6, 2)):
        va, length, raw = (num(table + 40 * k + at) for at in (12, 16, 20))
        if not (rva and va <= rva < va + length): continue
        root = raw + rva - va; todo = [root]; seen = set()
        while todo:
            at = todo.pop()
            if at in seen or at + 16 > len(data): continue
            seen.add(at); yield at
            for e in range(num(at + 12, 2) + num(at + 14, 2)):
                below = num(at + 16 + 8 * e + 4)
                if below & 0x80000000: todo.append(root + (below & 0x7fffffff))

def mask_dos_clock(data, when=None):
    """ILINK32's helper for Delphi (LNKDFM50) stamps the resource folders with the time as DOS packs it. Blank that field
    of each resource directory when it is such a time within the hour before the original ran."""
    now = when or int(time.time()); out = bytearray(data)
    for at in resource_directories(data):
        d, t = int.from_bytes(data[at + 6:at + 8], 'little'), int.from_bytes(data[at + 4:at + 6], 'little')
        if not (d >> 5 & 15 and d & 31): continue
        try: v = calendar.timegm((1980 + (d >> 9), d >> 5 & 15, d & 31, t >> 11, t >> 5 & 63, (t & 31) * 2))
        except ValueError: continue
        if now - 3600 <= v <= now + 60: out[at + 4:at + 8] = bytes(4)
    return bytes(out)

OVERLAY_DATE = rb'(\.(?:exe|dll)\0{1,9}ov)(.{4})(?=\xcd\x3f)'        # the file's name, the date, the first overlay stub

def mask_dos_date(data, when=None):
    """TLINK puts the date int 21h ah=2A gave into an overlaid program, as DOS returns it: day, month, year, between the
    program's name and its overlay stubs. Blank it there when it is the date of that side's run: with no time of a run
    (our output, made now) the host's fixed date, otherwise the original's (either side of midnight)."""
    if data[:2] != b'MZ': return data
    days = [time.localtime(t) for t in (when - 3600, when)] if when else [time.struct_time((1992, 12, 23, 0, 0, 0, 0, 0, 0))]
    dates = {bytes([d.tm_mday, d.tm_mon]) + d.tm_year.to_bytes(2, 'little') for d in days}
    return re.sub(OVERLAY_DATE, lambda m: m[1] + bytes(4) if m[2] in dates else m[0], data, flags=re.S | re.I)

def mask_tasm_clock(data):
    """The time of the run in a Turbo Assembler listing: the page headings and the ??date and ??time symbols. The date's
    separator stays (3.1 and the real-mode 4.0 write slashes, TASM32 dashes), so a wrong one still counts."""
    data = re.sub(rb'(Turbo Assembler\t Version [0-9.]+\t +)\d\d([/-])\d\d\2\d\d \d\d:\d\d:\d\d', rb'\1<clock\2>', data)
    return re.sub(rb'(\?\?(?:DATE|TIME|date|time)[ \t]+Text[ \t]+)"\d\d([/:-])\d\d\2\d\d"', rb'\1<clock\2>', data)

def console(t, s):
    """console output as verify compares it"""
    s = s.replace(b'\r', b'')                  # RC /v prints its temporary files, named after the process id
    return re.sub(rb'R[CD]a[0-9]{5}', b'RCtmp', s) if 'temp-names' in t.spec.get('volatile', []) else s

def dll_overrides(spec, install=None):
    """make Wine load the DLLs that were translated in place of its own. An optional one that this install lacks is left
    to Wine: asking for a native DLL that is not there stops it from loading at all"""
    extra = [m for m in spec.get('optional_modules', []) if not install or os.path.exists(os.path.join(install, m[0]))]
    own = [os.path.splitext(os.path.basename(f))[0].lower() for f, _ in spec.get('modules', []) + extra if f.upper().endswith('.DLL')]
    return {'WINEDLLOVERRIDES': ','.join(own) + '=n'} if own else {}

def pass_key(t):
    """Names a build together with the code that judges it. A job it matched on need not run again until one changes.
    RERUN=1, or any variable that changes how the program runs, turns this off."""
    if any(os.environ.get(v) for v in ('RERUN', 'NO_REF_CACHE', 'MSC7_INTERP', 'DOS16_INTERP', 'HOSTENV', 'TOOL_SYSTEM_DLLS')): return None
    h = hashlib.sha256()
    for f in [t.exe] + sorted(glob.glob(os.path.dirname(t.exe) + '/*.dll')):
        with open(f, 'rb') as o: h.update(hashlib.sha256(o.read()).digest())
    with open(__file__, 'rb') as o: h.update(o.read())        # every mask, pattern and helper a comparison uses
    return h.hexdigest()[:32]

def sample(jobs, n):
    """n jobs spread evenly over the set, since generators cycle through their kinds in order"""
    return jobs if not n or n >= len(jobs) else [jobs[(2 * i + 1) * len(jobs) // (2 * n)] for i in range(n)]

def verify(t, install, jobs, keep=None, quick=0):
    install = t.install(install)
    if not os.path.exists(t.exe): die('not built yet')
    out = os.path.abspath(keep or tempfile.mkdtemp(prefix='verify'))
    if keep: shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    started = None                                              # a Windows build's Wine prefix takes a while: only if needed
    build, known = None if keep else pass_key(t), 0
    count, queued = collections.Counter(), []
    record = not t.target.startswith('windows') and not os.environ.get('NO_RECORD')
    pool = concurrent.futures.ThreadPoolExecutor(workers())       # each job has a folder of its own
    for job, orig, cache in originals(t, install, jobs, out, quick):
        name = os.path.basename(job)
        how = build and orig and cache.passed(job, build)
        if how: count[how] += 1; known += 1; continue
        cmd, env = started = started or native_env(t, out, TOOLSET=install)
        if orig is None: count['original hung'] += 1; print(f'{name}: the original did not finish'); continue
        work = f'{out}/native/{name}'
        if record:                                              # whatever this run interprets is compiled by the next build
            prof = f'{out}/profile/{name}'; os.makedirs(prof, exist_ok=True); env = dict(env, **{t.profile_var(): prof})
        queued.append((job, orig, cache, name, work, pool.submit(run_native, t, install, job, work, cmd, env)))
    for job, orig, cache, name, work, ran in queued:
        rc, stdout, err = ran.result()
        rc0, stdout0, files0, when = orig
        files, files0 = plain_names(t, snapshot(work)), plain_names(t, files0)
        diff = [f for f in sorted(set(files) | set(files0)) if f not in files or f not in files0 or differs(t, files[f], files0[f], when)]
        if console(t, stdout) != console(t, stdout0):
            diff.append('console output')
            for side, text in (('original', stdout0), ('native', stdout)):     # kept for --keep
                os.makedirs(f'{out}/{side}', exist_ok=True); open(f'{out}/{side}/{name}.out', 'wb').write(text)
        if rc0 is not None and rc != rc0: diff.append(f'exit code {rc0}/{rc}')
        # DOSBox gives no exit code to compare, so a run the host gave up on has to be caught by its message
        if rc0 is None and rc == 250 and re.search(r'^msc7: ', err, re.M): diff.append('the host stopped')
        for f in [f for f in diff if f in files0]:          # keep the original's version and say where they part
            os.makedirs(f'{out}/original/{name}', exist_ok=True); open(f'{out}/original/{name}/{f}', 'wb').write(files0[f])
            x, y = files0[f], files.get(f, b'')
            at = [i for i in range(min(len(x), len(y))) if x[i] != y[i]]
            print(f'  {name}/{f}: sizes {len(x)}/{len(y)}, {len(at)} bytes differ' + ''.join(f'; 0x{i:x}: {x[i:i+4].hex()}/{y[i:i+4].hex()}' for i in at[:4]))
        if diff: count['DIFFERENT'] += 1; print(f'{name} [{args_of(job)}] differs in {", ".join(diff)}: {(err or stdout.decode(errors="replace")).strip()[-200:]}')
        else:
            how = 'same' if set(files) - {f.upper() for f in os.listdir(job)} else 'same, no new file'
            count[how] += 1; cache.put(job, orig); cache.note_pass(job, build, how)
    if known: print(f'{known} of these matched before with this same build and were not run again')
    if record:
        new = merge(t, glob.glob(out + '/profile/*'))
        share_records(t, install)
        if new: print(f'{new} newly interpreted instructions or addresses recorded: build again to compile them')
    print(dict(count))
    if os.path.isdir(out + '/prefix'):                  # stop its wineserver, which would hold a caller's pipe open
        subprocess.run(['wineserver', '-k'], env={'PATH': '/usr/bin:/bin', 'WINEPREFIX': out + '/prefix'}, capture_output=True)
        shutil.rmtree(out + '/prefix', ignore_errors=True)
    if started: drop_native_prefix(out, started[1])
    if not keep: shutil.rmtree(out, ignore_errors=True)
    return count['DIFFERENT']

# ---------------------------------------------------------------- command line
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest='cmd', required=True)
    def add(name, *args):
        p = s.add_parser(name)
        for x in args: p.add_argument(x)
        return p
    add('inspect', 'file'); add('imports', 'file'); add('extract', 'file', 'outdir'); add('init', 'name', 'install', 'exe')
    p = add('jobs', 'out', 'src'); p.add_argument('--match', default='*.c'); p.add_argument('--args', default='-c {file}'); p.add_argument('--with', dest='extra', action='append', default=[])
    for name, more in (('build', ()), ('run', ('jobs',)), ('aot', ('jobs',)), ('verify', ('jobs',))):
        p = add(name, 'tool', 'install', *more); p.add_argument('--target', default='linux-x64', choices=list(TARGETS))
        if name == 'aot': p.add_argument('--rounds', type=int, default=4)
        if name == 'run': p.add_argument('--out', default=None); p.add_argument('--profile')
        if name == 'verify': p.add_argument('--keep'); p.add_argument('--quick', type=int, default=0, help='only this many jobs, spread over the set')
    p = add('merge', 'tool'); p.add_argument('dirs', nargs='+'); add('status', 'tool')
    o = a.parse_args()
    if o.cmd == 'inspect':
        d = open(o.file, 'rb').read(); kind, text = describe(d); print(f'{kind or "unsupported"}: {text} ({len(d)} bytes)')
    elif o.cmd == 'imports':
        rows = imports(o.file); missing = [r for r in rows if not (r[2] and r[3])]
        for dll, n, declared, done in missing: print(f'  {dll} {n}: ' + ', '.join(w for w, ok in (('add its argument bytes to recomp/kernel32.py', declared), ('implement it in native/pass.c', done)) if not ok))
        print(f'{len(rows)} imports, {len(missing)} to add')
    elif o.cmd == 'extract':
        d = open(o.file, 'rb').read(); os.makedirs(o.outdir, exist_ok=True)
        for n, (x, y) in enumerate(mz_parts(d)):
            path = f'{o.outdir}/part{n}.exe'; open(path, 'wb').write(d[x:y] if n + 1 < len(mz_parts(d)) else d[x:]); print(path, hex(x), hex(y))
    elif o.cmd == 'init':
        d = open(os.path.join(o.install, o.exe), 'rb').read(); kind, text = describe(d)
        if not kind: die(text)
        spec = {'name': o.name, 'kind': kind, 'exe': o.exe}
        if kind == 'pe32': spec.update(keep_case=True, cflags=['-DMASK=0xfffffffu', '-DFASTMEM'], gen_env={'GEN_BLOCKS': '1'})
        elif b'DOSX16' in d[:4096]: spec['reference_carve'] = [o.exe]
        open(f'{ROOT}/tools/{o.name}.json', 'w').write(json.dumps(spec, indent=1) + '\n'); print(f'tools/{o.name}.json: {text}')
    elif o.cmd == 'jobs':
        found = sorted(p for p in glob.glob(o.src + '/**/*', recursive=True) if os.path.isfile(p) and fnmatch.fnmatch(os.path.basename(p).lower(), o.match.lower()))
        for n, path in enumerate(found):
            job = f'{o.out}/{n:04d}'; os.makedirs(job, exist_ok=True); f = os.path.basename(path); shutil.copy(path, job)
            for h in glob.glob(os.path.dirname(path) + '/*'):
                if any(fnmatch.fnmatch(os.path.basename(h).lower(), w.lower()) for w in o.extra): shutil.copy(h, job)
            open(job + '/ARGS', 'w').write(o.args.replace('{file}', f).replace('{stem}', os.path.splitext(f)[0]) + '\n')
        print(f'{len(found)} jobs in {o.out}')
    else:
        t = Tool(o.tool, getattr(o, 'target', 'linux-x64'))
        if o.cmd == 'build': build(t, o.install)
        elif o.cmd == 'run': sys.exit(run(t, o.install, o.jobs, o.out or t.work + '/out', o.profile) > 0)
        elif o.cmd == 'aot': aot(t, o.install, o.jobs, o.rounds)
        elif o.cmd == 'merge': print(merge(t, o.dirs), 'new')
        elif o.cmd == 'verify': sys.exit(verify(t, o.install, o.jobs, o.keep, o.quick) > 0)
        elif o.cmd == 'status':
            for f in sorted(glob.glob(t.db + '/*')): print(f'{os.path.basename(f)}: {sum(1 for _ in open(f))} entries')
if __name__ == '__main__': main()
