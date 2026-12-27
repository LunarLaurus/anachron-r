# Borland C++: BCC32, recompiled from your own copy

Borland's 32-bit command-line compiler, BCC32, from Borland C++ 4.0 to the free command-line tools 5.5.1, recompiled
into a native program that takes the original command line and writes the same OMF objects.

Nothing from Borland is in this repository, and nothing built from it may be published: the output contains translated
Borland code. Bring your own install, CD image or the 5.5.1 installer.

## Building

    ./build-borland.sh /path/to/BC45 linux-x64           # the folder holding BIN/BCC32.EXE; or linux-x86, windows-x64, windows-x86

The program is named after the compiler's version, read from its own banner by `scripts/bcc_name.py`:
`Borland C++ 4.52` gives `bcc452-r`, `5.2` (the banner of the 5.02 release) gives `bcc52-r`, `5.5.1` gives `bcc551-r`. It is written to
`build/bcc32-TARGET/`, with `unicorn.dll` beside it on Windows.

BCC32 is a single 32-bit PE program, so `recomp/gen32.py` lifts all of it statically, in basic blocks
(`GEN_BLOCKS=1`). The host gives the guest 256 MB of address space, because Borland's run-time library reserves 64 MB
for its heap at start-up.

BCC32 4.0 is the exception: it reads through a null pointer on some sources, so `build-borland.sh` builds it with the
host that leaves the first 64 KB unmapped and dispatches exceptions (`native/modules.c`). It then ends with the same
access violation report as the original.

Straight from a CD image or the 5.5.1 installer, with 7z installed (it copies `BIN/BCC32.EXE`, `INCLUDE` and `LIB` into
`OUTDIR/toolset` and builds):

    scripts/borland-from-iso.sh image.iso OUTDIR [TARGET]

Borland C++ 4.0 came on floppies: install it yourself (or unpack its `.PAK` files) and use `build-borland.sh`.

## Running it

    BORLAND=/path/to/BC45 build/bcc32-linux-x64/bcc452-r -c -IC:\\INCLUDE file.c

- **`BORLAND`** (or `TOOLSET`) names the Borland folder, the one holding `BIN`, `INCLUDE` and `LIB`. The program refuses to
  start without it.
- **Drives.** The Borland folder is drive `C:` and the current directory is drive `D:`. Name the compiler's headers on
  `C:` (`-IC:\INCLUDE`) and pass relative paths for your own files.
- **Compile only.** Pass `-c`: BCC32 starting TLINK32 is not supported yet.

A harness that runs these programs as compiler profiles (Reddington's x86 gate is one) takes the recompiled program from
`--compiler-program` or from `ANACHRON_COMPILER_<PROFILE>`, and the profile `borland-4.52` also finds `BIN/bcc452-r`
under the compiler directory. The harness sets `BORLAND` and the drive `C:` paths itself.

The variable was named `REDDINGTON_COMPILER_<PROFILE>` before. A consumer reads `ANACHRON_COMPILER_<PROFILE>` first and
falls back to the old name; the old name is deprecated and will be dropped.

## Making it faster

Code the static lifter missed runs on the Unicorn emulator. The generic driver compiles your own sources with the
program, records what was interpreted, rebuilds with it, and repeats until a run finds nothing new (the spec is
`tools/bcc32.json`; [recompiling-a-tool.md](recompiling-a-tool.md) has every step):

    tools/recompile.py jobs jobs/ /path/to/your/sources --match '*.c' --args '-c {file}' --with '*.h'
    tools/recompile.py aot bcc32 /path/to/BC45 jobs/

Through the driver, BCC32 4.52 compiled all 30 sources of its training set identically. For one example with OWL and OLE headers (4.52) the
program takes 0.95 s, where the original under Wine takes 0.25 s; for a tiny file, 0.006 s against 0.1 s.

## Checked

`recomp/borland_validate.py` compiles generated cases with the recompiled program and with your original BCC32 (under Wine
on Linux), and compares objects, messages and exit codes:

    python3 recomp/borland_validate.py /path/to/BC45 build/bcc32-linux-x64/bcc452-r

| Release | Cases | Identical object | Identical failure | Different | Note |
|---|---|---|---|---|---|
| 4.0 | 120 | 18 | 102 | 0 | own headers, unpacked from the floppies by hand |
| 4.52 | 150 | 69 | 81 | 0 | |
| 5.0 | 120 | 75 | 45 | 0 | |
| 5.02 | 120 | 45 | 75 | 0 | |
| 5.5.1 | 96 | 15 | 81 | 0 | the free command-line tools |

Measured 2026-12-23 on linux-x64 only; the Windows targets are untried. 4.52 and 5.5.1 were rechecked with the final code,
the others with the build of the time. An identical failure (the same messages and exit code, no object) says much less
than an identical object.

## TLINK32

Borland's linker, TLINK32 1.50 (from 4.52), is recompiled by the same driver (`tools/tlink32.json`;
`tools/jobs/tlink_jobs.py` makes link jobs with varied options). Checked: 15 of 15 links it had not seen are identical
to the original's, with the PE timestamp masked because it follows the clock; linux-x64 only.

4.0's TLINK32 1.00 is `tools/borland-tlink32-4.0-r.json`: 59 unseen links the same, 53 of them with an EXE or DLL
(linux-x64). The original crashes under Wine at start-up, so the comparison runs a copy with three bytes changed
([quirks.md](quirks.md)).

The TLINK32 of 5.0 and 5.02 are `tools/borland-tlink32-{5.0,5.02}-r.json`: each matched on 44 unseen links, 35 with an
EXE and 9 with a DLL (linux-x64). The programs are on the CDs (`BC5/BIN`); put them in a folder as `BIN/TLINK32.EXE`,
with `BIN/RLINK32.DLL` and the CD's `LIB` files. Linking `.res` files loads RLINK32, which these specs do not carry.

## TLIB, IMPLIB and CPP32

`tools/borland-{tlib-4.5,implib-5.5,cpp32-5.5,cpp32-4.0}-r.json` build from a folder holding the programs as
`BIN/TLIB.EXE`, `BIN/IMPLIB.EXE` and `BIN/CPP32.EXE` (upper case). 3.1's TLIB and IMPLIB are 16-bit and build from
`borland-{tlib-3.02,implib-3.1}-r`. Each matched on 40 unseen inputs; see [coverage.md](coverage.md). The rows for BRCC32, BRC32
and ILINK32 are in [status.md](status.md).

## ILINK32 5.02

`tools/borland-ilink32-5.02-r.json` builds from `BIN/ILINK32.EXE` and `BIN/RLINK32.DLL` of the 5.02 CD, with `LIB` beside
them. `tools/jobs/tlink_jobs.py OUT BCC32 BORLAND --random N --seed S --dlls --ilink` writes its jobs: 5.02 does not split a
list of libraries at `+`, so they are separated by spaces. It always writes incremental state files (`.ILC`, `.ILD`, `.ILF`,
`.ILS`); the last two hold heap addresses that differ from the original's (see [quirks.md](quirks.md)).

    tools/checks/ilink_state.py KEEP SPEC INSTALL JOBS                                 # after verify --keep KEEP: only heap addresses differ
    tools/checks/relink_ilink.py borland-ilink32-5.02-r INSTALL JOBS KEEP    # JOBS from tlink_jobs.py ... --relink

The second one links, changes an object and links again with the original twice, the recompiled linker twice and one of
each in both orders. A linker that rejects state files links afresh and writes the same program, so it also measures the
work of each second link against a fresh one. Each second link took under a sixth of that.
It compares the state files a second link leaves by the same rule as `ilink_state.py`.

## TASM 3.1

`tools/borland-tasm-3.1-r.json` builds from a folder holding `tasm.exe` as `BIN/TASM.EXE`; `tools/jobs/asm_jobs.py` makes
its jobs. 160 unseen jobs gave the same files, messages and exit codes as the original under DOSBox: 137 wrote a file
(124 of them an object) and 23 only an error report (linux-x64). The date and time in listings are masked.

## Turbo Assembler 4.0

The install is a folder holding the programs as `BIN/TASM32.EXE`, `BIN/TASM.EXE` and `BIN/TLINK32.EXE`.

- `TASM32.EXE` is a Win32 console program: `tools/borland-tasm32-4.0-r.json`.
- `TASM.EXE` runs in real mode: `tools/borland-tasm-4.0-r.json`.
- `TLINK32.EXE` is byte for byte the TLINK32 1.00 of Borland C++ 4.0, so `tools/borland-tlink32-4.0-r.json` builds it.
  The checked links use `LIB/IMPORT32.LIB`, which was not in the unpacked Turbo Assembler folder: they used a copy of
  Borland C++ 4.0's, put in the folder's `LIB`.
- `TASMX.EXE` is a DPMI program that needs Borland's run-time manager: put `RTM.EXE` and `DPMI16BI.OVL` from `BC45/BIN` of
  the Borland C++ 4.5 CD beside it. `tools/borland-tasmx-4.0-r.json` builds it; the jobs are `tools/jobs/asm_jobs.py`.

`tools/jobs/asm_jobs.py` makes the assembly jobs (`--flat` for 32-bit programs), and `tools/jobs/asm_link_jobs.py` links
objects made by the recompiled TASM32.

Checked on linux-x64, on jobs not used to build (the Win32 programs against Wine, `TASM.EXE` against DOSBox):

| Program | Jobs | With output | Error reports | Different |
|---|---|---|---|---|
| TASM32 | 320 | 274 (244 objects, 30 listings only) | 46 | 0 |
| TASM | 160 | 135 (121 objects, 14 listings only) | 25 | 0 |
| TLINK32 | 160 | 135 (109 EXE, 26 DLL) | 25 | 0 |

The error reports are the programs broken on purpose, three 16-bit sources per set that both assemblers reject
(`Offset or pointer is 32-bit`), links naming a missing object, and in the first link set options TLINK32 1.00 does not
know (`-H:`, `-M`), since removed from the generator. 8 of the 135 linked images come from links with unresolved externals,
where both linkers report them and still write the file. Windows builds are not made.

## The 3.1 DPMI programs: TLINK, BCC and TASMX

`BCC.EXE`, `TLINK.EXE` and `TASMX.EXE` are NE programs behind a DOS stub. The stub runs `DPMILOAD.EXE`, which stays
resident, hooks the protected-mode vectors and loads the NE segments, some of them only when a not-present fault asks.
The DOS host is a DPMI server for them (`"dpmi": true` in the spec, [dos-host.md](dos-host.md)), so Borland's stub and
loader run as ordinary guest code and `DPMI16BI.OVL` is not used.

The install holds `BIN/` with the program, `DPMILOAD.EXE` and `DPMI16BI.OVL` (only the original needs that one), the
program's `.CFG` file if it has one, and `INCLUDE` or `LIB` in capitals.

    tools/recompile.py aot borland-bcc-3.1-r /path/to/install jobs/      # also borland-tlink-3.1-r, borland-tasmx-3.1-r
    tools/jobs/tlink16_jobs.py OUT /path/to/BC31                         # makes its objects with your BCC under DOSBox
    tools/jobs/bcc16_jobs.py OUT /path/to/BC31
    tools/jobs/asm_jobs.py OUT                                           # for TASMX

What the loader asks of the host, from the traces (`MSC7_TRACE=1`): `int 2Fh` 1687h; `int 31h` functions 0000 to 000C,
0202 to 0205, 0301, 0305, 0306 and 0500 to 0503; raw mode switches both ways; not-present exceptions; and DOS calls
made both from real mode and from protected mode.

Without `-c`, BCC starts `TLINK.EXE` from protected mode (`int 21h` 4B00h). The host runs it as a child in real mode,
where the loader that stayed resident serves it too, and then goes on in BCC. The install then holds `TLINK.EXE` and
`LIB` as well, and `tools/jobs/bcc16_jobs.py ... --link` writes the jobs. Overlays and the other 4Bh subfunctions are not
served from protected mode.

After `aot` on other jobs than the ones compared, the share of steps run as compiled code was 94.7% for TLINK, 96.3% for
TASMX and 92.3% for BCC (linux-x64). The rest is mostly instructions that load DS, ES or SS.

## Not done

- The 32-bit BCC32 starting TLINK32 itself (a compile without `-c`) is not supported: run the recompiled TLINK32 as a second step.
- Borland C++ 4.51 was not found online. Borland C++ 3.1's BCC, TLINK and TASMX are covered on linux-x64 only.
