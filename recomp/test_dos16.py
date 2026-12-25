"""dos16 host: code loaded by int 21h over already-executed code must be the code that runs."""
import os, struct, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))

def mz(code):
    size = 32 + len(code)
    return struct.pack('<14H', 0x5a4d, size % 512, (size + 511) // 512, 0, 2, 0x10, 0xffff, 0x100, 0x200, 0, 0, 0, 0x1c, 0) + bytes(4) + code

def program():
    target, name = 0x20, 0x23
    c = bytearray(b'\x0e\x1f')                                  # push cs; pop ds
    call = lambda: c.extend(b'\xe8' + struct.pack('<h', target - (len(c) + 3)))
    call()
    c += b'\xb8\x00\x3d\xba' + struct.pack('<H', name) + b'\xcd\x21\x89\xc3'    # open OVL.BIN
    c += b'\xb4\x3f\xb9\x03\x00\xba' + struct.pack('<H', target) + b'\xcd\x21'  # read over target
    call()
    c += b'\xb4\x4c\xcd\x21'                                    # exit(al)
    assert len(c) <= target
    c = c.ljust(target, b'\x90') + b'\xb0\x01\xc3' + b'OVL.BIN\0'
    return bytes(c)

def run(exe, env=None, extra=None):
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'BIN'))
        for path in (os.path.join(d, 'T.EXE'), os.path.join(d, 'BIN', 'CL.EXE')):
            open(path, 'wb').write(exe)
        for name, data in (extra or {}).items(): open(os.path.join(d, name), 'wb').write(data)
        e = dict(os.environ, TOOLSET=d)
        if env is not None: e['HOSTENV'] = env.hex()
        native = os.environ.get('NATIVE')                 # a built msc6 runs BIN/CL.EXE of TOOLSET
        cmd = [os.path.abspath(native)] if native else [sys.executable, os.path.join(HERE, 'dos16.py'), d, os.path.join(d, 'T.EXE')]
        return subprocess.run(cmd, cwd=d, env=e, capture_output=True, timeout=60).returncode

fails = 0
def check(name, got, want):
    global fails
    fails += got != want
    print(f'{name}: rc {got}', 'ok' if got == want else f'FAIL (want {want})')

check('overlay reload', run(mz(program()), extra={'OVL.BIN': b'\xb0\x02\xc3'}), 2)
# mov ax,[2Ch]; mov es,ax; mov al,es:[192]; exit(al): a long environment must not run into the program's header
long_env = b'A=' + b'A' * 400 + b'\0\0'
check('long environment', run(mz(bytes.fromhex('a12c008ec026a0c000b44ccd21')), env=long_env), ord('A'))
sys.exit(1 if fails else 0)
