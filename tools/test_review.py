#!/usr/bin/env python3
"""One test for each finding of the review of the tenth and eleventh updates that is about stamps, the table, the
runners and the media scan. The masks and linkdiff are in test_checks.py."""
import collections, importlib.util, os, shutil, subprocess, sys, tempfile, unittest, unittest.mock
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT + '/tools', ROOT + '/tools/checks', ROOT + '/validate', ROOT + '/scripts', ROOT + '/recomp']
import results, status_table as table, relink_verdict, corpus_verify, vt_check, wineprefix, recompile

def stamp(runtime, jobs='40 same', platform='linux-x64'):
    return {platform: {'commit': 'abc', 'date': '2026-12-26', 'jobs': jobs, 'runtime': runtime}}

class Table(unittest.TestCase):
    def test_never_stamped_is_not_awaiting_restamp(self):
        self.assertEqual(table.backed({}, ['a'], 'linux', 'now')[0], 'never')
        self.assertEqual(table.backed({'a': stamp('old')}, ['a'], 'linux', 'now')[0], 'stale')
        self.assertEqual(table.backed({'a': stamp('now')}, ['a'], 'linux', 'now')[0], 'current')

    def test_a_row_needs_every_key_it_names(self):
        stamps = {'a': stamp('now')}
        self.assertEqual(table.backed(stamps, ['a', 'a@b'], 'linux', 'now')[0], 'never')
        stamps['a@b'] = stamp('old')
        self.assertEqual(table.backed(stamps, ['a', 'a@b'], 'linux', 'now')[0], 'stale')

    def test_stated_job_count_must_match_the_stamps(self):
        stamps = {'a': stamp('now', '61 same, 5 same, no new file')}
        self.assertEqual(table.backed(stamps, ['a'], 'linux', 'now', 66)[0], 'current')
        with self.assertRaises(SystemExit): table.backed(stamps, ['a'], 'linux', 'now', 160)

    def test_two_rows_of_one_program_have_their_own_keys(self):
        import json
        with open(ROOT + '/docs/status-keys.json', encoding='utf-8') as f: keys = json.load(f)
        first, second = (v['keys'] for k, v in keys.items() if k.startswith('borland-tlink32-4.0-r|'))
        self.assertFalse(set(first) & set(second))

class Stamp(unittest.TestCase):
    def test_every_file_that_can_change_a_verdict_is_hashed(self):
        for path in ('tools/checks/linkdiff.py', 'tools/checks/regress.py', 'tools/jobs/tlink_jobs.py', 'tools/wineprefix.py',
                     'recomp/run.c', 'build.sh', 'tools/check.py'):
            with tempfile.TemporaryDirectory() as d:
                os.makedirs(os.path.dirname(f'{d}/{path}'), exist_ok=True)
                before = results.runtime_hash(d)
                with open(f'{d}/{path}', 'w') as f: f.write('changed\n')
                self.assertNotEqual(results.runtime_hash(d), before, path)

    def test_a_changed_mask_runs_passed_jobs_again(self):
        with tempfile.TemporaryDirectory() as d:
            exe = d + '/tool'; open(exe, 'wb').close()
            class T: pass
            T.exe = exe
            with open(recompile.__file__, 'rb') as f: source = f.read()
            changed = d + '/recompile.py'
            with open(changed, 'wb') as f: f.write(source.replace(b'FIXED_CLOCK = 725000000', b'FIXED_CLOCK = 725000001'))
            with unittest.mock.patch.dict(os.environ, {}, clear=True):
                before = recompile.pass_key(T)
                with unittest.mock.patch.object(recompile, '__file__', changed): self.assertNotEqual(recompile.pass_key(T), before)

class Runners(unittest.TestCase):
    def test_relinking_nothing_fails(self):
        ways = ['ours twice']
        good = collections.Counter({'jobs': 2, 'original twice: incremental': 2, 'ours twice: same': 2,
                                    'ours twice: incremental': 2, 'ours twice: state files compared': 8})
        self.assertEqual(relink_verdict.failures(good, ways), [])
        for key in ('jobs', 'original twice: incremental', 'ours twice: state files compared'):
            self.assertTrue(relink_verdict.failures(collections.Counter({**good, key: 0}), ways), key)
        self.assertTrue(relink_verdict.failures(collections.Counter(), ways))

    def test_comparing_no_ilink_state_file_fails(self):
        import ilink_state
        self.assertEqual(ilink_state.verdict(collections.Counter()), 1)
        self.assertEqual(ilink_state.verdict(collections.Counter({'state files': 2})), 0)
        self.assertEqual(ilink_state.verdict(collections.Counter({'state files': 2, 'missing': 1})), 1)
        self.assertEqual(ilink_state.verdict(collections.Counter({'state files': 2, 'unexplained': 1})), 1)

    def test_a_hung_original_fails_the_corpus_run(self):
        self.assertTrue(corpus_verify.passed(0, "{'same': 3}\n"))
        self.assertFalse(corpus_verify.passed(0, "{'same': 2, 'original hung': 1}\n"))
        self.assertFalse(corpus_verify.passed(1, "{'DIFFERENT': 1}\n"))

class Media(unittest.TestCase):
    def test_not_analysed_is_not_clean(self):
        self.assertFalse(vt_check.analysed({'malicious': 0, 'undetected': 0}))
        self.assertTrue(vt_check.analysed({'malicious': 0, 'undetected': 70}))

    @unittest.skipUnless(shutil.which('7z') or os.environ.get('CI'), '7z is not installed (CI installs p7zip-full)')
    def test_an_archive_that_cannot_be_opened_is_a_failure(self):
        with tempfile.TemporaryDirectory() as d:
            with open(d + '/broken.zip', 'wb') as f: f.write(b'not an archive')
            p = subprocess.run([sys.executable, '-I', ROOT + '/scripts/vt_check.py', '--list', d + '/broken.zip'], capture_output=True)
            self.assertNotIn(b'7z is not installed', p.stderr, 'the broken archive was never given to 7z')
            self.assertEqual(p.returncode, 3, p.stdout)

    def test_without_7z_the_check_cannot_finish(self):
        with tempfile.TemporaryDirectory() as d:
            with open(d + '/broken.zip', 'wb') as f: f.write(b'not an archive')
            env = dict(os.environ, PATH=d)                       # a PATH that holds no 7z
            p = subprocess.run([sys.executable, '-I', ROOT + '/scripts/vt_check.py', '--list', d + '/broken.zip'], capture_output=True, env=env)
            self.assertEqual(p.returncode, 3, p.stderr)
            self.assertIn(b'7z is not installed', p.stderr)

    def test_siblings_each_get_the_bound_and_nested_ones_share_it(self):
        half = vt_check.LIMIT // 2 + 1
        def fake(nest):
            def seven(*args):
                if args[0] == 'x' and nest:
                    out = next(a[2:] for a in args if a.startswith('-o'))
                    if not os.path.basename(args[-1]).startswith('inner'):
                        with open(out + '/inner.zip', 'wb') as f: f.write(b'PK')
                return subprocess.CompletedProcess([], 0, b'Size = %d\n' % half, b'')
            return seven
        for nest, opened in ((False, True), (True, False)):
            with tempfile.TemporaryDirectory() as d:
                for n in ('a.zip', 'b.zip'):
                    with open(f'{d}/{n}', 'wb') as f: f.write(b'PK')
                found, notes = {}, []
                with unittest.mock.patch.object(vt_check, 'seven', fake(nest)), \
                        unittest.mock.patch.object(vt_check.os.path, 'getsize', return_value=vt_check.LIMIT):
                    vt_check.walk(d, 'd', found, notes)
                self.assertEqual(not any('would unpack' in n for n in notes), opened, (nest, notes))

    def test_nested_archives_share_one_bound(self):
        half = subprocess.CompletedProcess([], 0, b'Size = %d\n' % (vt_check.LIMIT // 2 + 1), b'')
        with unittest.mock.patch.object(vt_check.subprocess, 'run', return_value=half), tempfile.NamedTemporaryFile() as f:
            budget = [vt_check.LIMIT]
            with unittest.mock.patch.object(vt_check.os.path, 'getsize', return_value=vt_check.LIMIT):
                self.assertIsNone(vt_check.too_big(f.name, budget))
                self.assertIn('would unpack', vt_check.too_big(f.name, budget))

    def test_extraction_is_bounded(self):
        listing = subprocess.CompletedProcess([], 0, b'Size = %d\n' % (vt_check.LIMIT + 1), b'')
        with unittest.mock.patch.object(vt_check.subprocess, 'run', return_value=listing), tempfile.NamedTemporaryFile() as f:
            self.assertIn('would unpack', vt_check.too_big(f.name))

class Windows(unittest.TestCase):
    def test_the_prefix_lock_works_without_fcntl(self):
        calls = []
        fake = type(sys)('msvcrt'); fake.LK_LOCK = 1; fake.locking = lambda *a: calls.append(a)
        with tempfile.TemporaryDirectory() as d, unittest.mock.patch.dict(sys.modules, {'fcntl': None, 'msvcrt': fake}):
            with wineprefix.locked(d + '/l'): pass
        self.assertEqual(len(calls), 1)

if __name__ == '__main__': unittest.main()
