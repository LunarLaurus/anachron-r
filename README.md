# Anachron-R

Anachron-R turns old compilers into native programs for today's Linux and Windows, so that a matching decompilation can
compile with the exact compiler a 1990s program was built with, quickly, without DOSBox or Wine. It also carries
tools for matching 16-bit DOS and Windows programs function by function.

You bring the compiler. Nothing from Microsoft or Borland is in this repository: each build reads your own copy of the
compiler and translates its machine code into C, which is then compiled for the host. That output contains translated
compiler code, so built programs stay private and are never published.

## What it offers

Each program is named after the compiler it is made from, its product and version with `-r`.

| Compiler | Program | Built by | Checked against the original | Details |
|---|---|---|---|---|
| Microsoft C/C++ 7.0 | `msc7-r` | `build.sh` | 1877 cases, 0 differences | [docs/microsoft.md](docs/microsoft.md) |
| Microsoft Visual C++ 1.5 (CL 8.00c) | `vc15-r` | `build.sh` with the VC 1.5 toolset | 823 cases; differs on out-of-range constant conversions | [docs/microsoft.md](docs/microsoft.md) |
| Microsoft C 6.00A | `msc6-r` | `build-msc6.sh` | 14 corpus objects, 240 random programs | [docs/microsoft.md](docs/microsoft.md) |
| Microsoft Visual C++ 6.0 RTM, SP4, SP5, SP5 Processor Pack | `ms-vc-6.0-r`, `ms-vc-6.0-sp4-r`, `ms-vc-6.0-sp5-r`, `ms-vc-6.0-sp5pp-r` | `tools/recompile.py` | 240 32-bit jobs per edition, 0 differences | [docs/microsoft.md](docs/microsoft.md) |
| Microsoft Visual C++ 5.0 SP3 | `ms-vc-5.0-sp3-r` | `tools/recompile.py` | 240 32-bit jobs, 0 differences | [docs/microsoft.md](docs/microsoft.md) |
| Microsoft Visual C++ 7.1 (.NET 2003, CL 13.10.3077) | `ms-vc-7.1-r` | `tools/recompile.py` | 240 32-bit jobs, 24 with debug databases or precompiled headers, 0 differences | [docs/microsoft.md](docs/microsoft.md) |
| Microsoft Visual C++ 7.1 LINK 7.10.3077 | `ms-vc-link-7.1-r` | `tools/recompile.py` | 138 links and 24 relinks; programs, libraries and maps identical, `.PDB` and `.ILK` differ in unused bytes, ids and times | [docs/microsoft.md](docs/microsoft.md) |
| Borland C++ BCC32, 4.0 to 5.5.1 | `bcc` + version + `-r`: `bcc452-r`, `bcc52-r`, `bcc551-r` | `build-borland.sh` | 96 to 150 cases per release, 0 different | [docs/borland.md](docs/borland.md) |
| Microsoft LINK 5.30 and CVPACK 4.00 (from C/C++ 7.0) | named by its spec, `link` | `tools/recompile.py` | 55 of 55 unseen links identical | [docs/recompiling-a-tool.md](docs/recompiling-a-tool.md) |
| Microsoft Visual C++ 6.0 RTM LINK | `ms-vc-link-6.0-r` | `tools/recompile.py` | 60 unseen links; differences only in uninitialised bytes | [docs/coverage.md](docs/coverage.md) |
| Microsoft LINK, CVTRES, RC of Visual C++ 5.0 SP3; LINK, CVTRES of 6.0 SP4, SP5, SP5 PP | `ms-vc-*-r` | `tools/recompile.py` | matches apart from unused bytes, incremental linking included | [docs/coverage.md](docs/coverage.md) |
| Microsoft Visual C++ 6.0 RC | `ms-vc-rc-6.0-r` | `tools/recompile.py` | 60 unseen scripts, all identical | [docs/coverage.md](docs/coverage.md) |
| Microsoft Visual C++ 6.0 CVTRES | `ms-vc-cvtres-6.0-r` | `tools/recompile.py` | 54 cases, identical apart from the clock | [docs/coverage.md](docs/coverage.md) |
| Microsoft Visual C++ 1.5 LINK, LIB, IMPLIB | `ms-vc-link-1.5-r`, `ms-vc-lib-1.5-r`, `ms-vc-implib-1.5-r` | `tools/recompile.py` | 79 links, 30 library jobs, 20 import libraries, all identical | [docs/coverage.md](docs/coverage.md) |
| Microsoft C 6.00A LINK, CVPACK, LIB, IMPLIB; C 7.0 LIB, IMPLIB; VC 1.5 RC | `ms-c-*-r`, `ms-vc-rc-1.5-r` | `tools/recompile.py` | 40 unseen cases each, all identical | [docs/coverage.md](docs/coverage.md) |
| Borland TLIB, IMPLIB, CPP32 (3.1, 4.0, 5.5) | `borland-*-r` | `tools/recompile.py` | 40 unseen cases each | [docs/coverage.md](docs/coverage.md) |
| Borland TLINK32 1.50 (from 4.52) | named by its spec, `tlink32` | `tools/recompile.py` | 15 of 15 unseen links identical | [docs/borland.md](docs/borland.md) |

The compilers compile only (`/c`, `-c`); link with the recompiled linkers as a second step. The C 7.0 generation give byte-identical
objects to the original compiler run under DOSBox; the Borland ones to the original BCC32 run under Wine. Visual C++
5.0 and 6.0 match the originals under Wine except for the COFF time stamp in each object, which follows the clock.

The status of every part of each toolchain, on Linux and on Windows: [docs/status.md](docs/status.md). What is still
missing from each toolchain, and the plan for it: [docs/coverage.md](docs/coverage.md).

**Any other tool.** `tools/recompile.py` turns a command-line tool from your own install into a native program by one
of two routes: a 32-bit PE program is lifted whole up front, and a 16-bit DOS program is recorded instruction by
instruction as it runs. It builds, runs your jobs, compiles in what was still interpreted, and compares with the original:
[docs/recompiling-a-tool.md](docs/recompiling-a-tool.md).

For matching work there are also:

- `bin/match.py`: list, show and try functions of a 16-bit NE program against the compiler (`{{a||b}}` alternatives).
- `bin/libmatch.py`: which run-time library modules a program holds. `bin/mapsym.py`: a MAPSYM `.SYM` reader.
- `simant-check/`: SimAnt functions that compile byte for byte, as a worked example.

A test harness can run these programs as compiler profiles (for example the profile `msc-7.0` runs `msc7-r`), naming the
program for each profile in `ANACHRON_COMPILER_<PROFILE>`. Reddington's x86 gate is one such consumer.

**Faster rebuilds.** If `ccache` is installed, every build uses it, also from a fresh copy (`NO_CCACHE=1` turns it off). The cache holds object
code translated from your compiler, so keep it as private as the built programs: do not share it or upload it from CI.

## How it works

1. **Lift.** The compiler's own passes are read from your copy and translated to C, function by function. A 32-bit PE pass
   (C 7.0, VC 1.5 and Borland run their passes under a DOS extender or as Win32 programs) is lifted statically by
   `recomp/gen32.py`. A 16-bit real-mode pass (C 6.00A) is traced by a patched DOSBox (`dosbox-genc/`) that writes C for
   what it executes.
2. **Host.** `native/` is a small C host. It loads each pass, answers the Win32 and DOS calls it makes, and runs the
   generated C. Code that was not lifted yet runs on the Unicorn CPU emulator with the same result, only slower.
   `profiles/` records the addresses that ran there, so the next build lifts them too.
3. **Drives.** The program sees two drives. `C:` is the compiler's folder (`TOOLSET`, or `BORLAND`), and `D:` is the
   current directory. Give it relative paths and run one compile per scratch directory. Its clock is fixed, so output is
   deterministic.
4. **Check.** `validate/` compiles the same inputs with the recompiled program and with the original compiler under a
   32-bit DOSBox (Microsoft) or Wine (Borland). Objects, messages and exit codes must be identical. A difference is a
   bug in Anachron-R until shown otherwise.

## Quick start (C 7.0, Debian or Ubuntu)

    sudo apt-get install gcc unzip python3-pip && pip install capstone
    python3 scripts/fetch_toolset.py          # the retail C 7.0 floppies from archive.org, hash checked, into ./toolset
    ./build.sh linux-x64                      # -> build/linux-x64/msc7-r  (also linux-x86, windows-x64, windows-x86)
    TOOLSET=$PWD/toolset ./build/msc7-r /c /Ox recomp/corpus/hello.c

At run time a program needs only itself and its toolset (`BIN`, `INCLUDE`, `LIB`); the Windows builds also need
`unicorn.dll` beside them.

## Layout

| Folder | Holds |
|---|---|
| `native/` | the C host: loads passes, serves their Win32 and DOS calls, runs the generated C |
| `recomp/` | the lifters (32-bit and 16-bit), run-time headers, the Python development host |
| `dosbox-genc/` | the DOSBox patch that traces a 16-bit program and writes C for what it executes |
| `profiles/` | per toolset, the addresses the static lifter missed (no code bytes) |
| `targets/` | the DOS environment each 16-bit toolset expects |
| `validate/` | the differential tests against the original compilers ([validate/README.md](validate/README.md)) |
| `bin/` | the matching workbench and the `.SYM` and OMF readers |
| `scripts/` | toolset fetching, DOSBox builds, recording and ahead-of-time helpers |
| `prebuilt/dos/HXRT.TXT` | the HX DOS extender runtime notice (HX itself is downloaded by `scripts/fetch_hx.py`, pinned by sha256) |

## Continuous integration

CI builds `msc7-r` for linux-x64, windows-x64 and windows-x86 from the retail toolset, fetched by hash. It runs the
self-tests of the generic driver and of the multi-DLL loader, which need no vendor software, and then
validates the program against the original compiler under the 32-bit DOSBox and keeps the programs as workflow
artifacts. Nothing is built on a developer machine.

The repository was called C7-R, the C 7.0 recompile, before it covered the other compilers.

The DOS that the rebuilt 16-bit tools run on is described in [docs/dos-host.md](docs/dos-host.md).
