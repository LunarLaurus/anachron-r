#!/usr/bin/env python3
"""Review item 8: an address made by translated protected-mode code stays inside the host's memory."""
import os, sys, shutil, subprocess, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

class Lifted(unittest.TestCase):
    def test_a_descriptor_base_beyond_memory_is_bounded(self):
        if not shutil.which('gcc'): self.skipTest('no gcc')
        src = ('#define RT_PM\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include "rt.h"\n'
               'int main(void) { static CPU cpu; CPU *c = &cpu; c->mem = calloc(PM_MEMTOP + 0x10000, 1);\n'
               '  uint8_t *d = c->mem + 0x120000 + 8; d[0] = 0xff; d[2] = 0x10; printf("%x ", lin(0xf, 2));\n'
               '  d[7] = 0xff; printf("%x ", lin(0xf, 2)); wr8(c, 0xf, 2, 7); printf("%d", c->mem[PM_MEMTOP]); return 0; }\n')
        with tempfile.TemporaryDirectory() as tmp:
            with open(tmp + '/t.c', 'w') as f: f.write(src)
            subprocess.run(['gcc', '-std=c99', '-w', '-I', ROOT + '/recomp', '-o', tmp + '/t', tmp + '/t.c'], check=True)
            out = subprocess.run([tmp + '/t'], capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ['12', '1000000', '7'])

    def access(self, access, limit, granular, offset):
        '''(exit code, message) of one byte written at `offset` of a segment with that descriptor'''
        src = ('#define RT_PM\n#include <string.h>\n#include "rt.h"\nint main(void) { static CPU cpu; CPU *c = &cpu; c->mem = calloc(PM_MEMTOP + 0x10000, 1);\n'
               f'  uint8_t *d = c->mem + 0x120000 + 8; d[0] = {limit & 255}; d[1] = {limit >> 8 & 255}; d[5] = {access}; d[6] = {0x80 if granular else 0};\n'
               f'  wr8(c, 0xf, {offset}, 1); return 0; }}\n')
        with tempfile.TemporaryDirectory() as tmp:
            with open(tmp + '/t.c', 'w') as f: f.write(src)
            subprocess.run(['gcc', '-std=c99', '-w', '-I', ROOT + '/recomp', '-o', tmp + '/t', tmp + '/t.c'], check=True)
            p = subprocess.run([tmp + '/t'], capture_output=True, text=True)
        return p.returncode, 'outside the segment' in p.stderr
    def test_the_descriptor_limit_is_checked(self):
        if not shutil.which('gcc'): self.skipTest('no gcc')
        ok, stopped = (0, False), (1, True)
        for case, expected in (((0xf2, 0x0f, False, 0x0f), ok), ((0xf2, 0x0f, False, 0x10), stopped),
                               ((0xf2, 0, True, 0xfff), ok), ((0xf2, 0, True, 0x1000), stopped),
                               ((0xf6, 0x0f, False, 0x10), ok), ((0xf6, 0x0f, False, 0x0f), stopped)):
            self.assertEqual(self.access(*case), expected, case)

    def test_emitted_code_looks_at_its_bytes_without_the_limit_check(self):
        """cs:ip can lie outside every segment, at a host stub: translated code must decline it, not stop the program"""
        if not shutil.which('gcc'): self.skipTest('no gcc')
        sys.path.insert(0, ROOT + '/recomp')
        try: import emit16
        except ImportError: self.skipTest('no capstone')
        with tempfile.TemporaryDirectory() as tmp:
            with open(tmp + '/db', 'w') as f: f.write('%08x 90\n' % (emit16.PM << 16 | 2))
            emit16.emit(tmp + '/db', tmp + '/gen.c', pm=True)
            with open(tmp + '/main.c', 'w') as f:
                f.write('#define RT_PM\n#include <string.h>\n#include "rt.h"\nint step16(CPU *c, uint16_t load);\n'
                        'int main(void) { static CPU cpu; cpu.mem = calloc(PM_MEMTOP + 0x10000, 1); cpu.cs = 0xf100; cpu.ip = 2;\n'
                        '  return step16(&cpu, 0) ? 2 : 0; }\n')
            subprocess.run(['gcc', '-std=c99', '-w', '-I', ROOT + '/recomp', '-o', tmp + '/t', tmp + '/main.c', tmp + '/gen.c'], check=True)
            self.assertEqual(subprocess.run([tmp + '/t'], capture_output=True).returncode, 0)

if __name__ == '__main__': unittest.main()
