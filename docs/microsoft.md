# Microsoft C: C 6.00A, C/C++ 7.0, Visual C++ 1.5, 5.0 and 6.0

Visual C++ 5.0 and 6.0 write 32-bit code and have their own section below: [Visual C++ 5.0 and 6.0](#visual-c-50-and-60).
The rest of this page starts with the 16-bit compilers.

Three Microsoft compilers that write 16-bit code for DOS and Windows 3.x, recompiled into native programs. They take
the original `CL` command line and write the same object files.

| Compiler | Program | Build | Toolset | How its passes are lifted |
|---|---|---|---|---|
| C/C++ 7.0 (retail, 1992) | `msc7-r` | `./build.sh TARGET` | `scripts/fetch_toolset.py` fetches it | statically: they are 32-bit PE programs |
| Visual C++ 1.5 (CL 8.00c) | `vc15-r` | `TOOLSET=<vc15> ./build.sh TARGET` | your own | statically, like C 7.0 |
| C 6.00A | `msc6-r` | `./build-msc6.sh TARGET` | your own | traced under DOSBox: they are 16-bit real-mode programs |

`TARGET` is `linux-x64`, `linux-x86`, `windows-x64` or `windows-x86`. A build needs gcc (or mingw-w64 for Windows),
python3 with capstone, and pip, which fetches the Unicorn emulator for the target.

## Running them

    TOOLSET=/path/to/toolset ./build/msc7-r /c /AM /G2 /Ox /Gs file.c

- **The toolset** is the compiler's own folder with `BIN`, `INCLUDE` and `LIB`. Name it with `TOOLSET`, or put it beside
  the program (or up to two folders above it) as `toolset`. `msc6-r` also takes `MSC6_TOOLSET` or `./toolset-msc6`.
- **Drives.** The toolset is drive `C:` and the current directory is drive `D:`; nothing else is visible. Pass relative
  paths and run each compile in its own scratch directory: the compiler writes its temporaries and the object there.
- **Compile only.** Always pass `/c`. `LINK.EXE` runs under a 16-bit DOS extender and is not hosted.
- **Deterministic.** The clock is fixed, so the same input gives the same object.
- **Diagnostics.** `STATS=1` prints how many instructions ran as generated C and how many were interpreted.
  `MSC7_TRACE=1` traces the Win32 calls.

## C/C++ 7.0

`build.sh` lifts the passes `CL`, `C13216`, `C1XX3216`, `C23216` and `C33216` with `recomp/gen32.py`. `Q23`, the
16-bit pass `/Od` builds use, is compiled from C recorded under DOSBox (`scripts/record-q23.sh`, kept in `.deps/q23.c`).
Without it Q23 is interpreted, with the same output.

**Checked:** `validate/validate.py` against the original under the 32-bit DOSBox (linux-x64): the MFC suite's
402 cases with a `windows.h` in the toolset ([validate/README.md](../validate/README.md)): 298 give the same object, 104
the same error, 0 differ. Of the 104, 93 are Windows programs under `/D_DOS`, 6 miss the `min` macro of Microsoft's
header, 4 need `_DEBUG` and 1 has an illegal initialiser. Without `windows.h`, which the disks do not have, the MFC cases
compare only diagnostics. The other suites were last run before this (1877 cases with those MFC reports, 0 differences).

**The C++ heap base is calibrated, not derived.** Debug record order follows where the C++ front end's heap lies, and
`native/pass.c` starts it 0x2000 higher than the host's other passes. The 125 MFC Windows `/Zi` cases used here
could not have been used to choose it, as they did not compile without `windows.h`. All of them match; without the offset 95 of them differ, and at 64 KB higher all 125 do.
Over six sensitive cases, offsets from 0x1000 to 0x2100 match and 0, 0x3000 and above do not. The original's objects for
four sensitive cases stayed the same with 8, 32 or 63 MB of DOS memory, longer environments and an earlier program under
the DPMI host, so nothing tried there gives a rule to derive the figure from. A program much larger than these could
still order debug records differently.

**Making it faster.** Code the static lifter missed runs on Unicorn. Record it and rebuild:

    MSC7_PROFILE=$PWD/profiles/c700 ./build/msc7-r /c ...     # appends the addresses that were interpreted
    sort -u -o profiles/c700/C23216.addr profiles/c700/C23216.addr && ./build.sh linux-x64

## Visual C++ 1.5

The same `build.sh` with `TOOLSET` pointing at a VC 1.5 install. `build.sh` sees that its passes are standard PE files
and uses `profiles/vc15` instead of the C 7.0 profiles.

**Checked:** 833 cases and two sets of random programs, identical apart from the `/Zi` time signature
([coverage.md](coverage.md) has the detail). A floating constant that does not fit its integer type, such as
`(char)1e10`, puts leftover addresses into the object. The front ends are loaded where the original's DOS extender has
them, so these match too ([quirks.md](quirks.md)).
### 6.0 linker and resource tools

| Program | Made from | `BIN` must hold | Covers |
|---|---|---|---|
| `ms-vc-link-6.0-r` | 6.0 RTM LINK | `LINK.EXE`, `CVPACK.EXE`, `MSPDB60.DLL`, `MSVCRT.DLL`, `IMAGEHLP.DLL`, `MSDIS110.DLL`, `MSVCP60.DLL` | link, `/lib`, `/dump`, `/edit` |
| `ms-vc-rc-6.0-r` | 6.0 RC | `RC.EXE`, `RCDLL.DLL`, `MSVCRT.DLL` | resource scripts |
| `ms-vc-cvtres-6.0-r` | 6.0 CVTRES | `CVTRES.EXE`, `MSVCRT.DLL` | `.res` to object |

On the 6.0 RTM disc the linker's three extra files are `OS/SYSTEM/IMAGEHLP.DLL`, `VC98/REDIST/MSVCP60.DLL` and
`COMMON/MSDEV98/BIN/MSDIS110.DLL`. Copy all three into `BIN`, also for plain linking: the build stops without them.

The 5.0 SP3 and service-pack programs are named the same way. `ms-vc-link-5.0-sp3-r` needs `LINK.EXE`, `CVPACK.EXE`,
`MSPDB50.DLL`, `MSDIS100.DLL`, `MSVCRT.DLL`, `MSVCP50.DLL` and `IMAGEHLP.DLL` in `BIN`. See
[coverage.md](coverage.md) for what was checked, incremental linking included.

`ms-vc-midl-5.0-sp3-r` (MIDL 3.01.75) needs only `MIDL.EXE` in `BIN`. Run it with `/no_cpp`: it does not start `CL`, so
`.idl` files must do without `#include` and `#define` and cannot import the system `.idl` files that use them. `library`
blocks and type libraries are left out, since they read `oaidl.idl` and the system OLE DLLs. Jobs:
`tools/jobs/midl_jobs.py OUT SEED COUNT`.

Build each with `tools/recompile.py build <name> /path/to/vc6`. `rc` reads headers from the `INCLUDE` folder of the
toolset. `docs/coverage.md` says what was compared and what does not work.

**Not checked:** `/Zi`, which embeds the clock; C++; Windows-hosted builds. No profile has been recorded yet, so
everything the static lifter missed is interpreted.

## C 6.00A

C 6.00A's passes (`CL`, `C1`, `C2`, `C3`) are 16-bit real-mode DOS programs, which cannot be lifted statically. A
DOSBox built with the `dosbox-genc` patch runs them and writes C for every instruction they execute:

    export TOOLSET=<your C 6.00A install, with BIN and INCLUDE>
    DOSBOX=<the generator DOSBox> scripts/record-msc6.sh   # writes .deps/msc6/{CL,C1,C2,C3}.c; slow, run once
    ./build-msc6.sh linux-x64                              # without the recorded C it still works, interpreted
    build/msc6-linux-x64/msc6-r /c /Ox FILE.C              # a DOS command line: at most 125 characters

**Checked:** 14 corpus objects (`/Od`, `/Ox`) identical on Linux and Windows, x64 and x86. 240 seeded random programs over
10 option sets (linux-x64) give the same object, output and exit status, or the same failure.

**Compile and link** (linux-x64): `msc6-r` without `/c` runs LINK, which needs `BIN/LINK.EXE` 5.10 in the toolset and
the libraries in `LIB`. CL asks for `SLIBCE.LIB`, `MLIBCE.LIB` or `LLIBCE.LIB`; the install used had only the
`?LIBC7.LIB` files, so they were copied to those names. `recomp/msc6_link.py` compares every file the build leaves
(objects, program, map), the console output and the exit code. On 48 cases from seed 5, 35 give a program and 13 the
same error: 3 deliberate syntax errors, 3 missing sources and 7 where the original compiler itself refuses a random
module (6 of them with C1001, internal compiler error). LINK is not lifted here, so it is interpreted. C++ is not
covered.

    DOSBOX=<x87 build> python3 recomp/msc6_link.py --count 48 --seed 5

**Behaviour to know:**
- 6.00 sizes its optimiser pools from free DOS memory, so its code depends on the memory layout. The host reproduces
  DOSBox 0.74's. A real DOS machine with less free memory can give different code for large functions.
- It spells the keywords `_far`, `_huge`, `_pascal` (one underscore).
- `DOS16_INTERP=C1,C2` interprets those passes, to find a lifting fault.

### 1.5 linker and librarian

RC 3.11 (`ms-vc-rc-1.5-r`) compiles resource scripts and binds them into 16-bit Windows programs.
`tools/jobs/rcbind_jobs.py` makes binding jobs (icons, cursors, bitmaps and the other resource kinds, into programs
linked by LINK 5.30 and 5.60); its usage line says what it needs.

`ms-vc-link-1.5-r`, `ms-vc-lib-1.5-r` and `ms-vc-implib-1.5-r` are built from `BIN/LINK.EXE` (with `CVPACK.EXE`),
`BIN/LIB.EXE` and `BIN/IMPLIB.EXE` using `tools/recompile.py build <name> <toolset>`. The linker reads libraries from
the toolset's `LIB`.

## Visual C++ 5.0 and 6.0

Each edition is its own program, built by the generic driver from your own copy:

| Edition | Program | CL.EXE / code generator |
|---|---|---|
| 6.0 RTM (build 8168) | `ms-vc-6.0-r` | 12.00.8168 |
| 6.0 Service Pack 4 | `ms-vc-6.0-sp4-r` | CL 12.00.8804 |
| 6.0 Service Pack 5 | `ms-vc-6.0-sp5-r` | C2 build 8966 |
| 6.0 SP5 with the Processor Pack | `ms-vc-6.0-sp5pp-r` | C2.DLL 13.00.9044 |
| 5.0 Service Pack 3 | `ms-vc-5.0-sp3-r` | CL 11.00.7022 |

    python3 tools/recompile.py build ms-vc-6.0-r /path/to/vc6
    TOOLSET=/path/to/vc6 .deps/tools/ms-vc-6.0-r/build/linux-x64/ms-vc-6.0-r /nologo /c /O2 file.cpp

- **The toolset** holds `BIN` and `INCLUDE`. `BIN` needs `CL.EXE`, the front ends and code generator, `MSPDB60.DLL`
  (`MSPDB50.DLL` for 5.0) **and `MSVCRT.DLL`**: the Microsoft C run-time is translated too. The copy used for testing is
  the one on the Visual C++ 6.0 disc (`OS/SYSTEM`), for all five editions.
- **`INCLUDE` from the 6.0 disc needs renaming.** The disc holds some headers under 8.3 names that setup renames. Copy
  them from an installed tree, or rename `ALGRITHM` to `algorithm`, `FCTIONAL` to `functional`, `STDXCEPT` to
  `stdexcept`, `STREAMBF` to `streambuf`, `STRSTREM` to `strstream` and `XCEPTION` to `exception`. Without this the
  standard library headers fail with C1083, in the original compiler too.
- **Compile only** (`/c`) for these five programs. The 6.0 linker and resource tools are separate programs, below.
- A build takes about ten minutes on one core.

**How it works.** `CL` loads `C1`/`C1XX` and `C2` as DLLs. The spec (`tools/ms-vc-6.0-r.json`) lists every module with
the guest address it gets; `recomp/gen32.py` lifts each for that address (`GEN_BASE`), and `native/modules.c` loads,
relocates and binds them, runs `DllMain`, and dispatches Windows exceptions (the front end uses one to recover from some
errors). Guest memory is a first-fit heap, because these compilers allocate far more in total than they hold at once,
and `ole32`'s `CLSIDFromString` is supplied for `__declspec(uuid)`, which `<windows.h>` uses in C++. In 5.0 the code generator is a separate program, `C2.EXE`, which `CL` starts. `C2.EXE` has no relocation table,
so `GEN_POINTERS=1` seeds the lifter from every pointer into its code.

**Checked** on linux-x64, each edition against its own original under Wine: every object file, the console output and the
exit code. Object files match except for the COFF time stamp, which follows the clock. 240 jobs of random 32-bit C and
C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210) per edition, with 0 differences, after 109 earlier ones that
include local headers, `<windows.h>` and the standard library. An older set of 130 is no longer counted: 100 of its
files used 16-bit keywords and gave an error message only. To run it: `tools/recompile.py verify`.

**Not checked:** `/Zi` and `/Z7` debug information, precompiled headers, `/Gm`, response files, MFC and ATL, and
what `docs/coverage.md` lists. [releases.md](releases.md) lists which of these programs CI builds and tests.

## Visual C++ 7.1 (.NET 2003)

`ms-vc-7.1-r` is `CL` 13.10.3077 with `C1`, `C1XX`, `C2` and their DLLs. It is the compiler of the Visual C++ Toolkit 2003,
version 1.01, and of Visual Studio .NET 2003.

- **Two toolkits are in circulation.** Look at the version of `C2.DLL`. The file with MD5 `90d8b963ca196aa9855b2ca6c3174c14`
  holds 13.10.3077. The one with MD5 `3e1e1cad2e4b4e2427dbe4616cccaa02` is version 1.0 and holds 13.10.3052.
- **Install tree:** `BIN`, `INCLUDE` and `LIB` from the toolkit. `BIN` needs `CL.EXE`, `C1.DLL`, `C1XX.DLL`, `C2.DLL`,
  `MSPDB71.DLL`, `MSOBJ71.DLL`, `MSVCP71.DLL` and `MSVCR71.DLL`. The toolkit has no Windows headers.
- **Build:** `tools/recompile.py build ms-vc-7.1-r /path/to/tree`. The first build takes about 15 minutes on two cores.
- **Function order depends on the build path**, in the original too. See [quirks.md](quirks.md).
- **Debug databases and precompiled headers** are checked: `/Zi`, `/ZI`, `/Yd`, `/YX`, `/Yc` and `/Yu`
  (`tools/checks/pch.py`). A `.PCH` made by the original does not work with this build, nor the other way round.
- **Not checked:** `/clr`, `/Zi` with several compilers writing one `.PDB`, and code that uses `<windows.h>`, which the
  toolkit does not include.

### LINK 7.10

`ms-vc-link-7.1-r` is LINK 7.10.3077 from the same toolkit. It includes `C2` for `/LTCG`.

- **Checked:** programs and DLLs, import libraries, `/MAP`, `/DEBUG`, `/OPT`, `/LTCG` on `/GL` objects, objects made with
  `/Zi`, and incremental linking. Programs, libraries and map files are byte-identical apart from the clock and the random
  id of a `.PDB`. In `.PDB` and `.ILK` files `tools/checks/linkdiff.py` accounts for every differing byte
  ([quirks.md](quirks.md)).
- **Not checked:** `/clr` modules, `/BASE` lists, and the profile-guided options, which need a DLL that is not in the toolkit.

## Validating a change

The reference is the original compiler under a 32-bit DOSBox built with the x87 core (`scripts/build-dosbox.sh x87`).
A 64-bit DOSBox does x87 maths in doubles and gets the last bit of some floating-point constants wrong.

    python3 validate/validate.py --native build/linux-x64/msc7-r
    DOSBOX=<x87 build> python3 recomp/msc6_validate.py 120 1000        # NATIVE=<msc6-r> tests the built program

To fix a difference, first add the failing comparison to `validate/test_parity.py`, then fix the toolkit. Suites and
reports are described in [validate/README.md](../validate/README.md).

## Matching with it

    export PROGRAM=/path/SIMANTW.EXE TOOLSET=$PWD/toolset MSC7=$PWD/build/msc7-r
    python3 bin/match.py list --leaf --max 80
    python3 bin/match.py show TileIsVisible
    python3 bin/match.py try  TileIsVisible file.c --opts "/AM /G2 /Ox /Gs"

`{{a||b||c}}` in the source marks alternatives; every combination is compiled and scored, and exit status 0 means a byte
match. SimAnt for Windows was built with `/AM /G2 /Ox /Gs`. A harness such as
Reddington's x86 gate runs the profile `msc-7.0` as `msc7-r`, named by `ANACHRON_COMPILER_<PROFILE>` or
`--compiler-program` (the deprecated `REDDINGTON_COMPILER_<PROFILE>` is still read as a fallback).

## Not done

- Linker: only 5.30 (C 7.0) and 6.0 RTM are hosted.
- A generated program still reads the original compiler's image at run time for its data, and Unicorn for what was not
  lifted.
- Matching compares single functions, not link order or whole segments.

## MASM 6.15

`ms-masm-6.15-r` is `ML.EXE` 6.15.8803, as shipped with the Visual C++ 6.0 SP5 Processor Pack.

- **Install tree:** `BIN/ML.EXE`, `BIN/ML.ERR` (the message texts) and, for your own include files, `INCLUDE`.
- **Build:** `tools/recompile.py build ms-masm-6.15-r /path/to/tree [--target windows-x64]`.
- **Run:** `TOOLSET=/path/to/tree .deps/tools/ms-masm-6.15-r/build/linux-x64/ms-masm-6.15-r /c /coff file.asm`.
- **Assemble only.** Always pass `/c`: without it ML starts LINK, which is not part of this build.
- **Checked:** OMF and COFF objects, `/Zi`, `/Zd`, `/Sa`, `/Cp`, `/D`, `/I`, x87, MMX and SSE source and error reports, on
  linux-x64 and windows-x64 against the original under Wine 8.0. Listings (`/Fl`) are not checked. One difference is open:
  [quirks.md](quirks.md).
- **Compare again** (needs Wine; build the target first):

      python3 tools/jobs/masm_jobs.py /tmp/masm-jobs
      python3 tools/recompile.py verify ms-masm-6.15-r /path/to/tree /tmp/masm-jobs [--target windows-x64]

  `OUT` must not exist yet. `verify` exits with 1 while the open difference stands: the jobs `omfzi` and `zirepro` differ.

## Visual C++ 8.0 (2005)

`ms-vc-8.0-r` (CL 14.00.50727.42) and `ms-vc-link-8.0-r` (LINK 8.00.50727.42), from the Visual C++ 2005 Express image.

- **Install tree:** `BIN` (the programs, their DLLs, `msvcr80`, `msvcp80` and the message DLLs in `BIN/1033`), `INCLUDE`
  and `LIB`. [vc8-spike.md](vc8-spike.md) lists the modules.
- **Build:** `tools/recompile.py build ms-vc-8.0-r /path/to/tree`. The C compiler needs about 5 GB of memory for the
  largest modules (`C1XX`, `C2`).
- **Checked:** `/c`, `/Z7`, `/Zi` and `/ZI`, and links without `/DEBUG` (`/LTCG`, `/lib`, `/DLL`, `/MANIFEST`, `/RELEASE`, a `.res`
  file through `cvtres`). Jobs: `tools/jobs/vc_jobs.py`, `program_jobs.py OUT vc8`, `vc_link_jobs.py`.
- **The PDB server:** `MSPDB80` hands `.PDB` work to `mspdbsrv.exe`. The host loads `mspdbcore.dll`, the server's own
  engine, in its place. The original under Wine needs the server started first and RPC authentication off
  (`reference_server` and `reference_patch` in the spec).
- **`link /DEBUG`:** programs and `.PDB` files match, apart from fields nothing sets (mask `pdb-unset`). The original runs
  without address randomisation (`reference_no_aslr`). An incremental `.ILK` holds LINK's heap pointers, so it is not
  byte-identical: `python3 -I tools/checks/linkdiff.py` on the files `verify --keep` leaves sorts them out. Jobs:
  `vc_link_jobs.py OUT SEED COUNT CL TOOLSET debug`.
- **Not checked:** `/clr`, `/analyze`, PGO, `/openmp`, MFC and ATL, Windows builds of the recompiled tools.

