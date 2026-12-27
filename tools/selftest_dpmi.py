#!/usr/bin/env python3
"""The DOS host's DPMI server (native/dpmi16.h) with no vendor software: a client assembled from tools/dosprobe/dpmi.asm
runs on a build with "dpmi": true, and its answers are compared with what the DPMI 0.9 specification says. nasm is needed.
usage: tools/selftest_dpmi.py"""
import json, os, re, shutil, struct, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANSWERS = [0, 1577, 0, 7, 0, 0x20cd, 0x1234, 0x1fff, 2, 2, 3, 0x5555, 0x0005, 0x0005, 0x1113, 0, 0, 0x4321, 0x0022, 0x00ff, 2, 0, 7, 2]
work = tempfile.mkdtemp(prefix='selftest-dpmi')
os.makedirs(work + '/install/BIN'); os.makedirs(work + '/jobs/J1')
subprocess.run(['nasm', '-f', 'bin', ROOT + '/tools/dosprobe/dpmi.asm', '-o', work + '/code'], check=True)
code = open(work + '/code', 'rb').read()
size = 32 + len(code)
header = struct.pack('<14H', 0x5a4d, size % 512, (size + 511) // 512, 0, 2, 0x200, 0xffff, 0, 0x2000, 0, 0, 0, 0x1c, 0)
open(work + '/install/BIN/SELF.EXE', 'wb').write(header + bytes(32 - len(header)) + code)
open(work + '/jobs/J1/ARGS', 'w').write('\n')
spec = work + '/self.json'; open(spec, 'w').write(json.dumps({'name': 'selftest-dpmi', 'kind': 'dos16', 'exe': 'BIN/SELF.EXE', 'dpmi': True}))
env = dict(os.environ, RECOMP_WORK=work + '/work', RECORD_STORE=work + '/store')
def run(*args):
    r = subprocess.run([sys.executable, ROOT + '/tools/recompile.py', *args], env=env, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stdout + r.stderr)
    return r.stdout
run('build', spec, work + '/install')
exe = f'{work}/work/selftest-dpmi/build/linux-x64/selftest-dpmi'
def client(what):
    r = subprocess.run([exe], cwd=work + '/jobs/J1', env=dict(env, TOOLSET=work + '/install', STATS='1'), capture_output=True, text=True, timeout=60)
    try: data = open(work + '/jobs/J1/DPMI.BIN', 'rb').read()
    except OSError: sys.exit(f'{what}: no DPMI.BIN: exit {r.returncode}: {r.stdout}{r.stderr}')
    os.remove(work + '/jobs/J1/DPMI.BIN')
    got = list(struct.unpack(f'<{len(data) // 2}H', data))
    bad = [f'answer {i + 1}: {g:#06x}, not {a:#06x}' for i, (g, a) in enumerate(zip(got, ANSWERS)) if g != a]
    if len(got) != len(ANSWERS): bad.append(f'{len(got)} answers, not {len(ANSWERS)}')
    if bad or r.returncode: sys.exit(f'{what}: ' + ('\n'.join(bad) or f'exit {r.returncode}: {r.stderr}'))
    return int(re.search(r'native (\d+)', r.stderr)[1]), len(got)
client('interpreted')
def program(code):
    size = 32 + len(code)
    head = struct.pack('<14H', 0x5a4d, size % 512, (size + 511) // 512, 0, 2, 0x200, 0xffff, 0, 0x2000, 0, 0, 0, 0x1c, 0)
    return head + bytes(32 - len(head)) + code
# what a client may not do with its addresses (tools/dosprobe/dpmi_bounds.asm): (case, exit code, what the host says)
BOUNDS = [('a base outside memory', 5, ''), ('that base written into the LDT', 250, 'outside'), ('a store behind the limit', 250, 'outside'),
          ('a read longer than the segment', 16, ''), ('a write longer than the segment', 16, ''), ('a name with no end', 250, 'outside'),
          ('0500h behind the limit', 250, 'outside'), ('a small transfer area', 250, 'outside'), ('0300h behind the limit', 250, 'outside'),
          ('a command tail behind the limit', 250, 'outside'),
          ('a base outside memory in a segment that is not present', 5, '')]
keep = open(work + '/install/BIN/SELF.EXE', 'rb').read(); failed = []
for k, (what, status, says) in enumerate(BOUNDS, 1):
    subprocess.run(['nasm', '-f', 'bin', f'-DCASE={k}', ROOT + '/tools/dosprobe/dpmi_bounds.asm', '-o', work + '/code'], check=True)
    with open(work + '/install/BIN/SELF.EXE', 'wb') as f: f.write(program(open(work + '/code', 'rb').read()))
    r = subprocess.run([exe], cwd=work + '/jobs/J1', env=dict(env, TOOLSET=work + '/install'), capture_output=True, text=True, errors='replace', timeout=60)
    if r.returncode != status or says not in r.stderr: failed.append(f'{what}: exit {r.returncode}, wanted {status}: {r.stderr.strip()[-200:]}')
    if os.path.exists(work + '/jobs/J1/BOUNDS.BIN'): os.remove(work + '/jobs/J1/BOUNDS.BIN')
if failed: sys.exit('bounds:\n' + '\n'.join(failed))
with open(work + '/install/BIN/SELF.EXE', 'wb') as f: f.write(keep)
run('aot', spec, work + '/install', work + '/jobs')          # records the protected-mode code and lifts it
native, count = client('lifted')
if not native: sys.exit('lifted: no step ran as compiled code')
shutil.rmtree(work)
print(f'DPMI client: {count} answers as the specification says, interpreted and with {native} steps as C, {len(BOUNDS)} bounds cases')
