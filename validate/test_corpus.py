#!/usr/bin/env python3
"""Checks on the test corpus that need no vendor software: program headers, families, quirk names, file names, the
link and regression manifests, and the shared programs built with host gcc (the same check as validate/programs/check.sh).
usage: python -I validate/test_corpus.py   (from the repository root)"""
import glob, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'jobs'))
import program_jobs as pj
import corpus_jobs as cj

PROGRAMS = os.path.join(HERE, 'programs')
GCC_NEEDS = ('c89', 'c89-msext', 'cxx-early', 'cxx98')      # built by programs/check.sh; c89-msext with msext.h
KNOWN_NEEDS = GCC_NEEDS + ('c89-msasm',)                    # the last needs the original compilers
WIDTHS = {'16', '32'}

def gcc_flag():
    """-m32 when the host can build 32-bit programs (the CI step installs gcc-multilib), else None"""
    t = tempfile.mkdtemp()
    try:
        with open(t + '/t.c', 'w') as f: f.write('int main(void){return 0;}\n')
        return '-m32' if subprocess.run(['gcc', '-m32', '-o', t + '/t', t + '/t.c'], capture_output=True).returncode == 0 else None
    finally:
        shutil.rmtree(t, ignore_errors=True)

M32 = gcc_flag()

def main_file(folder):
    for name in ('main.c', 'main.cpp'):
        if os.path.exists(os.path.join(folder, name)): return os.path.join(folder, name)
    return None

def slurp(path):
    with open(path, newline='') as f: return f.read()

def read(path, mode='r'):
    with open(path, mode, **({} if 'b' in mode else {'encoding': 'utf-8', 'errors': 'replace'})) as f:
        return f.read()

def header(path):
    text = read(path)
    need = re.search(r'needs:\s*(\S+)', text); bits = re.search(r'bits:\s*([0-9 ]+)', text)
    return (need.group(1) if need else None, bits.group(1).split() if bits else None)

def manifest(folder):
    """the keys of a case.txt: key -> value (only the first line of each key)"""
    out = {}
    for line in read(os.path.join(folder, 'case.txt')).splitlines(True):
        if ':' in line and not line.startswith(' '):
            k, v = line.split(':', 1); out.setdefault(k.strip(), v.strip())
    return out

def program_folders():
    return sorted(f for f in glob.glob(PROGRAMS + '/*/*/'))

def trees():
    """every folder of the corpus that has a manifest or a main file"""
    for t in ('regress', 'link'):
        for f in sorted(glob.glob(os.path.join(HERE, t, '*/'))): yield t, f

def corpus_files():
    for t in ('programs', 'regress', 'link', 'asm'):
        for dirpath, _, files in os.walk(os.path.join(HERE, t)):
            for f in files: yield os.path.join(dirpath, f)

class Headers(unittest.TestCase):
    def test_program_headers_are_valid(self):
        for folder in program_folders():
            main = main_file(folder)
            self.assertIsNotNone(main, folder)
            need, bits = header(main)
            self.assertIn(need, KNOWN_NEEDS, folder)
            self.assertTrue(bits and set(bits) <= WIDTHS and bits, folder)

    def test_asm_headers_are_valid(self):
        for f in sorted(glob.glob(os.path.join(HERE, 'asm', '*', '*.asm'))):
            text = read(f)
            self.assertIn('; needs: asm', text, f)
            self.assertRegex(text, r'; bits: [0-9 ]+', f)
            self.assertRegex(text, r'; takes: ', f)

    def test_manifests_are_valid(self):
        for t, folder in trees():
            m = manifest(folder)
            self.assertIn('needs', m, folder)
            if t == 'regress':
                self.assertIn('quirk', m, folder); self.assertIn('family', m, folder); self.assertIn('host', m, folder)
            else:
                self.assertIn(m.get('host'), ('yes', 'no', 'error'), folder)

class Families(unittest.TestCase):
    def test_16_bit_families_exist(self):
        for fam in ('msc6', 'msc7', 'vc15'):
            self.assertIn(fam, pj.FAMILIES)
            self.assertEqual(pj.BITS.get(fam), 16, fam)

    def test_every_tag_is_taken_by_a_family(self):
        taken = set()
        for needs, _, _ in pj.FAMILIES.values(): taken |= set(needs)
        for tag in KNOWN_NEEDS: self.assertIn(tag, taken, tag)

    def test_every_family_yields_jobs_and_the_base_corpus(self):
        for fam in pj.FAMILIES:
            out = tempfile.mkdtemp()
            try:
                with mock.patch.object(sys, 'argv', ['program_jobs.py', out, fam]):
                    pj.main()
                jobs = os.listdir(out)
                self.assertTrue(jobs, fam)
                needs, c, cxx = pj.FAMILIES[fam]
                base = list(pj.programs(('c89',), pj.BITS.get(fam, 32)))
                self.assertTrue(base, fam + ' has no base C programs')
                expected = 0
                for _, _, sources in pj.programs(needs, pj.BITS.get(fam, 32)):
                    opts = cxx if sources[0].endswith('.cpp') else c
                    expected += 0 if opts is None else len(opts)
                self.assertEqual(len(os.listdir(out)), expected, fam)
            finally:
                shutil.rmtree(out, ignore_errors=True)

class Quirks(unittest.TestCase):
    def test_regression_names_a_quirk_in_the_quirks_page(self):
        text = read(os.path.join(ROOT, 'docs', 'quirks.md'))
        for t, folder in trees():
            if t != 'regress': continue
            self.assertIn(manifest(folder)['quirk'], text, folder)

class FileNames(unittest.TestCase):
    def test_8_3_names_and_no_em_dash(self):
        for f in corpus_files():
            base = os.path.basename(f)
            stem, _, ext = base.rpartition('.') if '.' in base else (base, '', '')
            if base.endswith(('.h', '.c', '.cpp', '.asm', '.rc', '.def', '.txt')) or '.' in base:
                self.assertLessEqual(len(stem), 8, f); self.assertLessEqual(len(ext), 3, f)
            self.assertNotIn('\u2014', read(f), f)
        for doc in (os.path.join(ROOT, 'docs', 'corpus.md'), os.path.join(HERE, 'test_corpus.py')):
            if os.path.exists(doc):
                self.assertNotIn('\u2014', read(doc), doc)

def build(sources, out, flags, m32):
    """compile each .c or .cpp, archive any 'archive:' members, link the sources given; returns the link's return code"""
    return subprocess.run(['gcc'] + ([m32] if m32 else []) + flags + ['-o', out] + sources, capture_output=True)

@unittest.skipIf(M32 is None, 'the host cannot build 32-bit programs with gcc (CI installs gcc-multilib)')
class GccPrograms(unittest.TestCase):
    def test_gcc_dialect_programs_match_expected(self):
        bad, n = [], 0
        for folder in program_folders():
            need, _ = header(main_file(folder))
            if need not in GCC_NEEDS: continue
            n += 1
            self.assertTrue(os.path.exists(folder + 'expected.txt'), folder + ' has no expected.txt')
            work = tempfile.mkdtemp()
            try:
                sources = sorted(glob.glob(folder + '*.c') + glob.glob(folder + '*.cpp'))
                if main_file(folder).endswith('.c'):
                    inc = ['-include', os.path.join(PROGRAMS, 'msext.h')] if need == 'c89-msext' else []
                    cmd = ['gcc', M32, *inc, '-std=c89', '-pedantic', '-Wall', '-Werror', '-O2', '-o', work + '/p', *sources, '-lm']
                else:
                    cmd = ['g++', '-std=c++98', '-pedantic', '-Wall', '-Wno-non-virtual-dtor', '-O2', '-o', work + '/p', *sources, '-lm']
                r = subprocess.run(cmd, capture_output=True)
                if r.returncode: bad.append(folder + ' (build): ' + r.stderr.decode(errors='replace')[-200:]); continue
                p = subprocess.run([work + '/p'], capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
                if p.stdout != read(folder + 'expected.txt', 'rb'): bad.append(folder + ' (output)')
            finally:
                shutil.rmtree(work, ignore_errors=True)
        self.assertGreater(n, 0)
        self.assertEqual(bad, [], f'{len(bad)} of {n} failed')

@unittest.skipIf(M32 is None, 'the host cannot build 32-bit programs with gcc (CI installs gcc-multilib)')
class GccLinkCases(unittest.TestCase):
    def test_host_link_cases_match_expected(self):
        for t, folder in trees():
            if t != 'link': continue
            m = manifest(folder)
            if m.get('host') == 'no' or m.get('host') == 'error':
                continue
            work = tempfile.mkdtemp()
            try:
                flags = m.get('flags', '').split()

                def compile_(src):
                    o = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + '.o')
                    r = subprocess.run(['gcc', M32, *flags, '-c', os.path.join(folder, src), '-o', o], capture_output=True)
                    self.assertEqual(r.returncode, 0, f'{folder}{src}: {r.stderr[-200:]!r}')
                    return o

                objs, libs = [], []
                for src in m.get('sources', '').split():
                    if src.endswith('.a'): libs.append(os.path.join(work, src))
                    elif src.endswith(('.c', '.cpp')): objs.append(compile_(src))
                if m.get('archive'):
                    name, *members = m['archive'].split()
                    lib = os.path.join(work, name)
                    subprocess.run(['ar', 'rcs', lib, *[compile_(x) for x in members]], check=True)
                    libs = [lib if x.endswith('.a') else x for x in libs]
                exe = os.path.join(work, 'prog')
                link_flags = ['-Wl,-Map=' + exe + '.map'] if m.get('map') == 'yes' else []
                r = subprocess.run(['gcc', M32, *link_flags, '-o', exe, *objs, *libs], capture_output=True)
                self.assertEqual(r.returncode, 0, f'{folder}: link failed {r.stderr[-300:]!r}')
                if m.get('map') == 'yes': self.assertTrue(os.path.getsize(exe + '.map') > 0, folder)
                p = subprocess.run([exe], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
                self.assertEqual(p.stdout, read(os.path.join(folder, m['expected']), 'rb'), folder)
            finally:
                shutil.rmtree(work, ignore_errors=True)

FAKE_CC = """#!/bin/sh
# stand-in compiler for the tests: writes an OBJ named after each source, nothing else
for a in "$@"; do case "$a" in *.c|*.cpp) s=${a##*/}; s=${s%.*}; printf obj > "$(echo "$s" | tr a-z A-Z).OBJ";; esac; done
"""

class JobGeneration(unittest.TestCase):
    """the job folders for the regress, link and asm groups, made with a stand-in compiler: nothing vendor runs here"""
    def setUp(self):
        self.out = tempfile.mkdtemp(prefix='corpus-test')
        self.cc_dir = tempfile.mkdtemp(prefix='corpus-cc')
        self.cc = os.path.join(self.cc_dir, 'cl.sh')
        with open(self.cc, 'w') as f: f.write(FAKE_CC)
        os.chmod(self.cc, 0o755)

    def tearDown(self):
        shutil.rmtree(self.out, ignore_errors=True); shutil.rmtree(self.cc_dir, ignore_errors=True)

    def test_regress_jobs_follow_the_job_lines(self):
        jobs, skipped = cj.regress(self.out)
        total = sum(len(cj.read_case(f).get('job', [])) for f in cj.cases('regress'))
        self.assertEqual(len(jobs), total)
        with open(os.path.join(self.out, 'vc-output-name-case-0', 'ARGS')) as f:
            self.assertEqual(f.read().strip(), '/c /Fooutname.obj main.c')
        self.assertTrue(os.path.exists(os.path.join(self.out, 'vc-output-name-case-0', 'main.c')))
        self.assertFalse(os.path.exists(os.path.join(self.out, 'vc-output-name-case-0', 'case.txt')))
        self.assertEqual({n for n, _ in skipped}, {'qsort-tie-order', 'relink-one-object', 'tlib-e-tail', 'vc71-pch-signature'})

    def test_regress_tool_filter(self):
        rc, _ = cj.regress(tempfile.mkdtemp(), 'RC')
        bcc, _ = cj.regress(tempfile.mkdtemp(), 'bcc32')
        self.assertEqual(len(rc), 1)
        self.assertEqual(len(bcc), 2)

    def test_link_jobs_make_objects_and_a_response_file(self):
        jobs, skipped = cj.link(self.out, self.cc)
        self.assertEqual({os.path.basename(j) for j in jobs}, {'multi-object', 'common-symbols', 'dup-strong', 'map-file'})
        rsp = slurp(os.path.join(self.out, 'multi-object', 'PROG.LNK'))
        self.assertTrue(rsp.startswith('MAIN+UTIL+TABLE\r\nPROG.EXE\r\nPROG.MAP'), rsp)
        self.assertEqual(slurp(os.path.join(self.out, 'multi-object', 'ARGS')).strip(), '@PROG.LNK')
        self.assertIn('/MAP', slurp(os.path.join(self.out, 'map-file', 'PROG.LNK')))
        self.assertTrue(os.path.exists(os.path.join(self.out, 'multi-object', 'UTIL.OBJ')))
        self.assertEqual({n for n, _ in skipped}, {'lib-pull', 'resources', 'def-exports'})

    def test_link_needs_a_compiler(self):
        with self.assertRaises(ValueError):
            cj.link(self.out, None)

    def test_link_stops_when_the_compiler_makes_no_object(self):
        with self.assertRaises(RuntimeError):
            cj.link(self.out, '/bin/false')

    def test_asm_jobs_use_masm_mode(self):
        jobs, skipped = cj.asm(self.out)
        self.assertEqual(len(jobs), 3)
        self.assertEqual(slurp(os.path.join(self.out, 'fpu87-fpu', 'ARGS')).strip(), '/ML fpu.asm')
        self.assertEqual(skipped, [])

    def test_runner_skips_without_an_install(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'corpus_verify.py'), 'regress', 'CL', os.path.join(self.out, 'no-such-install')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn('SKIPPED', r.stdout)
        self.assertNotIn('match', r.stdout.lower())

@unittest.skipUnless(os.environ.get('CORPUS_INSTALL') and os.environ.get('CORPUS_TOOL'),
                     'set CORPUS_INSTALL and CORPUS_TOOL to compare a built tool with its original (not run in CI)')
class OriginalComparison(unittest.TestCase):
    """the vendor part: needs the original install and a built tool, so it only runs where both exist"""
    def test_regress_group_matches_the_original(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'corpus_verify.py'), 'regress', os.environ['CORPUS_TOOL'],
                            os.environ['CORPUS_INSTALL'], '--tool', os.environ.get('CORPUS_JOB_TOOL', 'CL')], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 3, 'skipped: ' + r.stdout[-300:])
        self.assertEqual(r.returncode, 0, r.stdout[-800:] + r.stderr[-400:])


if __name__ == '__main__':
    unittest.main(verbosity=1)
