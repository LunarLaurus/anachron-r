#!/usr/bin/env python3
"""The two lifters against the Unicorn emulator, instruction by instruction, on instructions written out here, so no
vendor program is needed. Needs capstone, unicorn and gcc. usage: python3 -I tools/test_lifter.py"""
import contextlib, ctypes as C, io, os, random, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/recomp', ROOT + '/scripts']
from capstone import Cs, CS_ARCH_X86, CS_MODE_32, CS_MODE_16
from unicorn import Uc, UcError, UC_ARCH_X86, UC_ERR_FETCH_UNMAPPED, UC_MODE_32, UC_MODE_16
from unicorn import x86_const as U
import emit16, gen32, interp_report

CF, PF, AF, ZF, SF, DF, OF = 1, 4, 16, 64, 128, 1024, 2048
ALL = CF | PF | ZF | SF | OF                     # AF is compared where the instruction defines it
TRIALS = 40

# (bytes, flags that must agree). Registers, eip and memory always must.
CASES32 = [
    ('01d8', ALL | AF), ('11d8', ALL | AF), ('29d8', ALL | AF), ('19d8', ALL | AF), ('39d8', ALL | AF),        # add adc sub sbb cmp
    ('21d8', ALL), ('09d8', ALL), ('31d8', ALL), ('85d8', ALL),                                                # and or xor test
    ('00d8', ALL | AF), ('6601d8', ALL | AF), ('0307', ALL | AF), ('0107', ALL | AF), ('83c07f', ALL | AF),
    ('40', ALL | AF), ('48', ALL | AF), ('fec4', ALL | AF), ('f7d8', ALL | AF), ('f7d0', ALL | AF),            # inc dec neg not
    ('c1e005', CF | PF | ZF | SF), ('c1e805', CF | PF | ZF | SF), ('c1f805', CF | PF | ZF | SF), ('d1e0', ALL),  # shifts
    ('c1c003', CF), ('c1c803', CF), ('c1d003', CF), ('c1d803', CF),                                            # rotates
    ('f7e3', CF | OF), ('f7eb', CF | OF), ('0fafc3', CF | OF), ('6bc307', CF | OF),                            # mul imul
    ('8b07', ALL), ('8907', ALL), ('8a4701', ALL), ('668907', ALL), ('8b449f10', ALL), ('8d449f10', ALL),      # mov lea
    ('0fb6c3', ALL), ('0fbec3', ALL), ('0fbfc3', ALL), ('93', ALL), ('98', ALL), ('99', ALL),
    ('50', ALL), ('58', ALL), ('6a81', ALL), ('6878563412', ALL), ('c9', ALL), ('c8100000', ALL), ('9c', ALL),  # stack
    ('0f94c0', ALL), ('0f9fc0', ALL), ('7410', ALL), ('7c10', ALL), ('7710', ALL), ('eb10', ALL), ('ffe0', ALL),
    ('e810000000', ALL), ('ffd0', ALL), ('c3', ALL), ('c20800', ALL), ('e210', ALL), ('e310', ALL),            # calls, loops
    ('fc', ALL | DF), ('fd', ALL | DF), ('90', ALL), ('a4', ALL), ('a5', ALL), ('ab', ALL), ('ac', ALL),       # strings
    ('f3a4', ALL), ('f3ab', ALL), ('f3a6', ALL), ('f2ae', ALL),
]
CASES16 = [
    ('01d8', ALL | AF), ('11d8', ALL | AF), ('29d8', ALL | AF), ('19d8', ALL | AF), ('39d8', ALL | AF),
    ('21d8', ALL), ('09d8', ALL), ('31d8', ALL), ('00d8', ALL | AF), ('0307', ALL | AF), ('0107', ALL | AF),
    ('40', ALL | AF), ('48', ALL | AF), ('f7d8', ALL | AF), ('f7d0', ALL | AF), ('d1e0', ALL), ('d3e8', CF | PF | ZF | SF),
    ('d1c0', CF), ('d1d8', CF), ('f7e3', CF | OF), ('f7eb', CF | OF),
    ('8b07', ALL), ('8907', ALL), ('8a4701', ALL), ('8b4002', ALL), ('8d4002', ALL), ('93', ALL), ('98', ALL), ('99', ALL),
    ('c41f', ALL), ('50', ALL), ('58', ALL), ('9c', ALL), ('9d', CF | PF | AF | ZF | SF | OF), ('9e', ALL), ('9f', ALL),
    ('7410', ALL), ('7c10', ALL), ('eb10', ALL), ('ffe0', ALL), ('e81000', ALL), ('c3', ALL), ('c20800', ALL), ('e210', ALL),
    ('9a34127856', ALL), ('ea34127856', ALL), ('cb', ALL),
    ('f8', ALL), ('f9', ALL), ('f5', ALL), ('fc', ALL | DF), ('fd', ALL | DF), ('d7', ALL),
    ('a4', ALL), ('a5', ALL), ('aa', ALL), ('ad', ALL), ('f3a4', ALL), ('f3ab', ALL),
]
# instructions neither lifter may claim: the interpreter and the host have to see them
NOT_LIFTED = ['cd21', 'cc', 'f4', 'e460', 'd9c0', '0fa2']

def build(tmp, name, includes):
    so = f'{tmp}/{name}.so'
    subprocess.run(['gcc', '-std=c99', '-O1', '-shared', '-fPIC', '-w', *includes, f'{tmp}/{name}.c', '-o', so], check=True)
    return C.CDLL(so)

@unittest.skipUnless(shutil.which('gcc') and os.name == 'posix', 'needs gcc on a POSIX system')
class Lift32(unittest.TestCase):
    BASE, DATA, LEN, SIZE = 0x400000, 0x800000, 0x10000, 0x4000000
    REGS = [U.UC_X86_REG_EAX, U.UC_X86_REG_ECX, U.UC_X86_REG_EDX, U.UC_X86_REG_EBX, U.UC_X86_REG_ESP, U.UC_X86_REG_EBP,
            U.UC_X86_REG_ESI, U.UC_X86_REG_EDI]

    class CPU(C.Structure):
        _fields_ = [('r', C.c_uint32 * 8), ('eip', C.c_uint32), ('flags', C.c_uint32), ('mem', C.c_void_p),
                    ('wlog', C.c_uint32 * 16), ('nw', C.c_int)]

    def test_each_instruction_like_the_emulator(self):
        img, seen, at = bytearray(), {}, []
        for hexb, _ in CASES32:
            at.append(len(img)); raw = bytes.fromhex(hexb); seen[len(img)] = len(raw); img += raw.ljust(16, b'\x90')
        with tempfile.TemporaryDirectory() as tmp:
            said = io.StringIO()
            with contextlib.redirect_stdout(said): gen32.emit(self.BASE, img, seen, tmp + '/t.c', 'step')
            self.assertIn(f'{len(CASES32)}/{len(CASES32)} instructions', said.getvalue())
            so = build(tmp, 't', ['-DFASTMEM', '-DMASK=0x3ffffffu', '-I', ROOT + '/recomp'])
            so.step.argtypes = [C.POINTER(self.CPU)]
            rng = random.Random(1); noise = rng.randbytes(self.LEN)
            mine = (C.c_uint8 * self.SIZE)(); mem = C.addressof(mine)
            uc = Uc(UC_ARCH_X86, UC_MODE_32); uc.mem_map(0, self.SIZE)
            uc.mem_write(self.BASE, bytes(img))
            for (hexb, mask), off in zip(CASES32, at):
                for trial in range(TRIALS):
                    C.memmove(mem + self.DATA, noise, self.LEN); uc.mem_write(self.DATA, noise)
                    regs = [self.DATA + rng.randrange(0x4000, 0x8000, 4) for _ in range(8)]
                    for k in (0, 2):                                # eax and edx take any value, and the edges
                        regs[k] = rng.choice([0, 1, 0x7fffffff, 0x80000000, 0xffffffff, rng.getrandbits(32)])
                    if hexb[0] == 'f' and hexb[:2] in ('f3', 'f2'): regs[1] = rng.randrange(0, 40)          # a repeat count
                    if hexb == 'e210': regs[1] = rng.choice([1, 2])
                    if hexb == 'e310': regs[1] = rng.choice([0, 1])
                    if hexb in ('01d8', '39d8', '29d8') and trial % 4 == 0: regs[3] = regs[0]
                    flags = rng.getrandbits(12) & (ALL | AF | (DF if hexb[-2] == 'a' or hexb[:2] == 'f3' else 0))
                    if hexb == '9c': flags |= rng.getrandbits(32) & 0x240000     # pushfd keeps AC and ID: a CRT flips ID to test for CPUID
                    cpu = self.CPU(); cpu.r[:] = regs; cpu.eip = self.BASE + off; cpu.flags = flags; cpu.mem = mem
                    for r, v in zip(self.REGS, regs): uc.reg_write(r, v)
                    uc.reg_write(U.UC_X86_REG_EFLAGS, flags | 0x202)        # user code runs with interrupts on
                    try: uc.emu_start(self.BASE + off, 0, count=1)
                    except UcError as e:                            # a jump to nowhere has still jumped
                        if e.errno != UC_ERR_FETCH_UNMAPPED: raise
                    # a repeated string instruction is one step here and one repeat per count in the emulator
                    for _ in range(64):
                        if hexb[:2] not in ('f3', 'f2') or uc.reg_read(U.UC_X86_REG_EIP) != self.BASE + off: break
                        uc.emu_start(self.BASE + off, 0, count=1)
                    self.assertEqual(so.step(C.byref(cpu)), 1, hexb)
                    want = [uc.reg_read(r) for r in self.REGS]
                    state = f'{hexb} registers {[hex(x) for x in regs]} flags {flags:#x}'
                    self.assertEqual([hex(x) for x in cpu.r], [hex(x) for x in want], state)
                    self.assertEqual(hex(cpu.eip), hex(uc.reg_read(U.UC_X86_REG_EIP)), state)
                    self.assertEqual(hex((cpu.flags ^ uc.reg_read(U.UC_X86_REG_EFLAGS)) & mask), '0x0', state)
                    self.assertTrue(C.string_at(mem + self.DATA, self.LEN) == bytes(uc.mem_read(self.DATA, self.LEN)), 'memory: ' + state)

    def test_what_is_left_to_the_interpreter(self):
        md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
        for hexb in NOT_LIFTED:
            i = next(md.disasm(bytes.fromhex(hexb), self.BASE))
            self.assertRaises(gen32.No, gen32.lift, i)

@unittest.skipUnless(shutil.which('gcc') and os.name == 'posix', 'needs gcc on a POSIX system')
class Lift16(unittest.TestCase):
    SEGS = {'es': (0x3000, U.UC_X86_REG_ES), 'cs': (0x1000, U.UC_X86_REG_CS), 'ss': (0x4000, U.UC_X86_REG_SS),
            'ds': (0x2000, U.UC_X86_REG_DS)}
    REGS = [('ax', U.UC_X86_REG_AX), ('cx', U.UC_X86_REG_CX), ('dx', U.UC_X86_REG_DX), ('bx', U.UC_X86_REG_BX),
            ('sp', U.UC_X86_REG_SP), ('bp', U.UC_X86_REG_BP), ('si', U.UC_X86_REG_SI), ('di', U.UC_X86_REG_DI)]

    class CPU(C.Structure):
        _fields_ = [(n, C.c_uint16) for n in 'ax cx dx bx sp bp si di es cs ss ds ip flags'.split()] + \
                   [('mem', C.c_void_p), ('touched', C.c_int)]

    def test_each_instruction_like_the_emulator(self):
        with tempfile.TemporaryDirectory() as tmp:
            keys = [k * 16 for k in range(len(CASES16))]
            with open(tmp + '/t.db', 'w') as f:
                f.writelines(f'{key:08x} {hexb}\n' for key, (hexb, _) in zip(keys, CASES16))
            lifted, total, missed = emit16.emit(tmp + '/t.db', tmp + '/t.c')
            self.assertEqual((lifted, total, dict(missed)), (len(CASES16), len(CASES16), {}))
            so = build(tmp, 't', ['-I', ROOT + '/recomp'])
            so.step16.argtypes = [C.POINTER(self.CPU), C.c_uint16]
            rng = random.Random(2); size = 0x100000
            noise = bytearray(rng.randbytes(size))
            code, load = self.SEGS['cs'][0], self.SEGS['cs'][0]
            for key, (hexb, _) in zip(keys, CASES16):
                noise[code * 16 + key:code * 16 + key + 16] = bytes.fromhex(hexb).ljust(16, b'\x90')
            noise = bytes(noise)
            mine = (C.c_uint8 * size)(); mem = C.addressof(mine)
            for key, (hexb, mask) in zip(keys, CASES16):
                for _ in range(TRIALS):
                    C.memmove(mem, noise, size)
                    uc = Uc(UC_ARCH_X86, UC_MODE_16); uc.mem_map(0, size + 0x10000); uc.mem_write(0, noise)
                    cpu = self.CPU(); cpu.mem = mem; cpu.ip = key
                    for name, reg in self.REGS:
                        v = rng.randrange(0x100, 0x7f00, 2) if name not in ('ax', 'dx') else \
                            rng.choice([0, 1, 0x7fff, 0x8000, 0xffff, rng.getrandbits(16)])
                        if name == 'cx' and hexb[:2] in ('f3', 'd3'): v = rng.randrange(0, 40)
                        if name == 'cx' and hexb == 'e210': v = rng.choice([1, 2])
                        setattr(cpu, name, v); uc.reg_write(reg, v)
                    for name, (v, reg) in self.SEGS.items(): setattr(cpu, name, v); uc.reg_write(reg, v)
                    flags = rng.getrandbits(12) & (ALL | AF | (DF if hexb[-2] == 'a' or hexb[:2] == 'f3' else 0))
                    cpu.flags = flags | 2; uc.reg_write(U.UC_X86_REG_EFLAGS, flags | 2)
                    start = code * 16 + key
                    uc.emu_start(start, 0, count=1)
                    for _ in range(64):
                        if hexb[:2] != 'f3' or uc.reg_read(U.UC_X86_REG_IP) != key: break
                        uc.emu_start(start, 0, count=1)
                    self.assertEqual(so.step16(C.byref(cpu), load), 1, hexb)
                    state = f'{hexb} flags {flags:#x}'
                    for name, reg in self.REGS: self.assertEqual(hex(getattr(cpu, name)), hex(uc.reg_read(reg)), f'{name} {state}')
                    for name, (_, reg) in self.SEGS.items(): self.assertEqual(hex(getattr(cpu, name)), hex(uc.reg_read(reg)), f'{name} {state}')
                    self.assertEqual(hex(cpu.ip), hex(uc.reg_read(U.UC_X86_REG_IP)), state)
                    self.assertEqual(hex((cpu.flags ^ uc.reg_read(U.UC_X86_REG_EFLAGS)) & mask), '0x0', state)
                    self.assertTrue(C.string_at(mem, size) == bytes(uc.mem_read(0, size)), 'memory: ' + state)

class Report(unittest.TestCase):
    def test_what_stays_interpreted_per_tool(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + '/t/db')
            with open(d + '/t/db/T.db', 'w') as f: f.write('00000000 cd21\n00000002 cd10\n00000004 01d8\n')
            rows = interp_report.tool_report({'name': 't', 'kind': 'dos16', 'exe': 'BIN/T.EXE'}, d)
            self.assertEqual(rows, [('T', 3, 1, {'int': 2})])
            text = interp_report.render({'t': rows, 'quiet': []})
            self.assertIn('| `t` | T | 3 | 1 | 2 | int 2 |', text)
            self.assertIn('`quiet`', text)

    def test_a_missing_program_is_said_not_guessed(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + '/t/db')
            with open(d + '/t/db/T.addr', 'w') as f: f.write('401000\n401002\n')
            rows = interp_report.tool_report({'name': 't', 'kind': 'pe32', 'exe': 'BIN/T.EXE'}, d)
            self.assertEqual(rows, [('T', 2, None, 'no copy of the program here')])

if __name__ == '__main__': unittest.main()
