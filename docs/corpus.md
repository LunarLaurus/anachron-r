# The test corpus

The corpus is the set of source folders that every compiler, linker and librarian is compared on. It grows by group.
Nothing in this page has been run against the original compilers yet. The gcc results below come from the host only.

## Groups

| Group | Covers | Needs (header) | Taken by | Status |
|---|---|---|---|---|
| `validate/programs/c-core`, `c-game` | 26 base C89 programs: parsers, allocators, sorts, game data | `c89`, bits 16 and 32 | every family (`program_jobs.py`), `check.sh`, `run_programs.py`, `borland_validate.py --programs` | run against the originals (earlier work) |
| `validate/programs/c-fp/fpmath` | double arithmetic and float to double on the x87 path, Newton square roots, truncation, fixed digit printing | `c89`, bits 16 and 32 | the same as the base corpus | new: host gcc output only |
| `validate/programs/c-codegen` | switch tables (dense, sparse, nested, on long), long and unsigned long arithmetic, calling conventions with eight arguments and struct returns, bit fields | `c89`, bits 16 and 32 | the same as the base corpus | new: host gcc output only |
| `validate/programs/c-msext` (far, callconv) | far and huge pointers and far data, `_cdecl` and `_pascal` functions | `c89-msext`, bits 16 | `msc6`, `msc7`, `vc15` only (`program_jobs.py`); `check.sh` builds them with `msext.h`, which maps the keywords to nothing | new: host gcc output only, not a DOS build |
| `validate/programs/c-msext/inlineasm` | `_asm` blocks, one with an x87 store | `c89-msasm`, bits 16 and 32 | `msc6`, `msc7`, `vc15`, `vc5`, `vc6`, `vc71` (`program_jobs.py`) | compile only: no expected output, gcc cannot take `_asm` |
| `validate/programs/cxx-early/memberptr` | pointers to data and function members, operator overloads, a static counter | `cxx-early`, bits 16 and 32 | `msc7`, `vc15`, and the C++ options of every family that takes `cxx-early` | new: host g++ output only |
| `validate/asm` | standalone MASM sources: x87 instructions (`.8087`), far procedures and segments, macros, `STRUC`, `REPT` | `asm` (header only) | `validate/corpus_verify.py asm` with TASM in `/ML` mode, for the sources whose `takes:` line names TASM | new: no original run yet |
| `validate/link` | multi-object programs, common symbols, a library that pulls one member, a map file, resources, a `.DEF` with an import library, a duplicate-symbol error | `link` in `case.txt` | host gcc builds for the cases marked `host: yes` (`test_corpus.py`). `corpus_verify.py link` for LINK, with objects made by a native compiler | new: no original run yet |
| `validate/regress` | one case per quirk in `docs/quirks.md` that can be written as input, named after the quirk | `regress` in `case.txt` with `quirk:` | `corpus_verify.py regress --tool CL` (or BCC32, RC) for each `job:` line | new: no original run yet |

Families (`tools/jobs/program_jobs.py`): `msc6`, `msc7` and `vc15` take 16-bit programs (`BITS`). The others take 32-bit
programs. Option sets for the 16-bit families come from `validate/validate.py` (`OPTSETS`). The compiled job counts are
msc6 238, msc7 196, vc15 196, vc5 228, vc6 260, vc71 260, bcc4 176, bcc5 224. These are counts of jobs, not of runs.

## What each header means

- `needs:` is the dialect. `c89`, `cxx-early` and `cxx98` build with host gcc. `c89-msext` builds with host gcc through
  `validate/programs/msext.h`. `c89-msasm` is compiled by the original compilers only, with no expected output.
- `bits:` is the widths the program is meant for. The new programs are written to be the same on 16 and 32 bits
  (`long` for anything over 32767, no `sizeof` or pointer output). The 16-bit claim is not yet checked against an original.
- `expected.txt` for the gcc dialects is the output of host gcc (`-m32` where the host has it). It is not the output of
  the original. A new program is trusted only after the original gives the same output.

## Regression and quirk cases

Each `validate/regress/*/case.txt` names one row or heading of `docs/quirks.md` in its `quirk:` line. The test fails when
that text is not in the page. The 15 cases are:

| Case | Quirk (from `quirks.md`) | Input |
|---|---|---|
| `vc15-float-constant-to-integer` | Visual C++ 1.5 floating constant out of range | cast and static initialiser |
| `vc-virtual-base-order` | Visual C++ orders functions by address | class with a virtual base |
| `msc-locale-settings` | the run-time reads the locale's numeric settings | `localeconv` |
| `borland-tlink32-startupinfo` | TLINK32 1.00 leaves 60 bytes for `STARTUPINFO` | `GetStartupInfoA` |
| `vc-output-name-case` | programs capitalise new files | `/Fo` with a lower-case name |
| `qsort-tie-order` | Wine's `qsort` orders ties unlike Microsoft's | `qsort` on equal keys |
| `borland-bss-virtual-size` | section 0 size in memory | a large uninitialised array |
| `ltcg-oleaut-by-number` | LINK 7.10 looks up OLEAUT32 by number | `/LTCG` with an OLEAUT32 import |
| `co-segmap-write` | LINK 5.30 `/CO` write bit | `/SEG:256 /CO` on objects without `/Zi` |
| `vc71-pch-signature` | precompiled header signature | `/Yc` then `/Yu` |
| `vc15-zi-signature` | VC 1.5 `/Zi` time as a signature | `/Zi` |
| `vc6-pdb2-pointers` | format 2.00 PDB pointers | `/Zi` and a link with several streams |
| `tlib-e-tail` | TLIB 4.5 `/E` last two bytes | a library written with `/E` |
| `rc-verbose-temp-names` | RC `/v` temporary names | `RC /v` |
| `relink-one-object` | incremental linking heap pointers | a relink after one object changes |

### Quirks that cannot be written as input

- Heap and address layout: `VirtualAlloc` 64 KB boundaries, `MEM_TOP_DOWN`, the 2 GB `.ILK` window, LINK's address choice
  by physical memory (LNK4073), `MapViewOfFile` arguments, and Wine's `0x40000000` range.
- The environment: the length of the environment that moves DOS programs, and the 40-character variable in the LINK 5.30 case.
- The clock: timestamps, the `link-clock` window and `FIXED_CLOCK` are masks on a run, not an input.
- The C2 9044 internal compiler error (`/Od /GZ`) comes from a valid C file that is not in this repository. It has no case
  until that file is found. The page does not name it.
- DOS and Win32 service answers recorded from DOSBox, and the `GetLocaleInfoA` answers. These are host behaviour.
- Service-pack optional header lengths, Borland 4.0's `STARTUPINFO` buffer offset at run time, and the MISC debug record.
- Turbo Assembler's listing date and `??date`, and an undefined symbol's listing address.
- `TLINK32` 5.0 and 5.02's `.\tlink32.ini` read: a build folder with that file does not link, so it needs a folder setup, not source.

## Checks that need no vendor software

`validate/test_corpus.py` runs in CI (`.github/workflows/lint.yml`). It checks:

- every program, regression and link header is present and valid, and every asm source has its `; needs:` line;
- every tag is taken by a family, and every family builds jobs, with the job count checked;
- every regression case names a quirk that is in `docs/quirks.md`;
- file names are 8.3, and no corpus file or this page has an em dash;
- the gcc dialect programs build with host gcc and print their `expected.txt` (`check.sh` does the same);
- the host link cases build and print their expected output.

## Running the comparison with the originals

The recompiled tool is built first with `tools/recompile.py build`. Then the original's install folder is named:

    python3 validate/corpus_verify.py regress ms-vc-6.0-r /path/to/VC6 --tool CL
    python3 validate/corpus_verify.py link ms-vc-link-6.0-r /path/to/VC6 --cc /path/to/native/cl --toolset /path/to/native
    python3 validate/corpus_verify.py asm borland-tasm-3.1-r /path/to/BC45

The runner makes the job folders in a temporary directory (`--keep DIR` keeps them) and runs `tools/recompile.py verify`
on them. `REF_CACHE` and `NO_REF_CACHE` work as they do for `verify`. Exit status: 0 every job matched, 1 a job differed
or the driver failed, 2 bad arguments, 3 SKIPPED. A missing install is always SKIPPED (exit 3), never a pass.

Cases that need two tool runs (a compile, then a link, or a library before a link) have no job. The runner lists them
by name. A link case needs `--cc`, the native compiler that makes the objects. The TASM asm run uses `/ML` for each source,
which is not yet checked against TASM.

The vendor comparison test in `validate/test_corpus.py` runs only when `CORPUS_INSTALL` and `CORPUS_TOOL` are set.
Otherwise it reports as skipped.

## What is not done

- No original compiler, linker, librarian or assembler has run any of the new cases. Their expected outputs are not checked
  against the originals.
- The `c89-msasm` and `c89-msext` 16-bit claims are not checked. Only the 32-bit host builds are.
- The `asm` sources are not assembled by MASM, ML or TASM. The `/ML` argument is not checked.
- The regress, link and asm runners have not been run against an original. Their job folders are unit tested only.
- The regression cases that need two tool runs (qsort, relink, TLIB, PCH) have no job yet.
- The `vc8` family and the Turbo Assembler cases (`asm_jobs.py`) are separate and not part of this corpus.
