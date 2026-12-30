#!/usr/bin/env python3
"""End-to-end check of the multi-DLL route (the one Visual C++ 5 and 6 take) with no vendor software: compile a tiny
program and two DLLs with mingw, recompile them, and compare the output with the expected text. Covers a static import
of code and data, DllMain order, LoadLibrary with GetProcAddress, an indirect call, DllMain at
process exit and reserving
memory at a chosen address. usage: tools/selftest_modules.py"""
import json, os, shutil, struct, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CC = shutil.which('i686-w64-mingw32-gcc') or sys.exit('selftest_modules needs i686-w64-mingw32-gcc')
BASE = '''#include <windows.h>
__declspec(dllexport) int counter;
__declspec(dllexport) int add(int a, int b) { return a + b; }
static void say(const char *s) { DWORD done; WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), s, 5, &done, 0); }
BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID r) { (void)h; if (why == 1) counter = 5; if (why == 0 && r) say("base\\n"); return 1; }
'''
LATE = '''#include <windows.h>
static int extra;
__declspec(dllimport) int counter;
__declspec(dllexport) int twice(int x) { return 2 * x + extra; }
static void say(const char *s) { DWORD done; WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), s, 5, &done, 0); }
BOOL WINAPI DllMain(HINSTANCE h, DWORD why, LPVOID r) { (void)h; if (why == 1) extra = 10 * counter; if (why == 0 && r) say("late\\n"); return 1; }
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
/* mapping a file leaves its position where it was (CVTRES 8.00 hashes a mapped file, then reads it); two random calls
   differ (CL 8.00 names a temporary file with one and asks again while that file exists) */
static int position_and_random(void) {
    HANDLE f = CreateFileA("pos.bin", GENERIC_READ | GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0), m; DWORD done; char *p;
    HCRYPTPROV c; DWORD a = 0, b = 0;
    WriteFile(f, "abcd", 4, &done, 0); SetFilePointer(f, 1, 0, FILE_BEGIN);
    m = CreateFileMappingA(f, 0, PAGE_READONLY, 0, 0, 0); p = MapViewOfFile(m, FILE_MAP_READ, 0, 0, 0);
    if (!p || SetFilePointer(f, 0, 0, FILE_CURRENT) != 1) return 1;
    UnmapViewOfFile(p);
    if (!CryptAcquireContextA(&c, 0, 0, PROV_RSA_FULL, CRYPT_VERIFYCONTEXT)) return 2;
    CryptGenRandom(c, 4, (BYTE *)&a); CryptGenRandom(c, 4, (BYTE *)&b);
    return a == b ? 3 : 0;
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
    /* the current folder is D:\\ itself (Visual C++ 8.0 stores it in a /Zi object) */
    { char d[16]; if (GetFullPathNameA(".", 16, d, 0) != 3 || d[2] != '\\\\') return 6; if (GetFullPathNameA("D:.", 16, d, 0) != 3 || d[2] != '\\\\') return 7; }
    /* the size by handle is where Windows has it (Visual C++ 8.0 records each header's size for /ZI) */
    { HANDLE f = CreateFileA("size.bin", GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); DWORD done; BY_HANDLE_FILE_INFORMATION i;
      WriteFile(f, "abcd", 4, &done, 0);
      if (!GetFileInformationByHandle(f, &i) || i.nFileSizeLow != 4 || i.nFileSizeHigh || i.nNumberOfLinks != 1) return 8;
      CloseHandle(f); }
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
/* sizes and paths a program gives the host: one case a run, picked by the file bounds.N. 0: as it should be */
static int refused(const char *dll) { SetLastError(0); return LoadLibraryExA(dll, 0, LOAD_LIBRARY_AS_DATAFILE) || GetLastError() != 193; }
/* a handler that takes its arguments off the stack and writes over two first: both are its right (Windows keeps its own
   stack pointer and its own copies) */
int clobbered_to; extern char pop_after[]; int pop_fault(void);
__asm__(".globl _pop_handler\\n_pop_handler: mov 12(%esp),%eax\\n movl $_pop_after,0xb8(%eax)\\n movl $0,12(%esp)\\n movl $0,4(%esp)\\n"
        " xor %eax,%eax\\n ret $16\\n"
        ".globl _pop_fault\\n.globl _pop_after\\n_pop_fault: push $_pop_handler\\n push %fs:0\\n mov %esp,%fs:0\\n mov %esp,_clobbered_to\\n"
        " xor %eax,%eax\\n mov 4(%eax),%eax\\n_pop_after: mov _clobbered_to,%esp\\n pop %fs:0\\n add $4,%esp\\n mov $42,%eax\\n ret\\n");
static int bound(int n) {
    char text[8]; DWORD done, got = 0; HANDLE f;
    if (n == 1) { HCRYPTPROV c; HCRYPTHASH h;
        CryptAcquireContextA(&c, 0, 0, PROV_RSA_FULL, CRYPT_VERIFYCONTEXT); CryptCreateHash(c, CALG_MD5, 0, 0, &h);
        SetLastError(0); if (CryptHashData(h, (BYTE *)text, 0xfffffff0u, 0) || GetLastError() != 87) return 1;
        return !CryptHashData(h, (BYTE *)text, 8, 0); }
    if (n == 2) return VirtualAlloc(0, 0xfffff001u, MEM_RESERVE, PAGE_NOACCESS) || VirtualAlloc(0, 0xffffffffu, MEM_COMMIT, PAGE_READWRITE);
    if (n == 3) return refused("short.dll");
    if (n == 4) return refused("wrap.dll");
    if (n == 5) return refused("sect.dll");
    if (n == 6) return refused("headers.dll");
    if (n == 7) return refused("folder.dll");
    if (n == 8) {                                                /* a file copied onto itself keeps what it holds */
        f = CreateFileA("self.bin", GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); WriteFile(f, "abcd", 4, &done, 0); CloseHandle(f);
        if (CopyFileA("self.bin", "D:\\\\SELF.BIN", FALSE) || CopyFileA("self.bin", "self.bin", FALSE)) return 1;
        f = CreateFileA("self.bin", GENERIC_READ, 0, 0, OPEN_EXISTING, 0, 0); ReadFile(f, text, 8, &got, 0); return got != 4; }
    if (n == 9) {                                                /* no way out from the drive's root, and no drive E: */
        f = CreateFileA("D:\\\\..\\\\..\\\\escaped.bin", GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); if (f == INVALID_HANDLE_VALUE) return 1;
        CloseHandle(f);
        return CreateFileA("E:\\\\nowhere.bin", GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0) != INVALID_HANDLE_VALUE; }
    if (n == 10) return pop_fault() != 42;
    if (n == 11) {                                               /* a folder and STARTUPINFOW are not read: docs/quirks.md */
        STARTUPINFOW si; PROCESS_INFORMATION pi; DWORD code = 0; WCHAR line[] = L"C:\\\\BIN\\\\APP.EXE child"; unsigned i;
        for (i = 0; i < sizeof si; i++) ((char *)&si)[i] = 0;
        si.cb = sizeof si;
        if (!CreateProcessW(0, line, 0, 0, TRUE, 0, 0, L"E:\\\\no\\\\such\\\\folder", &si, &pi)) return 1;
        GetExitCodeProcess(pi.hProcess, &code); return code != 3; }
    if (n == 12) {                                               /* only a data file loads this way: docs/quirks.md */
        SetLastError(0); if (LoadLibraryExA("base.dll", 0, 0) || GetLastError() != 126) return 1;
        return !LoadLibraryExA("C:\\\\BIN\\\\BASE.DLL", 0, LOAD_LIBRARY_AS_DATAFILE); }
    if (n == 13) {                                               /* a host absolute path is that path, not one under D: */
        char dir[400], name[440], full[440]; DWORD k; const char *tail = "/abs.bin";
        f = CreateFileA("abs.txt", GENERIC_READ, 0, 0, OPEN_EXISTING, 0, 0); ReadFile(f, dir, 399, &got, 0); CloseHandle(f);
        for (k = 0; k < got; k++) name[k] = dir[k];
        do name[k++] = *tail; while (*tail++);
        if (!GetFullPathNameA(name, 440, full, 0) || full[0] != 'Z' || full[1] != ':') return 1;
        f = CreateFileA(full, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); if (f == INVALID_HANDLE_VALUE) return 2;
        WriteFile(f, "abcd", 4, &done, 0); CloseHandle(f);
        f = CreateFileA(name, GENERIC_READ, 0, 0, OPEN_EXISTING, 0, 0); if (f == INVALID_HANDLE_VALUE) return 3;
        ReadFile(f, text, 8, &got, 0); return got != 4; }
    if (n == 14) {                                               /* temporary files go where TOOL_TMP says */
        char name[440]; DWORD k = GetEnvironmentVariableA("TMP", name, 400); const char *tail = "\\\\tmp.bin";
        if (!k || k >= 400) return 1;
        do name[k++] = *tail; while (*tail++);
        f = CreateFileA(name, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); return f == INVALID_HANDLE_VALUE; }
    /* Visual C++ 6.0 names its temporary files after the thread: two copies running at once must differ */
    if (n == 15) return GetCurrentThreadId() != GetCurrentProcessId();
    if (n == 16) {                  /* a relative .. is the folder above, never one of the same name here: /I../inc */
        char full[440];
        f = CreateFileA("..\\\\beside.bin", GENERIC_READ, 0, 0, OPEN_EXISTING, 0, 0); if (f == INVALID_HANDLE_VALUE) return 1;
        ReadFile(f, text, 8, &got, 0); CloseHandle(f); if (got != 2 || text[0] != 'u') return 2;
        /* and its full name, which a compiler may ask for, is the same file */
        if (!GetFullPathNameA("..\\\\beside.bin", 440, full, 0) || full[0] != 'Z') return 3;
        f = CreateFileA(full, GENERIC_READ, 0, 0, OPEN_EXISTING, 0, 0); if (f == INVALID_HANDLE_VALUE) return 4;
        got = 0; ReadFile(f, text, 8, &got, 0); return got != 2 || text[0] != 'u'; }
    return 99;
}
void start(void) {
    { const char *c = GetCommandLineA(); while (*c) c++; if (c[-1] == 'd' && c[-2] == 'l' && c[-3] == 'i') ExitProcess(3); }
    { char name[] = "bounds.00"; int k; for (k = 1; k <= 16; k++) { name[7] = (char)('0' + k / 10); name[8] = (char)('0' + k % 10);
          if (GetFileAttributesA(name) != INVALID_FILE_ATTRIBUTES) ExitProcess((UINT)(100 + bound(k))); } }
    /* an exit code with the top bit set ends the program too: MIDL 3.01 reports its own fault with 0xC0000005 */
    if (GetFileAttributesA("negative.exit") != INVALID_FILE_ATTRIBUTES) ExitProcess(0xC0000005u);
    int (*twice)(int) = (int (*)(int))GetProcAddress(LoadLibraryA("late"), "twice");
    int s = 0, i, n = 0; char text[32], rev[16]; DWORD done;
    for (i = 0; i < 1000; i++) s = add(s, i);
    for (s = twice(s) + counter; s; s /= 10) rev[n++] = (char)('0' + s % 10);
    for (i = 0; i < n; i++) text[i] = rev[n - 1 - i];
    text[n++] = '\\n';
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), text, (DWORD)n, &done, 0);
    { int wrong = reserve(); if (!wrong && view()) wrong = 20; if (!wrong && (wrong = names())) wrong += 30; if (!wrong && top_down()) wrong = 40; if (!wrong && null_pointer()) wrong = 45; if (!wrong && (wrong = position_and_random())) wrong += 50; ExitProcess(7 + 5 * wrong); }
}
'''
work = tempfile.mkdtemp(prefix='selftestmod')
os.makedirs(work + '/install/BIN')
def cc(*a): subprocess.run([CC, '-O1', '-fno-builtin', '-nostdlib', *a], cwd=work, check=True)
for name, text in (('base.c', BASE), ('late.c', LATE), ('app.c', APP)): open(f'{work}/{name}', 'w').write(text)
cc('-shared', '-e', '_DllMain@12', 'base.c', '-o', 'install/BIN/BASE.DLL', '-lkernel32', '-Wl,--out-implib,libbase.a')
cc('-shared', '-e', '_DllMain@12', 'late.c', '-o', 'install/BIN/LATE.DLL', 'libbase.a', '-lkernel32')
cc('-e', '_start', 'app.c', '-o', 'install/BIN/APP.EXE', 'libbase.a', '-lkernel32', '-ladvapi32')
spec = work + '/mod.json'
open(spec, 'w').write(json.dumps({'name': 'selftestmod', 'kind': 'pe32', 'exe': 'BIN/APP.EXE', 'gen_env': {'GEN_BLOCKS': '1'},
    'cflags': ['-DMASK=0x7fffffffu', '-DFASTMEM'],
    'modules': [['BIN/APP.EXE', '400000'], ['BIN/BASE.DLL', '800000'], ['BIN/LATE.DLL', 'a00000']]}))
env = dict(os.environ, RECOMP_WORK=work + '/work'); env.pop('TOOL_TMP', None)
r = subprocess.run([sys.executable, ROOT + '/tools/recompile.py', 'build', spec, work + '/install'], env=env, capture_output=True, text=True)
if r.returncode: sys.exit('selftest_modules FAILED to build:\n' + r.stdout[-1000:] + r.stderr[-2000:])
exe = work + '/work/selftestmod/build/linux-x64/selftestmod'
want = b'%d\nlate\nbase\n' % (2 * sum(range(1000)) + 50 + 5)      # the DLLs are detached at exit, the last attached first
for extra in ({}, {'MSC7_INTERP': '1'}):                      # the lifted code, then the interpreter alone
  r = subprocess.run([exe], cwd=work, env=dict(env, TOOLSET=work + '/install', STATS='1', **extra), capture_output=True, timeout=120)
  if (r.stdout, r.returncode) != (want, 7): sys.exit(f'selftest_modules FAILED: {r.stdout!r} exit {r.returncode}, wanted {want!r} exit 7\n{r.stderr.decode()[-1000:]}')
  print(r.stderr.decode().strip())
open(work + '/negative.exit', 'w').close()
r = subprocess.run([exe], cwd=work, env=dict(env, TOOLSET=work + '/install'), capture_output=True, timeout=120)
if r.returncode != 5: sys.exit(f'selftest_modules FAILED: ExitProcess(0xC0000005) gave exit {r.returncode}, wanted 5')
os.remove(work + '/negative.exit')
def dll(nsec=0, image=0x1000, headers=0x200, size=0x200):
    d = bytearray(size); d[:2] = b'MZ'; struct.pack_into('<I', d, 60, 64); d[64:68] = b'PE\0\0'
    struct.pack_into('<H', d, 70, nsec); struct.pack_into('<H', d, 84, 0xe0); struct.pack_into('<II', d, 64 + 24 + 56, image, headers)
    return bytes(d)
job = work + '/job'; os.makedirs(job + '/folder.dll')
wrap = bytearray(dll()); struct.pack_into('<I', wrap, 60, 0xfffffff0)
for name, data in (('short.dll', b'MZ'), ('wrap.dll', bytes(wrap)), ('sect.dll', dll(nsec=0xffff)),
                   ('headers.dll', dll(image=0x1000, headers=0x200000, size=0x300000))):
    with open(f'{job}/{name}', 'wb') as f: f.write(data)
CASES = ['CryptHashData length', 'VirtualAlloc size', 'short DLL', 'DLL header offset that wraps', 'DLL section table', 'DLL header size',
         'a folder as a DLL', 'copy onto itself', 'path out from the root of the drive', 'handler that pops its arguments', 'CreateProcessW folder',
         'LoadLibraryExA flags', 'host absolute path', 'TOOL_TMP', 'thread id differs between processes', 'relative path above the folder']
for where, content in ((work, b'up'), (job, b'down')):
    with open(where + '/beside.bin', 'wb') as f: f.write(content)
outside = tempfile.mkdtemp(prefix='selftestabs')               # not under the job folder
with open(job + '/abs.txt', 'w') as f: f.write(outside)
failed = []
for k, what in enumerate(CASES, 1):
    mark = f'{job}/bounds.{k:02}'; open(mark, 'w').close()
    try: r = subprocess.run([exe], cwd=job, env=dict(env, TOOLSET=work + '/install', TOOL_TMP=outside), capture_output=True, timeout=30)
    except subprocess.TimeoutExpired: failed.append(f'{what}: did not end'); continue
    finally: os.remove(mark)
    if r.returncode != 100: failed.append(f'{what}: exit {r.returncode} {r.stderr.decode(errors="replace").strip()[-200:]}')
for name in ('abs.bin', 'tmp.bin'):
    if not os.path.exists(f'{outside}/{name}'): failed.append(f'{name} was not written to its folder outside the job')
shutil.rmtree(outside)
if os.path.exists(work + '/escaped.bin'): failed.append('a file was written outside the job folder')
if failed: sys.exit('selftest_modules FAILED:\n' + '\n'.join(failed))
# A host key: the size GetStartupInfoA reports is the host's own (68 here) unless the spec's startupinfo_size says another.
SI = '''#include <windows.h>
void start(void) { STARTUPINFOA si; GetStartupInfoA(&si); ExitProcess(si.cb); }
'''
open(f'{work}/si.c', 'w').write(SI)
cc('-e', '_start', 'si.c', '-o', 'install/BIN/SI.EXE', '-lkernel32')
for name, key, want_cb in (('selftestsi', None, 68), ('selftestsikey', 60, 60)):
    si_spec = {'name': name, 'kind': 'pe32', 'exe': 'BIN/SI.EXE', 'gen_env': {'GEN_BLOCKS': '1'},
               'cflags': ['-DMASK=0x7fffffffu', '-DFASTMEM'], 'modules': [['BIN/SI.EXE', '400000']]}
    if key: si_spec['startupinfo_size'] = key
    open(f'{work}/{name}.json', 'w').write(json.dumps(si_spec))
    r = subprocess.run([sys.executable, ROOT + '/tools/recompile.py', 'build', f'{work}/{name}.json', work + '/install'], env=env,
                       capture_output=True, text=True)
    if r.returncode: sys.exit(f'selftest_modules FAILED to build {name}:\n' + r.stdout[-1000:] + r.stderr[-2000:])
    r = subprocess.run([f'{work}/work/{name}/build/linux-x64/{name}'], cwd=work, env=dict(env, TOOLSET=work + '/install'),
                       capture_output=True, timeout=120)
    if r.returncode != want_cb: sys.exit(f'selftest_modules FAILED: {name} reported a startup info size of {r.returncode}, wanted {want_cb}\n{r.stderr.decode()[-1000:]}')
shutil.rmtree(work); print(f'selftest_modules ok, {len(CASES)} bounds cases')
