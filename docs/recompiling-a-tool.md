# Recompiling a new tool

Before a target of a new kind, go through [x86-watchlist.md](x86-watchlist.md): the old processor, memory and DOS features
that can trip it, and what is supported.

`tools/recompile.py` turns a command-line tool from **your own** install into a native program. Nothing from any vendor
is in this repository, and builds contain translated vendor code, so do not publish them or `.deps/`.

Needs: python3 with capstone, gcc (mingw-w64 for Windows targets), pip for the Unicorn wheel (or `UC=<unpacked wheel>`).
To compare with the original: DOSBox for DOS tools (`DOSBOX=`), Wine for Win32 tools.

## Steps

    tools/recompile.py inspect  INSTALL/BIN/TOOL.EXE              # which route: dos16 or pe32 (or not supported)
    tools/recompile.py init     tool INSTALL BIN/TOOL.EXE         # writes tools/tool.json
    tools/recompile.py imports  INSTALL/BIN/TOOL.EXE              # pe32 only: Win32 calls still to add to the host
    tools/recompile.py jobs     jobs/ my-sources/ --match '*.c' --args '-c {file}' --with '*.h'
    tools/recompile.py aot      tool INSTALL jobs/                # build, run, merge, rebuild until nothing new
    tools/recompile.py verify   tool INSTALL jobs/                # against the original, every output file

A job is a folder holding its input files and a file `ARGS` with the command line. `jobs` makes them from a source
tree; `tools/jobs/` has generators with varied options for the linkers. Verify on jobs the loop has **not** seen: the
loop's own jobs only show that recorded code is right.

## The overlay

Whatever is not compiled yet is interpreted, with the same result, only slower. `aot` records it and compiles it in:

* dos16: nothing is compiled at first. The host writes each interpreted instruction to `<PROG>.db`;
  `recomp/emit16.py` turns that into C. Programs the tool launches get their own database automatically.
* pe32: the lifter translates the whole executable up front; the host records addresses it had to interpret.

Databases live in `.deps/tools/<name>/db` and only grow. To bring in coverage from real use, on any machine:

    DOS16_PROFILE=prof ./link ...          # dos16          (the folder must exist)
    MSC7_PROFILE=prof ./tlink32 ...        # pe32
    tools/recompile.py merge link prof     # then build (or aot) again

`run` prints the share of steps that ran as compiled code. `status` lists database sizes. `extract` splits a bound
DOS executable into its parts.

## The spec (tools/NAME.json)

| key | meaning |
|---|---|
| `kind` | `dos16` or `pe32` |
| `exe` | path inside the install |
| `env` | extra environment for DOS tools, for example `LIB` |
| `reference_carve` | files the DOSBox reference must see carved (their DOS extender hangs there) |
| `reference_ram_mb` | pe32: the physical memory the original is shown under Wine, to match what the host reports |
| `reference_patch` | pe32: bytes changed in the copy of the original that Wine runs, where it cannot run unchanged |
| `reference_temp` | pe32: the temporary folder the original is given under Wine (`D:\` is the host's) |
| `keep_case` | pe32: the tool expects long, case-preserving names |
| `volatile` | masks verify applies before comparing; each is described in [quirks.md](quirks.md) |
| `reloc_triples` | pe32, default off: the images of the 1991 NT linker (linker major version 1) hold 12-byte (site, target, type) relocation records, not pages. Only an image with that version byte is read this way |
| `caller_cleans_imports` | pe32, default off: every import leaves its arguments to the caller, whatever its `@n` suffix says (the July 1992 NT preview) |
| `ntdll_crt` | pe32, default off: `_setjmp` and `_longjmp` are done by the host (its own buffer layout, caller cleans) and `DbgPrint` answers 0, as the 1991 preview takes them from ntdll |
| `startupinfo_size` | pe32, default the host's own (68 with the modules route, 48 without): the size `GetStartupInfoA` reports and clears, a multiple of 4 from 4 to 4096. The NT previews use 60 |
| `cflags`, `gen_env` | pe32 build and lifter settings. `-DWINDOWS=0x0a280105u` tells the tool it runs on Windows XP (build, minor, major) |

**A tool split into DLLs** (Visual C++ 5 and 6) adds `"modules": [["BIN/CL.EXE", "400000"], ["BIN/C2.DLL", "c00000"], ...]`:
every program and DLL with its guest address (hex). Programs the tool starts itself are listed too and may share an
address. DLLs are moved to the address given, so give each enough room. `tools/selftest_modules.py` is a small example.

## When something fails

* `unimplemented int 21h ah=..`: add the call to `dos_call` in `native/dos16.c`. `MSC7_TRACE=1` logs every DOS call.
* `unknown import` or a new Win32 call: add its argument bytes to `recomp/kernel32.py` and the call to `native/pass.c`.
* A difference in verify: rule out the interpreter first (`DOS16_INTERP=all` for dos16). If the difference goes away,
  the lifter is wrong. If not, the host answers a system call differently from the real thing.
* What `aot` records lives under `.deps/tools/<name>/db`. It holds bytes of your tool, so it is never committed; without
  it a `dos16` program interprets everything and is many times slower (`build` warns). Set `RECOMP_WORK` to a folder
  outside the checkout to keep it across fresh clones.
* `verify` keeps what the original produced, for each job that matched, under `.deps/refcache` (`REF_CACHE` moves it)
  and only runs the original again when the job, the tool's folder, its spec or DOSBox or Wine changes. Job inputs are all given one fixed date first
  (see [quirks.md](quirks.md)). `NO_REF_CACHE=1`
  runs everything again. The cache holds the original's output: keep it private.
* `verify --keep DIR` keeps both sides' outputs; differing originals are under `DIR/original`.

## State

| tool | route | checked against the original | compiled |
|---|---|---|---|
| LINK 5.30 + CVPACK 4.00 (C/C++ 7.0) | dos16 | 55 of 55 unseen links identical | 99.99% |
| TLINK32 1.50 (Borland 4.52) | pe32 | 15 of 15 unseen links identical, PE timestamp masked | 100% of the training set |
| BCC32 (Borland 4.52) | pe32 | 30 of 30 sources identical (the training set) | 100% |

LINK also built and checked for windows-x64 on one `/CO` link; TLINK32 is checked on linux-x64 only.
A 16-bit DPMI program (Borland's `TLINK.EXE` of 3.1) takes the `dos16` route with `"dpmi": true` in its spec, which you
add by hand ([borland.md](borland.md)). Not handled by either route: LE (DOS/4G)
executables. An NE program bound with the family API (a DOS loader in front) runs on the `dos16` route.

`tools/selftest.py` exercises the DOS route with a program it assembles itself, so it needs no vendor software.

## Recorded code is shared and automatic
`verify` notes every instruction a Linux build had to interpret and adds it to the tool's database. The next `build`
compiles it. The database is also kept in `~/.cache/anachron-recorded/` (RECORD_STORE moves it), keyed on the bytes of
your copy of the tool, so every clone and worktree on the machine starts from what any of them has seen.
`build-msc6.sh` shares its recorded C the same way. NO_RECORD=1 turns recording off. The store is derived from your own
copy of the tool: keep it private.
