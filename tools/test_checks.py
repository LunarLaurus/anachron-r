#!/usr/bin/env python3
"""Tests of the checking code itself, which needs no vendor software: each mask blanks its own field and nothing else,
a cached original is dropped when anything it depends on changes and longer PE headers load.
usage: python3 -I tools/test_checks.py"""
import ast, glob, json, os, re, shutil, struct, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp']
sys.path.insert(0, ROOT + '/tools/checks')
import recompile as r
import regress
from earlype import load, is_standard

class Spec:
    def __init__(self, *volatile): self.spec = {'volatile': list(volatile)}

def differing(a, b): return [i for i in range(len(a)) if a[i] != b[i]] if len(a) == len(b) else None

def debug_exe(flags):
    """an MZ file with a CodeView NB08 trailer holding one segment map"""
    body = b'MZ' + bytes(62)
    table = struct.pack('<HH', len(flags), len(flags)) + b''.join(struct.pack('<6H2I', f, 0, 0, 7, 7, 7, 7, 7) for f in flags)
    directory_at = 8
    table_at = directory_at + 8 + 12
    cv = b'NB08' + struct.pack('<I', directory_at) + struct.pack('<HHI', 8, 12, 1) + struct.pack('<HHII', 0x12d, 0xffff, table_at, len(table)) + table
    return body + cv + b'NB08' + struct.pack('<I', len(cv) + 8)

class Masks(unittest.TestCase):
    def test_segmap_write_bit_only(self):
        a, b = debug_exe([5, 7, 7]), debug_exe([5, 5, 5])
        t = Spec('cv-segmap-write')
        self.assertEqual(r.mask(t, a), r.mask(t, b))
        self.assertNotEqual(r.mask(Spec(), a), r.mask(Spec(), b))
        for other in ([5, 3, 7], [5, 15, 7], [1, 7, 7]):                 # execute, 32-bit, execute of entry 0
            self.assertNotEqual(r.mask(t, a), r.mask(t, debug_exe(other)), other)
    def test_segmap_leaves_other_bytes(self):
        a = debug_exe([7, 7])
        self.assertEqual(len(differing(a, r.mask(Spec('cv-segmap-write'), a))), 2)
        for junk in (b'', b'MZ', b'x' * 100 + b'NB08\xff\xff\xff\x7f', a[:-4] + bytes(4)):
            self.assertEqual(r.mask_segmap_write(junk), junk)
    def test_tlib_tail(self):
        a = b'\xf0' + bytes(20) + b'\xff\xff' + b'AB'
        t = Spec('tlib-dictionary-tail')
        self.assertEqual(r.mask(t, a), a[:-2] + bytes(2))
        self.assertEqual(r.mask(t, a[1:]), a[1:])
    def test_timestamps(self):
        pe = bytearray(b'MZ' + bytes(126)); struct.pack_into('<I', pe, 60, 64); pe[64:68] = b'PE\0\0'
        changed = bytearray(pe); changed[72:76] = b'abcd'
        t = Spec('pe-timestamp')
        self.assertEqual(r.mask(t, bytes(pe)), r.mask(t, bytes(changed)))
        changed[80] = 1
        self.assertNotEqual(r.mask(t, bytes(pe)), r.mask(t, bytes(changed)))
    def test_clock_uses_the_stored_time(self):
        then = 1700000000
        data = b'head' + struct.pack('<I', then - 30) + b'tail'
        self.assertEqual(r.mask_clock(data, then), b'head' + bytes(4) + b'tail')
        self.assertEqual(r.mask_clock(data, then + 90000), data)
    def test_vc15_signature(self):
        with open(ROOT + '/validate/validate.py') as f: src = f.read()
        fn = next(n for n in ast.parse(src).body if getattr(n, 'name', '') == 'unstamp')
        space = {}; exec(compile(ast.Module([fn], []), 'validate.py', 'exec'), space)
        sig = b'\x39\xff\x2b\x6b'
        for name in (b'D:\\msvc.pdb', b'D:\\J0001\\msvc.pdb'):
            record = struct.pack('<HH', 2 + 4 + 4 + 1 + len(name), 0x16) + sig + bytes(4) + bytes([len(name)]) + name
            files = {'MSVC.PDB': bytes(0x30) + sig + sig, 'T.OBJ': b'....' + record + sig}
            out = space['unstamp'](files)
            self.assertEqual(out['MSVC.PDB'], bytes(0x34) + sig)
            self.assertEqual(out['T.OBJ'], (b'....' + record).replace(sig, bytes(4)) + sig)

class Quirks(unittest.TestCase):
    def test_coff_timestamp(self):
        obj = bytes([0x4c, 1, 2, 0]) + b'TIME' + bytes(range(20))
        t = Spec('coff-timestamp')
        self.assertEqual(r.mask(t, obj), r.mask(t, obj[:4] + b'ELSE' + obj[8:]))
        self.assertEqual(differing(obj, r.mask(t, obj)), [4, 5, 6, 7])
        self.assertEqual(r.mask(t, b'xx' + obj), b'xx' + obj)                 # not an object file
    def test_gl_object_time(self):
        t = Spec('coff-timestamp'); head = b'\0\0\xff\xff\1\0\x4c\1'
        obj = lambda x, y: head + x + bytes(range(24)) + y + b'rest'
        self.assertEqual(r.mask(t, obj(b'AAAA', b'AAAA')), r.mask(t, obj(b'BBBB', b'BBBB')))
        self.assertEqual(r.mask(t, obj(b'AAAA', b'CCCC')), obj(b'AAAA', b'CCCC'))            # the two do not agree: not the time
        self.assertEqual(differing(obj(b'AAAA', b'AAAA'), r.mask(t, obj(b'AAAA', b'AAAA'))), [*range(8, 12), *range(36, 40)])
    def test_link_clock_forms(self):
        then = 1700000000
        for stored in (struct.pack('<I', r.FIXED_CLOCK), struct.pack('<I', then)):
            self.assertEqual(r.mask_clock(b'a' + stored + b'z', then), b'a' + bytes(4) + b'z')
        member = lambda t: b'/               ' + str(t).encode().ljust(24) + b'0       727'
        self.assertEqual(r.mask_clock(member(then - 5), then), r.mask_clock(member(r.FIXED_CLOCK), then))
        self.assertNotEqual(r.mask_clock(member(r.INPUT_CLOCK), then), r.mask_clock(member(r.INPUT_CLOCK + 1), then))
        line = lambda h: b'  Timestamp is %s (some day)\n  size 10' % h
        self.assertEqual(r.mask_clock(line(b'0000002a'), then), r.mask_clock(line(b'12345678'), then))
    def test_console_temp_names(self):
        a, b = b'temp RCa01234 done\r\n', b'temp RDa99999 done\n'
        self.assertEqual(r.console(Spec('temp-names'), a), r.console(Spec('temp-names'), b))
        self.assertNotEqual(r.console(Spec(), a), r.console(Spec(), b))
        self.assertEqual(r.console(Spec(), b'one\r\n'), b'one\n')
    def test_translated_dlls_override_wine(self):
        spec = {'modules': [['BIN/LINK.EXE', '400000'], ['BIN/MSVCRT.DLL', 'f00000'], ['BIN/MSPDB50.DLL', 'e00000']]}
        self.assertEqual(r.dll_overrides(spec), {'WINEDLLOVERRIDES': 'msvcrt,mspdb50=n'})
        self.assertEqual(r.dll_overrides({}), {})
    def test_reference_sees_the_memory_the_host_reports(self):
        self.assertEqual(r.ram_shim({}), {})
        if not shutil.which('gcc'): self.skipTest('no gcc')
        with open(ROOT + '/native/pass.c') as f: host = f.read()
        self.assertIn('{32, 50, 0x4000000,', host)                              # 64 MB, what GlobalMemoryStatus says
        for spec in glob.glob(ROOT + '/tools/ms-vc-link-[56]*.json'):
            with open(spec) as f: self.assertEqual(json.load(f).get('reference_ram_mb'), 64, spec)
        env = dict(os.environ, **r.ram_shim({'reference_ram_mb': 64}))
        seen = subprocess.run([sys.executable, '-I', '-c', 'import os; print(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))'],
                              env=env, capture_output=True, text=True)
        self.assertEqual(seen.stdout.strip(), str(64 << 20), seen.stderr)

    def test_dosx16_carve(self):
        def mz(body):
            size = 32 + len(body)
            return struct.pack('<3H', 0x5a4d, size % 512, (size + 511) // 512).ljust(32, b'\0') + body
        stub = mz(b'DOSX16'.ljust(48, b'.')); program = mz(b'program')
        bound = stub.ljust((len(stub) + 15) & ~15, b'\0') + program
        self.assertEqual(r.carve(bound), program)
        self.assertEqual(r.carve(program), program)
    def test_linker_padding_sorter(self):
        misc = struct.pack('<II', 1, 0x110)
        exe = b'\0' * 16 + misc + b'\0' * 16
        pad = bytearray(exe); pad[16 + 9] = 7
        real = bytearray(exe); real[2] = 7
        pdb = struct.pack('<2I', 0x00400000, 5); heap = struct.pack('<2I', 0x00500000, 5); wrong = struct.pack('<2I', 0x00400000, 6)
        for native, want in (({'T.EXE': pad, 'T.PDB': heap}, 'unexplained: 0 '), ({'T.EXE': real}, 'unexplained: 1 '),
                             ({'T.PDB': wrong}, 'unexplained: 1 ')):
            with tempfile.TemporaryDirectory() as d:
                for side, files in (('original', {'T.EXE': exe, 'T.PDB': pdb}), ('native', native)):
                    os.makedirs(f'{d}/{side}/J')
                    for name, data in files.items():
                        if side == 'native' or name in native:
                            with open(f'{d}/{side}/J/{name}', 'wb') as f: f.write(data)
                out = subprocess.run([sys.executable, '-I', ROOT + '/tools/checks/linkdiff.py', d], capture_output=True, text=True)
                self.assertIn(want, out.stdout + out.stderr, sorted(native))

class Incremental(unittest.TestCase):
    def sort(self, name, original, native):
        with tempfile.TemporaryDirectory() as d:
            for side, data in (('original', original), ('native', native)):
                os.makedirs(f'{d}/{side}/J')
                with open(f'{d}/{side}/J/{name}', 'wb') as f: f.write(data)
            out = subprocess.run([sys.executable, '-I', ROOT + '/tools/checks/linkdiff.py', d], capture_output=True, text=True)
            return out.stdout.split('unexplained: ')[1].split()[0] if 'unexplained: ' in out.stdout else out.stderr

    @staticmethod
    def words(*w): return b'head' + b''.join(struct.pack('<I', x) for x in w) + b'??_C@_name\0'

    def test_ilk_heap_pointers(self):
        w = self.words
        self.assertEqual(self.sort('T.ILK', w(0x00c6f5f8, 7), w(0x01011102, 7)), '0')
        self.assertEqual(self.sort('T.ILK', w(7, 8), w(7, 9)), '1')
        self.assertEqual(self.sort('T.ILK', w(7, 8), w(7, 0x00a10098)), '1')

    def test_ilk_pointer_left_before_a_string(self):
        w, p = self.words, 0x00a10098
        self.assertEqual(self.sort('T.ILK', w(7, p), w(7, 0)), '0')
        self.assertEqual(self.sort('T.ILK', b'x' * 4 + w(p, p, p), b'x' * 4 + w(0, 0, 0)), '1')   # only the last one precedes a name
        self.assertEqual(self.sort('T.ILK', w(p, 7), w(0, 7)), '1')                                # not before a string
        self.assertEqual(self.sort('T.PDB', w(7, p), w(7, 0)), '1')                                # only in an .ILK

    def test_ilk_unaligned_stack_pointer(self):
        rec = lambda p: self.words(1) + b'\x0c\0' + struct.pack('<I', p) + b'\0\0' + bytes(8)
        self.assertEqual(self.sort('T.ILK', rec(0x0059000c), rec(0x7eff000c)), '0')
        self.assertEqual(self.sort('T.ILK', rec(0x0059000c), rec(0x0eff000c)), '0')                # a 32-bit build's stack
        self.assertNotEqual(self.sort('T.ILK', rec(0x0059000c), rec(0x0000000c)), '0')
        self.assertNotEqual(self.sort('T.PDB', rec(0x0059000c), rec(0x7eff000c)), '0')

    def test_pdb_section_contribution_padding(self):
        sc = lambda isect, pad1, mod, pad2, flags=0xc0300040: b'head' + struct.pack('<2H3I2H', isect, pad1, 0x238, 0x10, flags, mod, pad2) + bytes(8)
        self.assertEqual(self.sort('T.PDB', sc(3, 0x275, 0, 0xe2), sc(3, 0, 0, 0)), '0')
        self.assertEqual(self.sort('T.PDB', sc(3, 0x275, 0, 0xe2), sc(4, 0, 0, 0)), '1')           # the field itself
        self.assertEqual(self.sort('T.PDB', sc(3, 0, 0, 0), sc(3, 1, 0, 0)), '1')              # ours is not zero
        self.assertNotEqual(self.sort('T.PDB', sc(3, 0x275, 0, 0xe2, 5), sc(3, 0, 0, 0, 5)), '0')  # not a section record

class Link7(unittest.TestCase):
    """what LINK 7.10 leaves unset, one test for each rule of linkdiff.py: accepted there and nowhere beside it"""
    sort = Incremental.sort

    @staticmethod
    def ilk(*body): return b'\0' * 0x28 + struct.pack('<2I', 0x3b8ee0c3, 0x01dd943b) + b''.join(struct.pack('<I', x) for x in body) + bytes(48)

    def test_link7_ilk_record_leftovers(self):
        ours = [1, 0, 0x0001fde9, 0x014ce410, 0x0003e400, 0xff000177, 0x000a0005, 0x0002000d, 0x005c0000, 0x5c2e5c44, 0x316b6e6c, 0x504d542e, 0, 0, 0, 0, 0x0001fcf8, 0x500223bc, 1]
        orig = [1, 0, 0x00c98fe1, 0x014c0010, 0x00035b00, 0xff000177, 0x000a0005, 0x0006000d, 0x005c0000, 0x01480020, 0x20, 0, 0x00c98cc8, 0x00c98fe0, 0x1003, 0x01480600, 0x00c97ea8, 0x500223bc, 1]
        self.assertEqual(self.sort('T.ILK', self.ilk(*orig), self.ilk(*ours)), '0')
        for k, wrong in ((4, 0x0004e400), (5, 0xff000178), (6, 0x000a0006), (7, 0x0002000e), (18, 2)):
            bad = list(ours); bad[k] = wrong
            self.assertNotEqual(self.sort('T.ILK', self.ilk(*orig), self.ilk(*bad)), '0', (k, hex(wrong)))
        late = lambda t: b'\0' * 0x28 + struct.pack('<2I', t, 0x01dd943b) + bytes(64)
        self.assertEqual(self.sort('T.ILK', late(5), late(9)), '0')                        # the program's time
        self.assertEqual(self.sort('T.ILK', self.ilk(5), self.ilk(9)), '1')

    def test_link7_ilk_view_page(self):
        self.assertEqual(self.sort('T.ILK', self.ilk(0x7fff00dc), self.ilk(0x7eef00dc)), '0')
        self.assertEqual(self.sort('T.ILK', self.ilk(0x7fff00dc), self.ilk(0x1eef00dc)), '0')         # a 32-bit build
        self.assertEqual(self.sort('T.ILK', self.ilk(0x000200dc), self.ilk(0x000300dc)), '1')

    def test_link7_ilk_gaps(self):
        text = [0x41464544, 0x44544c55]; p = 0x00c70098
        file = lambda *g: self.ilk(7, g[0], *text, g[1], *text, g[2], *text, g[3], *text)
        self.assertEqual(self.sort('T.ILK', file(p, p, p, p), file(0, 0, 0, 0)), '0')
        self.assertNotEqual(self.sort('T.ILK', file(p, p + 8, p + 16, p + 24), file(0, 0, 0, 0)), '0')            # not one value
        self.assertNotEqual(self.sort('T.ILK', file(p, p, p, p), file(0, 5, 0, 0)), '0')                     # ours is not zero

    def test_link7_pdb_name_padding(self):
        pdb = lambda name, leaf=0x110a: b'Microsoft C/C++ MSF 7.00' + bytes(8) + name + struct.pack('<2H', 0x20, leaf) + bytes(8)
        self.assertEqual(self.sort('T.PDB', pdb(b'x\0\0\0'), pdb(b'x\0\0\x7e')), '0')
        self.assertNotEqual(self.sort('T.PDB', pdb(b'x\0\0\0'), pdb(b'y\0\0\x7e')), '0')            # the name itself
        self.assertNotEqual(self.sort('T.PDB', pdb(b'\1\2\3\0', 5), pdb(b'\1\2\3\x7e', 5)), '0')            # no name ends there

    def test_link7_pdb_objname_fill(self):
        pdb = lambda fill, name=b'D:\\main.obj\0': b'Microsoft C/C++ MSF 7.00' + b'\x16\0\1\x11' + bytes(4) + name + struct.pack('<I', fill) + bytes(8)
        self.assertEqual(self.sort('T.PDB', pdb(0xf0), pdb(0)), '0')
        self.assertNotEqual(self.sort('T.PDB', pdb(0xf0), pdb(1)), '0')
        self.assertNotEqual(self.sort('T.PDB', pdb(0xf0, b'D:\\main.cpp\0'), pdb(0, b'D:\\main.cpp\0')), '0')

    def test_msf_tails(self):
        def pdb(text, tail):
            page = 512; head = b'Microsoft C/C++ MSF 7.00\r\n\x1aDS\0\0\0' + struct.pack('<6I', page, 1, 6, 12, 0, 3)
            return b''.join(x.ljust(page, b'\0') for x in (head, b'\xff', b'\xff', struct.pack('<I', 4), struct.pack('<3I', 1, 8, 5), text + tail))
        self.assertEqual(r.mask_pdb_id(pdb(b'contents', b'old')), r.mask_pdb_id(pdb(b'contents', b'')))
        self.assertNotEqual(r.mask_pdb_id(pdb(b'contents', b'')), r.mask_pdb_id(pdb(b'contentz', b'')))

    def test_dos_clock(self):
        class T: spec = {'volatile': ['dos-clock']}
        when = 1798199400                                                       # 2026-12-25 11:50:00
        stamp = lambda h, m: struct.pack('<2H', h << 11 | m << 5, 46 << 9 | 12 << 5 | 25)
        self.assertEqual(r.mask(T, b'abcd' + stamp(11, 49), when), b'abcd' + bytes(4))
        self.assertNotEqual(r.mask(T, b'abcd' + stamp(9, 0), when), b'abcd' + bytes(4))          # not the last hour
        self.assertNotEqual(r.mask(T, b'ab' + stamp(11, 49) + b'cd', when), b'ab' + bytes(4) + b'cd')   # not on a word

    def test_pdb_id_only(self):
        exe = lambda i, age=1, name=b'D:\\t.pdb\0': b'MZ' + bytes(30) + b'RSDS' + i + struct.pack('<I', age) + name
        a, b = bytes(range(16)), bytes(range(16, 32))
        self.assertEqual(r.mask_pdb_id(exe(a)), r.mask_pdb_id(exe(b)))
        self.assertNotEqual(r.mask_pdb_id(exe(a)), r.mask_pdb_id(exe(a, 2)))
        self.assertNotEqual(r.mask_pdb_id(exe(a)), r.mask_pdb_id(exe(a, 1, b'D:\\u.pdb\0')))
        pdb = lambda i, age=1: b'Microsoft C/C++ MSF 7.00' + bytes(8) + struct.pack('<3I', 0x01312e94, 0x2b369f40, age) + i + b'tail'
        self.assertEqual(r.mask_pdb_id(pdb(a)), r.mask_pdb_id(pdb(b)))
        self.assertNotEqual(r.mask_pdb_id(pdb(a)), r.mask_pdb_id(pdb(a, 2)))
        self.assertEqual(r.mask_pdb_id(b'\x7fELF' + exe(a)[4:]), b'\x7fELF' + exe(a)[4:])

class Vc7(unittest.TestCase):
    def test_pdb_id_in_objects(self):
        obj = lambda i, name=b'd:\\vc70.pdb\0', leaf=b'\x15\x15': b'\x4c\x01' + bytes(30) + b'\x22\0' + leaf + i + b'\1\0\0\0' + name
        a, b = bytes(range(16)), bytes(range(16, 32))
        self.assertEqual(r.mask_pdb_id(obj(a)), r.mask_pdb_id(obj(b)))
        self.assertNotEqual(r.mask_pdb_id(obj(a)), r.mask_pdb_id(obj(a, b'd:\\vc71.pdb\0')))
        self.assertNotEqual(r.mask_pdb_id(obj(a, leaf=b'\x16\x15')), r.mask_pdb_id(obj(b, leaf=b'\x16\x15')))

    def test_pdb2_pointers(self):
        page = 0x400
        def pdb(ptr, time, size=8, old=0x00c8f4f0, text=b'data'):
            head = (b'Microsoft C/C++ program database 2.00\r\n\x1aJG').ljust(0x2c, b'\0') + struct.pack('<IHHII', page, 1, 6, 4 + 8 * 3 + 2 * 3, ptr) + struct.pack('<H', 2)
            live = struct.pack('<HH6I3H', 3, 0, 12, ptr + 8, size, ptr + 16, 5, ptr + 24, 3, 4, 5)
            stale = struct.pack('<HH2I', 1, 0, 8, old)
            stream1 = struct.pack('<3I', 0x0130ba2c, time, 1)
            return b''.join(x.ljust(page, b'\0') for x in (head, b'\xff', live, stale, stream1, text))
        a = r.mask_pdb2(pdb(0x00c80000, 7))
        self.assertEqual(a, r.mask_pdb2(pdb(0x01010000, 9)))
        self.assertEqual(a, r.mask_pdb2(pdb(0x00c80000, 7, old=0x0101f528)))
        self.assertNotEqual(a, r.mask_pdb2(pdb(0x00c80000, 7, size=9)))                                  # a stream's size
        self.assertNotEqual(a, r.mask_pdb2(pdb(0x00c80000, 7, text=b'dat\0')))                          # what it holds
        self.assertEqual(a, r.mask_pdb2(pdb(0x00c80000, 7, text=b'data\0\0\0\0' + b'left')))              # past its end
        obj = lambda time, name=b'd:\\vc60.pdb', leaf=b'\x16\0': b'\x4c\x01' + bytes(30) + b'\x16\0' + leaf + time + b'\1\0\0\0' + bytes([len(name)]) + name
        self.assertEqual(r.mask_pdb2(obj(b'abcd')), r.mask_pdb2(obj(b'wxyz')))
        self.assertNotEqual(r.mask_pdb2(obj(b'abcd')), r.mask_pdb2(obj(b'abcd', b'd:\\vc50.pdb')))
        self.assertNotEqual(r.mask_pdb2(obj(b'abcd', leaf=b'\x17\0')), r.mask_pdb2(obj(b'wxyz', leaf=b'\x17\0')))

    def test_link_temp_names(self):
        class T: spec = {'volatile': ['link-temp-names']}
        self.assertEqual(r.mask(T, b'D:\\lnk45c0.tmp'), r.mask(T, b'D:\\lnk1000.TMP'.replace(b'TMP', b'tmp')))
        self.assertNotEqual(r.mask(T, b'D:\\lnk45c0.tmp'), r.mask(T, b'E:\\lnk45c0.tmp'))
        self.assertEqual(r.plain_names(T, {'LNK7A0.TMP': 1, 'T.EXE': 2}), {'LNK.TMP': 1, 'T.EXE': 2})

    def test_pch_masks(self):
        front = b'VCPCH0' + bytes(range(90))
        self.assertEqual(r.mask_pch(front + b'\1' * 50), r.mask_pch(front + b'\2' * 50))                 # memory
        self.assertNotEqual(r.mask_pch(front + b'\1' * 50), r.mask_pch(front + b'\1' * 5000))            # its size
        self.assertNotEqual(r.mask_pch(front + b'\1' * 50), r.mask_pch(front[:0x40] + b'\0' + front[0x41:] + b'\1' * 50))
        def obj(sig, fill, name=b'D:\\all.obj\0', tail=b'\x38\0\x16\x11'):
            body = b'\x01\x11' + sig + name + fill
            return b'\x4c\x01' + bytes(8) + struct.pack('<H', len(body)) + body + tail
        self.assertEqual(r.mask_pch(obj(b'abcd', b'\x10')), r.mask_pch(obj(b'wxyz', b'\0')))
        self.assertNotEqual(r.mask_pch(obj(b'abcd', b'\0')), r.mask_pch(obj(b'abcd', b'\0', b'D:\\alm.obj\0')))
        self.assertNotEqual(r.mask_pch(obj(b'abcd', b'\0')), r.mask_pch(obj(b'abcd', b'\0', tail=b'\x39\0\x16\x11')))
        old = lambda sig, n=b'\x08': b'\x4c\x01' + bytes(8) + b'\x0f\0\x09\0' + sig + n + b'D:\\t.obj' + b'8'
        self.assertEqual(r.mask_pch(old(b'abcd')), r.mask_pch(old(b'wxyz')))
        self.assertNotEqual(r.mask_pch(old(b'abcd')), r.mask_pch(old(b'abcd', b'\x09')))

class Flags(unittest.TestCase):
    def test_32_bit_builds_get_the_ilk_window(self):
        class T: spec = {'cflags': ['-DMASK=0x7fffffffu', '-DFASTMEM']}; target = 'windows-x86'
        self.assertEqual(r.cflags_for(T), ['-DMASK=0xfffffffu', '-DFASTMEM', '-DILK_WINDOW'])
        T.spec = {'cflags': ['-DMASK=0x7fffffffu', '-DLAST_ADDRESS=0xfffeffffu']}                 # LINK 7.10
        self.assertEqual(r.cflags_for(T), ['-DMASK=0x1fffffffu', '-DLAST_ADDRESS=0xfffeffffu', '-DILK_WINDOW', '-DILK_WINDOW_7'])
        T.target = 'windows-x64'
        self.assertEqual(r.cflags_for(T), T.spec['cflags'])

class Lifting(unittest.TestCase):
    def test_lifted_code_is_dropped_when_an_input_changes(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ('a.exe', 'b.exe'):
                with open(f'{d}/{name}', 'wb') as f: f.write(name.encode())
            key = r.lift_key
            base = key(d + '/a.exe', {'GEN_BASE': '400000', 'HOME': '/x'})
            self.assertEqual(base, key(d + '/a.exe', {'GEN_BASE': '400000', 'HOME': '/y'}))
            self.assertNotEqual(base, key(d + '/b.exe', {'GEN_BASE': '400000'}))
            self.assertNotEqual(base, key(d + '/a.exe', {'GEN_BASE': '500000'}))
            self.assertNotEqual(base, key(d + '/a.exe', {'GEN_BASE': '400000', 'GEN_BLOCKS': '1'}))

class Status(unittest.TestCase):
    def test_every_spec_has_a_row(self):
        with open(ROOT + '/docs/status.md') as f: rows = [l.split('|') for l in f if l.startswith('| ')]
        named = {c[2].strip().strip('`') for c in rows if len(c) > 3}
        specs = {f[:-5] for f in os.listdir(ROOT + '/tools') if f.endswith('.json')}
        self.assertEqual(specs - named, set())

class Runner(unittest.TestCase):
    def test_padding_allowance_covers_nothing_else(self):
        with tempfile.TemporaryDirectory() as keep:
            os.makedirs(f'{keep}/original/0001')
            for name in ('T.EXE', 'T.PDB'): open(f'{keep}/original/0001/{name}', 'w').close()
            line = lambda what: f'  0001/T.EXE: sizes 1/1\n0001 [/OUT:t.exe /DEBUG] differs in {what}: LINK : text\n'
            self.assertTrue(regress.only_padding(line('T.EXE, T.PDB'), 1, keep))
            for what in ('exit code 0/232', 'console output', 'T.EXE, exit code 0/1', 'T.ILK', 'EXTRA.EXE', 'T.LIB'):
                self.assertFalse(regress.only_padding(line(what), 1, keep), what)
            self.assertFalse(regress.only_padding(line('T.EXE'), 2, keep), 'a differing job with no line')
    def test_changed_job_command_gets_a_new_folder(self):
        a, b = ({'make': ['gen.py', '{jobs}', '--seed', s]} for s in ('11', '9090'))
        self.assertNotEqual(regress.jobs_dir('x', a, '/r')[0], regress.jobs_dir('x', b, '/r')[0])
        self.assertIn(regress.jobs_dir('x', a, '/r')[0], regress.jobs_dir('x', a, '/r')[1])
    def test_example_trains_on_other_jobs(self):
        with open(ROOT + '/tools/checks/example.json') as f: cfg = json.load(f)
        for c in cfg['checks']:
            if 'train' in c: self.assertNotEqual(c['train'], {'make': c['make']}, c['name'])

class Register(unittest.TestCase):
    """docs/quirks.md is the register: it names a test for each quirk and every mask a spec can ask for"""
    def test_register_matches_the_code(self):
        with open(ROOT + '/docs/quirks.md') as f: doc = f.read()
        known = set()
        for path in glob.glob(ROOT + '/tools/*.json'):
            with open(path) as f: known |= set(json.load(f).get('volatile', []))
        with open(ROOT + '/tools/recompile.py') as f: known |= set(re.findall(r"'([a-z-]+)' in t\.spec\.get\('volatile'", f.read()))
        for name in known: self.assertIn(f'`{name}`', doc, 'mask not in docs/quirks.md')
        tests = {n for c in list(globals().values()) if isinstance(c, type) and issubclass(c, unittest.TestCase) for n in dir(c) if n.startswith('test_')}
        for name in re.findall(r'`(test_[a-z0-9_]+)`', doc): self.assertIn(name, tests, 'docs/quirks.md names a missing test')
        for name in tests - {'test_register_matches_the_code'}: self.assertIn(f'`{name}`', doc, 'test not in the register')

class References(unittest.TestCase):
    def test_cache_is_dropped_when_an_input_changes(self):
        with tempfile.TemporaryDirectory() as d:
            for sub in ('install/BIN', 'job', 'cache'): os.makedirs(f'{d}/{sub}')
            def write(path, data):
                with open(f'{d}/{path}', 'wb') as f: f.write(data)
            write('install/BIN/T.EXE', b'one'); write('install/dosbox', b'box'); write('job/ARGS', b'a')
            class Tool: kind, spec = 'dos16', {'name': 't', 'env': {}}
            old = {k: os.environ.get(k) for k in ('DOSBOX', 'REF_CACHE', 'NO_REF_CACHE')}
            os.environ.update(DOSBOX=f'{d}/install/dosbox', REF_CACHE=f'{d}/cache'); os.environ.pop('NO_REF_CACHE', None)
            try:
                def cache(): return r.RefCache(Tool(), f'{d}/install', r.reference_dos)
                result = (None, b'console', {'OUT': b'bytes'}, 123)
                cache().put(f'{d}/job', result)
                self.assertEqual(cache().get(f'{d}/job'), result)
                for path, data, back in (('job/ARGS', b'b', b'a'), ('install/BIN/T.EXE', b'two', b'one'), ('install/dosbox', b'new', b'box')):
                    write(path, data); self.assertIsNone(cache().get(f'{d}/job'), path); write(path, back)
                Tool.spec = {'name': 't', 'env': {'X': '1'}}
                self.assertIsNone(cache().get(f'{d}/job'), 'spec')
            finally:
                for k, v in old.items():
                    if v is None: os.environ.pop(k, None)
                    else: os.environ[k] = v

class Passes(unittest.TestCase):
    def test_a_pass_counts_only_for_the_same_program_and_job(self):
        with tempfile.TemporaryDirectory() as d:
            for x in ('build', 'job', 'tool'): os.makedirs(f'{d}/{x}')
            def write(path, data):
                with open(f'{d}/{path}', 'wb') as f: f.write(data)
            write('build/t', b'one'); write('job/ARGS', b'a')
            class T: exe = f'{d}/build/t'
            cache = object.__new__(r.RefCache); cache.off, cache.root, cache.tool = False, d, 'tool'
            held = {k: os.environ.pop(k, None) for k in ('RERUN', 'NO_REF_CACHE', 'MSC7_INTERP', 'DOS16_INTERP', 'HOSTENV')}
            try:
                one = r.pass_key(T); cache.put(f'{d}/job', (0, b'', {}, 1)); cache.note_pass(f'{d}/job', one, 'same')
                self.assertEqual(cache.passed(f'{d}/job', one), 'same')
                write('build/t', b'two'); self.assertIsNone(cache.passed(f'{d}/job', r.pass_key(T)), 'another program')
                write('build/x.dll', b'dll'); write('build/t', b'one'); self.assertNotEqual(r.pass_key(T), one)
                write('job/ARGS', b'b'); self.assertIsNone(cache.passed(f'{d}/job', one), 'another job')
                os.environ['RERUN'] = '1'; self.assertIsNone(r.pass_key(T))
            finally:
                os.environ.pop('RERUN', None); os.environ.update({k: v for k, v in held.items() if v is not None})
    def test_quick_runs_cover_every_kind_of_job(self):
        jobs = list(range(60)); q = r.sample(jobs, 6)
        self.assertEqual(len(q), 6); self.assertLess(q[0], 10); self.assertGreaterEqual(q[-1], 50)
        self.assertEqual(r.sample(jobs, 0), jobs); self.assertEqual(r.sample(jobs, 99), jobs)

class Jobs(unittest.TestCase):
    def test_inputs_are_dated_the_same_every_time(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(f'{d}/job/sub')
            for name, when in (('a.obj', 1_000_000_000), ('sub/b.h', 1_500_000_000)):
                open(f'{d}/job/{name}', 'w').close(); os.utime(f'{d}/job/{name}', (when, when))
            r.copy_job(f'{d}/job', f'{d}/copy')
            for name in ('a.obj', 'sub/b.h'):
                self.assertEqual(os.stat(f'{d}/copy/{name}').st_mtime, r.INPUT_CLOCK)
            self.assertNotEqual(r.INPUT_CLOCK, r.FIXED_CLOCK)          # so a stored input date is compared, not masked

class Loader(unittest.TestCase):
    def test_long_optional_header(self):
        for optsz in (0xe0, 0x120):
            d = bytearray(0x600); d[:2] = b'MZ'; struct.pack_into('<I', d, 0x3c, 0x80); d[0x80:0x84] = b'PE\0\0'
            struct.pack_into('<HH', d, 0x84, 0x14c, 1); struct.pack_into('<H', d, 0x80 + 20, optsz)
            opt = 0x80 + 24
            struct.pack_into('<H', d, opt, 0x10b); struct.pack_into('<I', d, opt + 16, 0x1000)
            struct.pack_into('<I', d, opt + 28, 0x400000); struct.pack_into('<I', d, opt + 56, 0x2000)
            struct.pack_into('<4I', d, opt + optsz + 8, 0x10, 0x1000, 0x200, 0x400); d[0x400] = 0xc3
            with tempfile.NamedTemporaryFile(delete=False) as f: f.write(d)
            try:
                self.assertTrue(is_standard(f.name), hex(optsz))
                _, entry, base, secs, img = load(f.name)
                self.assertEqual((entry, base, secs[0][0], img[0x1000]), (0x1000, 0x400000, 0x1000, 0xc3), hex(optsz))
            finally: os.remove(f.name)

class TempFileName(unittest.TestCase):
    """GetTempFileNameA (native/modules.c temp_file_name) creates the file it names in one step."""
    HARNESS = r'''
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#define O_BINARY 0
static char mem[1024];
static char *str(uint32_t at) { return mem + at; }
static void host_path(const char *name, char *out, size_t size) {
    size_t i; snprintf(out, size, "%s", name); for (i = 0; out[i]; i++) if (out[i] == '\\') out[i] = '/';
}
static uint32_t fail(uint32_t code, uint32_t ret) { (void)code; return ret; }
@FUNCTION@
int main(int argc, char **argv) {
    (void)argc; strcpy(mem, argv[1]); strcpy(mem + 256, "abc");
    printf("%u\n", (unsigned)temp_file_name(0, 256, 0, 512)); return 0;
}
'''
    def test_names_are_taken_by_creating_them(self):
        if not shutil.which('gcc'): self.skipTest('no gcc')
        with open(ROOT + '/native/modules.c') as f: source = f.read()
        start = source.index('static uint32_t temp_file_name'); end = source.index('static uint32_t search_path')
        self.assertIn('O_EXCL', source[start:end])
        with tempfile.TemporaryDirectory() as d:
            with open(d + '/harness.c', 'w') as f: f.write(self.HARNESS.replace('@FUNCTION@', source[start:end]))
            subprocess.run(['gcc', '-o', d + '/harness', d + '/harness.c'], check=True, capture_output=True)
            work = d + '/work'; os.makedirs(work)
            with open(work + '/abc1000.tmp', 'w') as f: f.write('keep')     # names start at 0x1000, as on Windows
            for want in ('4097', '4098'):
                out = subprocess.run([d + '/harness', work], capture_output=True, text=True)
                self.assertEqual(out.stdout.strip(), want, out.stderr)
            with open(work + '/abc1000.tmp') as f: self.assertEqual(f.read(), 'keep')
            self.assertEqual(sorted(os.listdir(work)), ['abc1000.tmp', 'abc1001.tmp', 'abc1002.tmp'])

if __name__ == '__main__': unittest.main()
