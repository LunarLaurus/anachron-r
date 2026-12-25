#!/usr/bin/env python3
"""bin/match.py must never reuse an object built by a different compiler. No Microsoft files needed."""
import os, sys, tempfile, unittest, stat
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'bin'))

class MatchCache(unittest.TestCase):
    def test_other_compiler_is_not_served_from_cache(self):
        tmp = tempfile.mkdtemp()
        os.environ.setdefault('TOOLSET', tmp)
        import match
        match.CACHE = tmp + '/cache'
        def fake(name, body):
            p = os.path.join(tmp, name); open(p, 'w').write('#!/bin/sh\n' + body + '\n'); os.chmod(p, 0o755); return p
        os.environ['MSC7'] = fake('good', 'echo x > T.OBJ')
        self.assertIsNotNone(match.compile_one('int x;\n', '/Ox')[0])
        os.environ['MSC7'] = fake('broken', 'exit 1')
        self.assertIsNone(match.compile_one('int x;\n', '/Ox')[0])

if __name__ == '__main__': unittest.main()
