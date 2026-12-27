#!/usr/bin/env python3
"""Tests of the Wine prefix template (wineprefix.py). Wine itself is not needed: a small folder stands for a prefix.
usage: python3 -I tools/test_wineprefix.py"""
import os, sys, tempfile, threading, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wineprefix as w

DLL = 'drive_c/windows/system32/a.dll'
MINE = os.path.join('drive_c', 'users', 'me', 'x.dll')     # a file of a Wine user's own folder

def put(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f: f.write(data)

def read(path):
    with open(path, 'rb') as f: return f.read()

class Clone(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = self.d = self.tmp.name
        self.made = []
        self.held = {k: os.environ.pop(k, None) for k in ('WINE_TEMPLATES', 'WINE_FRESH')}
        os.environ['WINE_TEMPLATES'] = d + '/templates'
        self.key, w.key = w.key, lambda: 'k'                    # the real one asks Wine for its version
    def tearDown(self):
        w.key = self.key
        os.environ.pop('WINE_TEMPLATES')
        os.environ.update({k: v for k, v in self.held.items() if v is not None})
        self.tmp.cleanup()
    def make(self, pfx):
        self.made.append(pfx)
        put(f'{pfx}/{DLL}', b'code'); put(pfx + '/system.reg', b'reg'); put(f'{pfx}/{MINE}', b'mine')
        put(pfx + '/drive_c/windows/win.ini', b'ini'); put(pfx + '/wineserver', b'lock')
        os.makedirs(pfx + '/dosdevices'); os.symlink('../drive_c', pfx + '/dosdevices/c:')

    def test_one_boot_and_what_is_shared(self):
        a, b = self.d + '/a', self.d + '/b'
        w.clone(a, self.make); w.clone(b, self.make)
        self.assertEqual(len(self.made), 1)
        self.assertEqual(os.stat(f'{a}/{DLL}').st_ino, os.stat(f'{b}/{DLL}').st_ino)
        for own in ('system.reg', MINE, 'drive_c/windows/win.ini'):
            self.assertNotEqual(os.stat(f'{a}/{own}').st_ino, os.stat(f'{b}/{own}').st_ino, own)
        self.assertEqual(os.readlink(a + '/dosdevices/c:'), '../drive_c')
        self.assertFalse(os.path.exists(a + '/wineserver'))

    def test_changes_in_one_clone_stay_there(self):
        a, b = self.d + '/a', self.d + '/b'
        w.clone(a, self.make)
        put(a + '/system.reg', b'changed'); put(a + '/drive_c/windows/temp/t', b'new')
        os.remove(f'{a}/{DLL}'); put(f'{a}/{DLL}', b'replaced')
        w.clone(b, self.make)
        self.assertEqual((read(b + '/system.reg'), read(f'{b}/{DLL}'), len(self.made)), (b'reg', b'code', 1))
        self.assertFalse(os.path.exists(b + '/drive_c/windows/temp'))

    def test_a_write_into_a_shared_file_remakes_the_template(self):
        a, b = self.d + '/a', self.d + '/b'
        w.clone(a, self.make)
        with open(f'{a}/{DLL}', 'r+b') as f: f.write(b'XXXXXXXX')
        w.clone(b, self.make)
        self.assertEqual((read(f'{b}/{DLL}'), len(self.made)), (b'code', 2))

    def test_an_existing_prefix_is_left_alone(self):
        a = self.d + '/a'
        w.clone(a, self.make); put(a + '/system.reg', b'kept'); w.clone(a, self.make)
        self.assertEqual(read(a + '/system.reg'), b'kept')

    def test_a_failed_boot_leaves_no_template(self):
        def fail(pfx): raise RuntimeError('no wine')
        self.assertRaises(RuntimeError, w.clone, self.d + '/a', fail)
        self.assertEqual(sorted(os.listdir(self.d + '/templates')), ['k.lock'])

    def test_parallel_clones_boot_once(self):
        threads = [threading.Thread(target=w.clone, args=(f'{self.d}/p{n}', self.make)) for n in range(8)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(len(self.made), 1)
        self.assertEqual([read(f'{self.d}/p{n}/{DLL}') for n in range(8)], [b'code'] * 8)

if __name__ == '__main__': unittest.main()
