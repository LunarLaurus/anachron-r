#!/usr/bin/env python3
"""Tests of the checking code itself, which needs no vendor software: each mask blanks its own field and nothing else,
a cached original is dropped when anything it depends on changes and longer PE headers load.
usage: python3 -I tools/test_checks.py"""
import ast, glob, inspect, json, os, re, runpy, shutil, struct, subprocess, sys, tempfile, unittest
import unittest.mock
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
    def test_pe_unused(self):
        d = bytearray(0x600); d[:2] = b'MZ'; struct.pack_into('<I', d, 60, 64); d[64:68] = b'PE\0\0'
        struct.pack_into('<H', d, 70, 2); struct.pack_into('<H', d, 84, 0xe0); table = 88 + 0xe0
        struct.pack_into('<III', d, table + 40 + 12, 0x2000, 0x200, 0x400)        # the second section holds the imports
        struct.pack_into('<I', d, 88 + 104, 0x2000); struct.pack_into('<I', d, 0x400 + 12, 0x2100)     # one descriptor
        struct.pack_into('<I', d, 0x400, 0x2040); struct.pack_into('<I', d, 0x440, 0x2050)       # its thunk and one name
        d[0x450:0x456] = b'\0\0ab\0\0'
        t = Spec('pe-unused'); a = r.mask(t, bytes(d))
        for at, unused in [(table + 23, False), (table + 24, True), (table + 75, True), (table + 36, False), (0x400, False),
                           (0x404, True), (0x40b, True), (0x40c, False), (0x410, False), (0x418, False),
                           (0x452, False), (0x454, False), (0x455, True), (0x456, False)]:
            was = d[at]; d[at] = was ^ 9
            (self.assertEqual if unused else self.assertNotEqual)(r.mask(t, bytes(d)), a, hex(at)); d[at] = was
    def test_ilink_state_heap_addresses_only(self):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + '/checks'); from ilink_state import unexplained, moved
        w = lambda *v: struct.pack(f'<{len(v)}I', *v)
        self.assertEqual(moved(w(1, 2, 3), [w(1, 5, 3), w(1, 2, 3), w(9)]), {4})
        self.assertEqual(unexplained(w(0xbe4478, 0x40be71ca, 7), w(0xbf3e50, 0x40be6b9e, 7), {0, 4}), [])
        self.assertEqual(unexplained(w(0xbe4478), w(0xbf3e50), set()), [0])       # a heap-range word the original never moves
        for x, y in [(1, 2), (0xbe4478, 0x10bf0000), (0xbe4478, 0x40bf3e50), (0xbe4478, 0)]:
            self.assertEqual(unexplained(w(x), w(y), {0}), [0], hex(y))
        self.assertEqual(unexplained(w(1, 2), w(1), set()), [4])
    def test_timestamps(self):
        pe = bytearray(b'MZ' + bytes(126)); struct.pack_into('<I', pe, 60, 64); pe[64:68] = b'PE\0\0'
        changed = bytearray(pe); changed[72:76] = b'abcd'
        t = Spec('pe-timestamp')
        self.assertEqual(r.mask(t, bytes(pe)), r.mask(t, bytes(changed)))
        changed[80] = 1
        self.assertNotEqual(r.mask(t, bytes(pe)), r.mask(t, bytes(changed)))
    def test_pe_checksum_only_when_right(self):
        pe = bytearray(b'MZ' + bytes(254)); struct.pack_into('<I', pe, 60, 64); pe[64:68] = b'PE\0\0'
        def stamped(time, off=0):
            d = bytearray(pe); struct.pack_into('<I', d, 72, time)
            total = sum(struct.unpack('<128H', d))
            while total >> 16: total = (total & 0xffff) + (total >> 16)
            struct.pack_into('<I', d, 64 + 88, total + len(d) + off)
            return bytes(d)
        t = Spec('pe-checksum', 'pe-timestamp')
        self.assertEqual(r.mask(t, stamped(1000)), r.mask(t, stamped(2000)))
        self.assertNotEqual(r.mask(t, stamped(1000)), r.mask(t, stamped(2000, 1)))     # a wrong checksum still counts
        self.assertEqual(r.mask_pe_checksum(b'MZ'), b'MZ')
    def test_idb_unused_field_only(self):
        def rec(junk, after=b'\1', size=0x38):
            return b'DRS ' + struct.pack('<IiII', size, -1, 0, 12) + junk + after + bytes(size - 33)
        t = Spec('idb-unused'); differ = lambda a, b: self.assertNotEqual(r.mask(t, a), r.mask(t, b))
        same = lambda a, b: self.assertEqual(r.mask(t, a), r.mask(t, b))
        a, b = b'n\0c\0l\0u\0d\0e\0', b'\t_E\0' + bytes(8)
        same(msf(rec(a)), msf(rec(b)))
        same(msf(rec(b'x' * 12, size=0x48)), msf(rec(bytes(12), size=0x48)))
        chain = lambda junk: b'drs ' + struct.pack('<I', 0x28 + 2 * 0x38) + bytes(32) + rec(a) + rec(junk)
        same(msf(chain(a)), msf(chain(b)))
        same(msf(b'', free=rec(a)), msf(b'', free=rec(b)))                              # a page the file has given up
        differ(msf(rec(bytes(12))), msf(rec(bytes(12), b'\2')))                          # what follows still counts
        differ(msf(bytes(8) + rec(a)), msf(bytes(8) + rec(b)))                          # no chain of records leads there
        differ(msf(b'text' + rec(a)), msf(b'text' + rec(b)))
        differ(b'MZ' + rec(a), b'MZ' + rec(b))                                          # not a program database

    def test_idb_names_its_pdb(self):
        def idb(time, guid, other=b'\7', copy=None):
            tail = bytes(8) + struct.pack('<I', 4) + time + struct.pack('<I', 1) + (copy or guid) + other
            record = b'DRS ' + struct.pack('<IiII', 48 + len(tail), -5, 0, 0x20) + bytes(8) + struct.pack('<I', 1) + guid + tail
            header = struct.pack('<I', 0x0131a627) + bytes(8) + guid + b'\1\0\0\0'
            return msf(record, header)
        t = Spec('pdb-id')
        self.assertEqual(r.mask(t, idb(b'abcd', b'g' * 16)), r.mask(t, idb(b'wxyz', b'h' * 16)))
        self.assertNotEqual(r.mask(t, idb(b'abcd', b'g' * 16)), r.mask(t, idb(b'abcd', b'g' * 16, b'\x08')))
        self.assertNotEqual(r.mask(t, idb(b'abcd', b'g' * 16, copy=b'i' * 16)), r.mask(t, idb(b'abcd', b'g' * 16, copy=b'j' * 16)))

    def test_pdb_id_in_a_gl_object(self):
        def obj(guid, length=None):
            body = b'\x15\x15' + guid + b'\1\0\0\0d:\\vc80.pdb\0'
            return b'\0\0\xff\xff' + bytes(60) + bytes([len(body) if length is None else length]) + body
        t = Spec('pdb-id')
        self.assertEqual(r.mask(t, obj(b'g' * 16)), r.mask(t, obj(b'h' * 16)))
        self.assertNotEqual(r.mask(t, obj(b'g' * 16, 7)), r.mask(t, obj(b'h' * 16, 7)))          # not a record of that length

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

class CachedReference(unittest.TestCase):
    def test_each_side_is_masked_at_its_own_run_time(self):
        now = int(r.time.time()); then = now - 4 * 3600
        t = Spec('link-clock'); out = lambda v: b'head' + v.to_bytes(4, 'little') + b'tail'
        self.assertFalse(r.differs(t, out(now - 5), out(then - 5), then))
        self.assertTrue(r.differs(t, out(now - 2 * 3600), out(then - 5), then))      # neither run's time
        self.assertTrue(r.differs(Spec(), out(now - 5), out(then - 5), then))
        self.assertFalse(r.differs(t, out(then - 9), out(then - 9), then))           # the same bytes, a time for one side only

class SystemFolder(unittest.TestCase):
    def test_system_folder_is_never_counted_as_unchanged(self):
        """TOOL_SYSTEM_DLLS changes what /bind writes, so a stored pass must not stand in for a run"""
        with unittest.mock.patch.dict(os.environ, {'TOOL_SYSTEM_DLLS': '/nowhere'}):
            self.assertIsNone(r.pass_key(None))

class Quirks(unittest.TestCase):
    def test_tlink_overlay_date(self):
        t = Spec('dos-date'); when = 1798199400                                 # 2026-12-25
        date = lambda d, m, y: struct.pack('<BBH', d, m, y)
        exe = lambda day, before=b'MZovl.exe\0\0\0ov', after=b'\xcd\x3f': before + day + after
        host, run, other = date(23, 12, 1992), date(25, 12, 2026), date(1, 2, 2000)
        self.assertEqual(r.mask(t, exe(host)), r.mask(t, exe(run), when))        # ours, then the original's
        self.assertNotEqual(r.mask(t, exe(host)), r.mask(t, exe(other), when))   # any other date counts
        self.assertNotEqual(r.mask(t, exe(run)), r.mask(t, exe(run), when))      # ours has the host's date, not today's
        self.assertNotEqual(r.mask(t, exe(host)), r.mask(t, exe(host), when))    # and the original has its own, not the host's
        self.assertNotEqual(r.mask(Spec(), exe(host)), r.mask(Spec(), exe(run), when))
        for before, after in ((b'MZ....ov', b'\xcd\x3f'), (b'MZovl.exe\0\0\0', b'\xcd\x3f'), (b'MZovl.exe\0\0\0ov', b'\x90\x90'),
                              (b'xxovl.exe\0\0\0ov', b'\xcd\x3f')):
            self.assertNotEqual(r.mask(t, exe(host, before, after)), r.mask(t, exe(run, before, after), when), (before, after))

    def test_tasm_listing_clock(self):
        listing = lambda d, t, line=b'12/23/92': (b'Turbo Assembler\t Version 3.1\t    %s %s\t    Page 1\r\n??DATE\t\t\t\t  Text\t "%s"\r\n'
                                              b'??TIME\t\t\t\t  Text\t "%s"\r\ndb "%s"\r\n') % (d, t, d, t, line)
        t = Spec('tasm-clock'); a = listing(b'12/25/26', b'19:17:23')
        self.assertEqual(r.mask(t, a), r.mask(t, listing(b'12/23/92', b'00:02:05')))
        self.assertNotEqual(r.mask(t, a), r.mask(t, listing(b'12/25/26', b'19:17:23', b'01/01/99')))       # a date in the source
        self.assertNotEqual(r.mask(Spec(), a), r.mask(Spec(), listing(b'12/23/92', b'00:02:05')))
        new = lambda d, t, line=b'12-23-92': (b'Turbo Assembler\t Version 4.0\t    %s %s\t    Page 1\r\n??date\t\t\t\t  Text\t "%s"\r\n'
                                              b'??time\t\t\t\t  Text\t "%s"\r\ndb "%s"\r\n') % (d, t, d, t, line)
        a = new(b'12-25-26', b'22:42:55')
        self.assertEqual(r.mask(t, a), r.mask(t, new(b'12-22-92', b'04:53:20')))
        self.assertNotEqual(r.mask(t, a), r.mask(t, new(b'12-25-26', b'22:42:55', b'01-01-99')))
        self.assertNotEqual(r.mask(t, a), r.mask(t, new(b'12/25/26', b'22:42:55')))                  # the separator counts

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
        spec = {'modules': [['BIN/LINK.EXE', '400000']], 'optional_modules': [['BIN/IMAGEHLP.DLL', '320000']]}
        with tempfile.TemporaryDirectory() as d:                         # an optional DLL is Wine's own when the install lacks it
            self.assertEqual(r.dll_overrides(spec, d), {})
            os.makedirs(d + '/BIN'); open(d + '/BIN/IMAGEHLP.DLL', 'w').close()
            self.assertEqual(r.dll_overrides(spec, d), {'WINEDLLOVERRIDES': 'imagehlp=n'})
    def test_section_without_a_virtual_size(self):
        d = bytearray(0x600); d[:2] = b'MZ'; struct.pack_into('<I', d, 0x3c, 0x80); d[0x80:0x84] = b'PE\0\0'
        struct.pack_into('<HH', d, 0x84, 0x14c, 1); struct.pack_into('<H', d, 0x80 + 20, 0xe0)
        opt = 0x80 + 24
        struct.pack_into('<H', d, opt, 0x10b); struct.pack_into('<I', d, opt + 16, 0x1000)
        struct.pack_into('<I', d, opt + 28, 0x10000); struct.pack_into('<I', d, opt + 56, 0x2000)
        struct.pack_into('<4I', d, opt + 0xe0 + 8, 0, 0x1000, 0x200, 0x400); d[0x400] = 0xc3
        with tempfile.NamedTemporaryFile(delete=False) as f: f.write(d)
        try:
            _, entry, base, secs, img = load(f.name)
            self.assertEqual((secs[0][:2], img[0x1000]), ((0x1000, 0x200), 0xc3))
        finally: os.remove(f.name)

    def test_reference_patch_changes_only_what_it_names(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(f'{d}/in/BIN')
            for name, data in (('BIN/T.EXE', b'abcdef'), ('BIN/OTHER', b'keep')):
                with open(f'{d}/in/{name}', 'wb') as f: f.write(data)
            r.patched_copy({'BIN/T.EXE': [[2, '6364', '4344']]}, f'{d}/in', f'{d}/out')
            def read(p):
                with open(p, 'rb') as f: return f.read()
            self.assertEqual(read(f'{d}/out/BIN/T.EXE'), b'abCDef')
            self.assertEqual(read(f'{d}/in/BIN/T.EXE'), b'abcdef')                  # the install is never written
            self.assertEqual(read(f'{d}/out/BIN/OTHER'), b'keep')
            with self.assertRaises(SystemExit): r.patched_copy({'BIN/T.EXE': [[2, '0000', '1111']]}, f'{d}/in', f'{d}/again')
        self.assertNotIn('patched_copy', r.reference_source({}))                    # other tools keep their cached originals
        self.assertIn('def patched_copy', r.reference_source({'reference_patch': {}}))

    def test_reference_sees_the_memory_the_host_reports(self):
        self.assertEqual(r.ram_shim({}), {})
        if not shutil.which('gcc'): self.skipTest('no gcc')
        with tempfile.TemporaryDirectory() as d:                                # what GlobalMemoryStatus says
            with open(d + '/t.c', 'w') as f:
                f.write('#include <stdio.h>\n#include "memstatus.h"\nint main(void){printf("%u", memory_status[2] >> 20); return 0;}\n')
            subprocess.run(['gcc', '-std=c99', '-I', ROOT + '/native', '-o', d + '/t', d + '/t.c'], check=True)
            self.assertEqual(subprocess.run([d + '/t'], capture_output=True, text=True, check=True).stdout, '64')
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
    @staticmethod
    def misc_program(kind=4, decoy=False):
        """a program whose debug directory points at a MISC record at 0x440; decoy: the same two words in its code too"""
        d = bytearray(pe({6: (0x2000, 28)}, [(0x2000, 0x200, 0x400)], 0x600))
        d[0x400:0x41c] = struct.pack('<2I2H4I', 0, 0, 0, 0, kind, 0x110, 0, 0x440)
        d[0x440:0x448] = struct.pack('<II', 1, 0x110)
        if decoy: d[0x300:0x308] = struct.pack('<II', 1, 0x110)
        return bytes(d)

    def test_misc_padding_only_where_the_header_says(self):
        def sort(exe, at):
            ours = bytearray(exe); ours[at] ^= 7
            with tempfile.TemporaryDirectory() as d:
                for side, data in (('original', exe), ('native', ours)):
                    os.makedirs(f'{d}/{side}/J')
                    with open(f'{d}/{side}/J/T.EXE', 'wb') as f: f.write(data)
                out = subprocess.run([sys.executable, '-I', ROOT + '/tools/checks/linkdiff.py', d], capture_output=True, text=True)
                return out.stdout.split('unexplained: ')[1].split()[0]
        for at in (0x449, 0x44a, 0x44b): self.assertEqual(sort(self.misc_program(decoy=True), at), '0', hex(at))
        for at in (0x448, 0x44c): self.assertEqual(sort(self.misc_program(), at), '1', hex(at))
        self.assertEqual(sort(self.misc_program(decoy=True), 0x309), '1')          # the same two words elsewhere
        self.assertEqual(sort(self.misc_program(kind=2), 0x449), '1')              # the directory names no MISC record
        self.assertEqual(sort(b'\0' * 16 + struct.pack('<II', 1, 0x110) + bytes(16), 25), '1')        # no header at all

    def test_linker_padding_sorter(self):
        exe = self.misc_program()
        pad = bytearray(exe); pad[0x449] = 7
        real = bytearray(exe); real[2] = 7
        pdb = struct.pack('<2I', 0x00400000, 5); heap = struct.pack('<2I', 0x00500000, 5); wrong = struct.pack('<2I', 0x00400000, 6)
        for native, want in (({'T.EXE': pad, 'T.PDB': heap}, 'unexplained: 0 '), ({'T.EXE': real}, 'unexplained: 1 '),
                             ({'T.PDB': wrong}, 'unexplained: 1 ')):
            with tempfile.TemporaryDirectory() as d:
                again = [('heap/0', {'T.PDB': pdb}), ('heap/0b', {'T.PDB': pdb}), ('heap/100', {'T.PDB': shifted(pdb, 0x00400000)})]
                for side, files in (('original', {'T.EXE': exe, 'T.PDB': pdb}), ('native', native), *again):
                    os.makedirs(f'{d}/{side}/J')
                    for name, data in files.items():
                        if side != 'original' or name in native:
                            with open(f'{d}/{side}/J/{name}', 'wb') as f: f.write(data)
                out = subprocess.run([sys.executable, '-I', ROOT + '/tools/checks/linkdiff.py', d], capture_output=True, text=True)
                self.assertIn(want, out.stdout + out.stderr, sorted(native))

class Msc6Driver(unittest.TestCase):
    def test_msc6_gives_lib_to_a_link_only(self):
        """C 6.00 sizes its pools from free memory, so a compile must keep the environment it was compared with"""
        if not shutil.which('gcc'): self.skipTest('no gcc')
        stub = ('#include <stdio.h>\n#include <stdlib.h>\n#include "host.h"\nconst char *dos16_env, *toolset;\n'
                'const char *find_toolset(const char *a, const char *b) { (void)a; return b; }\n'
                'int run_dos16(const char *tool, const char *tail) { (void)tool; (void)tail; puts(dos16_env ? dos16_env : "-"); return 0; }\n'
                'void die(const char *fmt, ...) { (void)fmt; exit(1); }\n')
        with tempfile.TemporaryDirectory() as d:
            with open(d + '/stub.c', 'w') as f: f.write(stub)
            subprocess.run(['gcc', '-std=c99', '-D_GNU_SOURCE', '-I', ROOT + '/native', '-o', d + '/msc6', ROOT + '/native/msc6.c', d + '/stub.c'], check=True)
            said = lambda *a: subprocess.run([d + '/msc6', *a], capture_output=True, text=True, check=True, env={'TOOLSET': d}).stdout.strip()
            for compile_ in (['/c', 'A.C'], ['/Ox', '-c', 'A.C'], ['A.C', '/c']):
                self.assertEqual(said(*compile_), '-', compile_)
            for link in (['A.C'], ['/Ox', 'A.C', 'B.OBJ'], ['/Gc', 'A.C'], ['A.C', '/link', '/MAP'], ['/Feprog-c', 'A.C'], ['src/c.c']):
                self.assertEqual(said(*link), 'LIB=C:\\LIB', link)

class Msc7Heap(unittest.TestCase):
    def test_cxx_front_end_heap_offset_is_in_the_measured_window(self):
        """the original's C++ debug records come out for offsets 0x1000 to 0x2100 and not for 0 or 0x3000"""
        if not shutil.which('gcc'): self.skipTest('no gcc')
        cxx, std, c, other = (int(x, 16) for x in valloc_probe('''
    printf("%x %x ", (unsigned)pass_heap_start("C1XX3216", 0, 0x1000000), (unsigned)pass_heap_start("C1XX3216", 1, 0x1000000));
    printf("%x %x", (unsigned)pass_heap_start("C13216", 0, 0x1000000), (unsigned)pass_heap_start("LINK", 1, 0x1000000));'''))
        self.assertTrue(0x1001000 <= cxx <= 0x1002100, hex(cxx))
        self.assertEqual((std, c, other), (0x1000000,) * 3)        # a standard PE32 pass and every other one start at the heap

def valloc_probe(body):
    """the words printed by `body`, compiled against native/valloc.h"""
    with tempfile.TemporaryDirectory() as d:
        with open(d + '/t.c', 'w') as f: f.write('#include <stdio.h>\n#include "valloc.h"\nint main(void) {' + body + '\n    return 0;\n}\n')
        subprocess.run(['gcc', '-std=c99', '-I', ROOT + '/native', '-o', d + '/t', d + '/t.c'], check=True)
        return subprocess.run([d + '/t'], capture_output=True, text=True, check=True).stdout.split()

def coff(*sections):
    """an i386 object with these (name, contents) sections"""
    at = 20 + 40 * len(sections); head = struct.pack('<HHIIIHH', 0x14c, len(sections), 0, 0, 0, 0, 0); body = b''
    for name, data in sections:
        head += name.ljust(8, b'\0') + struct.pack('<6I2HI', 0, 0, len(data), at + len(body), 0, 0, 0, 0, 0); body += data
    return head + body

def pe(directories, sections, size):
    """a PE32 program of this many bytes: data directories {index: (rva, size)} and sections (rva, size, file offset)"""
    d = bytearray(size); d[:2] = b'MZ'; struct.pack_into('<I', d, 60, 64); d[64:68] = b'PE\0\0'
    struct.pack_into('<H', d, 70, len(sections)); struct.pack_into('<H', d, 84, 0xe0); struct.pack_into('<H', d, 88, 0x10b)
    struct.pack_into('<I', d, 88 + 92, 16)
    for k, (rva, n) in directories.items(): struct.pack_into('<2I', d, 88 + 96 + 8 * k, rva, n)
    for k, (rva, n, at) in enumerate(sections): struct.pack_into('<3I', d, 88 + 0xe0 + 40 * k + 12, rva, n, at)
    return bytes(d)

def msf(*streams, free=b''):
    """a 7.00 program database of one-page streams: page 3 lists the directory, page 4 is it, the streams follow. free: a
    page no stream owns, at the end"""
    size = 512; page = lambda b: b.ljust(size, b'\0')
    root = struct.pack('<I', len(streams)) + b''.join(struct.pack('<I', len(s)) for s in streams)
    root += b''.join(struct.pack('<I', 5 + k) for k in range(sum(map(bool, streams))))
    head = b'Microsoft C/C++ MSF 7.00\r\n\x1aDS\0\0\0' + struct.pack('<6I', size, 1, 5 + len(streams), len(root), 0, 3)
    return page(head) + bytes(2 * size) + page(struct.pack('<I', 4)) + page(root) + b''.join(page(s) for s in streams if s) + (page(free) if free else b'')

def shifted(data, *addresses):
    """the file as the original writes it with its heap 0x90 higher: these addresses move, nothing else does"""
    for a in addresses: data = data.replace(struct.pack('<I', a), struct.pack('<I', a + 0x90))
    return data

class Incremental(unittest.TestCase):
    def sort(self, name, original, native, moved=None, again=None):
        """moved: the original's file with its heap elsewhere; again: a second run with the heap where it was"""
        sides = [('original', original), ('native', native)]
        if moved is not None: sides += [('heap/0', original), ('heap/0b', original if again is None else again), ('heap/100', moved)]
        with tempfile.TemporaryDirectory() as d:
            for side, data in sides:
                os.makedirs(f'{d}/{side}/J')
                with open(f'{d}/{side}/J/{name}', 'wb') as f: f.write(data)
            out = subprocess.run([sys.executable, '-I', ROOT + '/tools/checks/linkdiff.py', d], capture_output=True, text=True)
            return out.stdout.split('unexplained: ')[1].split()[0] if 'unexplained: ' in out.stdout else out.stderr

    @staticmethod
    def words(*w): return b'head' + b''.join(struct.pack('<I', x) for x in w) + b'??_C@_name\0'

    def test_heap_word_only_where_the_original_moves(self):
        w = self.words
        a, b = w(0x00500000, 7), w(0x00400000, 7)                    # both look like addresses
        self.assertEqual(self.sort('T.ILK', a, b), '1')                        # nothing shows that it is one
        self.assertEqual(self.sort('T.ILK', a, b, moved=a), '1')               # it stays when the heap moves
        self.assertEqual(self.sort('T.ILK', a, b, moved=w(0x00500090, 7)), '0')
        self.assertEqual(self.sort('T.PDB', a, b, moved=w(0x00500090, 7)), '0')
        self.assertEqual(self.sort('T.ILK', a, b, moved=w(0x00500000, 9)), '1')            # another word moved
        # a word that changes with the heap where it was is a clock or noise, not an address
        self.assertEqual(self.sort('T.ILK', a, b, moved=w(0x00500090, 7), again=w(0x00500008, 7)), '1')
        self.assertEqual(self.sort('T.ILK', a, b, moved=w(0x00500090, 7) + b'x'), '1')     # another file altogether

    def test_ilk_heap_pointers(self):
        w = self.words
        self.assertEqual(self.sort('T.ILK', w(0x00c6f5f8, 7), w(0x01011102, 7), shifted(w(0x00c6f5f8, 7), 0x00c6f5f8)), '0')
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
        moved = shifted(self.ilk(*orig), 0x00c98fe1, 0x014c0010, 0x00c98cc8, 0x00c98fe0, 0x00c97ea8, 0x01480600)
        self.assertEqual(self.sort('T.ILK', self.ilk(*orig), self.ilk(*ours), moved), '0')
        for k, wrong in ((4, 0x0004e400), (5, 0xff000178), (6, 0x000a0006), (7, 0x0002000e), (18, 2)):
            bad = list(ours); bad[k] = wrong
            self.assertNotEqual(self.sort('T.ILK', self.ilk(*orig), self.ilk(*bad), moved), '0', (k, hex(wrong)))
        late = lambda t: b'\0' * 0x28 + struct.pack('<2I', t, 0x01dd943b) + bytes(64)
        self.assertEqual(self.sort('T.ILK', late(5), late(9)), '0')                        # the program's time
        self.assertEqual(self.sort('T.ILK', self.ilk(5), self.ilk(9)), '1')

    def test_reference_without_address_randomisation(self):
        calls = []                                                              # the original's run is prepared, Wine stubbed
        with unittest.mock.patch.object(r, 'no_aslr', lambda: calls.append(1)), unittest.mock.patch.object(r.shutil, 'which', lambda n: n), \
             unittest.mock.patch.object(r.wineprefix, 'clone', lambda p: os.makedirs(p + '/dosdevices') or os.makedirs(p + '/drive_c')), \
             unittest.mock.patch.object(r.wineprefix, 'serve', lambda env: None), unittest.mock.patch.object(r, 'stop_wine_at_exit', lambda env: None):
            for spec, expected in (({}, 0), ({'reference_no_aslr': True}, 1)):
                with tempfile.TemporaryDirectory() as d:
                    os.makedirs(d + '/install'); r.wine_prefix(type('T', (), {'spec': spec})(), d + '/install', d + '/out')
                self.assertEqual(len(calls), expected, spec)
        self.assertNotIn('no_aslr', r.reference_source({}))
        self.assertIn('def no_aslr', r.reference_source({'reference_no_aslr': True}))

    def test_link8_ilk_leftovers(self):
        def ilk(time=5, ident=b'g' * 16, buffer=(0x13782b51, 0x01470020, 0x20), pointer=0x00c8c7a0, tag=0x000d000a, base=0x57ff0000, size=7):
            head = bytearray(0x340); struct.pack_into('<3I', head, 0x2c, base, time, 0x01dd9522); head[0x320:0x330] = ident
            return bytes(head) + struct.pack('<9I', tag, *buffer, *[0] * 4, pointer) + struct.pack('<I', size) + bytes(16)
        ours = dict(time=9, ident=b'h' * 16, buffer=(0, 0x006c005c, 0x006b006e), pointer=0x008bbb58)
        moved = shifted(ilk(), 0x00c8c7a0)
        self.assertEqual(self.sort('T.ILK', ilk(), ilk(**ours), moved), '0')
        self.assertNotEqual(self.sort('T.ILK', ilk(), ilk(**dict(ours, size=8)), moved), '0')          # behind the buffer
        self.assertNotEqual(self.sort('T.ILK', ilk(tag=0x000d000b), ilk(tag=0x000d000b, **ours), shifted(ilk(tag=0x000d000b), 0x00c8c7a0)), '0')     # no record there
        self.assertNotEqual(self.sort('T.ILK', ilk(base=0x6fff0000), ilk(base=0x6fff0000, **ours), shifted(ilk(base=0x6fff0000), 0x00c8c7a0)), '0')
        def twice(second, copy): return ilk()[:0x308] + second + ilk()[0x310:] + copy + bytes(8)
        one, two = struct.pack('<2I', 7, 0x01dd9522), struct.pack('<2I', 8, 0x01dd9522)
        self.assertEqual(self.sort('T.ILK', twice(one, one), twice(two, two)), '0')             # the time at 0x308, copied
        self.assertNotEqual(self.sort('T.ILK', twice(one, one), twice(one, two)), '0')

    def test_link8_ilk_time_across_a_high_word_step(self):
        def ilk(*times, at=(0x30,), base=0x57ff0000):
            d = bytearray(0x340); struct.pack_into('<I', d, 0x2c, base)
            for where, time in zip(at, times): struct.pack_into('<Q', d, where, time)
            return bytes(d)
        step = 0x01dd9523 << 32
        before, after = step - 0x100, step + 0x100                  # 512 ticks apart, the high words one step apart
        for at in (0x30, 0x308):
            self.assertEqual(self.sort('T.ILK', ilk(before, at=(at,)), ilk(after, at=(at,))), '0', hex(at))
        self.assertEqual(self.sort('T.ILK', ilk(before, before, at=(0x308, 0x200)), ilk(after, after, at=(0x308, 0x200))), '0')    # a DLL's copy
        for at in (0x20, 0x38, 0x200, 0x300):                                       # the same pair anywhere else
            self.assertNotEqual(self.sort('T.ILK', ilk(before, at=(at,)), ilk(after, at=(at,))), '0', hex(at))
        self.assertNotEqual(self.sort('T.ILK', ilk(before), ilk(before + (1 << 32))), '0')            # 429 s or more apart
        self.assertNotEqual(self.sort('T.ILK', ilk(before), ilk(after + (16 << 32))), '0')
        self.assertNotEqual(self.sort('T.ILK', ilk(before, base=0x6fff0000), ilk(after, base=0x6fff0000)), '0')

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
        now, old, blank = stamp(11, 49), stamp(9, 0), bytes(4)
        def program(x, at):
            """a program whose resources are two directories, the second below the first, and some code"""
            tree = struct.pack('<IIIHH2I', 0, 0, 0, 0, 1, 1, 0x80000018) + struct.pack('<IIIHH', 0, 0, 0, 0, 0)
            d = bytearray(pe({2: (0x2000, 0x100)}, [(0x2000, 0x200, 0x400)], 0x600)); d[0x400:0x400 + len(tree)] = tree
            d[at:at + 4] = x; return bytes(d)
        for at in (0x404, 0x41c):
            self.assertEqual(r.mask(T, program(now, at), when), program(blank, at), hex(at))
            self.assertEqual(r.mask(T, program(old, at), when), program(old, at))                 # not the last hour
        for at in (0x300, 0x408, 0x440, 0x500):                                  # the headers' padding, another field, code
            self.assertEqual(r.mask(T, program(now, at), when), program(now, at), hex(at))
        for junk in (b'abcd' + now, b'MZ' + now, pe({}, [], 0x200)):
            self.assertEqual(r.mask(T, junk, when), junk)

    def test_pdb_id_only(self):
        def exe(i, age=1, name=b'D:\\t.pdb\0', kind=2, extra=b''):
            record = b'RSDS' + i + struct.pack('<I', age) + name
            d = bytearray(pe({6: (0x2000, 28)}, [(0x2000, 0x200, 0x400)], 0x600))
            d[0x400:0x41c] = struct.pack('<2I2H4I', 0, 0, 0, 0, kind, len(record), 0, 0x440)
            d[0x440:0x440 + len(record)] = record; return bytes(d) + extra
        a, b = bytes(range(16)), bytes(range(16, 32))
        self.assertEqual(r.mask_pdb_id(exe(a)), r.mask_pdb_id(exe(b)))
        self.assertNotEqual(r.mask_pdb_id(exe(a)), r.mask_pdb_id(exe(a, 2)))
        self.assertNotEqual(r.mask_pdb_id(exe(a)), r.mask_pdb_id(exe(a, 1, b'D:\\u.pdb\0')))
        self.assertNotEqual(r.mask_pdb_id(exe(a, kind=4)), r.mask_pdb_id(exe(b, kind=4)))          # no CodeView record there
        more = lambda i: b'RSDS' + i + b'\1\0\0\0D:\\t.pdb\0'
        self.assertNotEqual(r.mask_pdb_id(exe(a, extra=more(a))), r.mask_pdb_id(exe(a, extra=more(b))))      # the same bytes elsewhere
        head = lambda i, age=1: struct.pack('<3I', 0x01312e94, 0x2b369f40, age) + i + b'tail'
        self.assertEqual(r.mask_pdb_id(msf(head(a))), r.mask_pdb_id(msf(head(b))))
        self.assertEqual(r.mask_pdb_id(msf(b'', free=head(a))), r.mask_pdb_id(msf(b'', free=head(b))))
        self.assertNotEqual(r.mask_pdb_id(msf(head(a))), r.mask_pdb_id(msf(head(a, 2))))
        self.assertNotEqual(r.mask_pdb_id(msf(bytes(8) + head(a))), r.mask_pdb_id(msf(bytes(8) + head(b))))      # not on its page's start
        older = lambda i, after=b'/names\0': struct.pack('<3I', 4, 0x2b369f40, 1) + i + struct.pack('<I', 7) + after
        self.assertEqual(r.mask_pdb_id(msf(b'', free=older(a))), r.mask_pdb_id(msf(b'', free=older(b))))
        self.assertNotEqual(r.mask_pdb_id(msf(older(a, b'/other\0'))), r.mask_pdb_id(msf(older(b, b'/other\0'))))
        self.assertNotEqual(r.mask_pdb_id(msf(bytes(8) + older(a))), r.mask_pdb_id(msf(bytes(8) + older(b))))
        for junk in (b'\x7fELF' + head(a), b'Microsoft Linker Database' + bytes(487) + head(a), b'Microsoft C/C++ MSF 7.00' + head(a)):
            self.assertEqual(r.mask_pdb_id(junk), junk)

class Vc7(unittest.TestCase):
    def test_pdb_id_in_objects(self):
        def obj(i, name=b'd:\\vc70.pdb\0', leaf=0x1515, section=b'.debug$T'):
            body = struct.pack('<H', leaf) + i + b'\1\0\0\0' + name
            return coff((section, struct.pack('<IH', 4, len(body)) + body))
        a, b = bytes(range(16)), bytes(range(16, 32))
        self.assertEqual(r.mask_pdb_id(obj(a)), r.mask_pdb_id(obj(b)))
        self.assertNotEqual(r.mask_pdb_id(obj(a)), r.mask_pdb_id(obj(a, b'd:\\vc71.pdb\0')))
        self.assertNotEqual(r.mask_pdb_id(obj(a, leaf=0x1516)), r.mask_pdb_id(obj(b, leaf=0x1516)))
        self.assertNotEqual(r.mask_pdb_id(obj(a, section=b'.text')), r.mask_pdb_id(obj(b, section=b'.text')))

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

    def linked(self, name, fill=b'', leaf=0x1101, more=b''):
        """a 7.00 program database with one module, whose stream starts with an S_OBJNAME record"""
        body = struct.pack('<HI', leaf, 0) + name + b'\0'
        body += fill or bytes(-(len(body) + 2) % 4)
        module = bytearray(64) ; struct.pack_into('<H', module, 34, 4)
        module += b't.res\0t.res\0'; module += bytes(-len(module) % 4)
        dbi = bytearray(64); struct.pack_into('<I', dbi, 0, 0xffffffff); struct.pack_into('<I', dbi, 24, len(module))
        return msf(b'', b'', b'', bytes(dbi + module), struct.pack('<IH', 4, len(body)) + body + more)

    def test_link_temp_names(self):
        t = Spec('link-temp-names')
        same = lambda a, b: self.assertEqual(r.mask(t, a), r.mask(t, b))
        differ = lambda a, b: self.assertNotEqual(r.mask(t, a), r.mask(t, b))
        pdb = self.linked
        same(pdb(b'D:\\lnka7c.tmp'), pdb(b'D:\\lnk1001.tmp'))               # a shorter number takes up more fill
        differ(pdb(b'D:\\lnka7c.tmp'), pdb(b'E:\\lnk1001.tmp'))
        differ(pdb(b'D:\\lnk1.tmp'), pdb(b'D:\\LNK2.TMP'))                    # LINK spells its own in small letters
        differ(pdb(b'D:\\lnk1.tmp', leaf=0x1102), pdb(b'D:\\lnk2.tmp', leaf=0x1102))      # another record
        differ(pdb(b'D:\\a\\lnk1.tmp'), pdb(b'D:\\a\\lnk2.tmp'))               # not a name LINK makes
        ilk = lambda name, after=0x0040d8f0, at=64: (b'Microsoft Linker Database\n'.ljust(at, b'\0') + name.ljust(16, b'\0')
                                                     + struct.pack('<I', after))
        same(ilk(b'D:\\lnk1841.tmp'), ilk(b'D:\\lnk18ed.tmp'))
        same(ilk(b'D:\\lnke2f.tmp'), ilk(b'D:\\lnk1013.tmp'))
        differ(ilk(b'D:\\lnk1.tmp', after=7), ilk(b'D:\\lnk2.tmp', after=7))          # no pointer into LINK behind it
        differ(ilk(b'D:\\lnk1.tmp', at=65), ilk(b'D:\\lnk2.tmp', at=65))              # not on a word

    def test_link_temp_name_in_utf16_in_the_ilk(self):
        t = Spec('link-temp-names')
        def ilk(name, after=0x0040cdb8, at=64, head=b'Microsoft Linker Database\n'):
            text = name.encode('utf-16le') + bytes(2)
            return head.ljust(at, b'\0') + text + bytes(-(at + len(text)) % 4) + struct.pack('<I', after)
        self.assertEqual(r.mask(t, ilk('D:\\lnkf753.tmp')), r.mask(t, ilk('D:\\lnk1001.tmp')))
        for other in (dict(after=7), dict(at=66), dict(head=b'MZ')):             # no pointer behind it, not on a word, another file
            self.assertNotEqual(r.mask(t, ilk('D:\\lnk1.tmp', **other)), r.mask(t, ilk('D:\\lnk2.tmp', **other)), other)
        self.assertNotEqual(r.mask(t, ilk('D:\\lnk1.tmp')), r.mask(t, ilk('E:\\lnk1.tmp')))

    def test_link_temp_names_elsewhere_still_differ(self):
        t = Spec('link-temp-names')
        differ = lambda a, b: self.assertNotEqual(r.mask(t, a), r.mask(t, b))
        for head in (b'', b'MZ', b'\x4c\x01', b'Microsoft C/C++ program database 2.00\r\n'):
            differ(head + b'D:\\lnk1.tmp\0', head + b'D:\\LNK2.TMP\0')
            differ(head + b'D:\\lnk45c0.tmp\0', head + b'D:\\lnk1000.tmp\0')
        # in a program database, but not where the name of a module is
        differ(self.linked(b'D:\\m0.obj', more=b'D:\\lnk1.tmp\0'), self.linked(b'D:\\m0.obj', more=b'D:\\lnk2.tmp\0'))

    def test_link_temp_file_names(self):
        t = Spec('link-temp-names')
        self.assertEqual(r.plain_names(t, {'LNK7A0.TMP': 1, 'T.EXE': 2}), r.plain_names(t, {'LNK1000.TMP': 1, 'T.EXE': 2}))
        self.assertNotEqual(r.plain_names(t, {'LNK1.TMP': 1}), r.plain_names(t, {'LNK1.TMP': 1, 'LNK2.TMP': 1}))     # two are not one
        self.assertEqual(r.plain_names(t, {'LNK1.TMP': b'a', 'LNK2.TMP': b'b'}), r.plain_names(t, {'LNK9.TMP': b'b', 'LNK8.TMP': b'a'}))
        for name in ('XLNK1.TMP', 'LNK1.TMPX', 'LNK12345.TMP'):
            self.assertEqual(r.plain_names(t, {name: 1}), {name: 1})
        self.assertEqual(r.plain_names(Spec(), {'LNK1.TMP': 1}), {'LNK1.TMP': 1})

    def test_pdb_unset_fields_only(self):
        t = Spec('pdb-unset')
        def pdb(junk=0, thunks=0, field=1, name=b'ab', flag=0):
            j = bytes([junk])
            contribution = struct.pack('<H', 1) + j * 2 + struct.pack('<IIIH', field, 2, 3, 4) + j * 2 + bytes(8)
            module = bytes(4) + contribution + bytes(20) + j * 4 + bytes(8) + b'a\0b\0'
            dbi = struct.pack('<IIIHHHHHHII', 0xffffffff, 0, 0, 0, 0, 3 + 1, 0, 4 + 1, 0, len(module), 32).ljust(64, b'\0')
            dbi += module + struct.pack('<I', 0) + contribution
            publics = struct.pack('<IIII', 0, 0, thunks, 0) + struct.pack('<H', 1) + j * 2 + j * 4 + j * 4
            record = struct.pack('<HIIH', 0x110e, flag, 0, 1) + name + b'\0' + j * 3
            return msf(b'', b'', b'', dbi, publics, struct.pack('<H', len(record)) + record)
        self.assertEqual(r.mask(t, pdb(0)), r.mask(t, pdb(9)))
        self.assertNotEqual(r.mask(t, pdb(0)), r.mask(t, pdb(9, field=2)))              # a section contribution's own field
        self.assertNotEqual(r.mask(t, pdb(0)), r.mask(t, pdb(0, name=b'ac')))           # a public symbol's name
        self.assertNotEqual(r.mask(t, pdb(0)), r.mask(t, pdb(0, flag=1)))
        self.assertNotEqual(r.mask(t, pdb(0, thunks=2)), r.mask(t, pdb(9, thunks=2)))   # with thunks the table's place counts

    def test_pch_masks(self):
        front = b'VCPCH0' + bytes(range(90))
        self.assertEqual(r.mask_pch(front + b'\1' * 50), r.mask_pch(front + b'\2' * 50))                 # memory
        self.assertNotEqual(r.mask_pch(front + b'\1' * 50), r.mask_pch(front + b'\1' * 5000))            # its size
        self.assertNotEqual(r.mask_pch(front + b'\1' * 50), r.mask_pch(front[:0x40] + b'\0' + front[0x41:] + b'\1' * 50))
        def symbols(sig, fill, name=b'D:\\all.obj\0', tail=b'\x38\0\x16\x11'):
            body = b'\x01\x11' + sig + name + fill
            record = struct.pack('<H', len(body)) + body + tail
            return coff((b'.debug$S', struct.pack('<3I', 4, 0xf1, len(record)) + record))
        self.assertEqual(r.mask_pch(symbols(b'abcd', b'\x10')), r.mask_pch(symbols(b'wxyz', b'\0')))
        self.assertNotEqual(r.mask_pch(symbols(b'abcd', b'\0')), r.mask_pch(symbols(b'abcd', b'\0', b'D:\\alm.obj\0')))
        self.assertNotEqual(r.mask_pch(symbols(b'abcd', b'\0')), r.mask_pch(symbols(b'abcd', b'\0', tail=b'\x39\0\x16\x11')))
        for version in (1, 2):
            old = lambda sig, n=b'\x08': coff((b'.debug$S', struct.pack('<I', version) + b'\x0f\0\x09\0' + sig + n + b'D:\\t.obj' + b'8'))
            self.assertEqual(r.mask_pch(old(b'abcd')), r.mask_pch(old(b'wxyz')))
            self.assertNotEqual(r.mask_pch(old(b'abcd')), r.mask_pch(old(b'abcd', b'\x09')))
        uses = lambda sig, n=7: coff((b'.debug$T', struct.pack('<IHHII', 4, 22, 0x1509, 0x1000, n) + sig + b'D:\\a.obj\0'))
        self.assertEqual(r.mask_pch(uses(b'abcd')), r.mask_pch(uses(b'wxyz')))
        self.assertNotEqual(r.mask_pch(uses(b'abcd')), r.mask_pch(uses(b'abcd', 8)))
        makes = lambda sig: coff((b'.debug$P', struct.pack('<IHH2sHH', 4, 4, 0x1001, b'ab', 6, 0x14) + sig))
        self.assertEqual(r.mask_pch(makes(b'abcd')), r.mask_pch(makes(b'wxyz')))

    def test_pch_signature_only_in_its_record(self):
        shown = [bytes.fromhex('B806001400C3909090'), bytes.fromhex('B806001400C3CCCCCC')]
        self.assertNotEqual(*(r.mask_pch(coff((b'.text', x))) for x in shown))
        self.assertNotEqual(*(r.mask_pch(b'\x4c\x01' + bytes(18) + x) for x in shown))             # in no section at all
        # the same bytes elsewhere: code, a symbol record, inside another record of the types, past the end of the records
        end = lambda sig: b'\x06\0\x14\0' + sig
        inside = lambda sig: struct.pack('<IHH', 4, 10, 0x1001) + end(sig)
        for section, make in ((b'.text', end), (b'.debug$S', lambda sig: struct.pack('<I', 2) + end(sig)),
                              (b'.debug$P', inside), (b'.debug$T', inside), (b'.debug$T', lambda sig: bytes(8) + end(sig))):
            self.assertNotEqual(r.mask_pch(coff((section, make(b'abcd')))), r.mask_pch(coff((section, make(b'wxyz')))), section)
        name = lambda sig: b'\x10\0\x09\0' + sig + b'\x08D:\\t.obj'
        self.assertNotEqual(r.mask_pch(coff((b'.data', name(b'abcd')))), r.mask_pch(coff((b'.data', name(b'wxyz')))))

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
            for name in ('T.EXE', 'T.PDB', 'T.ILK', 'T.LIB'): open(f'{keep}/original/0001/{name}', 'w').close()
            line = lambda what: f'  0001/T.EXE: sizes 1/1\n0001 [/OUT:t.exe /DEBUG] differs in {what}: LINK : text\n'
            self.assertTrue(regress.only_padding(line('T.EXE, T.PDB'), 1, keep))
            self.assertTrue(regress.only_padding(line('T.ILK, T.PDB'), 1, keep))
            for what in ('exit code 0/232', 'console output', 'T.EXE, exit code 0/1', 'EXTRA.ILK', 'EXTRA.EXE', 'T.LIB'):
                self.assertFalse(regress.only_padding(line(what), 1, keep), what)
            self.assertFalse(regress.only_padding(line('T.EXE'), 2, keep), 'a differing job with no line')
            open(f'{keep}/original/0001/T.ILK', 'w').close()         # linkdiff.py sorts an .ILK too
            self.assertTrue(regress.only_padding(line('T.ILK, T.PDB'), 1, keep))
    def test_changed_job_command_gets_a_new_folder(self):
        a, b = ({'make': ['gen.py', '{jobs}', '--seed', s]} for s in ('11', '9090'))
        self.assertNotEqual(regress.jobs_dir('x', a, '/r')[0], regress.jobs_dir('x', b, '/r')[0])
        self.assertIn(regress.jobs_dir('x', a, '/r')[0], regress.jobs_dir('x', a, '/r')[1])
    def test_example_trains_on_other_jobs(self):
        with open(ROOT + '/tools/checks/example.json') as f: cfg = json.load(f)
        for c in cfg['checks']:
            if 'train' in c: self.assertNotEqual(c['train'], {'make': c['make']}, c['name'])

class Regress(unittest.TestCase):
    """regress.check with the real linkdiff.py on real files; only the build and verify are stood in for"""
    def check(self, pairs):
        """pairs: {job: (the original's .ILK, ours)}"""
        real = regress.run; info = {}
        def run(cmd):
            if 'build' in cmd: return 0, '', ''
            if 'verify' in cmd:
                keep = cmd[cmd.index('--keep') + 1]; lines = ''
                for job, sides in pairs.items():
                    for side, data in zip(('original', 'native'), sides):
                        os.makedirs(f'{keep}/{side}/{job}')
                        with open(f'{keep}/{side}/{job}/T.ILK', 'wb') as f: f.write(data)
                    lines += f'{job} [/DEBUG] differs in T.ILK: \n'
                return 1, lines + str({'same': 1, 'DIFFERENT': len(pairs)}) + '\n', ''
            return real(cmd[:cmd.index('tools/checks/linkdiff.py') + 2])          # no original here to run again
        with tempfile.TemporaryDirectory() as jobs, unittest.mock.patch.object(regress, 'run', run), unittest.mock.patch('sys.stdout'):
            open(jobs + '/0001', 'w').close()
            why = regress.check({'name': 'x', 'tool': 'x', 'install': jobs, 'jobs': jobs, 'allow': 'linkdiff'}, jobs, info=info)
        return why, info

    def test_an_ilk_word_that_only_looks_like_an_address_fails_the_check(self):
        word = lambda v: struct.pack('<2I', v, 7)
        why, info = self.check({'0001': (word(0x500000), word(0x400000))})           # the review's case
        self.assertIsNotNone(why)
        self.assertIn('0001', why); self.assertIn('T.ILK', why)
        self.assertNotIn('differ only in unset bytes', info['counts'])

    def test_links_that_differ_only_in_unset_bytes_are_counted_and_named(self):
        pointer = lambda v: struct.pack('<I', v) + b'name\0\0\0\0'
        why, info = self.check({'0003': (pointer(0x00a10098), pointer(0))})           # left before a name (linkdiff.py)
        self.assertIsNone(why, why)
        self.assertEqual(info['counts'], {'same': 1, 'differ only in unset bytes': 1})
        self.assertIn("links that differ only in unset bytes: 1 {'0003': ['T.ILK']}", info['log'][-1])

    def test_a_difference_linkdiff_does_not_see_fails_the_check(self):
        why, info = self.check({'0001': (b'the same bytes', b'the same bytes')})       # verify's masks told the two apart
        self.assertIsNotNone(why)
        self.assertIn('0001/T.ILK', why)
        self.assertNotIn('differ only in unset bytes', info['counts'])

class HeapRuns(unittest.TestCase):
    def test_a_heap_run_of_another_size_is_run_again(self):
        sys.path.insert(0, ROOT + '/tools/checks'); import linkdiff
        with tempfile.TemporaryDirectory() as tmp:
            keep, d = tmp + '/keep', tmp + '/d'
            os.makedirs(keep + '/original/0001'); os.mkdir(d)
            with open(keep + '/original/0001/t.ilk', 'wb') as f: f.write(bytes(8))
            calls = []
            def link(name, env, short):
                calls.append(name)                                  # a temporary name with a digit fewer: a shorter file
                with open(d + '/t.ilk', 'wb') as f: f.write(bytes(4 if len(calls) <= short else 8))
            linkdiff.heap_runs(keep, {}, d, ['0001'], lambda n, e: link(n, e, 2))
            for label, _ in linkdiff.HEAP_RUNS:
                self.assertEqual(os.path.getsize(f'{keep}/heap/{label}/0001/T.ILK'), 8, label)
            del calls[:]
            linkdiff.heap_runs(keep, {}, d, ['0001'], lambda n, e: link(n, e, 10 ** 6))        # never that size: it gives up
            self.assertLessEqual(len(calls), 8 * len(linkdiff.HEAP_RUNS))

class Relink(unittest.TestCase):
    """tools/checks/relink.py itself, with a linker made of a few lines standing in for both sides"""
    def relink(self, ours_ilk=7, incremental=True, args='/DEBUG m0.obj'):
        sys.path.insert(0, ROOT + '/tools/checks')
        real = subprocess.run
        def link(folder, ilk):
            with open(folder + '/m0.obj', 'rb') as f: obj = f.read()
            how = b'inc ' if incremental in (True, obj) and os.path.exists(folder + '/T.ILK') else b'full '
            for name, data in (('T.EXE', how + obj), ('T.ILK', struct.pack('<2I', ilk, 1)), ('T.PDB', b'same')):
                with open(f'{folder}/{name}', 'wb') as f: f.write(data)
            return subprocess.CompletedProcess([], 0, b'', b'')
        def run(cmd, *a, **k):
            return link(k['cwd'], ours_ilk) if cmd[0] == 'native' else real(cmd, *a, **k)
        def prefix(t, install, out):
            os.makedirs(out + '/d'); return {}, out + '/d'
        class Tool(Spec):
            def __init__(self, *a): super().__init__()
            def install(self, path): return path
        with tempfile.TemporaryDirectory() as tmp:
            for k in range(2):
                os.makedirs(f'{tmp}/jobs/{k}')
                with open(f'{tmp}/jobs/{k}/ARGS', 'w') as f: f.write(args)
                with open(f'{tmp}/jobs/{k}/m0.obj', 'wb') as f: f.write(b'object %d' % k)
            fakes = dict(Tool=Tool, wine_prefix=prefix, run_wine=lambda t, env, d, args: link(d, 7),
                         native_env=lambda t, out, **e: (['native'], {}), drop_native_prefix=lambda *a: None,
                         console=lambda t, s: s)
            with unittest.mock.patch.multiple(r, **fakes), unittest.mock.patch.object(subprocess, 'run', run), \
                 unittest.mock.patch.object(sys, 'argv', ['relink.py', 'spec', tmp, f'{tmp}/jobs', f'{tmp}/keep']), \
                 unittest.mock.patch('sys.stdout'):
                try: runpy.run_path(ROOT + '/tools/checks/relink.py', run_name='__main__')
                except SystemExit as e: return 1 if isinstance(e.code, str) else int(e.code or 0)   # a message exits 1
            return 0
    def test_relink_passes_when_all_is_well(self):
        self.assertEqual(self.relink(), 0)
    def test_relink_fails_on_what_linkdiff_cannot_explain(self):
        self.assertEqual(self.relink(ours_ilk=8), 1)
    def test_relink_fails_without_incremental_links(self):
        self.assertEqual(self.relink(incremental=False), 1)
        self.assertEqual(self.relink(args='m0.obj'), 1)             # no job has anything to relink
    def test_relink_fails_when_one_link_was_not_incremental(self):
        self.assertEqual(self.relink(incremental=b'object 1'), 1)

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

class Memory(unittest.TestCase):
    def test_win32_tools_get_blocks_on_64kb_boundaries(self):
        if not shutil.which('gcc'): self.skipTest('no gcc')
        out = valloc_probe('''
    uint32_t brk = 0x1000000, k, size[3] = {0x4100, 0x1000, 0x5000}; int windows[2] = {1, 0};
    for (k = 0; k < 6; k++) { if (k == 3) brk = 0x1000000; printf("%x ", (unsigned)valloc_for(&brk, size[k % 3], 0x2000000, windows[k / 3])); }
    brk = 0x1000018; printf("%x ", (unsigned)valloc_for(&brk, 0x10, 0x2000000, 0)); printf("%x ", (unsigned)brk);
    brk = 0x1ff1000; printf("%x ", (unsigned)valloc_for(&brk, 0x1000, 0x2000000, 1)); printf("%x ", (unsigned)brk);
    /* a size that rounds up to nothing, and a break that the rounding would carry past the top */
    brk = 0x1000000; printf("%x ", (unsigned)valloc_for(&brk, 0xfffff001u, 0x2000000, 1)); printf("%x ", (unsigned)valloc_for(&brk, 0xffffffffu, 0x2000000, 0));
    printf("%x ", (unsigned)brk);
    brk = 0xffff8000u; printf("%x ", (unsigned)valloc_for(&brk, 0x1000, 0xfffff000u, 1)); printf("%x", (unsigned)brk);''')
        self.assertEqual(out[:3], ['1000000', '1010000', '1020000'])          # Windows
        self.assertEqual(out[3:6], ['1000000', '1005000', '1006000'])         # the DOS extender's pages
        self.assertEqual(out[6:8], ['1000018', '1001018'])                    # where the heap ended, as before
        self.assertEqual(out[8:10], ['0', '1ff1000'])                          # no room: nothing moves
        self.assertEqual(out[10:13], ['0', '0', '1000000'])
        self.assertEqual(out[13:], ['0', 'ffff8000'])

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

def build_bases():
    """build.sh run with stand-ins for python3 and the compiler: {pass: the address it asks the lifter to use}"""
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(d + '/bin'); os.makedirs(d + '/tools/BIN')
        stubs = {'python3': '#!/bin/sh\ncase "$*" in *--overlay*|*gen_tables*) ;; recomp/gen32.py*) echo "$(basename "$2" .EXE) ${GEN_BASE:-none}" >> "$LOG"; : > "$3" ;; *) exit 1 ;; esac\n',
                 'gcc': '#!/bin/sh\nexit 0\n'}
        for name, text in stubs.items():
            with open(f'{d}/bin/{name}', 'w') as f: f.write(text)
            os.chmod(f'{d}/bin/{name}', 0o755)
        env = {'PATH': d + '/bin:/usr/bin:/bin', 'TOOLSET': d + '/tools', 'BUILD': d + '/out', 'UC': d, 'LOG': d + '/log', 'NO_CCACHE': '1', 'Q23C': d + '/none'}
        subprocess.run(['sh', ROOT + '/build.sh', 'linux-x86'], env=env, capture_output=True, check=True)
        with open(d + '/log') as f: return dict(line.split() for line in f)

class Loader(unittest.TestCase):
    def test_a_heap_block_size_cannot_wrap(self):
        if not shutil.which('gcc'): self.skipTest('no gcc')
        out = valloc_probe('''
    printf("%x %x %x %x", block_fits(0x1000, 0x100, 0x2000), block_fits(0x1000, 0x1000, 0x2000),
           block_fits(0x1000, 0xfffffff0u, 0x2000), block_fits(0xfffff000u, 0x1000, 0xfffff800u));''')
        self.assertEqual(out, ['1', '0', '0', '0'])
    def test_vc15_front_ends_sit_where_the_original_has_them(self):
        """the addresses the original wrote into objects: 000C8EA0 from the stack, 000A0145 from the image"""
        bases = build_bases()                                                   # what build.sh makes the lifted C for
        base = int(bases['C13216'], 16)
        self.assertEqual({n: b for n, b in bases.items() if b != 'none'}, {'C13216': bases['C13216'], 'C1XX3216': bases['C13216']})
        self.assertEqual(0x000a0145 - 0x52145 + 0x10000, base)
        if not shutil.which('gcc'): self.skipTest('no gcc')
        main = ('#include <stdio.h>\n#include "passlayout.h"\nint main(void){'
                'printf("%x %x %x %x %x %x", pass_base("C13216"), pass_base("C1XX3216"), pass_base("C23216"), pass_base("CL"),'
                'pass_stack(pass_base("C13216"), 0x63000, 0x8000), pass_stack(pass_base("C1XX3216"), 0x99000, 0x8000));return 0;}\n')
        with tempfile.TemporaryDirectory() as d:
            with open(f'{d}/t.c', 'w') as f: f.write(main)
            subprocess.run(['gcc', '-I', ROOT + '/native', f'{d}/t.c', '-o', f'{d}/t'], check=True)
            out = subprocess.run([f'{d}/t'], capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, '5e000 5e000 0 0 c9000 ff000')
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

class Midl(unittest.TestCase):
    """MIDL 3.01: the creation date mask and the word sort its symbol tables need"""
    def test_midl_date_only(self):
        ran = 1_800_000_000
        date = lambda t: __import__('time').strftime('%a %b %d %H:%M:%S %Y', __import__('time').localtime(t)).encode()
        def text(a, b, version=b'3.01.75', note=b'Sat Dec 26 12:00:00 2026'):
            return (b'/* File created by MIDL compiler version ' + version + b' */\r\n/* at ' + a + b'\r\n */\r\n'
                    b'/****\r\n * Generated header\r\n * at ' + b + b'\r\n ****/\r\nconst char *s = "at ' + note + b'";\r\n')
        t = Spec('midl-date')
        fixed = b'Tue Dec 22 04:53:20 1992'
        self.assertEqual(r.mask(t, text(fixed, fixed), ran), r.mask(t, text(date(ran - 5), date(ran - 5)), ran))
        self.assertNotEqual(r.mask(Spec(), text(fixed, fixed), ran), r.mask(Spec(), text(date(ran), date(ran)), ran))
        for other in (b'Mon Jan 02 10:00:00 2006', b'not a date at all, here.'):      # neither the fixed time nor the run's
            self.assertNotEqual(r.mask(t, text(other, fixed), ran), r.mask(t, text(fixed, fixed), ran), other)
        self.assertNotEqual(r.mask(t, text(fixed, fixed, version=b'3.01.76'), ran), r.mask(t, text(fixed, fixed), ran))
        self.assertNotEqual(r.mask(t, text(fixed, fixed, note=fixed), ran), r.mask(t, text(fixed, fixed), ran))

    def test_word_sort_as_windows(self):
        with open(ROOT + '/native/modules.c') as f: source = f.read()
        start = source.index('static uint32_t word_sort'); body = source[start:source.index('\n}\n', start) + 3]
        pairs = [('I159', 'error_status_t', 3), ('Eq1', 'Eq1_v0', 1), ('__MIDL_I1_0001', 'Eq1', 1), ('a_b', 'a1', 1),
                 ('a1', 'ab', 1), ('abc', 'ABD', 1), ('abc', 'Abc', 1), ('Abc', 'abc', 3), ('h', 'h', 2)]
        calls = ''.join(f'  if (word_sort((const uint8_t *)"{a}", {len(a)}, (const uint8_t *)"{b}", {len(b)}) != {want}) return {k + 1};\n'
                        for k, (a, b, want) in enumerate(pairs))
        with tempfile.TemporaryDirectory() as d:
            with open(d + '/w.c', 'w') as f: f.write('#include <ctype.h>\n#include <stdint.h>\n' + body + 'int main(void) {\n' + calls + '  return 0;\n}\n')
            subprocess.run(['gcc', '-o', d + '/w', d + '/w.c'], check=True)
            self.assertEqual(subprocess.run([d + '/w']).returncode, 0, 'the number of the first wrong pair')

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

class Stamps(unittest.TestCase):
    """the results file behind the README status table"""
    def test_runtime_hash_follows_content_not_line_endings(self):
        import results
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(d + '/native')
            def put(data):
                with open(d + '/native/host.c', 'wb') as f: f.write(data)
                return results.runtime_hash(d)
            self.assertEqual(put(b'a\nb\n'), put(b'a\r\nb\r\n'))
            self.assertNotEqual(put(b'a\n'), put(b'b\n'))

    def test_a_failed_full_run_removes_the_stamp(self):
        import results
        with tempfile.TemporaryDirectory() as d:
            path = d + '/results.json'
            results.store(path, 'x', 'linux-x64', {'runtime': 'r', 'date': '2026-01-01', 'commit': 'c', 'jobs': '1 same'})
            self.assertIn('x', results.load(path))
            results.store(path, 'x', 'linux-x64', None)
            self.assertEqual(results.load(path), {})

    def test_only_a_stamp_of_the_current_code_counts(self):
        import status_table
        found = {'linux-x64': {'runtime': 'old', 'date': '2026-01-01'}}
        self.assertIsNone(status_table.current(found, 'linux', 'new'))
        self.assertTrue(status_table.current(found, 'linux', 'old'))
        self.assertIsNone(status_table.current(found, 'windows', 'old'))

class HostKeys(unittest.TestCase):
    """the spec keys that change the host's answers for one tool: default off, one -D each, wrong types refused"""
    def test_a_spec_without_the_keys_gets_no_flag(self):
        specs = sorted(glob.glob(ROOT + '/tools/*.json'))
        self.assertTrue(specs)
        for path in specs:
            spec = json.load(open(path))
            if not set(spec) & set(r.HOST_KEYS): self.assertEqual(r.host_flags(spec), [], path)
    def test_each_key_is_one_define(self):
        spec = {'kind': 'pe32', 'reloc_triples': True, 'caller_cleans_imports': True, 'ntdll_crt': True, 'startupinfo_size': 60}
        self.assertEqual(r.host_flags(spec), ['-DHOST_RELOC_TRIPLES', '-DHOST_CALLER_CLEANS', '-DHOST_NTDLL_CRT',
                                              '-DHOST_STARTUPINFO_SIZE=60'])
    def test_false_is_the_same_as_absent(self):
        self.assertEqual(r.host_flags({'kind': 'pe32', 'reloc_triples': False, 'ntdll_crt': False}), [])
    def test_wrong_values_are_refused(self):
        for bad in ({'ntdll_crt': 1}, {'reloc_triples': 'yes'}, {'startupinfo_size': True}, {'startupinfo_size': 0},
                    {'startupinfo_size': 62}, {'startupinfo_size': 8192}, {'startupinfo_size': '60'}, {'startupinfo_size': 60.0}):
            with self.assertRaises(SystemExit, msg=bad): r.host_flags(dict(bad, kind='pe32'))
    def test_a_dos_tool_has_no_such_keys(self):
        with self.assertRaises(SystemExit): r.host_flags({'kind': 'dos16', 'ntdll_crt': True})
    def test_the_flags_reach_the_build(self):
        spec = {'cflags': ['-DMASK=0xfffffffu'], 'kind': 'pe32', 'startupinfo_size': 60}
        class T: pass
        t = T(); t.spec, t.target = spec, 'linux-x64'
        self.assertEqual(r.cflags_for(t), ['-DMASK=0xfffffffu', '-DHOST_STARTUPINFO_SIZE=60'])
        del spec['startupinfo_size']
        self.assertEqual(r.cflags_for(t), ['-DMASK=0xfffffffu'])
    def test_every_define_is_used_by_the_host(self):
        host = open(ROOT + '/native/pass.c').read() + open(ROOT + '/native/modules.c').read()
        for key, (_, define) in r.HOST_KEYS.items():
            self.assertIn(f'#ifdef {define}', host, key)
            self.assertIn(f'spec key {key}', host, key)

if __name__ == '__main__': unittest.main()
