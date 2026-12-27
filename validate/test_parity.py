#!/usr/bin/env python3
"""Regression tests: every case that once differed from the original compiler. Run before and after any change.
usage: test_parity.py [path/to/msc7-r]   (env as validate.py)"""
import os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validate as v

NATIVE = os.path.abspath(sys.argv.pop(1) if len(sys.argv) > 1 else os.path.join(v.ROOT, 'build', 'msc7'))

class Parity(unittest.TestCase):
    def check(self, cases):
        cl = v.toolset_key()
        named = [(c, v.case_name(c)) for c in cases]
        todo = [x for x in named if not os.path.exists(v.refdir(x[0], x[1], cl) + '/rc')]
        for i in range(0, len(todo), 25): v.reference(todo[i:i + 25], cl)
        for c, name in named:
            with self.subTest(case=c.label, opts=c.opts):
                status, why = v.native([NATIVE], c, name, cl)
                self.assertIn(status, ('same', 'same-no-obj'), why[:600])

    def sample_cases(self, wanted):
        all_cases = v.build_cases(['samples'], 0, 1)
        found = [c for c in all_cases if (c.label.split('/')[-1], c.opts) in wanted]
        if len(found) != len(wanted): self.skipTest('Microsoft sample sources not available')
        return found

    def test_preprocess_to_file(self):                      # /P gave C1068 "cannot open file"
        src = b'#define TWICE(x) ((x) * 2)\nint f(int a) { return TWICE(a); }\n'
        self.check([v.Case('parity', 'preprocess', src, '/P')])

    def test_debug_info_samples(self):
        self.check(self.sample_cases({('LINKAGE.CPP', '/Od /Zi'), ('NEWDEL2.CPP', '/Od /Zi'),
                                      ('CHRTDEMO.C', '/Od /Zi'), ('CHRTSUPT.C', '/Od /Zi')}))

    def test_mfc_tutorial_debug(self):
        cases = [c for c in v.build_cases(['mfc'], 0, 1)
                 if c.label.lower().endswith('tutorial/cmdbook.cpp') and c.opts == '/AL /Od /Zi /D_DOS']
        if not cases: self.skipTest('MFC sources not available')
        self.check(cases)

    def test_mfc_windows_debug(self):                       # differ without the C++ front end's heap offset (native/pass.c)
        if not os.path.exists(os.path.join(v.TOOL, 'INCLUDE', 'WINDOWS.H')): self.skipTest('no windows.h in the toolset (validate/README.md)')
        names = ('fileview.cpp', 'linefile.cpp', 'mainwnd.cpp')
        cases = [c for c in v.build_cases(['mfc'], 0, 1) if c.label.lower().split('/')[-1] in names and c.opts == '/AL /Od /Zi /GA /D_WINDOWS']
        if not cases: self.skipTest('MFC sources not available')
        self.check(cases)

    def test_debug_info_c_samples(self):                    # moved when the heap base was guessed globally
        self.check(self.sample_cases({('TEXT.C', '/Od /Zi'), ('CHRTOPT.C', '/Od /Zi')}))

    def test_emplist(self):
        self.check(self.sample_cases({('EMPLIST.CPP', '/Gw /AS /W4')}))

class Coverage(unittest.TestCase):
    """A comparison only means something if the original compiler accepts most of the inputs."""
    def compiled(self, cases):
        cl = v.toolset_key()
        named = [(c, v.case_name(c)) for c in cases]
        todo = [x for x in named if not os.path.exists(v.refdir(x[0], x[1], cl) + '/rc')]
        for i in range(0, len(todo), 25): v.reference(todo[i:i + 25], cl)
        made = 0
        for c, name in named:
            d = v.refdir(c, name, cl) + '/files'
            made += os.path.isdir(d) and any(f.endswith('.OBJ') for f in os.listdir(d))
        return made / max(1, len(cases))

    def test_random_programs_mostly_compile(self):
        self.assertGreaterEqual(self.compiled(v.build_cases(['random'], 30, 7)), 0.8)

    def test_mfc_library_compiles(self):
        cases = [c for c in v.build_cases(['mfc'], 0, 1) if '/SRC/' in c.label.upper()]
        if not cases: self.skipTest('MFC sources not available')
        self.assertGreaterEqual(self.compiled(cases[:20]), 0.8)

if __name__ == '__main__': unittest.main()
