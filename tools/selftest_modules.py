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
    VirtualAlloc(0, 0x1000, MEM_RESERVE, PAGE_NOACCESS);
    if ((unsigned)VirtualAlloc(0, 0x1000, MEM_RESERVE, PAGE_NOACCESS) & 0xffff) return 7;     /* on a 64 KB boundary */
    return 0;
}
/* a view takes five arguments: a sixth word on the stack is not a chosen address */
static int view(void) {
    HANDLE f = CreateFileA("map.bin", GENERIC_READ | GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0), m; DWORD done; char *p;
    WriteFile(f, "abcd", 4, &done, 0); m = CreateFileMappingA(f, 0, PAGE_READONLY, 0, 0, 0);
    __asm__ volatile ("push $0x50001234; push $0; push $0; push $0; push $4; push %1; call *%2; pop %%ecx"
                      : "=a"(p) : "r"(m), "r"(MapViewOfFile) : "ecx", "edx", "memory");
    return !p || p[0] != 'a' || p[3] != 'd';
}
/* names come back as they are on the disk, a folder with its separator too; a missing file has none */
static int names(void) {
    typedef DWORD (WINAPI *Long)(const WCHAR *, WCHAR *, DWORD);
    Long full = (Long)GetProcAddress(LoadLibraryA("kernel32.dll"), "GetLongPathNameW"); WCHAR out[64]; int i;
    static const WCHAR ask[] = L"c:\\\\bin\\\\", want[] = L"c:\\\\BIN\\\\";
    if (!full) return 1;
    if (full(ask, out, 64) != 7) return 2;
    for (i = 0; i < 7; i++) if (out[i] != want[i]) return 3;
    if (GetShortPathNameW(ask, out, 64) != 7 || out[3] != 'B') return 4;
    if (full(L"c:\\\\bin\\\\nothing", out, 64)) return 5;
    return 0;
}
static int top_down(void) {
    char *low = VirtualAlloc(0, 0x10000, MEM_RESERVE, PAGE_NOACCESS), *high = VirtualAlloc(0, 0x10000, MEM_RESERVE | MEM_TOP_DOWN, PAGE_NOACCESS);
    char *next = VirtualAlloc(0, 0x10000, MEM_RESERVE, PAGE_NOACCESS);
    return !(high > next && next > low);
}
/* a null pointer raises an exception the program can catch, which is how a compiler reports an internal error */
int caught, where, saved_sp; extern char np_after[]; int np(int write);
EXCEPTION_DISPOSITION __cdecl np_handler(EXCEPTION_RECORD *r, void *frame, CONTEXT *c, void *d) {
    (void)frame; (void)d;
    if (r->ExceptionCode != 0xc0000005 || r->NumberParameters != 2) return ExceptionContinueSearch;
    caught++; where = (int)r->ExceptionInformation[1] + 1000 * (int)r->ExceptionInformation[0];
    c->Eip = (DWORD)np_after; return ExceptionContinueExecution;
}
__asm__(".globl _np\\n.globl _np_after\\n_np: mov 4(%esp),%ecx\\n push $_np_handler\\n push %fs:0\\n mov %esp,%fs:0\\n mov %esp,_saved_sp\\n"
        " xor %eax,%eax\\n test %ecx,%ecx\\n jne 2f\\n mov 9(%eax),%edx\\n jmp 1f\\n2: movl $5,4(%eax)\\n jmp 1f\\n"
        "_np_after: mov _saved_sp,%esp\\n1: pop %fs:0\\n add $4,%esp\\n mov _where,%eax\\n ret\\n");
static int null_pointer(void) { return np(0) != 9 || np(1) != 1004 || caught != 2; }
void start(void) {
    int (*twice)(int) = (int (*)(int))GetProcAddress(LoadLibraryA("late"), "twice");
    int s = 0, i, n = 0; char text[32], rev[16]; DWORD done;
    for (i = 0; i < 1000; i++) s = add(s, i);
    for (s = twice(s) + counter; s; s /= 10) rev[n++] = (char)('0' + s % 10);
    for (i = 0; i < n; i++) text[i] = rev[n - 1 - i];
    text[n++] = '\\n';
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), text, (DWORD)n, &done, 0);
    { int wrong = reserve(); if (!wrong && view()) wrong = 20; if (!wrong && (wrong = names())) wrong += 30; if (!wrong && top_down()) wrong = 40; if (!wrong && null_pointer()) wrong = 45; ExitProcess(7 + 5 * wrong); }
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
want = b'%d\n' % (2 * sum(range(1000)) + 50 + 5)
for extra in ({}, {'MSC7_INTERP': '1'}):                      # the lifted code, then the interpreter alone
  r = subprocess.run([exe], cwd=work, env=dict(env, TOOLSET=work + '/install', STATS='1', **extra), capture_output=True, timeout=120)
  if (r.stdout, r.returncode) != (want, 7): sys.exit(f'selftest_modules FAILED: {r.stdout!r} exit {r.returncode}, wanted {want!r} exit 7\n{r.stderr.decode()[-1000:]}')
  print(r.stderr.decode().strip())
shutil.rmtree(work); print('selftest_modules ok')
