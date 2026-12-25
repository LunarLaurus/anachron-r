#!/usr/bin/env python3
"""End-to-end check of the multi-DLL route (the one Visual C++ 5 and 6 take) with no vendor software: compile a tiny
program and two DLLs with mingw, recompile them, and compare the output with the expected text. Covers a static import
of code and data, DllMain order, LoadLibrary with GetProcAddress, an indirect call and reserving
memory at a chosen address. usage: tools/selftest_modules.py"""
import json, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CC = shutil.which('i686-w64-mingw32-gcc') or sys.exit('selftest_modules needs i686-w64-mingw32-gcc')
BASE = '''#include <windows.h>
__declspec(dllexport) int counter;
__declspec(dllexport) int add(int a, int b) { return a + b; }
BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID r) { (void)h; (void)r; if (why == 1) counter = 5; return 1; }
'''
LATE = '''#include <windows.h>
static int extra;
__declspec(dllimport) int counter;
__declspec(dllexport) int twice(int x) { return 2 * x + extra; }
BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID r) { (void)h; (void)r; if (why == 1) extra = 10 * counter; return 1; }
'''
APP = '''#include <windows.h>
__declspec(dllimport) int counter;
__declspec(dllimport) int add(int, int);
/* reserving at a chosen address, as LINK does behind its .ilk mapping: the number of the first wrong answer */
static int reserve(void) {
    char *at = (char *)0x43ff0000, *hole = (char *)0x3fff0000;
    if (VirtualAlloc(at, 0x10000, MEM_RESERVE, PAGE_NOACCESS) != at) return 1;
    if (VirtualAlloc(at, 0x10000, MEM_RESERVE, PAGE_NOACCESS)) return 2;            /* taken */
    if (VirtualAlloc(at, 0x1000, MEM_COMMIT, PAGE_READWRITE) != at) return 3;       /* committing inside it */
    at[5] = 1;
    if (!VirtualFree(at, 0, MEM_RELEASE)) return 4;
    if (VirtualAlloc(at, 0x10000, MEM_RESERVE, PAGE_NOACCESS) != at || at[5]) return 5;
    if (VirtualAlloc(hole, 0x20000, MEM_RESERVE, PAGE_NOACCESS)) return 6;          /* reaches 0x40000000 */
    return 0;
}
void start(void) {
    int (*twice)(int) = (int (*)(int))GetProcAddress(LoadLibraryA("late"), "twice");
    int s = 0, i, n = 0; char text[32], rev[16]; DWORD done;
    for (i = 0; i < 1000; i++) s = add(s, i);
    for (s = twice(s) + counter; s; s /= 10) rev[n++] = (char)('0' + s % 10);
    for (i = 0; i < n; i++) text[i] = rev[n - 1 - i];
    text[n++] = '\\n';
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), text, (DWORD)n, &done, 0);
    ExitProcess(7 + 10 * reserve());
}
'''
work = tempfile.mkdtemp(prefix='selftestmod')
os.makedirs(work + '/install/BIN')
def cc(*a): subprocess.run([CC, '-O1', '-fno-builtin', '-nostdlib', *a], cwd=work, check=True)
for name, text in (('base.c', BASE), ('late.c', LATE), ('app.c', APP)): open(f'{work}/{name}', 'w').write(text)
cc('-shared', '-e', '_DllMain@12', 'base.c', '-o', 'install/BIN/BASE.DLL', '-Wl,--out-implib,libbase.a')
cc('-shared', '-e', '_DllMain@12', 'late.c', '-o', 'install/BIN/LATE.DLL', 'libbase.a')
cc('-e', '_start', 'app.c', '-o', 'install/BIN/APP.EXE', 'libbase.a', '-lkernel32')
spec = work + '/mod.json'
open(spec, 'w').write(json.dumps({'name': 'selftestmod', 'kind': 'pe32', 'exe': 'BIN/APP.EXE', 'gen_env': {'GEN_BLOCKS': '1'},
    'cflags': ['-DMASK=0x7fffffffu', '-DFASTMEM'],
    'modules': [['BIN/APP.EXE', '400000'], ['BIN/BASE.DLL', '800000'], ['BIN/LATE.DLL', 'a00000']]}))
env = dict(os.environ, RECOMP_WORK=work + '/work')
r = subprocess.run([sys.executable, ROOT + '/tools/recompile.py', 'build', spec, work + '/install'], env=env, capture_output=True, text=True)
if r.returncode: sys.exit('selftest_modules FAILED to build:\n' + r.stdout[-1000:] + r.stderr[-2000:])
exe = work + '/work/selftestmod/build/linux-x64/selftestmod'
r = subprocess.run([exe], env=dict(env, TOOLSET=work + '/install', STATS='1'), capture_output=True, timeout=60)
want = b'%d\n' % (2 * sum(range(1000)) + 50 + 5)
if (r.stdout, r.returncode) != (want, 7): sys.exit(f'selftest_modules FAILED: {r.stdout!r} exit {r.returncode}, wanted {want!r} exit 7\n{r.stderr.decode()[-1000:]}')
print(r.stderr.decode().strip()); shutil.rmtree(work); print('selftest_modules ok')
