#!/usr/bin/env python3
"""The processor rows of docs/x86-watchlist.md, each as a hand-encoded snippet run up to four ways:

  real    on this CPU (watchlist_real.c, -m32)
  lifter  as the C from gen32.lift() or emit16.py alone (watchlist_lift.c, watchlist_lift16.c); no interpreter
  interp  by the SHIPPED host with everything interpreted: native/pass.c, modules.c or dos16.c, built as a driver
  mixed   by the same driver as users get it: lifted C, with its interpreter for what was refused

A snippet leaves its registers, flags and results in a 256-byte area which every leg prints. The real CPU is the oracle.
A leg that cannot be built is a skipped test, never a passed one; WATCHLIST_REQUIRE=1 makes it a failure (for CI).
A difference that is known and not yet fixed is asserted as it is today and printed as KNOWN, so a fix fails loudly.

Needs gcc (and -m32 support for the real leg), capstone and unicorn (the pip wheel, for its headers and static
library). No file of any vendor is used: every program is put together here.  usage: test_watchlist.py [-v]"""
import os, platform, re, shutil, struct, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
NATIVE = os.path.join(os.path.dirname(HERE), 'native')
sys.path.insert(0, HERE)

BASE, TEXT, SPAN = 0x400000, 0x401000, 0x20000
OUT = 0x411000; RES = OUT + 0x40; HOSTESP = 0x411100; STACK = 0x413000; BUF = 0x413000; CONST = 0x414000
IAT, IDT, NAMES, TLSDIR, TLSDATA, TLSINDEX = 0x415000, 0x415100, 0x415200, 0x416000, 0x416100, 0x416200
FLAGS = 0xcd5                                                        # CF PF AF ZF SF DF OF
CF, PF, AF, ZF, SF, DF, OF = 1, 4, 16, 64, 128, 1024, 2048
EAX, ECX, EDX, EBX, ESP, EBP, ESI, EDI = range(8)

d32 = lambda v: struct.pack('<I', v & 0xffffffff)
d16 = lambda v: struct.pack('<H', v & 0xffff)
h = bytes.fromhex
movi = lambda r, v: bytes([0xb8 + r]) + d32(v)                      # mov r32, imm32
store = lambda r, a: bytes([0x89, 0x05 | r << 3]) + d32(a)          # mov [a], r32
store16 = lambda r, a: b'\x66' + store(r, a)

# ------------------------------------------------------------------ 32-bit snippets
class S:
    """body(address of its first byte) -> code; refused: the mnemonics lift() must turn down, exactly"""
    def __init__(self, name, body, refused=(), undef=0, handler=False):
        self.name, self.body, self.refused, self.undef, self.handler = name, body, set(refused), undef, handler

def frame(body_at, body):
    """state is the same on every leg at the first byte of the body: flags from 0+0, DF clear, known registers"""
    head = b'\x89\x25' + d32(HOSTESP) + movi(ESP, STACK) + h('31c0 83c000 fc')
    for r, v in ((EAX, 0x11223344), (ECX, 0x55667788), (EDX, 0x99aabbcc), (EBX, 0xddeeff00), (EBP, 0x0a0b0c0d), (ESI, BUF), (EDI, BUF + 0x100)):
        head += movi(r, v)
    code = body(body_at + len(head))
    tail = b''.join(store(r, OUT + 4 * r) for r in range(8)) + h('9c 58') + b'\xa3' + d32(OUT + 0x20)
    tail += b'\x8b\x25' + d32(HOSTESP) + h('fc c3')
    return head, code, tail

def x87_body(at):
    return (b'\xd9\x3d' + d32(RES) +                                                        # fnstcw
            b'\xdd\x05' + d32(CONST) + b'\xdc\x0d' + d32(CONST + 8) + b'\xdb\x3d' + d32(RES + 16) +      # 1e10*0.1, tbyte
            h('d9e8') + b'\xdc\x35' + d32(CONST + 16) + b'\xdb\x3d' + d32(RES + 32))         # 1/3

def fault_handler(at, resume):
    """a Windows exception handler: notes code, write flag, address and where, and resumes"""
    return (h('8b442404') + h('8b08') + store(ECX, RES) + h('8b4814') + store(ECX, RES + 4) + h('8b4818') + store(ECX, RES + 8) +
            h('8b480c') + store(ECX, RES + 12) + h('9c 59') + store(ECX, RES + 16) + h('8b44240c') + b'\xc7\x80' + d32(0xb8) + d32(resume) + h('31c0 c3'))

def seh(fault):
    """body that installs a handler, runs `fault`, and resumes after it"""
    def body(at):
        # jmp over the handler; push handler; push fs:[0]; mov fs:[0],esp; <fault>; pop fs:[0]; add esp,4
        def build(resume):
            hd = fault_handler(0, resume)
            return b'\xe9' + d32(len(hd)) + hd, at + 5
        pre, hat = build(0)
        setup = b'\x68' + d32(hat) + h('64ff3500000000') + h('64892500000000')
        resume = at + len(pre) + len(setup) + len(fault)
        pre, _ = build(resume)
        return pre + setup + fault + h('648f0500000000') + h('83c404')
    return body

def smc(at):
    patch = at + 7
    return b'\xc6\x05' + d32(patch + 1) + b'\x02' + b'\xb0\x01'                             # mov byte [P+1],2; P: mov al,1

def smc_refused(at):
    """an interpreted instruction, patched by lifted code, and run again"""
    head = movi(ECX, 2)
    p = at + len(head) + 2
    loop = (b'\xb0\x37' + b'\xd4\x10' +                                                     # mov al,37h; P: aam 16
            b'\x66\x89\x04\x4d' + d32(RES) +                                                # mov [RES+ecx*2],ax
            b'\xc6\x05' + d32(p + 1) + b'\x0a' +                                            # mov byte [P+1],10
            b'\x49')                                                                        # dec ecx
    return head + loop + bytes([0x75, (-(len(loop) + 2)) & 0xff])

def copy_out(body, src=BUF, off=0x100):
    """body, then 64 bytes of the buffer into the result area without touching flags or the recorded registers"""
    def b(at):
        code = body(at)
        for k in range(16): code += b'\x8b\x2d' + d32(src + off + 4 * k) + store(EBP, RES + 4 * k)   # through ebp
        return code
    return b

SNIPPETS = [
    S('x87', x87_body, refused=('fnstcw', 'fld', 'fmul', 'fstp', 'fld1', 'fdiv')),
    # REP and the direction flag
    S('movsb overlap forward', copy_out(lambda a: movi(EDI, BUF + 1) + movi(ECX, 40) + h('f3a4'), off=0)),
    S('movsd overlap backward', copy_out(lambda a: movi(ESI, BUF + 60) + movi(EDI, BUF + 62) + movi(ECX, 12) + h('fd f3a5'), off=0)),
    S('cmpsb, scasb', lambda a: movi(ECX, 32) + h('f3a6') + store(ECX, RES) + h('9c58') + store(EAX, RES + 4) +
                                  movi(EAX, 0x1d) + movi(EDI, BUF) + movi(ECX, 64) + h('f2ae')),
    S('lodsw and stosd down', copy_out(lambda a: movi(ESI, BUF + 32) + movi(EDI, BUF + 0x120) + movi(ECX, 3) + h('fd 66f3ad f3ab'))),
    S('rep with ecx 0 keeps flags', lambda a: h('f9') + movi(ECX, 0) + h('f3a6 f2ae f3a4')),
    S('DF from lifted std to interpreted rep movsb', copy_out(lambda a: movi(ESI, BUF + 31) + movi(EDI, BUF + 0x11f) +
                                                             movi(ECX, 16) + h('fd f32ea4')), refused=('rep movsb',)),
    # BOUND, ENTER, AAM, AAD, SALC
    S('bound in range', lambda a: movi(EAX, 5) + b'\x62\x05' + d32(CONST + 0x20), refused=('bound',)),
    S('bound out of range', lambda a: movi(EAX, 50) + b'\x62\x05' + d32(CONST + 0x20), refused=('bound',)),
    S('enter level 0', lambda a: h('c8200000') + h('892c24') + h('c9'), ),
    S('enter level 2', lambda a: movi(EBP, STACK - 0x20) + h('c8100002') + b''.join(
        h('8b45') + bytes([(-4 * k) & 0xff]) + store(EAX, RES + 4 * k) for k in (1, 2)) + h('892d') + d32(RES + 12) +
        h('8925') + d32(RES + 16) + h('c9'), refused=('enter',)),
    S('aam 10', lambda a: movi(EAX, 0x4f) + h('d40a'), refused=('aam',), undef=OF | AF | CF),
    S('aam 16', lambda a: movi(EAX, 0x1204) + h('d410'), refused=('aam',), undef=OF | AF | CF),
    S('aad', lambda a: movi(EAX, 0x0709) + h('d50a'), refused=('aad',), undef=OF | AF | CF),
    S('aam 0', lambda a: h('d400'), refused=('aam',)),
    S('salc carry set', lambda a: h('f9 d6'), refused=('salc',)),
    S('salc carry clear', lambda a: h('f8 d6'), refused=('salc',)),
    # MMX and SSE
    S('mmx', lambda a: h('0f6ec0 0f6ecb 0ffcc1 0fd5c0') + b'\x0f\x7f\x05' + d32(RES) + h('0f77'),
      refused=('movd', 'paddb', 'pmullw', 'movq', 'emms')),
    S('mmx shares the x87 stack', lambda a: h('0f6ec0 d9e8') + b'\xdb\x3d' + d32(RES) + h('0f77'), refused=('movd', 'fld1', 'fstp', 'emms')),
    S('sse', lambda a: b'\x0f\x10\x05' + d32(CONST + 0x40) + b'\x0f\x10\x0d' + d32(CONST + 0x50) + h('0f58c1') + b'\x0f\x11\x05' + d32(RES) +
      b'\xf2\x0f\x10\x15' + d32(CONST) + b'\xf2\x0f\x59\x15' + d32(CONST + 8) + b'\xf2\x0f\x11\x15' + d32(RES + 16) + h('f30f2cc0') +
      b'\x0f\xae\x1d' + d32(RES + 32), refused=('movups', 'addps', 'movsd', 'mulsd', 'cvttss2si', 'stmxcsr')),
    # self-modifying code
    S('self-modifying code', smc),
    S('patched interpreted instruction', smc_refused, refused=('aam',), undef=OF | AF | CF),
    # null pointers and exceptions
    S('null read', lambda a: movi(EAX, 7) + h('a100000000')),
    S('null write', lambda a: h('c705 10000000 01000000')),
    S('null read, handled', seh(h('a120000000'))),
    S('null write, handled', seh(h('a320000000'))),
    S('direction flag in a handler', seh(h('fd a120000000'))),
    S('divide by zero', lambda a: h('31c9 f7f1')),
    S('divide by zero, handled', seh(h('31c9 f7f1'))),
    S('int3', lambda a: h('cc'), refused=('int3',)),
    S('ud2', lambda a: h('0f0b'), refused=('ud2',)),
    # thread-local storage: fs:[2ch] -> array of blocks, indexed by the image's TLS index
    S('tls', lambda a: h('64a12c000000') + b'\x8b\x0d' + d32(TLSINDEX) + h('8b0488') + h('8b18') + h('8b5004') + store(ECX, RES)),
]
BY = {s.name: s for s in SNIPPETS}

class Image:
    """one PE32 image holding every snippet; only the entry point differs from program to program"""
    def __init__(self):
        img = bytearray(SPAN)
        def put(a, b): img[a - BASE:a - BASE + len(b)] = b
        at, self.at = TEXT, {}
        calls = ('GetStdHandle', 'WriteFile', 'ExitProcess')
        for s in SNIPPETS:
            head, code, tail = frame(at, s.body)
            start, body, end = at, at + len(head), at + len(head) + len(code)
            put(at, head + code + tail); at = (at + len(head) + len(code) + len(tail) + 15) & ~15
            stub = at
            run = b'\xe8' + d32(start - (stub + 5))
            run += h('6af5') + b'\xff\x15' + d32(IAT)                                       # GetStdHandle(-11)
            run += h('6a00') + b'\x68' + d32(OUT + 0x104) + b'\x68' + d32(256) + b'\x68' + d32(OUT) + h('50') + b'\xff\x15' + d32(IAT + 4)
            run += h('6a00') + b'\xff\x15' + d32(IAT + 8)
            put(at, run); at = (at + len(run) + 15) & ~15
            self.at[s.name] = dict(start=start, body=body, end=end, stop=stub - 1, stub=stub, code=code, head=head, tail=tail, run=run)
        assert at < OUT - 0x1000
        put(BUF, bytes((3 * k + 1) & 0xff for k in range(0x100)))
        put(BUF + 0x100, bytes((3 * k + 1) & 0xff if k < 20 else 0xaa for k in range(0x100)))
        put(CONST, struct.pack('<ddd', 1e10, 0.1, 3.0))
        put(CONST + 0x20, struct.pack('<ii', 0, 10))
        put(CONST + 0x40, struct.pack('<4f4f', 1.5, 2.25, -3.0, 1e8, 0.1, 0.2, 0.3, 1.0))
        # imports
        put(IDT, struct.pack('<5I', NAMES - BASE, 0, 0, NAMES + 0x80 - BASE, IAT - BASE))
        put(NAMES + 0x80, b'KERNEL32.DLL\0')
        for k, n in enumerate(calls):
            where = NAMES + 0x100 + 0x40 * k
            put(where, b'\0\0' + n.encode() + b'\0'); put(NAMES + 4 * k, d32(where - BASE)); put(IAT + 4 * k, d32(where - BASE))
        # thread-local storage: 8 bytes of data, 8 of zero fill
        put(TLSDIR, struct.pack('<6I', TLSDATA, TLSDATA + 8, TLSINDEX, 0, 8, 0))
        put(TLSDATA, struct.pack('<II', 0xcafef00d, 0x0badc0de)); put(TLSINDEX, d32(0x7777))
        self.img = bytes(img)

    def pe(self, name):
        hdr = bytearray(0x400)
        hdr[0:2] = b'MZ'; struct.pack_into('<I', hdr, 0x3c, 0x40)
        hdr[0x40:0x44] = b'PE\0\0'
        struct.pack_into('<HHIIIHH', hdr, 0x44, 0x14c, 1, 0, 0, 0, 0xe0, 0x102)
        o = 0x58
        struct.pack_into('<H', hdr, o, 0x10b)
        struct.pack_into('<I', hdr, o + 16, self.at[name]['stub'] - BASE)
        struct.pack_into('<I', hdr, o + 28, BASE); struct.pack_into('<II', hdr, o + 32, 0x1000, 0x200)
        struct.pack_into('<II', hdr, o + 56, SPAN, 0x400); struct.pack_into('<I', hdr, o + 92, 16)
        struct.pack_into('<II', hdr, o + 96 + 8, IDT - BASE, 40)
        struct.pack_into('<II', hdr, o + 96 + 72, TLSDIR - BASE, 24)
        struct.pack_into('<8sIIIIIIHHI', hdr, o + 0xe0, b'.text', SPAN - 0x1000, 0x1000, SPAN - 0x1000, 0x400, 0, 0, 0, 0, 0xe0000020)
        return bytes(hdr) + self.img[0x1000:]

    def instructions(self, a, code):
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); md.detail = True
        out = list(md.disasm(code, a))
        assert sum(i.size for i in out) == len(code), 'undecodable byte at %x' % (a + sum(i.size for i in out))
        return out

# ------------------------------------------------------------------ 16-bit snippets (the DOS host)
OUT16, RES16, BUF16, CONST16 = 0x8000, 0x8040, 0x9000, 0xa000
mov16 = lambda r, v: bytes([0xb8 + r]) + d16(v)
st16 = lambda r, a: bytes([0x89, 0x06 | r << 3]) + d16(a)          # mov [a], r16

def smc16(at):
    patch = at + 6
    return b'\x2e\xc6\x06' + d16(patch + 1) + b'\x02' + b'\xb0\x01'

def x87_16(at):
    return (b'\xd9\x3e' + d16(RES16) + b'\xdd\x06' + d16(CONST16) + b'\xdc\x0e' + d16(CONST16 + 8) + b'\xdb\x3e' + d16(RES16 + 16) +
            h('d9e8') + b'\xdc\x36' + d16(CONST16 + 16) + b'\xdb\x3e' + d16(RES16 + 32))

class S16:
    def __init__(self, name, body, refused=()): self.name, self.body, self.refused = name, body, set(refused)

SNIPPETS16 = [
    S16('x87', x87_16, refused=('fnstcw', 'fld', 'fmul', 'fstp', 'fld1', 'fdiv')),
    S16('rep movsb down', lambda a: mov16(6, BUF16 + 31) + mov16(7, BUF16 + 33) + mov16(1, 16) + h('fd f3a4') +
        b''.join(h('8b2e') + d16(BUF16 + 2 * k) + st16(5, RES16 + 2 * k) for k in range(24))),
    # DS:FFFE, rep movsb of 4: SI wraps to 0000 inside the segment
    S16('SI wraps in the segment', lambda a: mov16(0, 0x3000) + h('8ed8 8ec0') + h('c606feff11 c606ffff22 c606000033 c606010044') +
        mov16(6, 0xfffe) + mov16(7, 0x100) + mov16(1, 4) + h('f3a4 a10001 8b1e0201') + h('0e1f') + st16(0, RES16) + st16(3, RES16 + 2)),
    # FFFF:0010 is linear 100000h: with A20 on it is not 0000:0000
    S16('above 1 MB', lambda a: h('31c0 8ec0') + h('26c70600003412') + mov16(0, 0xffff) + h('8ec0') + h('26c70610007856') +
        h('31c0 8ec0') + h('26a10000') + st16(0, RES16) + mov16(0, 0xffff) + h('8ec0 26a11000') + st16(0, RES16 + 2)),
    S16('word across the segment end', lambda a: mov16(0, 0x3000) + h('8ed8') + h('c606ffffaa c6060000bb') +
        mov16(0, 0x4000) + h('8ec0') + h('26c6060000cc') + h('a1ffff') + h('0e1f') + st16(0, RES16)),
    S16('self-modifying code', smc16),
    S16('null pointer reads the vector table', lambda a: h('31c0 8ec0') + h('26c70600003412') + h('26a10000') + st16(0, RES16)),
]
BY16 = {s.name: s for s in SNIPPETS16}

class Image16:
    def __init__(self):
        img = bytearray(0xb000); at, self.at, self.ins = 0x10, {}, {}
        for s in SNIPPETS16:
            head = h('0e1f 0e07') + h('31c0 050000 fc') + mov16(0, 0x1122) + mov16(1, 0x3344) + mov16(2, 0x5566) + mov16(3, 0x7788) + \
                   mov16(5, 0) + mov16(6, BUF16) + mov16(7, BUF16 + 0x100)
            code = s.body(at + len(head))
            tail = b''.join(st16(r, OUT16 + 2 * r) for r in range(8)) + h('9c 58') + b'\xa3' + d16(OUT16 + 0x20)
            stop = at + len(head) + len(code) + len(tail)
            write = h('0e1f') + mov16(2, OUT16) + mov16(1, 256) + mov16(3, 1) + h('b440 cd21 b8004c cd21')
            img[at:at + len(head + code + tail + write)] = head + code + tail + write
            self.at[s.name] = dict(start=at, body=at + len(head), code=code, stop=stop, head=head, tail=tail, write=write)
            at = (stop + len(write) + 15) & ~15
        assert at < OUT16
        img[BUF16:BUF16 + 0x100] = bytes((5 * k + 3) & 0xff for k in range(0x100))
        img[CONST16:CONST16 + 24] = struct.pack('<ddd', 1e10, 0.1, 3.0)
        self.img = bytes(img)

    def mz(self, name):
        hdr = struct.pack('<14H', 0x5a4d, (32 + len(self.img)) % 512, (32 + len(self.img) + 511) // 512, 0, 2, 0x1100, 0xffff,
                          0x1000, 0x1000, 0, self.at[name]['start'], 0, 0x1c, 0)
        return hdr + bytes(4) + self.img

    def instructions(self, a, code):
        import capstone
        md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16); md.detail = True
        out = list(md.disasm(code, a))
        assert sum(i.size for i in out) == len(code), 'undecodable byte at %x' % (a + sum(i.size for i in out))
        return out

# ------------------------------------------------------------------ building the legs
class Unavailable(Exception): pass

def write(path, data):
    with open(path, 'w' if isinstance(data, str) else 'wb') as f: f.write(data)

def sh(cmd, env=None):
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if r.returncode: raise AssertionError('build failed: %s\n%s' % (' '.join(cmd), r.stderr[-3000:]))

class Build:
    """everything is built once, when first asked for; a missing tool is remembered as the reason"""
    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix='watchlist-')
        self.done = {}

    def get(self, what, make):
        if what not in self.done:
            try: self.done[what] = (make(), None)
            except Unavailable as e: self.done[what] = (None, str(e))
            except AssertionError as e: self.done[what] = (e, None)           # a real build failure: every user fails
        value, why = self.done[what]
        if why: raise Unavailable(why)
        if isinstance(value, AssertionError): raise value
        return value

    def cc(self):
        if not shutil.which('gcc'): raise Unavailable('no gcc')
        return 'gcc'

    def image(self):
        return self.get('image', Image)

    def modules(self):
        try:
            import capstone, gen32, emit16
        except ImportError as e: raise Unavailable('missing Python module: %s' % e.name)
        return gen32, emit16

    def real(self):
        def make():
            if platform.machine().lower() not in ('x86_64', 'amd64', 'i686', 'i386'): raise Unavailable('not an x86 processor')
            cc = self.cc(); exe = self.dir + '/real'; probe = self.dir + '/probe'
            write(probe + '.c', '#include <stdio.h>\nint main(void){return 0;}\n')
            try: bad = subprocess.run([cc, '-m32', '-static', probe + '.c', '-o', probe], capture_output=True).returncode or subprocess.run([probe]).returncode
            except OSError: bad = True                              # a kernel without 32-bit programs
            if bad: raise Unavailable('gcc -m32 cannot build or run a program')
            sh([cc, '-m32', '-static', '-no-pie', '-fno-pie', '-O1', '-Wall', HERE + '/watchlist_real.c', '-o', exe])
            write(self.dir + '/image.bin', self.image().img)
            return exe
        return self.get('real', make)

    def lifted(self, mask=()):
        """the C of gen32's own emit() for every 32-bit snippet, one case an instruction or block as shipped builds do"""
        def make():
            gen32, _ = self.modules(); img = self.image(); cc = self.cc()
            seen = {}
            for s in SNIPPETS:
                a = img.at[s.name]
                for at, code in ((a['start'], a['head'] + a['code'] + a['tail']), (a['stub'], a['run'])):
                    for i in img.instructions(at, code): seen[i.address - BASE] = i.size
            os.environ['GEN_BLOCKS'] = '1'
            out = self.dir + '/T.c'; obj = self.dir + '/T%d.o' % len(mask)
            import contextlib, io
            with contextlib.redirect_stdout(io.StringIO()): gen32.emit(BASE, img.img, seen, out, 'step_T')
            sh([cc, '-w', '-O1', '-DFASTMEM', *mask, '-I' + HERE, '-c', out, '-o', obj])
            return obj
        return self.get('lifted%d' % len(mask), make)

    def lifter(self):
        def make():
            obj = self.lifted(); cc = self.cc()
            sh([cc, '-O1', '-DFASTMEM', '-Dstep=step_T', '-I' + HERE, HERE + '/watchlist_lift.c', obj, '-o', self.dir + '/lift'])
            write(self.dir + '/image.bin', self.image().img)
            return self.dir + '/lift'
        return self.get('lifter', make)

    def unicorn(self):
        uc = os.environ.get('UC')
        if not uc:
            try:
                import unicorn
            except ImportError: raise Unavailable('unicorn is not installed')
            uc = os.path.dirname(os.path.dirname(unicorn.__file__))
        inc, lib = uc + '/unicorn/include', uc + '/unicorn/lib/libunicorn.a'
        if not os.path.exists(inc + '/unicorn/unicorn.h') or not os.path.exists(lib):
            raise Unavailable('no unicorn headers and static library under ' + uc)
        return inc, lib

    def driver(self, kind):
        """a shipped driver, linked as its build script links it, around the program T (BCC32 for bcc32)"""
        def make():
            inc, lib = self.unicorn(); cc = self.cc()
            mask = ('-DMASK=0xfffffffu',) if kind == 'bcc32' else ()           # build-borland.sh's, for every object
            obj = self.lifted(mask)
            d = '%s/%s' % (self.dir, kind); os.makedirs(d, exist_ok=True)
            flags = ['-std=c99', '-O1', '-D_GNU_SOURCE', '-DFASTMEM', '-I' + d, '-I' + NATIVE, '-I' + HERE, '-I' + inc]
            flags += mask
            objs = []
            def compile_(src, name, extra=()):
                sh([cc, *flags, *extra, '-c', src, '-o', '%s/%s.o' % (d, name)]); objs.append('%s/%s.o' % (d, name))
            write(d + '/tool.h', '#define TOOL_NAME "T"\n#define TOOL_KEEP_CASE 0\n#define TOOL_ENV ""\n')
            names = ('GetStdHandle@4', 'WriteFile@20', 'ExitProcess@4')
            prog = 'BCC32' if kind == 'bcc32' else 'T'
            lines = ['#include "host.h"', 'int step_T(void *); static int none(void *c){(void)c;return 0;}']
            if kind == 'modules':
                lines += ['#include "modtab.h"', 'const Module modules[] = {{"BIN/T.EXE", 0x400000u, step_T, none}};', 'const int nmodules = 1;',
                          'const HostFn hostfns[] = {{"GetStdHandle", 4}, {"WriteFile", 20}, {"ExitProcess", 4}};', 'const int nhostfns = 3;',
                          'const Pass passes[] = {{0, 0, 0, 0, 0}}; const int npasses = 0;', 'const Export exports_[] = {{0, 0}}; const int nexports = 0;',
                          'int run_dos16(const char *t, const char *l) { (void)l; die("no 16-bit part: %s", t); return 250; }']
            else:
                lines += ['static const Import imp[] = {%s};' % ', '.join('{%#xu, %d}' % (IAT - BASE + 4 * k, 0x1000 + k) for k in range(3)),
                          'const Pass passes[] = {{"%s", step_T, none, imp, 3}}; const int npasses = 1;' % prog,
                          'const Export exports_[] = {%s}; const int nexports = 3;' % ', '.join('{%d, "_%s"}' % (0x1000 + k, n) for k, n in enumerate(names))]
                if kind == 'msc7':
                    lines.append('int run_dos16(const char *t, const char *l) { (void)l; die("no 16-bit part: %s", t); return 250; }')
            write(d + '/tables.c', '\n'.join(lines) + '\n')
            compile_(d + '/tables.c', 'tables')
            compile_(NATIVE + '/pass.c', 'pass', ['-DPE_MODULES'] if kind == 'modules' else [])
            if kind in ('modules', 'msc7'):                             # host.c's own main: CL and the passes it starts
                compile_(NATIVE + '/host.c', 'host', ['-DMAIN_PROGRAM="T"'])
                if kind == 'modules': compile_(NATIVE + '/fault.c', 'fault')
            else:
                compile_(NATIVE + '/host.c', 'host', ['-DHOST_HELPERS_ONLY'])
                compile_(NATIVE + '/%s.c' % kind, 'main')
            sh([cc, '-o', d + '/driver', *objs, obj, lib, '-lpthread', '-lm'])
            return d + '/driver'
        return self.get('driver ' + kind, make)

    def emitted16(self):
        def make():
            _, emit16 = self.modules(); img = self.get('image16', Image16); cc = self.cc()
            db = self.dir + '/T.db'
            with open(db, 'w') as f:
                for s in SNIPPETS16:
                    a = img.at[s.name]
                    for i in img.instructions(a['start'], a['head'] + a['code'] + a['tail'] + a['write']):
                        f.write('%08x %s\n' % (i.address, img.img[i.address:i.address + i.size].hex()))
            out = self.dir + '/T16.c'
            emit16.emit(db, out)
            sh([cc, '-w', '-O1', '-Dstep16=step16_T', '-I' + HERE, '-c', out, '-o', self.dir + '/T16.o'])
            return self.dir + '/T16.o'
        return self.get('emitted16', make)

    def lifter16(self):
        def make():
            obj = self.emitted16(); cc = self.cc()
            sh([cc, '-O1', '-Dstep16=step16_T', '-I' + HERE, HERE + '/watchlist_lift16.c', obj, '-o', self.dir + '/lift16'])
            write(self.dir + '/image16.bin', self.get('image16', Image16).img)
            return self.dir + '/lift16'
        return self.get('lifter16', make)

    def driver16(self):
        def make():
            inc, lib = self.unicorn(); obj = self.emitted16(); cc = self.cc()
            d = self.dir + '/dos'; os.makedirs(d, exist_ok=True)
            write(d + '/tool.h', '#define TOOL_NAME "T"\n#define TOOL_KEEP_CASE 0\n#define TOOL_ENV ""\n')
            write(d + '/programs.h', 'int step16_T(CPU *, uint16_t);\nstatic const struct { const char *name; int (*step)(CPU *, uint16_t); } PROGRAMS[] = {{"T", step16_T}};\n')
            flags = ['-std=c99', '-O1', '-D_GNU_SOURCE', '-I' + d, '-I' + NATIVE, '-I' + HERE, '-I' + inc]
            objs = []
            for name, extra in (('host', ['-DHOST_HELPERS_ONLY']), ('dos16', ['-DDOS16_PROGRAMS_H="programs.h"']), ('dostool', [])):
                sh([cc, *flags, *extra, '-c', '%s/%s.c' % (NATIVE, name), '-o', '%s/%s.o' % (d, name)]); objs.append('%s/%s.o' % (d, name))
            sh([cc, '-o', d + '/driver', *objs, obj, lib, '-lpthread', '-lm'])
            return d + '/driver'
        return self.get('driver16', make)

BUILD = None

# ------------------------------------------------------------------ results
class R:
    """what a leg produced: either the 256-byte area, or how it stopped"""
    def __init__(self, area=None, stop=None, text=''): self.area, self.stop, self.text = area, stop, text
    def reg(self, k): return struct.unpack_from('<I', self.area, 4 * k)[0]
    def word(self, k): return struct.unpack_from('<I', self.area, 0x40 + k)[0]
    def state(self, undef=0, wide=True):
        if self.area is None: return self.stop
        n = 32 if wide else 16
        flags = struct.unpack_from('<I' if wide else '<H', self.area, 0x20)[0] & FLAGS & ~undef
        return (self.area[:n].hex(), '%03x' % flags, self.area[0x40:0x100].hex())

def check_stats(r, interp):
    """a completed run says how much was lifted code: none when everything is interpreted, some when it is not"""
    if r.returncode: return
    m = re.search(r'native (\d+), interpreted (\d+)', r.stderr.decode('latin1'))
    assert m, 'the host printed no STATS line: ' + r.stderr.decode('latin1')[-500:]
    native, interpreted = map(int, m.groups())
    assert (native == 0 and interpreted > 0) if interp else native > 0, 'interp %s: native %d, interpreted %d' % (interp, native, interpreted)

def parse(r):
    out, err = r.stdout, r.stderr.decode('latin1')
    if out.startswith(b'FAULT '):
        v, eip, addr = out.split()[1:4]
        return R(stop=('fault', int(v), int(eip, 16), int(addr, 16)))
    if out.startswith(b'UNLIFTED '): return R(stop=('unlifted', int(out.split()[1], 16)))
    if len(out) == 256 and r.returncode == 0: return R(area=out)
    return R(stop=('died', r.returncode), text=err.strip())

class Legs(unittest.TestCase):
    """one topic a test; `ran` and `missing` make the table at the end of each"""
    topic = None
    def setUp(self): self.ran, self.missing = set(), {}

    def leg(self, name, fn):
        """run a leg, or note why it cannot run and return None"""
        try: r = fn()
        except Unavailable as e: self.missing[name] = str(e); return None
        self.ran.add(name); return r

    def tearDown(self):
        line = '%-28s ran: %-28s' % (self.id().rsplit('.', 1)[-1][5:], ' '.join(sorted(self.ran)) or 'none')
        if self.missing: line += ' SKIPPED: ' + '; '.join('%s (%s)' % e for e in sorted(self.missing.items()))
        print(line, flush=True)

    def finish(self):
        if not self.missing: return
        why = '; '.join('%s leg: %s' % e for e in sorted(self.missing.items()))
        if os.environ.get('WATCHLIST_REQUIRE'): self.fail(why)
        self.skipTest(why)

    def known(self, text): print('KNOWN   %s' % text, flush=True)

    def real(self, name, cw=0x27f):
        def go():
            exe = BUILD.real(); a = BUILD.image().at[name]
            return parse(subprocess.run([exe, BUILD.dir + '/image.bin', '%x' % a['start'], '%x' % cw], capture_output=True, timeout=20))
        return self.leg('real', go)

    def lifter(self, name):
        """asserts exactly which of the snippet's instructions lift() refuses; runs the C only when it refuses none"""
        s = BY[name]
        def go():
            gen32, _ = BUILD.modules(); img = BUILD.image(); a = img.at[name]
            refused = set()
            for i in img.instructions(a['body'], a['code']):
                try: gen32.lift(i)
                except gen32.No: refused.add(i.mnemonic)
            for i in img.instructions(a['start'], a['head'] + a['tail']) + img.instructions(a['stub'], a['run']): gen32.lift(i)
            self.assertEqual(refused, s.refused, name + ': refused by lift()')
            if refused: return 'refused'
            exe = BUILD.lifter()
            return parse(subprocess.run([exe, BUILD.dir + '/image.bin', '%x' % a['start']], capture_output=True, timeout=20))
        r = self.leg('lifter', go)
        if r == 'refused':
            self.ran.discard('lifter'); self.ran.add('refusal'); return None
        return r

    def shipped(self, name, interp, kind='petool', trace=False):
        def go():
            exe = BUILD.driver(kind); img = BUILD.image()
            d = tempfile.mkdtemp(dir=BUILD.dir); os.makedirs(d + '/BIN')
            write(d + '/BIN/%s.EXE' % ('BCC32' if kind == 'bcc32' else 'T'), img.pe(name))
            env = {k: v for k, v in os.environ.items() if not k.startswith(('MSC7_', 'HOST', 'DOS16_'))}
            env.update(TOOLSET=d, BORLAND=d)
            if interp: env['MSC7_INTERP'] = '1'
            if trace: env['MSC7_TRACE'] = '1'
            env['STATS'] = '1'
            r = subprocess.run([exe], cwd=d, env=env, capture_output=True, timeout=60); check_stats(r, interp)
            return parse(r)
        return self.leg(('interp' if interp else 'mixed') + ('' if kind == 'petool' else ':' + kind), go)

    def agree(self, name, cw=0x27f, kind='petool', real=True):
        """every leg that can run gives the real CPU's state; returns the legs' results"""
        s = BY[name]
        got = dict(real=self.real(name, cw) if real else None, lifter=self.lifter(name),
                   interp=self.shipped(name, True, kind), mixed=self.shipped(name, False, kind))
        have = {k: v for k, v in got.items() if v is not None}
        ref = 'real' if 'real' in have else 'interp' if 'interp' in have else None
        if ref:
            for k, v in have.items():
                self.assertEqual(v.state(s.undef), have[ref].state(s.undef), '%s: %s differs from %s %s' % (name, k, ref, v.text))
        return got

    # -------------------------------------------------------------- 16-bit
    def lifter16(self, name):
        s = BY16[name]
        def go():
            _, emit16 = BUILD.modules(); img = BUILD.get('image16', Image16); a = img.at[name]
            refused = set()
            for i in img.instructions(a['body'], a['code']):
                try: emit16.body(i)
                except emit16.No: refused.add(i.mnemonic)
            for i in img.instructions(a['start'], a['head'] + a['tail']): emit16.body(i)
            self.assertEqual(refused, s.refused, name + ': refused by emit16')
            if refused: return 'refused'
            exe = BUILD.lifter16()
            return parse(subprocess.run([exe, BUILD.dir + '/image16.bin', '%x' % a['start'], '%x' % a['stop']], capture_output=True, timeout=20))
        r = self.leg('lifter16', go)
        if r == 'refused':
            self.ran.discard('lifter16'); self.ran.add('refusal16'); return None
        return r

    def dos(self, name, interp):
        def go():
            exe = BUILD.driver16(); img = BUILD.get('image16', Image16)
            d = tempfile.mkdtemp(dir=BUILD.dir); os.makedirs(d + '/BIN')
            write(d + '/BIN/T.EXE', img.mz(name))
            env = {k: v for k, v in os.environ.items() if not k.startswith(('MSC7_', 'HOST', 'DOS16_'))}
            env.update(TOOLSET=d, STATS='1')
            if interp: env['DOS16_INTERP'] = 'all'
            r = subprocess.run([exe], cwd=d, env=env, capture_output=True, timeout=60); check_stats(r, interp)
            return parse(r)
        return self.leg('interp:dos' if interp else 'mixed:dos', go)

# ------------------------------------------------------------------ the topics
class Watchlist(Legs):
    def test_x87_control_word_from_the_host(self):
        """the word each shipped driver hands a program at entry, and what 1e10*0.1 and 1/3 come to under it"""
        ref = {cw: self.real('x87', cw) for cw in (0x27f, 0x37f)}
        if ref[0x27f]:
            for cw, r in ref.items(): self.assertEqual(r.word(0) & 0xffff, cw)
            self.assertNotEqual(ref[0x27f].state()[2][32:], ref[0x37f].state()[2][32:], 'the two precisions must differ')
        self.lifter('x87')
        for kind, cw in (('petool', 0x27f), ('bcc32', 0x27f), ('modules', 0x27f), ('msc7', 0x37f)):
            for interp in (True, False):
                got = self.shipped('x87', interp, kind)
                if not got: continue
                self.assertIsNotNone(got.area, got.text)
                self.assertEqual(got.word(0) & 0xffff, cw, '%s: control word at entry' % kind)
                if ref[cw]: self.assertEqual(got.state(), ref[cw].state(), kind)
        self.lifter16('x87')
        for interp in (True, False):
            got = self.dos('x87', interp)
            if not got: continue
            self.assertIsNotNone(got.area, got.text)
            self.assertEqual(struct.unpack_from('<H', got.area, 0x40)[0], 0x37f, 'DOS control word at entry')
            if ref[0x37f]: self.assertEqual(got.area[0x50:0x70], ref[0x37f].area[0x50:0x70], 'DOS extended results')
        self.finish()

    def test_rep_and_direction_flag(self):
        for name in ('movsb overlap forward', 'movsd overlap backward', 'cmpsb, scasb', 'lodsw and stosd down',
                     'rep with ecx 0 keeps flags', 'DF from lifted std to interpreted rep movsb'):
            with self.subTest(name): self.agree(name)
        got = [self.lifter16('rep movsb down'), self.dos('rep movsb down', True), self.dos('rep movsb down', False)]
        states = [g.state(wide=False) for g in got if g]
        self.assertEqual(states, states[:1] * len(states))
        self.finish()

    def test_bound(self):
        self.agree('bound in range')
        name = 'bound out of range'; at = BUILD.image().at[name]['body'] + 5
        real = self.real(name)
        if real: self.assertEqual(real.stop, ('fault', 5, at, 0))
        self.lifter(name)
        self.stops_at(name, at)
        self.finish()

    def stops_at(self, name, at, kind='petool'):
        """the shipped host gives the fault up to nobody: it ends the run and names the instruction"""
        for interp in (True, False):
            got = self.shipped(name, interp, kind)
            if got:
                self.assertIsNone(got.area, name + ': ran on past the fault')
                self.assertIn('crash at %08x' % at, got.text, name)

    def test_enter(self):
        self.agree('enter level 0'); self.agree('enter level 2'); self.finish()

    def test_aam_aad(self):
        for name in ('aam 10', 'aam 16', 'aad'):
            with self.subTest(name): self.agree(name)
        at = BUILD.image().at['aam 0']['body']
        real = self.real('aam 0')
        if real: self.assertEqual(real.stop, ('fault', 0, at, 0))
        self.lifter('aam 0')
        self.stops_at('aam 0', at)
        self.finish()

    def test_salc(self):
        self.agree('salc carry set'); self.agree('salc carry clear'); self.finish()

    def test_mmx(self):
        self.agree('mmx')
        # an MMX instruction leaves all eight registers in use, so an FLD without EMMS overflows: the CPU pushes a NaN
        name = 'mmx shares the x87 stack'; real = self.real(name); self.lifter(name)
        for interp in (True, False):
            got = self.shipped(name, interp)
            if got:
                self.assertIsNotNone(got.area, got.text)
                self.assertEqual(got.area[0x40:0x4a], h('0000000000000080ff3f'), 'Unicorn now sees x87 stack overflow; update this test')
                if real: self.assertEqual(real.area[0x40:0x4a], h('00000000000000c0ffff'))
                self.known('%s: FLD without EMMS gives 1.0 in the interpreter, a NaN on the CPU (%s)' % (name, 'interp' if interp else 'mixed'))
        self.finish()

    def test_sse(self):
        name = 'sse'; real = self.real(name); self.lifter(name)
        # MXCSR's low six bits say which exceptions have happened; the rest of it is compared exactly
        def split(r):
            a = bytearray(r.area); status = a[0x60] & 0x3f; a[0x60] &= 0xc0
            return R(area=bytes(a)).state(), status
        for interp in (True, False):
            got = self.shipped(name, interp)
            if not got: continue
            self.assertIsNotNone(got.area, got.text)
            self.assertEqual(struct.unpack_from('<I', got.area, 0x60)[0], 0x1f80, 'MXCSR as a new process has it')
            if real:
                self.assertEqual(split(got)[0], split(real)[0])
                self.assertEqual((split(real)[1], split(got)[1]), (0x20, 0), 'the CPU reports "inexact"; Unicorn now too?')
                self.known('%s: the interpreter does not set the SSE exception status bits (%s)' % (name, 'interp' if interp else 'mixed'))
        self.finish()

    def test_segment_wrap(self):
        """16-bit only, and no real leg: the 386 real mode this host stands for is not to be had from a Linux process"""
        name = 'word across the segment end'           # an 8086 wraps, a 386 faults: an open disagreement between the two
        got = [self.lifter16(name), self.dos(name, True), self.dos(name, False)]
        for k, (leg, r, high) in enumerate(zip(('lifter16', 'interp', 'mixed'), got, (0xbb, 0xcc, 0xbb))):
            if r:
                self.assertIsNotNone(r.area, r.text)
                self.assertEqual(r.area[0x40:0x42], bytes([0xaa, high]), leg)
        if got[0] and got[1]:
            self.known('word at offset FFFFh: generated C wraps to offset 0 (as an 8086), the interpreter reads the next segment; they disagree')
        for name in ('SI wraps in the segment', 'above 1 MB'):
            with self.subTest(name):
                got = dict(lifter=self.lifter16(name), interp=self.dos(name, True), mixed=self.dos(name, False))
                have = {k: v.state(wide=False) for k, v in got.items() if v}
                if len(have) < 2: continue
                self.assertEqual(len(set(have.values())), 1, '%s: %s' % (name, {k: str(v)[:200] for k, v in have.items()}))
        self.finish()

    def test_self_modifying_code_32(self):
        name = 'self-modifying code'
        real, lifted = self.real(name), self.lifter(name)
        interp, mixed = self.shipped(name, True), self.shipped(name, False)
        al = lambda r: r.reg(EAX) & 0xff
        for r in (real, interp): 
            if r: self.assertEqual(al(r), 2)
        for leg, r in (('lifter', lifted), ('mixed', mixed)):
            if r:
                self.assertEqual(al(r), 1, leg + ': 32-bit self-modifying code is now detected; update the watchlist and this test')
                self.known('%s runs the old bytes after a 32-bit program patches itself (documented: not detected)' % leg)
        self.finish()

    def test_self_modifying_interpreted_instruction_32(self):
        """lifted code patches an instruction that only the interpreter runs: it must not keep its old translation"""
        self.agree_but_lifted_patch('patched interpreted instruction')
        self.finish()

    def agree_but_lifted_patch(self, name):
        s = BY[name]
        real = self.real(name); self.lifter(name)
        for interp in (True, False):
            got = self.shipped(name, interp)
            if got and real: self.assertEqual(got.state(s.undef), real.state(s.undef), 'interp' if interp else 'mixed')

    def test_self_modifying_code_16(self):
        """emit16 checks the bytes before each instruction, so the changed one must go to the interpreter"""
        name = 'self-modifying code'
        lifted = self.lifter16(name)
        if lifted:
            a = BUILD.get('image16', Image16).at[name]
            self.assertEqual(lifted.stop, ('unlifted', a['body'] + 6), 'the generated C must give up at the patched instruction')
        for interp in (True, False):
            got = self.dos(name, interp)
            if got:
                self.assertIsNotNone(got.area, got.text)
                self.assertEqual(got.area[0], 2)
        self.finish()

    def test_null_pointers_dll_programs(self):
        """PE_MODULES builds protect the first 64 KB and raise what Windows raises"""
        for name, offset, addr, write in (('null read, handled', None, 0x20, 0), ('null write, handled', None, 0x20, 1)):
            with self.subTest(name):
                self.lifter_accepts(name)
                for interp in (True, False):
                    got = self.shipped(name, interp, 'modules')
                    if got:
                        self.assertIsNotNone(got.area, got.text)
                        self.assertEqual([got.word(0), got.word(4), got.word(8)], [0xc0000005, write, addr])
        for name, addr, off in (('null read', 0, 5), ('null write', 0x10, 0)):
            with self.subTest(name):
                at = BUILD.image().at[name]['body'] + off
                real = self.real(name)
                if real: self.assertEqual(real.stop, ('fault', 14, at, addr))
                for interp in (True, False):
                    got = self.shipped(name, interp, 'modules', trace=True)
                    if got:
                        self.assertIsNone(got.area, 'ran on past a null pointer')
                        self.assertIn('access to %08x' % addr, got.text)
                        self.assertIn('raised Win32 exception c0000005', got.text)
        self.finish()

    def test_direction_flag_cleared_for_handlers(self):
        """two-way. DLL programs: the handler must be entered with DF clear although the fault came with it set"""
        name = 'direction flag in a handler'; self.lifter_accepts(name)
        for interp in (True, False):
            got = self.shipped(name, interp, 'modules')
            if got:
                self.assertIsNotNone(got.area, got.text)
                self.assertEqual((got.word(0), got.word(16) & DF), (0xc0000005, 0))
        self.finish()

    def lifter_accepts(self, name):
        def go():
            gen32, _ = BUILD.modules(); img = BUILD.image(); a = img.at[name]
            for i in img.instructions(a['body'], a['code']): gen32.lift(i)
            return True
        if self.leg('lifter', go): self.ran.discard('lifter'); self.ran.add('lifts')

    def test_null_pointers_single_image_programs(self):
        """pass.c without PE_MODULES has no guard page: a null access goes through unnoticed"""
        for name in ('null read', 'null write'):
            with self.subTest(name):
                real = self.real(name)
                if real: self.assertEqual(real.stop[:2], ('fault', 14))
                for r in (self.lifter(name), self.shipped(name, True), self.shipped(name, False)):
                    if r: self.assertIsNotNone(r.area, 'single-image hosts now catch null pointers; update this test')
                self.known('%s: single-image builds (petool, bcc32, msc7) run on where Windows raises an exception' % name)
        self.finish()

    def test_exceptions_processor_faults(self):
        """the fault is at the same instruction on every leg that has one"""
        for name, off, vector in (('divide by zero', 2, 0), ('int3', 0, 3), ('ud2', 0, 6)):
            with self.subTest(name):
                at = BUILD.image().at[name]['body'] + off
                real = self.real(name)
                if real: self.assertEqual(real.stop[:2], ('fault', vector))
                lifted = self.lifter(name)
                if lifted: self.assertEqual(lifted.stop, ('unlifted', at))
                for interp in (True, False):
                    got = self.shipped(name, interp)
                    if got:
                        self.assertIsNone(got.area, name + ': ran on past the fault')
                        self.assertIn('%08x' % at, got.text, name)
        self.finish()

    def test_exceptions_to_the_guest_handler(self):
        """two-way: Linux has no structured exception handling to compare with"""
        name = 'divide by zero, handled'
        for interp in (True, False):
            got = self.shipped(name, interp, 'modules')
            if got:
                self.assertIsNone(got.area, 'processor faults now reach the guest handler; update this test')
                self.assertIn('crash at', got.text)
                self.known('%s: Windows gives EXCEPTION_INT_DIVIDE_BY_ZERO to the handler, the host ends the run (%s)' %
                           (name, 'interp' if interp else 'mixed'))
        self.finish()

    def test_tls(self):
        """two-way: the thread block and fs: are Windows'. DLL programs only (make_tls in modules.c)"""
        self.lifter_accepts('tls')
        for interp in (True, False):
            got = self.shipped('tls', interp, 'modules')
            if got:
                self.assertIsNotNone(got.area, got.text)
                self.assertEqual([got.reg(EBX), got.reg(EDX), got.word(0)], [0xcafef00d, 0x0badc0de, 0])
        self.finish()

    def test_null_pointer_dos(self):
        """two-way: a DOS program reads what is there, the vector table"""
        got = dict(lifter=self.lifter16('null pointer reads the vector table'),
                   interp=self.dos('null pointer reads the vector table', True), mixed=self.dos('null pointer reads the vector table', False))
        for k, v in got.items():
            if v:
                self.assertIsNotNone(v.area, v.text)
                self.assertEqual(struct.unpack_from('<H', v.area, 0x40)[0], 0x1234, k)
        self.finish()

def setUpModule():
    global BUILD
    BUILD = Build()
    BUILD.image()

def tearDownModule():
    if not os.environ.get('WATCHLIST_KEEP'): shutil.rmtree(BUILD.dir, ignore_errors=True)
    else: print('kept', BUILD.dir)

if __name__ == '__main__':
    unittest.main()
