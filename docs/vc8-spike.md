# Visual C++ 8.0 (2005): recompilation spike

Date: 2026-12-25. Branch `lane-vc8`. No vendor file or generated code is committed.

## Verdict

**Later (2026-12-26):** `/Zi` and `/ZI` now match and `link /DEBUG` runs, without parity. `winbind` was not needed. See
[microsoft.md](microsoft.md) and [status.md](status.md). The text below is the spike as written.

- **Go** for `CL` with `C1`, `C1XX` and `C2` (`/c` and `/Z7`) and for `LINK` without `/DEBUG`. The original runs under Wine
  here for these cases. The one loader gap found is the message DLL `1033/clui.dll` (below).
- **Not yet** for `/Zi`, `/ZI` and `LINK /DEBUG`. `MSPDB80` talks to a separate server, `MSPDBSRV.EXE`, over RPC. The host
  has no RPC. The original also fails these under Wine here because `ntlm_auth` is not installed.

Not done in the spike: no build, no recompiled binary, no parity comparison. Those followed: see [status.md](status.md).

## Source

`VC.iso`, the Visual C++ 2005 Express offline image from download.microsoft.com, 485,089,280 bytes, sha256
`5ae700d0285d94ec6df23828c7dc9f5634cd250363bed72e486916af22ff9545`. Unpacked with `7z`, `cabextract` and `msiinfo`.
No installer was run. The files are kept outside the repository.

The compiler and linker are in `Ixpvc.exe` (`vcsetup.msi`, `vcsetup1.cab`). The CRT is in the merge module
`Microsoft_VC80_CRT_x86.msm`, a stream of `vcsetup.msi`. The `msvcr80.dll` at the root of the image is the same file.

## Modules

`Code` is the virtual size of the executable sections. All are PE32 x86 dated 2005-09-23 except `msdis150` (2005-07-11).
No module forwards an export.

| file | version | code bytes | relocations | needed for |
|---|---|---:|---|---|
| `cl.exe` | 14.00.50727.42 | 46,921 | no | driver, TLS directory |
| `c1.dll` | 14.00.50727.42 | 452,437 | yes | C front end |
| `c1xx.dll` | 14.00.50727.42 | 1,802,719 | yes | C++ front end |
| `c2.dll` | 14.00.50727.42 | 1,898,683 | yes | back end, `/LTCG` |
| `link.exe` | 8.00.50727.42 | 659,138 | no | linker |
| `mspdb80.dll` | 8.00.50727.42 | 158,477 | yes | imported by `cl`, `c1`, `c1xx`, `c2`, `link` |
| `msobj80.dll` | 8.00.50727.42 | 50,820 | yes | delay import of `c2` and `mspdbcore` |
| `msvcr80.dll` | 8.00.50727.42 | 402,026 | yes | C run-time of all of them |
| `msvcp80.dll` | 8.00.50727.42 | 210,840 | yes | imported by `c1` and `c1xx` |
| `mspdbcore.dll` | 8.00.50727.42 | 242,817 | yes | imported by `mspdbsrv` (PDB only) |
| `mspdbsrv.exe` | 8.00.50727.42 | 101,108 | no | PDB server (PDB only) |
| `msdis150.dll` | 1.50.50711.0 | 233,085 | yes | delay import of `link` (disassembly) |
| `cvtres.exe` | 8.00.50727.42 | 19,386 | no | `.res` input to `link` |
| `1033/clui.dll` | 14.00.50727.42 | 0 | yes | messages of the compiler, resources only |
| `1033/linkui.dll` | 8.00.50727.42 | 0 | yes | messages of `link`, resources only |
| `1033/cvtresui.dll` | 8.00.50727.42 | 0 | yes | messages of `cvtres`, resources only |

Optional parts not extracted: `pgodb80.dll` (PGO), `c1ast.dll`, `c1xxast.dll`, `mspft80.dll` (`/analyze`). `c1xx` and `c2`
also delay-import COM and .NET DLLs (`mscoree`, `ole32`, `oleaut32`, `tlbref`) for `#import` and `/clr`.

`cl.exe` searches for `clui.dll` in a language folder (`GetUserDefaultUILanguage`, `GetFileAttributesW`). The host
needs `LoadLibraryW` and `LoadLibraryExW` in its module calls, which only handle the `A` form of `LoadLibrary` today.
It also needs a way to load a DLL with no code from a subfolder: `gen32.py` expects an entry point inside a section.

Counted limits in `native/modules.c` are enough: 16 modules in the table above against `MAXMOD` 16 (no room left if all
are in one build. A compiler spec needs 9) and 242 distinct external names in the first nine modules against
`MAXSTUB` 512.

## Loading `msvcr80`

- Every module except `msvcr80`, `msvcp80` and `msdis150` embeds a manifest that asks for the side-by-side assembly
  `Microsoft.VC80.CRT` 8.0.50608.0 (`x86`, key `1fc8b3b9a1e18e3b`). The image ships 8.0.50727.42 with its manifest and a
  publisher policy merge module.
- The host binds imports to modules by base name and ignores manifests. That needs no change.
- `msvcr80` checks how it was loaded. It looks up `FindActCtxSectionStringW` in `kernel32` by name. When the lookup
  returns NULL the check returns success (read from the disassembly). The host returns NULL for names it does not know,
  so **no activation context is needed**.

## New host features

| feature | how the CRT asks | what the host needs |
|---|---|---|
| Fiber local storage | `GetProcAddress` for `FlsAlloc` and three others. Falls back to `Tls*` if any is missing | nothing |
| `EncodePointer`, `DecodePointer` | `GetProcAddress`. The pointer passes through unchanged if missing | nothing |
| Activation context | see above | nothing |
| Security cookie | `GetSystemTimeAsFileTime`, process id, thread id, `GetTickCount`, `QueryPerformanceCounter` | nothing: none of them is in the missing lists |
| `IsProcessorFeaturePresent` | `GetProcAddress`. Asks for feature 0 (the Pentium `FDIV` erratum) and runs its own x87 test if missing | nothing |
| PDB server | `mspdb80` opens an `ncalrpc` endpoint and can start `mspdbsrv.exe -start -spawn` | RPC between two processes. The other route is a bridge to `mspdbcore` in one process |
| Threads | `CreateThread` is imported by `cl`, `msvcr80` and `mspdbcore`. No module called it in the three Wine runs below | nothing known |

The interpreter (Unicorn) ran `movsd`, `addpd`, `pshufd` and `stmxcsr` with the setup unchanged and reports SSE2 in
`CPUID`.

## Imports the host does not provide yet

Counted as `tools/recompile.py imports` does (no `IS("name")` in `native/pass.c` or `native/modules.c`), after removing
imports that another of the first nine modules satisfies. The last four modules also count imports satisfied among
all thirteen. Delay imports are not counted.

`InterlockedCompareExchange`, `IsDebuggerPresent` and `TerminateProcess` are missing in nearly every module. Inference:
they come from the C run-time's startup lock and failure paths, which the compiler links into each module.

Union over the first nine modules: **83**. The same nine roles in Visual C++ 7.1, which is at parity, give **38**. An
import can be missing and never called. 46 of the 83 are not in the 7.1 list.

Three runs of the original under Wine (`/O2` on a C file, `/O2 /EHsc` on a C++ file, one link) called **15** of them:
`CreateFileMappingW`, `CryptAcquireContextW`, `DeleteFileW`, `FindFirstFileW`, `GetDiskFreeSpaceExW`, `GetDriveTypeW`,
`GetEnvironmentVariableW`, `GetModuleHandleW`, `GetSystemDirectoryW`, `GetUserDefaultUILanguage`,
`InterlockedCompareExchange`, `LoadLibraryExW`, `LoadLibraryW`, `RegOpenKeyExW`, `lstrcmpiW`. This is a lower bound.

- `cl.exe` (24): advapi32: CryptAcquireContextW, RegOpenKeyExW, RegQueryValueExW; kernel32: CreateDirectoryW, CreateMutexW, CreatePipe, CreateProcessW, CreateThread, ExpandEnvironmentStringsA, FindFirstFileW, FindNextFileW, GetDiskFreeSpaceExW, GetEnvironmentVariableW, GetModuleHandleW, GetStartupInfoW, GetUserDefaultUILanguage, InterlockedCompareExchange, IsDebuggerPresent, LoadLibraryExW, LoadLibraryW, OpenEventW, SetEnvironmentVariableW, TerminateProcess; shell32: SHGetFolderPathW
- `c1.dll` (20): advapi32: CryptAcquireContextW, CryptCreateHash, CryptDestroyHash, CryptGetHashParam, CryptHashData; kernel32: CreateFileMappingW, CreateSemaphoreW, FindFirstFileW, FindNextFileW, FormatMessageW, GetComputerNameW, GetEnvironmentVariableW, GetModuleHandleW, GetUserDefaultUILanguage, InterlockedCompareExchange, IsDebuggerPresent, LoadLibraryExW, OpenFileMappingW, OpenProcess, TerminateProcess
- `c1xx.dll` (21): kernel32: CreateFileMappingW, CreateSemaphoreW, FindFirstFileW, FindNextFileW, FormatMessageW, GetComputerNameW, GetEnvironmentVariableW, GetFileAttributesExW, GetModuleHandleW, GetUserDefaultUILanguage, InterlockedCompareExchange, IsDebuggerPresent, LoadLibraryExW, LoadLibraryW, LockFileEx, OpenFileMappingW, OpenProcess, TerminateProcess, UnlockFileEx, lstrcmpiW; user32: UnregisterClassA
- `c2.dll` (13): kernel32: CreateFileMappingW, CreateSemaphoreW, FindFirstFileW, FindNextFileW, GetEnvironmentVariableW, GetModuleHandleW, GetTempFileNameW, GetTempPathW, GetUserDefaultUILanguage, InterlockedCompareExchange, IsDebuggerPresent, LoadLibraryExW, TerminateProcess
- `link.exe` (30): advapi32: CryptAcquireContextW, CryptCreateHash, CryptDestroyHash, CryptGetHashParam, CryptHashData, RegOpenKeyExW, RegQueryValueExW; kernel32: CopyFileW, CreateEventW, CreateFileMappingW, CreateMutexW, CreateProcessW, DeleteFileW, ExpandEnvironmentStringsW, FindFirstFileW, FindNextFileW, FormatMessageW, GetDriveTypeW, GetFileAttributesExW, GetModuleHandleW, GetTempFileNameW, GetTempPathW, GetUserDefaultUILanguage, InterlockedCompareExchange, IsDebuggerPresent, LoadLibraryExW, LoadLibraryW, SetEnvironmentVariableW, TerminateProcess, lstrcmpiW
- `mspdb80.dll` (25): advapi32: CryptCreateHash, CryptDestroyHash, CryptGetHashParam, CryptHashData, GetTokenInformation, OpenProcessToken, RegQueryValueExW; kernel32: CreateMutexW, CreateProcessW, ExpandEnvironmentStringsA, ExpandEnvironmentStringsW, InterlockedCompareExchange, IsDebuggerPresent, TerminateProcess; rpcrt4: NdrClientCall2, NdrServerCall2, RpcBindingFree, RpcBindingFromStringBindingW, RpcBindingSetAuthInfoExW, RpcStringBindingComposeW, RpcStringFreeW; secur32: GetUserNameExW; version: GetFileVersionInfoSizeW, GetFileVersionInfoW, VerQueryValueW
- `msobj80.dll` (3): kernel32: InterlockedCompareExchange, IsDebuggerPresent, TerminateProcess
- `msvcr80.dll` (36): kernel32: Beep, CreateDirectoryA, CreateDirectoryW, CreatePipe, CreateProcessW, CreateThread, DeleteFileW, EnumSystemLocalesA, ExitThread, FindFirstFileW, FindNextFileW, GetDriveTypeW, GetNumberOfConsoleInputEvents, GetSystemDirectoryW, GetTimeFormatA, HeapWalk, IsDebuggerPresent, LoadLibraryW, MoveFileW, PeekConsoleInputA, PeekNamedPipe, ReadConsoleA, ReadConsoleInputA, ReadConsoleInputW, ReadConsoleW, RemoveDirectoryA, RemoveDirectoryW, ResumeThread, SetCurrentDirectoryW, SetEnvironmentVariableW, SetFileAttributesW, SetLocalTime, TerminateProcess, WriteConsoleA, WriteConsoleW; msvcrt: _getdrives
- `msvcp80.dll` (3): kernel32: InterlockedCompareExchange, IsDebuggerPresent, TerminateProcess
- `mspdbcore.dll` (23): advapi32: CryptCreateHash, CryptDestroyHash, CryptGetHashParam, CryptHashData, RegQueryValueExW; kernel32: CopyFileW, CreateFileMappingW, CreateMutexW, CreateThread, CreateWaitableTimerA, DeleteFileW, DeviceIoControl, ExpandEnvironmentStringsA, ExpandEnvironmentStringsW, GetFileAttributesExW, InterlockedCompareExchange, IsDebuggerPresent, ResetEvent, SetFileAttributesW, SetWaitableTimer, SignalObjectAndWait, TerminateProcess, TerminateThread
- `mspdbsrv.exe` (27): advapi32: GetTokenInformation, OpenProcessToken; kernel32: CancelWaitableTimer, CreateEventW, CreateMutexW, CreateWaitableTimerA, ExpandEnvironmentStringsA, GetThreadTimes, InterlockedCompareExchange, IsDebuggerPresent, OpenEventW, OpenProcess, QueryPerformanceFrequency, SetPriorityClass, SetWaitableTimer, TerminateProcess; rpcrt4: NdrClientCall2, NdrServerCall2, RpcBindingInqAuthClientA, RpcMgmtInqStats, RpcMgmtStatsVectorFree, RpcMgmtStopServerListening, RpcServerListen, RpcServerRegisterIf2, RpcServerUnregisterIf, RpcServerUseProtseqEpW; secur32: GetUserNameExW
- `msdis150.dll` (6): kernel32: EnumSystemLocalesA, InterlockedCompareExchange, IsDebuggerPresent, TerminateProcess, WriteConsoleA, WriteConsoleW
- `cvtres.exe` (8): advapi32: CryptCreateHash, CryptDestroyHash, CryptGetHashParam, CryptHashData; kernel32: GetSystemDefaultLangID, InterlockedCompareExchange, IsDebuggerPresent, TerminateProcess

## Instructions `recomp/gen32.py` refuses

A refused instruction is not a blocker: the interpreter runs it. The counts come from `gen32.main` with its own seeding
and with code output replaced by a counter. `link.exe` has no relocations and was counted with `GEN_POINTERS=1`
(without it only 422,161 of its 659,138 code bytes are reached). `Found` includes data decoded as code. Much of `other` is therefore noise
(for example `push es`, `push cs`, `arpl`, `outsd`). It is static and says nothing about how often anything runs.

| module | found | refused | x87 | SSE | MMX | other |
|---|---:|---:|---:|---:|---:|---:|
| `cl.exe` | 13,773 | 33 | 15 | 0 | 0 | 18 |
| `c1.dll` | 142,109 | 1,883 | 239 | 7 | 0 | 1,637 |
| `c1xx.dll` | 546,749 | 1,713 | 286 | 12 | 0 | 1,415 |
| `c2.dll` | 605,612 | 6,024 | 508 | 16 | 1 | 5,499 |
| `link.exe` | 215,719 | 5,393 | 62 | 10 | 0 | 5,321 |
| `mspdb80.dll` | 54,006 | 841 | 41 | 1 | 0 | 799 |
| `msobj80.dll` | 18,076 | 153 | 8 | 0 | 0 | 145 |
| `msvcr80.dll` | 139,603 | 6,369 | 2,330 | 3,822 | 0 | 217 |
| `msvcp80.dll` | 74,355 | 2,956 | 2,927 | 2 | 0 | 27 |
| `mspdbcore.dll` | 87,090 | 1,145 | 31 | 4 | 0 | 1,110 |
| `mspdbsrv.exe` | 19,067 | 20 | 13 | 0 | 0 | 7 |
| `msdis150.dll` | 78,072 | 1,310 | 177 | 37 | 1 | 1,095 |
| `cvtres.exe` | 4,694 | 9 | 0 | 0 | 0 | 9 |
| **total** | **1,998,925** | **27,849** | **6,637** | **3,911** | **2** | **17,299** |

By mnemonic, all thirteen modules:

- **x87:** `fstp` 1891, `fld` 1846, `fnstsw` 391, `fxch` 288, `fmul` 246, `fcomp` 189, `fldz` 181, `fadd` 180, `fcom` 141,
  `fild` 132, `fchs` 121, `fdiv` 104, `fst` 69, `fmulp` 67, `fnstcw` 65, `fsub` 64, `fld1` 54, `faddp` 54, `fldcw` 53,
  `fdivr` 38, the rest under 36 each.
- **SSE:** `mulsd` 411, `addsd` 367, `movlpd` 357, `movapd` 262, `subsd` 212, `mulpd` 211, `movsd` 181, `movd` 168,
  `andpd` 117, `pextrw` 114, `pshufd` 110, `addpd` 109, `xorpd` 101, `mulss` 89, `movss` 86, `psrlq` 84, `psllq` 78,
  `addss` 65, `orpd` 64, `movdqa` 63, `subss` 60, `pinsrw` 56, `movq` 53, the rest under 39 each. 3,822 of 3,911 are in `msvcr80`.
- **MMX:** `psubw` 1, `pminub` 1.
- **Other (largest):** `push` 5580, `pop` 2053, `int3` 1591, `add` 963, `popal` 772, `outsd` 747, `outsb` 654,
  `insb` 544, `insd` 483, `arpl` 428.
- Real and cheap to add: `bsf` (165, mostly `c2`) and `rep ret` (13).

For comparison, Visual C++ 7.1 with the same script and `GEN_POINTERS=1` for its `link.exe` (eleven modules, without
`mspdbcore` and `mspdbsrv`, which it does not have): 1,521,475 found, 22,789 refused (x87 5,748, SSE 764). The first
nine modules of 8.0 have about 1.22 times as many instructions as the same nine of 7.1.

## The original under Wine

Wine 9.0 with a private prefix, removed afterwards. No `#include` was used (headers and libraries were not extracted).

| command | result |
|---|---|
| `cl /c`, `/c /O2 /arch:SSE2`, `/c /EHsc` (C++ with a template and a virtual call) | object written |
| `cl /c /Z7` | object written |
| `link /nodefaultlib` of an empty `main` | `.exe` written |
| `cl /c /Zi` | `C1902: Program database manager mismatch` |
| `link /debug` | `LNK1101: incorrect MSPDB80.DLL version` |

- The `/Zi` failure, from a `+relay` trace: `RpcBindingSetAuthInfoExW` returns 0x6d3 (unknown authentication service).
  Wine reports that `ntlm_auth` (package `winbind`) is not found. That the package fixes it is **not tested**. The cause of
  the `link /debug` failure is assumed to be the same and was not traced.
- With `msvcr80,msvcp80` forced to native, a private assembly beside `cl.exe` was **not** used: the loader reported
  `MSVCR80.dll` not found. What worked: copying the two Microsoft DLLs over Wine's own in
  `drive_c/windows/winsxs/x86_microsoft.vc80.crt_*/` of the private prefix. A `+loaddll` trace then showed them as native.
  `tools/recompile.py verify` would need this step.
- `wineserver` aborted with `free(): invalid pointer` under the agent shell's environment and ran under
  `env -i HOME=... PATH=/usr/bin:/bin`. Which variable causes it was not found. `wine_prefix` already builds a small
  environment.
- Determinism of the objects (timestamps and so on) was not checked.

## Effort by step

Estimates for agent time on this 2-core machine. They are guesses from the counts above and the 7.1 build time in
`docs/microsoft.md` (about 15 minutes for a first build). Nothing here was measured on 8.0.

| step | work | estimate |
|---|---|---|
| 1 | Specs `ms-vc-8.0-r` and `ms-vc-link-8.0-r`, module bases, `GEN_POINTERS` for the two EXEs, resource-only DLLs, first build | 1 to 2 h, of which about 20 min per first build |
| 2 | Host imports actually called, mostly `W` variants of existing calls (including `LoadLibraryW`), Crypt hashing | 3 to 6 h |
| 3 | Wine reference: native CRT in the prefix in `wine_prefix` | 1 h |
| 4 | `CL` parity: `/c` and `/Z7`, C and C++, profiles, differences | 4 to 12 h, the least certain |
| 5 | `LINK` without `/DEBUG`, `/LTCG`, `cvtres` | 3 to 8 h |
| 6 | Headers and libraries for realistic jobs (extract from the same media) | 1 to 2 h |
| 7 | PDB: confirm `ntlm_auth` gives a reference, then RPC or an in-process bridge to `mspdbcore` | separate spike first. Possibly more than steps 1 to 6 together |

## Open questions

- Does installing `winbind` make `/Zi` work under Wine? It is a system change and was not made.
- Do `/Yc` and `/Yu` work without the PDB server? Not tested.
- Which of the 68 untraced missing imports do error paths and other options reach?

## The PDB server, in plain words
With `/Zi`, `/ZI` or `link /DEBUG` the 2005 tools do not write the `.pdb` file themselves. `mspdb80.dll` starts a second
program, `mspdbsrv.exe`, and asks it to do the writing. It asks through Windows RPC (remote procedure call): a function
call whose body runs in another program, carried by `rpcrt4.dll` (`NdrClientCall2` on the asking side, `NdrServerCall2`
on the answering side). The host supplies the Windows calls a tool imports, and it has none of the RPC calls. It also has
no way to run a second program beside the first. Visual C++ 7.1 and earlier write the `.pdb` inside their own process,
which is why they work.

Ways to resolve it, neither tried:

1. **Bridge in one process (preferred).** Load `mspdbcore.dll`, the database engine the server uses, next to
   `mspdb80.dll`. The host answers `NdrClientCall2` by calling the matching server routine directly. Work: read the two
   stub tables, map each procedure number to its server routine and copy arguments across. Needs its own spike.
2. **Real RPC between two processes.** The host gains an RPC layer and process start. Much more code, and two native
   programs to ship.

A separate matter is the original under Wine, needed to compare against. There `/Zi` fails because `ntlm_auth` (package
`winbind`) is missing. Installing it is the first thing to try.
