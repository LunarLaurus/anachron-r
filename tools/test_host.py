#!/usr/bin/env python3
"""Tests of the host side that need no vendor software: the helpers of native/host.c (DOS paths, wildcards, the
environment handed to a child), compiled here with gcc, and the table of Win32 calls. usage: python3 -I tools/test_host.py
tools/selftest.py and tools/selftest_modules.py run the DOS services and the Win32 calls end to end."""
import os, re, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '/recomp')
from kernel32 import ARGBYTES

PROBE = r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "host.h"
int main(int argc, char **argv) {
    char out[600]; uint8_t back[64]; char *hex; size_t n, k; char *given[3];
    toolset = argv[1];
    if (!strcmp(argv[2], "path")) {
        host_new_case = atoi(argv[3]);
        for (k = 4; k < (size_t)argc; k++) { host_path(argv[k], out, sizeof out); puts(out); }
    } else if (!strcmp(argv[2], "spelled")) {
        given[0] = argv[0]; given[1] = "/Foout.obj"; given[2] = "-oTool.exe"; keep_spelling(3, given);
        for (k = 3; k < (size_t)argc; k++) { host_path(argv[k], out, sizeof out); puts(out); }
    } else if (!strcmp(argv[2], "wild")) {
        for (k = 3; k + 1 < (size_t)argc; k += 2) printf("%d", wild_match(argv[k], argv[k + 1]));
    } else {
        static const uint8_t block[] = "A=1\0B=two words\0";
        hex = env_to_hex(block, sizeof block); n = env_from_hex(hex, back, sizeof back);
        printf("%s %d %d", hex, (int)n, n == sizeof block && !memcmp(back, block, n));
        printf(" %d", (int)env_from_hex("4142zz43", back, sizeof back));
        printf(" %d", (int)env_from_hex("41424344", back, 2));
    }
    return 0;
}
'''

@unittest.skipUnless(shutil.which('gcc') and os.name == 'posix', 'needs gcc on a POSIX system')
class Helpers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); d = cls.d = cls.tmp.name
        with open(d + '/probe.c', 'w') as f: f.write(PROBE)
        subprocess.run(['gcc', '-std=c99', '-D_GNU_SOURCE', '-DHOST_HELPERS_ONLY', '-I', ROOT + '/native', d + '/probe.c',
                        ROOT + '/native/host.c', '-o', d + '/probe'], check=True)
        os.makedirs(d + '/tools/Include/Sys'); os.makedirs(d + '/cwd/Sub')
        for p in ('tools/Include/Sys/Types.h', 'cwd/Sub/Main.c'): open(f'{d}/{p}', 'w').close()
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def probe(self, *args, system=None):
        env = {k: v for k, v in os.environ.items() if k not in ('HOST_SPELLING', 'TOOL_SYSTEM_DLLS')}
        if system: env['TOOL_SYSTEM_DLLS'] = system
        return subprocess.run([self.d + '/probe', self.d + '/tools', *args], cwd=self.d + '/cwd', env=env, check=True,
                              capture_output=True, text=True).stdout

    def test_a_host_absolute_path_is_taken_as_it_is(self):
        out = self.probe('path', '0', self.d + '/cwd/Sub/Main.c', 'Z:' + self.d.replace('/', '\\') + '\\CWD\\sub\\main.c', '\\no_such_folder\\x.c').splitlines()
        real = self.d + '/cwd/Sub/Main.c'
        os.makedirs(self.d + '/cwd/tmp', exist_ok=True)          # a project with its own tmp/ does not hide /tmp
        self.assertEqual(self.probe('path', '0', real).strip(), real)
        self.assertEqual(out[:2], [real, real])
        self.assertTrue(out[2].startswith('./'), out[2])          # no such folder at the root: the current drive, as before

    def test_paths_ignore_case_and_c_is_the_toolset(self):
        got = self.probe('path', '0', 'C:\\INCLUDE\\SYS\\TYPES.H', 'c:/include/sys/types.h', 'SUB\\MAIN.C', 'D:\\sub\\main.c',
                         '.\\sub\\.\\main.c').split('\n')[:-1]
        self.assertEqual(got[:2], [self.d + '/tools/Include/Sys/Types.h'] * 2)
        self.assertEqual(got[2:], ['./Sub/Main.c'] * 3)

    def test_dot_dot_stays_inside_its_drive(self):
        got = self.probe('path', '0', 'D:\\..\\..\\x', 'C:\\..\\x', '\\..\\x', 'D:\\.. \\x', 'D:\\...\\x', 'C:..\\x').split('\n')[:-1]
        t = self.d + '/tools'
        self.assertEqual(got, ['./X', t + '/X', './X', './X', './X', t + '/X'])
        got = self.probe('path', '0', 'D:\\sub\\..\\sub\\main.c', 'C:\\INCLUDE\\..\\include\\sys\\types.h').split('\n')[:-1]
        self.assertEqual(got, ['./Sub/Main.c', t + '/Include/Sys/Types.h'])

    def test_a_relative_dot_dot_climbs_above_the_current_folder(self):
        # /I../inc must open the folder beside the current one, never one of the same name inside it
        os.makedirs(self.d + '/beside', exist_ok=True); os.makedirs(self.d + '/cwd/beside', exist_ok=True)
        open(self.d + '/beside/H.h', 'w').close(); open(self.d + '/cwd/beside/H.h', 'w').close()
        got = self.probe('path', '0', '../beside\\h.h', 'sub\\..\\..\\beside\\h.h', 'D:..\\beside\\h.h', '..\\..\\x').split('\n')[:-1]
        self.assertEqual(got, ['./../beside/H.h'] * 3 + ['./../../X'])

    def test_an_unknown_drive_names_no_file(self):
        self.assertEqual(self.probe('path', '0', 'E:\\sub\\main.c', 'z:x', 'A:\\', '1:\\x'), '\n' * 4)

    def test_the_system_folder_is_confined_too(self):
        sys_ = self.d + '/sys'; t = self.d + '/tools'
        got = self.probe('path', '0', 'C:\\WINDOWS\\SYSTEM32\\a.dll', 'c:\\windows\\system32\\..\\..\\..\\..\\x',
                         'C:\\WINDOWS\\SYSTEM32\\sub\\..\\a.dll', 'C:\\bin\\..\\windows\\system32\\a.dll', system=sys_).split('\n')[:-1]
        self.assertEqual(got, [sys_ + '/A.DLL', t + '/X', sys_ + '/A.DLL', sys_ + '/A.DLL'])

    def test_a_new_file_is_in_capitals_unless_asked_for(self):
        self.assertEqual(self.probe('path', '0', 'sub\\new.obj'), './Sub/NEW.OBJ\n')
        self.assertEqual(self.probe('path', '1', 'sub\\New.obj'), './Sub/New.obj\n')

    def test_names_from_the_command_line_keep_their_spelling(self):
        self.assertEqual(self.probe('spelled', 'FOOUT.OBJ', 'TOOL.EXE', 'OTHER.OBJ').split(),
                         ['./Foout.obj', './Tool.exe', './OTHER.OBJ'])

    def test_wildcards(self):
        cases = [('*.*', 'README', 1), ('*.C', 'main.c', 1), ('*.C', 'main.cpp', 0), ('M?IN.*', 'main.obj', 1),
                 ('A*B*C', 'axxbyyc', 1), ('A*B*C', 'axxbyy', 0), ('', '', 1), ('', 'a', 0), ('?', '', 0)]
        self.assertEqual(self.probe('wild', *[x for p, s, _ in cases for x in (p, s)]), ''.join(str(w) for *_, w in cases))

    def test_environment_survives_the_trip_to_a_child(self):
        hex_, n, same, stops, capped = self.probe('env').split()
        self.assertEqual(hex_[:8], '413d3100')
        self.assertEqual((same, stops, capped), ('1', '2', '2'))

RELOC = r'''#include <stdio.h>
#include <string.h>
#include "reloc.h"
static uint8_t image[0x3000];
static void word(uint32_t at, uint32_t v) { memcpy(image + at, &v, 4); }
/* one block at 0x2000 for page 0x1000: an address at 0x1004, then padding */
static int run(uint32_t page, uint32_t len, uint32_t rel, uint32_t size) {
    uint16_t e[2] = {0x3004, 0}; uint32_t v;
    memset(image, 0, sizeof image); word(0x1004, 0x400100); word(0x2000, page); word(0x2004, len); memcpy(image + 0x2008, e, 4);
    if (!pe_relocate(image, sizeof image, rel, size, 0x10)) return 0;
    memcpy(&v, image + 0x1004, 4); return v == 0x400110 ? 1 : 2;
}
int main(void) {
    printf("%d", run(0x1000, 12, 0x2000, 12));
    printf("%d", run(0x1000, 0xfffffff0u, 0x2000, 12));        /* a block longer than the table */
    printf("%d", run(0x1000, 12, 0x2000, 0xffffffffu));       /* a table longer than the image */
    printf("%d", run(0x1000, 12, 0xfffffff0u, 12));           /* a table outside the image */
    printf("%d", run(0xfffff000u, 12, 0x2000, 12));           /* a page outside the image */
    printf("%d", run(0x2ffa, 12, 0x2000, 12));                /* a word across the image's end */
    return 0;
}
'''

@unittest.skipUnless(shutil.which('gcc'), 'needs gcc')
class Relocations(unittest.TestCase):
    def test_the_table_cannot_reach_outside_the_image(self):
        """native/reloc.h, which native/pass.c moves a pass with"""
        with tempfile.TemporaryDirectory() as d:
            with open(d + '/t.c', 'w') as f: f.write(RELOC)
            subprocess.run(['gcc', '-std=c99', '-I', ROOT + '/native', d + '/t.c', '-o', d + '/t'], check=True)
            self.assertEqual(subprocess.run([d + '/t'], capture_output=True, text=True, check=True).stdout, '100000')

@unittest.skipUnless(shutil.which('gcc'), 'needs gcc')
class Hashes(unittest.TestCase):
    def test_md5_known_answers(self):
        """the MD5 behind CryptCreateHash, against hashlib: lengths around the block edges, added in two pieces"""
        import hashlib
        main = ('#include <stdio.h>\n#include "md5.h"\nint main(void){static uint8_t b[300];int n,i;for(i=0;i<300;i++)b[i]=(uint8_t)(i*7);'
                'for(n=0;n<300;n++){Md5 m;uint8_t o[16];md5_init(&m);md5_add(&m,b,n/3);md5_add(&m,b+n/3,n-n/3);md5_final(&m,o);'
                'for(i=0;i<16;i++)printf("%02x",o[i]);puts("");}return 0;}\n')
        with tempfile.TemporaryDirectory() as d:
            with open(d + '/t.c', 'w') as f: f.write(main)
            subprocess.run(['gcc', '-std=c99', '-I', ROOT + '/native', d + '/t.c', '-o', d + '/t'], check=True)
            got = subprocess.run([d + '/t'], capture_output=True, text=True, check=True).stdout.split()
        data = bytes(i * 7 & 255 for i in range(300))
        self.assertEqual(got, [hashlib.md5(data[:n]).hexdigest() for n in range(300)])

class Calls(unittest.TestCase):
    def test_every_implemented_call_can_be_reached(self):
        """a call the host implements but whose argument bytes are unknown is never dispatched"""
        for name in ('pass.c', 'modules.c'):
            with open(f'{ROOT}/native/{name}') as f: done = set(re.findall(r'IS\("(\w+)"\)', f.read()))
            self.assertGreater(len(done), 100, name)
            self.assertEqual(sorted(done - set(ARGBYTES)), [], name)

    def test_argument_bytes_are_whole_words(self):
        self.assertEqual({n: b for n, b in ARGBYTES.items() if b % 4 or b < 0}, {})

if __name__ == '__main__': unittest.main()
