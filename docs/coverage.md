# Toolchain coverage and plan

**Complete** for a toolchain means everything a matching decompilation build runs: compiler driver and passes,
linker, librarian, resource compiler (with its DLL), CVPACK and CVTRES, and NMAKE where the original build used it.
Debuggers, IDEs, help, profilers and spy tools are left out. `.LIB` files, headers and startup objects are data that
the tools read from your own copy; nothing in them is recompiled.

A tool counts as **done** only after comparing it with the original on inputs that were not used to build it.
A toolchain is complete only when every row for it is done. None is complete today.

## Status

| Toolchain | Tool | Status | Route and notes |
|---|---|---|---|
| Microsoft C 6.00A | CL and passes | done | `build-msc6.sh` |
| | LINK 5.10, CVPACK 3.01 | done | `tools/ms-c-link-6.0a-r.json`, `tools/ms-c-cvpack-6.0a-r.json`; family-API programs, `dos16` |
| | LIB, IMPLIB | done | `tools/ms-c-lib-6.0a-r.json`, `tools/ms-c-implib-6.0a-r.json` |
| | NMAKE | left out | runs arbitrary commands; use the original or GNU make |
| Microsoft C/C++ 7.0 | CL and passes | done | `build.sh` |
| | LINK 5.30, CVPACK 4.00 | done | `tools/link.json` |
| | LIB, IMPLIB | done | `tools/ms-c-lib-7.0-r.json`, `tools/ms-c-implib-7.0-r.json` |
| | NMAKE | left out | as above |
| Microsoft Visual C++ 1.5 | CL and passes | done, one known difference | `build.sh`; see below |
| | LINK 5.60, LIB, IMPLIB | done | `tools/ms-vc-{link,lib,implib}-1.5-r.json` |
| | RC 3.11 (`/r`) | done | `tools/ms-vc-rc-1.5-r.json`; binding resources into a program (RCPP and `rc file.res app.exe`) not checked |
| | CVPACK | done as a LINK child | `/CO` links; not run on its own |
| | NMAKE | left out | as above |
| Microsoft Visual C++ 5.0 SP3 | CL, C1, C1XX, C2 | done | `tools/ms-vc-5.0-sp3-r.json` |
| | LINK, with `/lib`, `/dump`, `/edit` | done | `tools/ms-vc-link-5.0-sp3-r.json` |
| | CVPACK | done as a LINK child | `/PDB:NONE` links; not run on its own |
| | CVTRES, RC | done | `tools/ms-vc-{cvtres,rc}-5.0-sp3-r.json` |
| Microsoft Visual C++ 6.0 (five editions) | CL, C1, C1XX, C2 | done | `tools/ms-vc-6.0*.json` |
| | LINK (6.0 RTM), with `/lib`, `/dump`, `/edit` | done, with limits below | `tools/ms-vc-link-6.0-r.json` |
| | CVPACK (6.0) | done as a LINK child | `/PDB:NONE` links; not run on its own |
| | CVTRES | done | `tools/ms-vc-cvtres-6.0-r.json` |
| | RC with RCDLL | done | `tools/ms-vc-rc-6.0-r.json` |
| | LINK, CVTRES of SP4, SP5, SP5 PP | done, incremental linking included | `tools/ms-vc-{link,cvtres}-6.0-{sp4,sp5,sp5pp}-r.json` |
| | NMAKE | left out | as above |
| | BSCMAKE, MIDL | out of scope unless a build needs them | |
| Borland C++ 4.0 to 5.5.1 | BCC32 | done | `build-borland.sh` |
| | TLINK32 1.50 (4.52) | done | `tools/tlink32.json`; other releases' linkers to do |
| | TLIB 4.5, IMPLIB, CPP32 (5.5) | done | `tools/borland-{tlib-4.5,implib-5.5,cpp32-5.5}-r.json` |
| | CPP32 (4.0) | done | `tools/borland-cpp32-4.0-r.json` |
| | BRCC32 (5.5) | not working | builds; raises a Delphi exception, then an assertion in the run-time's exception code |
| | BRC32 (5.5) | not working | starts BRCC32, so it waits on it |
| | ILINK32 (5.5) | not working | builds; stops with `Fatal: Error detected (LME279)` |
| | TASM32 | missing input | to be located on each disc |
| Borland C++ 3.1 | TLIB 3.02, IMPLIB | done | `tools/borland-{tlib-3.02,implib-3.1}-r.json` |
| | TLINK | not working | DPMI program; stops with `Failed to locate DPMI server (DPMI16BI.OVL)` |
| | BCC | not tried | DPMI program; the DOS host is real mode only |
| | TASM | to do | real-mode DOS |

The VC6 side tools come from the 6.0 RTM disc. Service packs replace LINK, so each edition needs its own copy
before its name is used for a linker.

## Platforms

The "Windows" column of [status.md](status.md) says, for each part, what was compared as a windows-x64 and a
windows-x86 build. Those builds ran under Wine; nothing has been run on a real Windows machine. Not compared on Windows
since the host changed: `msc7-r`, `msc6-r`, `vc15-r` and the BCC32 releases.

## Order of work
1. Borland ILINK32 and BRCC32: structured exception handling in the host.
2. BCC32 and C/C++ 7.0 compared again as Windows builds.

## VC6 LINK: what was checked
60 links not used while building it (objects, libraries, DLLs with exports, map files, PDBs, response files, a missing
symbol): 48 identical apart from clock values, 12 differing only in bytes the original never initialises (heap
addresses inside PDB files, padding in the MISC debug record). Console output and exit codes identical.

- **Clock values** are masked: the program reports a fixed 1992 time, the original uses the real one.
- **Incremental linking** matches, see VC 5.0 and service-pack linkers below.
- **The reference runs on the same MSVCRT.DLL and MSPDB60.DLL that were translated.** Wine's own C run-time sorts
  ties differently and reordered an import table.

## VC 1.5 side tools: what was checked
None of these needed a change to the host, so no input was used to build them.
- **LINK 5.60:** 79 link jobs of C 7.0 objects and libraries (DOS and Windows, map files, `/CO`, error cases): all identical.
- **LIB:** 30 create, add, delete, extract and list operations: all identical.
- **IMPLIB:** 20 module definition files: all identical.
- Linux only.
- **Compile then link:** 39 generated programs compiled by `vc15-r`, linked with VC 1.5's own large-model run-time
  parts by the rebuilt and the original linker: identical programs, no unresolved names.

## VC 1.5 compiler: what was checked
823 cases from two runs (the corpus, the trick files, error cases, and 60 random programs, 180 cases, at a seed not used
to build it):

- Identical, once two things are set aside:
- **The time signature** `/Zi` writes into `MSVC.PDB` and the object. `validate/validate.py` masks it.
- **Out-of-range constant conversions** such as `(char)1e10`. The original emits bytes left over from a memory
  address, which change with memory layout on both sides. The 823-case result was reached with the generator's
  `1e10` replaced by `1000.0`; with it, 61 of 180 random cases differ. The language leaves this undefined.

## VC6 side tools: what was checked
- **DUMPBIN:** 9 object dumps used while building it, then 35 dumps of programs, DLLs and libraries that were not:
  all identical. `/disasm`: 20 of 20 identical.
- **EDITBIN:** 30 `/edit` jobs: 29 identical; one `/rebase` differs only in the time stamp and the checksum over it.
- `/disasm` and `/edit` need three more files in `BIN`, from the 6.0 disc: `MSDIS110.DLL`, `MSVCP60.DLL` and
  `IMAGEHLP.DLL`. The build stops if one is missing.
- **CVPACK:** 12 `/PDB:NONE` links not used while building it: they differ only in unused padding (alignment bytes,
  the bytes after the last file name, and the MISC debug record).
- **RC:** 20 scripts used while building and 60 not used: all identical (some are error cases with no output).
- **Bytes 0x80 to 0xFF** in resource strings and C literals follow code page 1252. The character table matches
  Wine's for all 256 values. It has not been compared with a real Windows machine.
- **CVTRES:** 54 conversions of RC output: identical apart from the clock.

## VC 5.0 and service-pack linkers: what was checked
linux-x64, with the VC6 RTM run-time libraries for programs that need them.

- **5.0 RC** 60 new scripts and **CVTRES** 54 conversions: identical.
- **5.0 and SP5 LINK:** 48 of 60 links identical. The other 12 differ only in bytes LINK never sets
  (`tools/checks/linkdiff.py` sorts these). 35 image dumps, 20 disassemblies, 20 edits: identical.
- **CVPACK:** 12 `/PDB:NONE` links: differences only in unused padding.
- **SP4 and SP5 PP** hold byte-identical linker files; their builds were checked on the 35 dumps and 54 conversions.
- **Incremental linking:** 5.0, 6.0 RTM and SP5 were each run on two sets of 60 links and 12 relinks, SP4 and SP5 PP
  likewise (see [status.md](status.md)). Console output, exit codes and file lists are identical. A relink after one
  object changes is incremental. The original relinks from the program's `.ILK`. Differences are the unset bytes
  listed in [quirks.md](quirks.md). `tools/checks/relink.py` runs the relinks.
- **5.0 LINK needs** `MSVCP50.DLL` and `IMAGEHLP.DLL` beside its own files in `BIN` (the 6.0 `IMAGEHLP.DLL` was used).

## Borland side tools: what was checked
Each on 40 inputs not used to build it, against the original (DOSBox for the 16-bit ones, Wine for the others).
TLIB 3.02 gave output on 37 and none on either side for 3; TLIB 4.5 gave 36 and 4. TLIB 4.5 `/E` ends a library two bytes after the dictionary's last list with leftover memory, which changes with the
original's environment; those two bytes are masked. The link jobs for TLINK32 are separate (docs/borland.md).

## 16-bit Microsoft side tools: what was checked
LIB, IMPLIB (6.00A and 7.0), LINK 5.10, CVPACK 3.01 and RC 1.5: 40 unseen cases each, all identical to the original
under DOSBox. The host they run on is described in [dos-host.md](dos-host.md).

## Quirks of the originals

[quirks.md](quirks.md) lists them all, with what handles each and which test holds it. Check there before chasing a
difference.

## Checking for regressions

* `python3 -I tools/test_checks.py` needs no vendor software (only Python and capstone) and runs in CI. It checks that each mask blanks its own
  field and nothing next to it, that a cached original is dropped when an input of it changes, that job inputs are dated
  the same every time and that longer PE headers load.
* `python3 tools/selftest.py` checks the DOS route end to end, including a build without ccache.
* `tools/checks/regress.py CONFIG.json` builds a list of tools and compares each with its original on seeded jobs, from
  your own copies. `tools/checks/example.json` has the form. It records hot code from one job set and checks another. Run it after any change to a host, the lifter or a mask.

## Needed from you
- The Windows 3.0 and 3.1 SDK, if C 6.00A or C 7.0 builds need their resource compiler.
- `TASM32.EXE`.
