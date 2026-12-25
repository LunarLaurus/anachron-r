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

## TLIB, IMPLIB and CPP32

`tools/borland-{tlib-4.5,implib-5.5,cpp32-5.5,cpp32-4.0}-r.json` build from a folder holding the programs as
`BIN/TLIB.EXE`, `BIN/IMPLIB.EXE` and `BIN/CPP32.EXE` (upper case). 3.1's TLIB and IMPLIB are 16-bit and build from
`borland-{tlib-3.02,implib-3.1}-r`. Each matched on 40 unseen inputs; see [coverage.md](coverage.md). BRCC32, BRC32
and ILINK32 do not work yet.

## Not done

- BCC32 starting TLINK32 itself (a compile without `-c`) is not supported: run the recompiled TLINK32 as a second step.
- Borland C++ 4.51 was not found online. 3.1 and earlier write 16-bit code and are not covered.
