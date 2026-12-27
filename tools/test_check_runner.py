#!/usr/bin/env python3
"""Tests of tools/check.py: which checks run, what makes one run again, and what the evidence file keeps. The checks
themselves are replaced, so no compiler is needed. usage: python3 -I tools/test_check_runner.py"""
import contextlib, io, json, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '/tools')
import check

def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f: f.write(data)

def read(path):
    with open(path) as f: return f.read()

class Runner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = self.d = self.tmp.name
        put(d + '/install/BIN/T.EXE', 'tool'); put(d + '/jobs/0001/ARGS', 'a'); put(d + '/spec.json', '{}')
        entry = {'install': d + '/install', 'jobs': d + '/jobs', 'tool': d + '/spec.json'}
        self.cfg = {'tools': {'a': entry, 'b': dict(entry)}, 'evidence': d + '/ev.md', 'state': d + '/state.json',
                    'jobs_root': d + '/made', 'logs': d + '/logs'}
        self.ran, self.fails = [], {}
    def tearDown(self): self.tmp.cleanup()
    def runner(self, name, entry, tier, jobs_root):
        self.ran.append((name, tier))
        return self.fails.get(name), {'same': 2}, 'log of ' + name
    def go(self, tier='smoke', names=(), **kw):
        self.ran = []
        with contextlib.redirect_stdout(io.StringIO()): failed = check.run(self.cfg, list(names), tier, runner=self.runner, **kw)
        return [n for n, _ in self.ran], failed

    def test_only_changed_inputs_run_again(self):
        self.assertEqual(self.go(), (['a', 'b'], []))
        self.assertEqual(self.go(), ([], []))
        self.assertEqual(self.go(force=True), (['a', 'b'], []))
        for path, data in (('/jobs/0001/ARGS', 'b'), ('/install/BIN/T.EXE', 'new'), ('/spec.json', '{"env": {}}')):
            put(self.d + path, data)
            self.assertEqual(self.go(), (['a', 'b'], []), path)
        self.cfg['tools']['b']['allow'] = 'linkdiff'
        self.assertEqual(self.go(), (['b'], []))

    def test_tiers(self):
        self.go('smoke')
        self.assertEqual(self.go('full')[0], ['a', 'b'], 'a smoke pass is not a full one')
        put(self.d + '/jobs/0001/ARGS', 'c')
        self.go('full')
        self.assertEqual(self.go('smoke')[0], [], 'a full pass covers smoke')
        self.cfg['smoke'] = ['b']
        put(self.d + '/jobs/0001/ARGS', 'd')
        self.assertEqual(self.go('smoke')[0], ['b'])
        self.assertEqual(self.go('smoke', ['a'])[0], ['a'], 'a name given runs even outside the smoke list')

    def test_a_failure_runs_again_and_is_reported(self):
        self.fails['a'] = '1 differ: 0001'
        self.assertEqual(self.go()[1], ['a'])
        self.assertEqual(self.go(), (['a'], ['a']))
        self.assertIn('| `a` | smoke | FAIL: 1 differ: 0001 | 2 same |', read(self.d + '/ev.md'))

    def test_rows_of_other_checks_stay(self):
        self.go()
        before = [l for l in read(self.d + '/ev.md').split('\n') if l.startswith('| `b`')]
        os.remove(self.d + '/state.json')                        # as on another clone
        self.fails['a'] = 'build failed'
        self.go(names=['a'])
        after = read(self.d + '/ev.md')
        self.assertEqual([l for l in after.split('\n') if l.startswith('| `b`')], before)
        self.assertEqual(after.count('| `a` |'), 1)

    def test_a_hand_written_file_is_not_overwritten(self):
        put(self.d + '/ev.md', '# my notes\n')
        with self.assertRaises(SystemExit): self.go()
        self.assertEqual(read(self.d + '/ev.md'), '# my notes\n')

    def test_missing_install_and_listing(self):
        self.cfg['tools']['a']['install'] = self.d + '/nowhere'
        self.assertEqual(self.go(), (['b'], ['a']))
        self.assertNotIn('| `a` |', read(self.d + '/ev.md'))
        put(self.d + '/jobs/0001/ARGS', 'e')
        self.assertEqual(self.go(listing=True)[0], [])

    def test_a_check_that_raises_is_a_failure(self):
        def broken(*a): raise RuntimeError('boom')
        with contextlib.redirect_stdout(io.StringIO()): failed = check.run(self.cfg, ['a'], 'smoke', runner=broken)
        self.assertEqual(failed, ['a'])

    def test_evidence_holds_no_tool_messages(self):
        log = ['0001 [-c t.c] differs in T.OBJ: secret compiler text']
        self.assertEqual(check.reason('1 differ:\n0001 ...', log), '1 differ: 0001')
        self.assertEqual(check.reason('build failed: /srv/x/y', []), 'build failed')

    def test_example_config(self):
        with open(ROOT + '/tools/checks/local.example.json') as f: cfg = json.load(f)
        self.assertEqual(check.load_config(ROOT + '/tools/checks/local.example.json'), cfg)
        for name, e in cfg['tools'].items():
            if 'command' not in e: self.assertTrue(os.path.exists(f'{ROOT}/tools/{e.get("tool", name)}.json'), name)

class RunOne(unittest.TestCase):
    """the real run_one, with the programs it starts replaced"""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = self.d = self.tmp.name
        put(d + '/jobs/0001/ARGS', 'a')
        self.calls, self.status, self.verify = [], {}, "{'same': 1}"
        self.held = check.subprocess.run
        def fake(cmd, **kw):
            args = cmd[1:]; self.calls.append(args)
            out = self.verify if 'verify' in args else ''
            return check.subprocess.CompletedProcess(cmd, self.status.get(args[0], 0), out, '')
        check.subprocess.run = fake                             # regress.py uses the same module
    def tearDown(self): check.subprocess.run = self.held; self.tmp.cleanup()
    def entry(self, **more): return dict({'install': self.d, 'jobs': self.d + '/jobs', 'extra': [['x.py', '{tool}', '{jobs}']]}, **more)

    def test_tiers_target_and_extra(self):
        why, counts, _ = check.run_one('t', self.entry(target='windows-x64'), 'smoke', self.d)
        self.assertEqual((why, counts), (None, {'same': 1}))
        build, verify = self.calls
        self.assertEqual(build[1:], ['build', 't', self.d, '--target', 'windows-x64'])
        self.assertEqual(verify[-4:], ['--target', 'windows-x64', '--quick', str(check.QUICK)])
        self.calls.clear()
        self.assertIsNone(check.run_one('t', self.entry(), 'full', self.d)[0])
        self.assertNotIn('--quick', self.calls[1])
        self.assertEqual(self.calls[2], ['x.py', 't', self.d + '/jobs'])

    def test_failures(self):
        self.status['x.py'] = 1
        self.assertEqual(check.run_one('t', self.entry(), 'full', self.d)[0], 'extra check x.py failed')
        self.verify = "0001 [a] differs in T.OBJ: text\n{'DIFFERENT': 1}"
        self.assertEqual(check.run_one('t', self.entry(), 'full', self.d)[0], '1 differ: 0001')

    def test_a_command_check(self):
        e = {'command': {'smoke': ['s.py', '1'], 'full': ['f.py']}}
        self.assertEqual(check.run_one('c', e, 'smoke', self.d)[:2], (None, {}))
        self.status['f.py'] = 3
        self.assertEqual(check.run_one('c', e, 'full', self.d)[0], 'exit status 3')
        self.assertEqual(self.calls, [['s.py', '1'], ['f.py']])

if __name__ == '__main__': unittest.main()
