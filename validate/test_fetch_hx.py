"""Offline tests of scripts/fetch_hx.py: it must refuse any zip that is not the pinned one and write nothing."""
import hashlib, os, sys, tempfile, unittest, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import fetch_hx


def make_zip(path, exe=b'MZ fake', notice=b'notice'):
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('BIN/HDPMI32.EXE', exe)
        z.writestr('HXRT.TXT', notice)
    with open(path, 'rb') as f:
        return f.read()


class FetchHx(unittest.TestCase):
    def test_pins_are_well_formed(self):
        self.assertEqual(len(fetch_hx.ZIP_SHA256), 64)
        self.assertEqual(len(fetch_hx.EXE_SHA256), 64)
        self.assertTrue(fetch_hx.URL.startswith('https://github.com/Baron-von-Riedesel/HX/releases/download/'))

    def test_wrong_zip_is_refused_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as d:
            zp = os.path.join(d, 'x.zip')
            make_zip(zp)
            dest = os.path.join(d, 'out')
            with self.assertRaises(SystemExit):
                fetch_hx.install(dest, zp)
            self.assertFalse(os.path.exists(dest))

    def test_right_zip_wrong_exe_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            zp = os.path.join(d, 'x.zip')
            blob = make_zip(zp)
            saved = (fetch_hx.ZIP_SIZE, fetch_hx.ZIP_SHA256)
            fetch_hx.ZIP_SIZE, fetch_hx.ZIP_SHA256 = len(blob), hashlib.sha256(blob).hexdigest()
            try:
                with self.assertRaises(SystemExit):
                    fetch_hx.install(os.path.join(d, 'out'), zp)
            finally:
                fetch_hx.ZIP_SIZE, fetch_hx.ZIP_SHA256 = saved
            self.assertFalse(os.path.exists(os.path.join(d, 'out')))

    def test_matching_pins_install_the_two_members(self):
        with tempfile.TemporaryDirectory() as d:
            zp = os.path.join(d, 'x.zip')
            blob = make_zip(zp)
            saved = (fetch_hx.ZIP_SIZE, fetch_hx.ZIP_SHA256, fetch_hx.EXE_SHA256)
            fetch_hx.ZIP_SIZE, fetch_hx.ZIP_SHA256 = len(blob), hashlib.sha256(blob).hexdigest()
            fetch_hx.EXE_SHA256 = hashlib.sha256(b'MZ fake').hexdigest()
            try:
                out = fetch_hx.install(os.path.join(d, 'out'), zp)
            finally:
                fetch_hx.ZIP_SIZE, fetch_hx.ZIP_SHA256, fetch_hx.EXE_SHA256 = saved
            with open(out, 'rb') as f:
                self.assertEqual(f.read(), b'MZ fake')
            with open(os.path.join(d, 'out', 'HXRT.TXT'), 'rb') as f:
                self.assertEqual(f.read(), b'notice')


if __name__ == '__main__':
    unittest.main()
