#!/usr/bin/env python3
"""End-to-end check of the DOS route with no vendor software: assemble a tiny DOS program, run it through jobs, the
overlay loop and (when DOSBOX is set) verify. usage: tools/selftest.py"""
import json, os, shutil, struct, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# sum 1..1000 with LOOP, print a line, write the sum to OUT.BIN, exit 0
code = bytes.fromhex(
    '8cc8 8ed8'              # ds = cs
    'b9e803 31c0'            # cx = 1000, ax = 0
    '01c8 e2fc'              # add ax,cx; loop
    'a34000'                 # [0x40] = ax
    'ba4200 b409 cd21'       # print
    'ba4600 31c9 b43c cd21'  # create OUT.BIN
    '89c3 ba4000 b90200 b440 cd21'
    'b8004c cd21'.replace(' ', ''))
data = bytearray(0x60); data[:len(code)] = code; data[0x42:0x46] = b'ok\r\n'; data[0x45:0x46] = b'$'; data[0x42:0x46] = b'ok\n$'
data[0x46:0x4e] = b'OUT.BIN\0'
size = 32 + len(data)
header = struct.pack('<14H', 0x5a4d, size % 512, (size + 511) // 512, 0, 2, 0x100, 0xffff, 0x10, 0x200, 0, 0, 0, 0x1c, 0)
work = tempfile.mkdtemp(prefix='selftest')
os.makedirs(work + '/install/BIN'); os.makedirs(work + '/jobs/J1')
open(work + '/install/BIN/SELF.EXE', 'wb').write(header + bytes(32 - len(header)) + data)
open(work + '/jobs/J1/ARGS', 'w').write('x\n')
spec = work + '/self.json'; open(spec, 'w').write(json.dumps({'name': 'selftest', 'kind': 'dos16', 'exe': 'BIN/SELF.EXE'}))
env = dict(os.environ, RECOMP_WORK=work + '/work', RECORD_STORE=work + '/store', TZ='UTC0')   # or a second run finds its code recorded
# The answers tools/dosprobe/probe.asm writes to PROBE.BIN, one word each, in the order of its numbered sections. They
# were recorded under DOSBox; with DOSBOX set the run below is compared with it live as well.
PROBE_WORDS = (
    [0x0080] * 2 +      # 1. handles 3 and 4 (AUX, PRN) are devices: ioctl bit 7 set
    [0x0006] * 15 +     # 1. handles 5..19 are closed: error 6
    [0x0005, 0x0006,    # 2. a program's first own handle is 5, the next 6
     0x0000,            # 2. closing it succeeds
     0x000a,            # 3. a ten byte write writes ten
     0x0000,            # 3. a zero-length write at offset 4 succeeds
     0x0004,            # 3. and cuts the file at four bytes
     0x0000,            # 3. close succeeds
     0x0006,            # 3. closing it again fails: invalid handle
     0x0002,            # 4. opening a missing file: file not found
     0x0002,            # 4. extended error after it: file not found
     0x0012,            # 4. find first on a missing name: no more files
     0x0000,            # 5. the double-byte lead-byte table is empty (code page 437)
     0x0005,            # 6. DOS version 5.0 (AL=5, AH=0)
     0x0008,            # 7. asking for 0ffffh paragraphs: not enough memory
     0x0004,            # 8. opens end with error 4: too many open files
     0x000f,            # 8. fifteen opens succeeded (20 handles less the five at startup)
     0x0000,            # 9. raising the handle table to 40 succeeds
     0x0000,            # 9. and an open succeeds again
     0x0001,            # 10. country 1
     0x0000, 0x0024, 0x0000, 0x2c00, 0x2e00, 0x2d00, 0x3a00, 0x0000, 0x0002, 0x1560, 0xf000, 0x002c,   # 10. 24 bytes of it
     0xcccc, 0xcccc, 0xcccc, 0xcccc, 0xcccc,       # 10. and nothing more
     0x0194, 0x0188,    # 11. the PSP and environment segments, with PATH and INCLUDE set as the host sets them
     0xa354, 0x1867,     # 12. ARGS is dated 1992-03-07 20:26:40 (INPUT_CLOCK), as DOS packs it
    0x0000,             # 13. LONGNAMEXX.TEXT opens as LONGNAME.TEX
    0xa354, 0x1867])    # 14. find first on ARGS: the same time as section 12
def tool(*a):
    r = subprocess.run([sys.executable, ROOT + '/tools/recompile.py', *a], env=env, capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode: sys.exit('selftest FAILED: ' + a[0] + '\n' + r.stderr[-2000:])
    return r.stdout
out = tool('aot', spec, work + '/install', work + '/jobs')
assert 'round 2: 0 new' in out, 'the overlay loop did not converge'
assert 'ran as compiled code' in out and ' 0.00% ' not in out.split('round 1')[1], 'nothing ran as compiled code after the first round'
tool('run', spec, work + '/install', work + '/jobs', '--out', work + '/out')
got = open(work + '/out/J1/OUT.BIN', 'rb').read()
assert got == struct.pack('<H', 500500 & 0xffff), 'wrong result %r' % got
if os.environ.get('DOSBOX'): assert "'same': 1" in tool('verify', spec, work + '/install', work + '/jobs')
# The DOS services themselves: a probe whose answers were recorded under DOSBox, and compared with it again when present
env['NO_CCACHE'] = '1'          # the second program builds without ccache: that path once failed on its own
probe = work + '/probe'; os.makedirs(probe + '/install/BIN'); os.makedirs(probe + '/jobs/J1')
if shutil.which('nasm'):
    subprocess.run(['nasm', '-f', 'bin', ROOT + '/tools/dosprobe/probe.asm', '-o', probe + '/probe.img'], check=True)
    img = open(probe + '/probe.img', 'rb').read(); size = 32 + len(img)
    header = struct.pack('<14H', 0x5a4d, size % 512, (size + 511) // 512, 0, 2, 0x100, 0x100, 0, 0x800, 0, 0, 0, 0x1c, 0)
    open(probe + '/install/BIN/PROBE.EXE', 'wb').write(header + bytes(32 - len(header)) + img)
    open(probe + '/jobs/J1/ARGS', 'w').write('x\n')
    spec = probe + '/probe.json'; open(spec, 'w').write(json.dumps({'name': 'dosprobe', 'kind': 'dos16', 'exe': 'BIN/PROBE.EXE'}))
    tool('aot', spec, probe + '/install', probe + '/jobs')
    tool('run', spec, probe + '/install', probe + '/jobs', '--out', probe + '/out')
    got = open(probe + '/out/J1/PROBE.BIN', 'rb').read()
    want = struct.pack('<%dH' % len(PROBE_WORDS), *PROBE_WORDS)
    words = lambda b: ' '.join('%04x' % w for w in struct.unpack('<%dH' % (len(b) // 2), b))
    assert got == want, 'DOS probe differs\n got  %s\n want %s' % (words(got), words(want))
    if os.environ.get('DOSBOX'): assert "'same': 1" in tool('verify', spec, probe + '/install', probe + '/jobs')
    print('DOS probe ok')
else:
    print('DOS probe skipped: nasm not found')
shutil.rmtree(work)
print('selftest ok' + ('' if os.environ.get('DOSBOX') else ' (no DOSBOX: not compared with a real DOS)'))
