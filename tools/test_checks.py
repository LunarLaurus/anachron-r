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

class Flags(unittest.TestCase):
    def test_32_bit_builds_get_the_ilk_window(self):
        class T: spec = {'cflags': ['-DMASK=0x7fffffffu', '-DFASTMEM']}; target = 'windows-x86'
        self.assertEqual(r.cflags_for(T), ['-DMASK=0xfffffffu', '-DFASTMEM', '-DILK_WINDOW'])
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

if __name__ == '__main__': unittest.main()
