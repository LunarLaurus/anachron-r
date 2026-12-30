# Compilers, their parts and their status

One row for each part of each toolchain. Update it whenever a part is added or its check changes.
`tools/test_checks.py` fails when a spec in `tools/` has no row here.
The results of the last `tools/check.py` runs are generated in [status-checks.md](status-checks.md).

**Parity** means the recompiled program gave the same output as the original on inputs not used to build it, apart from
the clock and the leftover memory listed in [quirks.md](quirks.md). Counts are for linux-x64. "Windows" says what was
compared there.

## Microsoft C 6.00A

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL, C1, C2, C3 | `msc6-r` | Parity, compiling and linking | 14 corpus objects and 240 random programs with `/c`. 48 builds from a seed not used to build it, LINK included: 35 give a program, 13 the same error. LINK runs interpreted inside `msc6-r` | `/c` corpus, x64 and x86. Linking not compared |
| LINK 5.10 | `ms-c-link-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| CVPACK 3.01 | `ms-c-cvpack-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| LIB | `ms-c-lib-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| IMPLIB | `ms-c-implib-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| NMAKE | | Left out: it runs other programs | | |

## Microsoft C/C++ 7.0

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL and passes | `msc7-r` | Parity. C++ debug record order rests on a calibrated heap base, not a derived one ([quirks.md](quirks.md)) | 402 MFC cases with a `windows.h` ([validate](../validate/README.md)): 298 give an object, 104 the same error. The suites without MFC: the earlier run (1877 cases with the MFC error reports), not rerun | builds, not compared |
| LINK 5.30, CVPACK 4.00 | `link` | Parity | 79 links | x64, x86: 79 links, all same |
| LIB | `ms-c-lib-7.0-r` | Parity | 40 cases | x64, x86: same cases, all same |
| IMPLIB | `ms-c-implib-7.0-r` | Parity | 40 cases | x64, x86: same cases, all same |
| NMAKE | | Left out | | |

## Microsoft Visual C++ 1.5

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL and passes | `vc15-r` | Parity | 833 cases, and 240 more random jobs | not built |
| LINK 5.60 with CVPACK | `ms-vc-link-1.5-r` | Parity | 79 links. linux-x64, 2026-12-26: 79 links, all the same: none differs only in unset bytes | x64, x86: 79 links, all same |
| LIB | `ms-vc-lib-1.5-r` | Parity | 30 jobs | x64, x86: same cases, all same |
| IMPLIB | `ms-vc-implib-1.5-r` | Parity | 20 libraries | x64, x86: same cases, all same |
| RC 3.11 | `ms-vc-rc-1.5-r` | Parity, binding resources into NE programs and libraries included | 40 cases with `/r`. Binding: 80 jobs from a seed not used to build it, 68 give a bound program or library, 12 the same refusal | x64, x86: the 40 `/r` cases, all same. Binding not compared |
| NMAKE | | Left out | | |

## Microsoft Visual C++ 2.x and 4.x

Not planned. Contributions are welcome: [recompiling-a-tool.md](recompiling-a-tool.md).

## Microsoft Visual C++ 5.0 SP3

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL, C1, C1XX, C2 | `ms-vc-5.0-sp3-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| LINK, `/lib`, `/dump`, `/edit` | `ms-vc-link-5.0-sp3-r` | Not at parity: incremental linking leaves `.ILK` words that are not explained, so the check fails. Of 120 links, 12 differ only in unset bytes (`T.PDB` of 0004, 0014, 0024, 0034, 0044 and 0054 in each of the two job sets). Another 12 (`T.ILK` of 0003, 0013, 0023, 0033, 0043 and 0053 in each) have 42 words that `linkdiff.py` cannot explain | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| CVPACK | (inside LINK) | Parity for `/PDB:NONE` apart from unused bytes. Not run on its own | 12 links | not built |
| CVTRES | `ms-vc-cvtres-5.0-sp3-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| RC | `ms-vc-rc-5.0-sp3-r` | Parity | 60 scripts | x64, x86: 60 scripts, all same |
| MIDL 3.01.75 | `ms-vc-midl-5.0-sp3-r` | Not at parity: 1 of the 200 jobs in the check differs. Only `/no_cpp` is covered, the creation date masked. No preprocessor, `library` blocks or type libraries. Where the original depends on memory it never set or on its environment the outputs can differ ([quirks.md](quirks.md)) | 200 jobs from a seed not used to build or fix it (`tools/jobs/midl_jobs.py`, seed 71993): 160 write output files, 39 give only messages, all the same. 1 differs in two flags bytes, which the original writes the same as the host under `WINEDEBUG=warn+heap`. 200 more from seed 83117 on the committed build: 158 and 41 the same, 1 differs in the order of two expression routines, which matches when the host is given Wine's environment. Other differences seen while debugging are in [quirks.md](quirks.md) | not built |

## Microsoft Visual C++ 6.0

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL and passes, RTM | `ms-vc-6.0-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| CL and passes, SP4 | `ms-vc-6.0-sp4-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| CL and passes, SP5 | `ms-vc-6.0-sp5-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| CL and passes, SP5 Processor Pack | `ms-vc-6.0-sp5pp-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| LINK RTM, `/lib`, `/dump`, `/edit` | `ms-vc-link-6.0-r` | Not at parity: incremental linking leaves `.ILK` words that are not explained, so the check fails. Of 120 links, 12 differ only in unset bytes (`T.PDB`, in some jobs `T.EXE` too (which jobs varies from run to run), of 0004, 0014, 0024, 0034, 0044 and 0054 in each of the two job sets). Another 12 (`T.ILK` of 0003, 0013, 0023, 0033, 0043 and 0053 in each) have 42 words that `linkdiff.py` cannot explain. Of 6 further links one is of the first kind (0004, `T.PDB`) and one of the second (0003) | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| LINK SP4 | `ms-vc-link-6.0-sp4-r` | Not at parity: incremental linking leaves `.ILK` words that are not explained, so the check fails. Of 120 links, 12 differ only in unset bytes (`T.PDB`, in some jobs `T.EXE` too (which jobs varies from run to run), of 0004, 0014, 0024, 0034, 0044 and 0054 in each of the two job sets). Another 12 (`T.ILK` of 0003, 0013, 0023, 0033, 0043 and 0053 in each) have about 6100 to 7000 words that `linkdiff.py` cannot explain. In job 0003 the original mapped its `.ILK` at `0x43fe0000` and the host at `0x43ff0000` | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| LINK SP5 | `ms-vc-link-6.0-sp5-r` | Not at parity: incremental linking leaves `.ILK` words that are not explained, so the check fails. Of 120 links, 12 differ only in unset bytes (`T.PDB`, in some jobs `T.EXE` too (which jobs varies from run to run), of 0004, 0014, 0024, 0034, 0044 and 0054 in each of the two job sets). Another 12 (`T.ILK` of 0003, 0013, 0023, 0033, 0043 and 0053 in each) have about 6100 to 7000 words that `linkdiff.py` cannot explain. In job 0003 the original mapped its `.ILK` at `0x43fe0000` and the host at `0x43ff0000` | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| LINK SP5 Processor Pack | `ms-vc-link-6.0-sp5pp-r` | Not at parity: incremental linking leaves `.ILK` words that are not explained, so the check fails. Of 120 links, 12 differ only in unset bytes (`T.PDB`, in some jobs `T.EXE` too (which jobs varies from run to run), of 0004, 0014, 0024, 0034, 0044 and 0054 in each of the two job sets). Another 12 (`T.ILK` of 0003, 0013, 0023, 0033, 0043 and 0053 in each) have about 6100 to 7000 words that `linkdiff.py` cannot explain. In job 0003 the original mapped its `.ILK` at `0x43fe0000` and the host at `0x43ff0000` | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| CVPACK | (inside LINK) | Parity for `/PDB:NONE` apart from unused bytes. Not run on its own | 12 links | not built |
| CVTRES RTM | `ms-vc-cvtres-6.0-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| CVTRES SP4 | `ms-vc-cvtres-6.0-sp4-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| CVTRES SP5 | `ms-vc-cvtres-6.0-sp5-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| CVTRES SP5 Processor Pack | `ms-vc-cvtres-6.0-sp5pp-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| RC with RCDLL | `ms-vc-rc-6.0-r` | Parity | 60 scripts | x64, x86: 60 scripts, all same |
| NMAKE | | Left out | | |
| BSCMAKE | | Left out unless someone contributes it | | |

## Microsoft Visual C++ 8.0 (2005)

Headers and libraries from the same media (the Express image, CRT and `kernel32.lib` only: no `windows.h`). See
[microsoft.md](microsoft.md) and the spike, `docs/vc8-spike.md`.

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL, C1, C1XX, C2 14.00.50727.42 | `ms-vc-8.0-r` | Parity for `/c`, `/Z7`, `/Zi` and `/ZI` (`.PDB` and `.IDB` compared, ids, times and unset fields masked: [quirks.md](quirks.md)). With precompiled headers (`/Yc` then `/Yu`, `tools/checks/pch.py`, 2026-12-26) and `/Zi`, `VC80.PDB` differs in 34 jobs of the 155 whose second compile made an object; no difference was reported in any other file. The recompiled program loads `MSPDBCORE.DLL` where the original asks for `MSPDB80.DLL` | 114 jobs from seeds not used to build or fix it: 105 objects and 9 error reports. 267 earlier unseen jobs (260 with output, 113 of them the shared programs) and 159 training jobs, all same. `/Zi` and `/ZI`: 72 unseen jobs and 8 without headers, all same with output. 58 training jobs: 38 same, 15 error reports, 5 whose `.IDB` matched the masks added afterwards when the kept files were compared again | not run |
| LINK 8.00.50727.42, `/LTCG` and `/lib` included | `ms-vc-link-8.0-r` | Parity with notes, `/DEBUG` with `/INCREMENTAL:NO` included (`.PDB` compared, unset fields masked). Incremental `.ILK` files are **not byte-identical**: LINK's heap pointers differ ([quirks.md](quirks.md)). A relink from an `.ILK` is not checked. Of 90 links, 14 differ only in unset bytes (`T.ILK` of 0050, 0051, 0053, 0054, 0057, 0058, 0059, 0070, 0071, 0073, 0074, 0077, 0078 and 0079). In some runs one DLL link (seen in 0057 and in 0077) has one word that `linkdiff.py` cannot explain: the original repeats the DLL's file time in the `.ILK` and the two the host takes can differ by milliseconds | 50 links from a seed not used to build or fix it, all with output. 60 and 40 earlier ones, all same. 4 `/dump /out:` jobs and 16 `/dump` to the console, all same. `/DEBUG`, 40 links from a seed not used to build or fix it: 24 same, 4 with no new file (an option LINK 8.00 refuses, since taken out of the generator), 12 differ in the `.ILK` only, all sorted by `linkdiff.py` as it then was. An earlier 40 gave the same counts and 4 `/DEBUGTYPE:CV` links 2 same and 2 sorted the same way. linux-x64, 2026-12-26: the 90 links of the check, 76 same and 14 as said under Status | not run |

## Microsoft Visual C++ 7.1 (.NET 2003)

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL, C1, C1XX, C2 13.10.3077 | `ms-vc-7.1-r` | Parity | 120 jobs from a seed not used to build it: 113 objects and 7 error reports. 120 earlier jobs, 24 with `/Zi`, `/ZI`, `/YX` or `/Yc`, 11 two-step builds with `/Yc` and `/Yu` | x64, x86: the 120 unseen jobs, all same. x86: the 24 debug and header jobs too |
| LINK 7.10.3077, `/LTCG` pass included | `ms-vc-link-7.1-r` | Parity, incremental linking included. Of 138 links, 36 differ only in unset bytes: `T.ILK` and `T.PDB` of 0003, 0004, 0013, 0014, 0023, 0024, 0033, 0034, 0043, 0044, 0053 and 0054 in each of two job sets of 60. In the set of 18, `T.ILK` and `T.PDB` of 0002, 0003, 0008, 0009, 0014 and 0015 and `T.PDB` of 0004, 0005, 0010, 0011, 0016 and 0017 | 60 links from a seed not used to build it, 60 earlier ones, 18 with `/LTCG` or `/Zi` objects, 24 relinks | x64, x86: the 60 unseen links and the 18, all accounted for. Relinks not run |
| CVTRES 7.10.3052 | `ms-vc-cvtres-7.1-r` | Parity | 54 cases | not run |
| LIB, DUMPBIN, EDITBIN | (inside LINK: `/lib`, `/dump`, `/edit`) | Parity, `/edit /bind` with `IMAGEHLP.DLL` in `BIN`. `/bind` without `path=` with `TOOL_SYSTEM_DLLS`; `/rebase` ends with `LNK1173` on both sides (below) | 76 cases, disassembly included, and 60 `/edit` jobs (`tools/jobs/editbin_jobs.py`) | not run |
| RC, NMAKE | | Left out: NMAKE unless somebody contributes it. RC of 6.0 serves: the toolkit has none | | |

**A correction for 5.0 and 6.0.** Earlier versions of this page said 209 cases. 100 of them came from a generator that
wrote 16-bit keywords, which the 32-bit compilers reject, so they compared an error report and no code. The 240 jobs
above replace them. They found two real faults, both fixed: 6.0 RTM ordered functions differently in 2 jobs, and SP5 PP
hung where the original reports an internal compiler error ([quirks.md](quirks.md)).

## Microsoft MASM 6.15

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| ML 6.15.8803 | `ms-masm-6.15-r` | Not at parity: one open difference, a byte of the debug records in an OMF object made with `/Zi` ([quirks.md](quirks.md)) | 17 jobs of `tools/jobs/masm_jobs.py`, 11 written by hand and 6 from `validate/asm`: 9 give the same object, 6 the same messages and no object, 2 differ, both by the open difference. COFF time stamp masked. Not run on generated or unseen sources | x64: the same 17 jobs, the same results |

## Windows NT preview compilers (December 1991)

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL386 6.00 with its three passes | `cl386-600-r` | Parity not measured | Built in CI and run as far as its usage text; no output compared with the original | not compared |
| MASM386 | `masm386-r` | Parity not measured | Built in CI and run as far as its usage text; no output compared with the original | not compared |

## Borland C++

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| BCC32 4.02 | `bcc402-r` | Parity not measured | Built in CI and run as far as its banner; no output compared with the original | not compared |
| BCC32 4.0 | `bcc400-r` | Parity. The register values of its access violation report differ (below) | 477 cases, all the same | not compared |
| BCC32 4.52 | `bcc452-r` | Parity. One case differed once, cause not known | 150 cases, 69 with an object | not compared |
| BCC32 5.0 | `bcc50-r` | Parity | 120 cases, 75 with an object | not compared |
| BCC32 5.02 | `bcc52-r` | Parity | 120 cases, 45 with an object | not compared |
| BCC32 5.5.1 | `bcc551-r` | Parity. One case differed once, cause not known | 96 cases, 15 with an object | not compared |
| BCC32 through the generic driver | `bcc32` | Parity | 120 sources outside its training set with two option sets, only some of which compile to an object, compared after the processor watchlist fixes | not compared |
| TLINK32 1.50 (4.52) | `tlink32` | Parity | 26 links, 23 with output | x64, x86: 26 links, all same |
| TLINK32 1.00 (4.0) | `borland-tlink32-4.0-r` | Parity, PE timestamp masked. The original crashes under Wine, so it runs with three bytes changed ([quirks.md](quirks.md)). The original it is compared with has three bytes patched (`reference_patch`) | 59 unseen links, 53 with an EXE (48) or DLL (5), and 7 fixed cases: the 66 jobs the check runs | not built |
| TLINK32 1.6.71 (5.0) | `borland-tlink32-5.0-r` | Parity, PE timestamp masked. Linking resources (RLINK32) not checked | 44 unseen links: 35 EXE, 9 DLL | not built |
| TLINK32 2.0.68 (5.02) | `borland-tlink32-5.02-r` | Parity, PE timestamp masked. Linking resources (RLINK32) not checked | 44 unseen links: 35 EXE, 9 DLL | not built |
| ILINK32 (5.02) with RLINK32 | `borland-ilink32-5.02-r` | Parity, unused PE fields masked. The `.ILF` and `.ILS` incremental state files differ in heap addresses only (checked, not masked). Each linker relinks incrementally from the other's state files with the same program, map and `.TDS`, and the state files left after a relink differ in the same way only | 46 links (39 unseen random programs, all linked; 7 fixed cases also used in training); 59 relinks after a changed object (56 unseen), 4 ways each | not run |
| TLIB 3.02 (3.1) | `borland-tlib-3.02-r` | Parity | 40 cases, 37 with output | x64, x86: same cases, all same |
| TLIB 4.5 | `borland-tlib-4.5-r` | Parity | 40 cases, 36 with output | x64, x86: same cases, all same |
| IMPLIB (3.1) | `borland-implib-3.1-r` | Parity | 40 cases | x64, x86: same cases, all same |
| IMPLIB (5.5) | `borland-implib-5.5-r` | Parity | 40 cases | x64, x86: same cases, all same |
| CPP32 (4.0) | `borland-cpp32-4.0-r` | Parity | 40 cases | x64, x86: same cases, all same |
| CPP32 (5.5) | `borland-cpp32-5.5-r` | Parity | 40 cases | x64, x86: same cases, all same |
| BRCC32 (5.5) with RW32CORE | `borland-brcc32-5.5-r` | Parity | 40 scripts | not run |
| BRC32 (5.5) | `borland-brc32-5.5-r` | Parity, BRCC32 and ILINK32 included | 40 scripts | not run |
| ILINK32 (5.5) with RLINK32 and LNKDFM50 | `borland-ilink32-5.5-r` | Parity with `-Gn`. Incremental state is not at parity: no `.ILS` is written and the other state files differ. `-Gi` relinks not checked | 30 links | not run |
| TASM32 (Turbo Assembler 4.0) | `borland-tasm32-4.0-r` | Parity. Listing clock masked | 320 unseen jobs (160 flat 32-bit, 160 16-bit), 274 with output (244 OBJ, 30 listing only), 46 error reports | not built |
| TASM (Turbo Assembler 4.0, real mode) | `borland-tasm-4.0-r` | Parity. Listing clock masked | 160 unseen jobs, 135 with output (121 OBJ, 14 listing only), 25 error reports; 40 more after a rebuild, 34 with output | not built |
| TLINK32 1.00 (Turbo Assembler 4.0) | `borland-tlink32-4.0-r` | Parity on TASM32 objects. Same program as Borland C++ 4.0's, byte for byte. The original it is compared with has three bytes patched (`reference_patch`) | 160 unseen links, 135 with an EXE (109) or DLL (26), 25 error reports | not built |
| TASMX (Turbo Assembler 4.0) | `borland-tasmx-4.0-r` | Parity; DPMI, loaded by `RTM.EXE` and `DPMI16BI.OVL` of Borland C++ 4.5. Listing clock masked | 100 unseen jobs, 86 wrote a file, 14 only reported | not built |
| TLINK 5.1 (3.1) | `borland-tlink-3.1-r` | Parity. A DPMI program on the DOS host's server ([borland.md](borland.md)). The date in overlaid programs is masked | 84 links with the code recorded from other jobs, 82 wrote a file (72 EXE, 3 COM, 4 DLL among them), 2 messages only. 15 reuse the objects of a training link (5 with the same command too), so 69 link something new | not built |
| BCC 3.1 | `borland-bcc-3.1-r` | Parity, compile and link (BCC starts TLINK); DPMI. The "Available memory" figure is calibrated | 85 compiles (`-c`), 53 wrote an object or listing, 32 messages only, 72 with new input files. 94 compile-and-link jobs, 47 wrote a program (17 of them despite link errors), 10 other output only, 37 messages only; 63 with new input files, 30 of which wrote a program | not built |
| TASM 3.1 (`tasm.exe`, real mode) | `borland-tasm-3.1-r` | Parity. Listing clock masked | 160 unseen jobs, 137 with output (124 OBJ), 23 error reports | not built |
| TASMX 3.1 | `borland-tasmx-3.1-r` | Parity; DPMI. Listing clock masked | 100 unseen jobs, 88 wrote a file, 12 error reports | not built |

## Compared on the current code

The host changed with Visual C++ 7.1. What was rebuilt on it and compared again:

- **linux-x64, in full:** the 7.1 linker's 18 `/LTCG` and `/Zi` links, and the 5.0 and 6.0 linkers (60 links and 12 relinks
  each).
- **linux-x64, a sample:** 40 jobs of each Visual C++ compiler, 20 of each CVTRES and RC, 12 of the Borland tools, LIB, RC 3.11
  and TLINK32.
- **Windows x64, a sample:** the 7.1 compiler and linker and the 6.0 SP5 PP compiler and linker, 30 jobs each.
- **Not yet, on the last change:** Windows x86, and the other Windows builds. Their counts in the tables are from earlier builds.
- **Not rerun:** `bcc32` and the BCC32 releases, `msc7-r` and `msc6-r`, on any system, `vc15-r` on anything but linux-x64, and `/PDB:NONE` links.
- Nothing has been run on a real Windows machine.

Visual C++ 8.0 changed the Win32 host (file mappings, `CryptGenRandom`, new calls) and the 32-bit lifter (`pushfd`).
Rechecked on linux-x64 only: VC 7.1 CL on 40 jobs (38 with output, 2 without), 24 `/Zi` jobs and 12 precompiled header
jobs, all same. VC 7.1 LINK on 60 links: 48 same, 12 `/DEBUG` links differ in `.ILK` and `.PDB`, all of them unset heap
addresses (`linkdiff.py`: 0 unexplained). `validate/validate.py --quick` on C 7.0 as below: 398 cases, all same. Not
rerun: the other Win32 tools, which pick up the lifter change at their next build, and every Windows build.

The host then began to detach DLLs at `ExitProcess` (`DllMain`), which every multi-DLL tool sees. Rechecked on
linux-x64: VC 8.0 CL 30 jobs, VC 7.1 CL 40 and LINK 18 (the 2 `/DEBUG` differences are unset heap addresses), VC 6.0 CL 20,
LINK 6.0 21 `/dump` jobs, CVTRES 6.0 12, RC 6.0 10 and ILINK32 5.5 15 links with `-Gn`: all same. Without `-Gn`,
ILINK32 5.5 leaves no `.ILS` where the original does, before this change as well as after it.

`GetFileInformationByHandle` then moved the size to where Windows has it, and `GetFullPathName` of `.` changed: every tool
on the Win32 host sees both. Rechecked on linux-x64: VC 8.0 CL 30 jobs, VC 7.1 CL 40 (38 with output, 2 without) and 12
links, all same. The 50 VC 8.0 links with `mspdbcore` were all same too. Not rechecked: the other Win32 tools.

VC 8.0 `/DEBUG` then changed the Win32 host (where `MEM_TOP_DOWN` reservations go, for that linker only). Rechecked on
linux-x64: VC 8.0 LINK on the 50 links without `/DEBUG`, all same. VC 7.1 LINK on 20 links: 16 same (2 with no new file), 4
`/DEBUG` links differ in heap addresses only (`linkdiff.py`: 0 unexplained).

The DOS host (ah=38, ah=57), the DOSBox reference's variables, the Win32 host's `.INI` calls and the PE loader changed
with TASM 3.1 and the older TLINK32s. Rechecked on linux-x64: 12 jobs each of LINK 5.30, 5.10 and 5.60, CVPACK 3.01,
LIB and IMPLIB of C 6.00A, C/C++ 7.0 and VC 1.5, IMPLIB and TLIB 3.02 of Borland 3.1, and RC 3.11; `validate/validate.py --quick` on C 7.0, suites corpus, errors, tricks, cmdline, rsp and 20 random
programs: 398 cases, all same. Not rerun: the samples and MFC suites, the Win32 tools and every Windows build.

Turbo Assembler 4.0 left `native/` and `recomp/` untouched. Only the `tasm-clock` mask changed, and TASM 3.1 matched on 12
jobs with it (linux-x64).

## Compared again after the processor watchlist fixes (2026-12-26, linux-x64)

The fixes are in `native/pass.c`, `native/dos16.c`, `recomp/rt.h` and `recomp/difftest.c`. Every tool below was rebuilt on
them and compared with its original. In [status-checks.md](status-checks.md) a name ending in `@...` is a second job set of
the same tool.

| What | Compared | Result |
|---|---|---|
| 16-bit tools (`tools/check.py`) | LINK 5.30 79, LINK and CVPACK 6.00A 40 each, LIB 6.00A, LIB 7.0 and TLIB 3.02 40 + 40 each, IMPLIB (6.00A, 7.0, 3.1) and RC 3.11 40 each, TASM 3.1 160 | all same |
| C 6.00A | `msc6_test.py` 14, `msc6_validate.py` 240 programs (212 with an object) | all same |
| C/C++ 7.0 | `validate.py --quick`, suites corpus, errors, tricks, cmdline, rsp and 20 random programs: 398, and `test_parity.py` | all same |
| VC 1.5 | the same suites with 40 random programs: 458 | all same |
| VC 5.0 to 7.1 compilers | 240 jobs each, six compilers | all same |
| 32-bit linkers | VC 1.5 79. 5.0 and each 6.0: 120 links and 12 relinks. 7.1: 138 links and 12 relinks. A further 6 links on 6.0 RTM | the same but for debug links: 12 of each 60, 12 of the 18 7.1 `/LTCG` and `/Zi` links and 2 of the further 6. `linkdiff.py` left 0 unexplained. It accepts less now: the linker rows give the present counts |
| CVTRES, RC, LIB and IMPLIB of VC | CVTRES 54 each of six, RC 60 each of 5.0 and 6.0, LIB 1.5 30, IMPLIB 1.5 20 | all same |
| BCC32 releases (`borland_validate.py`) | shared programs with three option sets, 120 sources with two, 80 generated sources with three | all same but 3 on 4.0, below. The generated programs produced no object on any release, so they compare error reports only |
| `bcc32` (generic driver) | 120 sources with two option sets | all same |
| Other Borland tools | TLINK32 1.50 26, 1.00 66, 1.6.71 46, 2.0.68 45, ILINK32 30, TLIB 4.5, IMPLIB 5.5, CPP32, BRCC32 and BRC32 40 each | all same |

Cost of checking for changed code before each interpreted instruction. In a normal run it does not show: BCC32 5.02 over
120 sources took 24.8 to 26.4 s of CPU before and 24.8 to 25.8 s after (best of 3, three rounds), and the 4096-slot table
missed 7544 times in 2.4 million calls, each the first sight of an address. It does show when everything is interpreted
(`MSC7_INTERP`, one small source, 554629 instructions): 0.96 s with the check, 0.44 s without it and 0.71 s with 65536
slots. There the table does thrash: 35279 misses for 21401 addresses. The table was left at 4096 slots.

Counters in a throwaway build showed that two of the fixes were not exercised. The retry of an instruction that writes into
its own code never ran (C/C++ 7.0 corpus, BCC32 5.02, LINK 5.30, LIB 7.0, TASM 3.1, RC 3.11, C 6.00A corpus). No 16-bit
address reached 1 MB (the 16-bit ones of that list). These runs show that the two fixes do no harm there, not that they are
right: `recomp/test_watchlist.py` is what tests them.

The 6.0 RTM linker used to fail `tools/check.py` on two debug links (jobs 0003 and 0004, already so before these fixes):
`regress.py` refused any difference in an `.ILK` without asking `linkdiff.py`. It asks now. `linkdiff.py` has been narrowed
since: every count of 0 unexplained above comes from the rules of the day of that run. The linker rows give the present counts.

Not rerun: Windows builds; the option sets `--quick` leaves out and the samples and MFC suites of C/C++ 7.0 and VC 1.5;
VC 1.5's 240 random jobs; the sets built on Borland's examples in the Borland C++ table; the shared programs on VC 5.0,
6.0 and 7.1; the 109 earlier jobs of 5.0 and 6.0; the 7.1 debug database and precompiled header jobs; `/dump`, `/edit`,
resource and `/PDB:NONE` links; `tools/checks/pch.py` and `tools/checks/run_programs.py`.

**Since then, linux-x64:** `msc6-r` compiled 40 new random programs with `/c` and built 48 with LINK; `msc7-r` ran the MFC
suite and the 63 C++ sample cases with `/Zi` or `/Z7`; `ms-vc-rc-1.5-r` ran the binding jobs. All the same as the original.
The other suites of `msc7-r` and the other tools were not rerun.

The DOS host changed with the Borland 3.1 DPMI tools (8.3 names, find first's file times, int 21h shared with protected
mode). Rechecked on linux-x64: TASM 3.1 (40 jobs), TLIB 3.02, IMPLIB 3.1 and C/C++ 7.0 LIB (40 each), C 6.00A LINK (6)
and `tools/selftest.py` with the DOSBox probe: all same. The other DOS tools were not rerun.

## Open differences (rechecks of 2026-12-25, linux-x64)
- LINK 7.10 `/edit /rebase`: with the `IMAGEHLP.DLL` of the Visual C++ 5.0 and 6.0 discs, which has no
  `ReBaseImage64`, the original ends with `LNK1173` and so does the recompiled program (in the 30 `/edit` jobs of seed
  7411). A rebase that succeeds has never been compared: Wine 9.0's `imagehlp` has no `ReBaseImage64` either, and the
  Windows 10 `IMAGEHLP.DLL` that has it needs `ntdll.RtlImageNtHeaderEx`, which Wine 9.0 lacks (the original ends with
  `LNK1175`).
- LINK 7.10 `/edit /bind` without `path=` binds against the DLLs of the machine's system folder. The recompiled program
  has none unless `TOOL_SYSTEM_DLLS` names a folder of them. With Wine's `kernel32.dll`, `ntdll.dll` and
  `kernelbase.dll` there, 30 jobs of a seed not used to build it (90817) are the same as the original; without it all 30
  differ. A build without `IMAGEHLP.DLL` in `BIN` ends with `LNK1173` at `/bind`, where Wine's `imagehlp` changes
  nothing and exits 0.
- BCC32 4.0 access violation report: the three sources that crash the original (0016, 0052, 0092 with `-5 -O2 -v`) now
  end the same way, with exit code 1 and the same output. The report on stderr has the same module, start address,
  `EAX` and `EBX`; `EIP` is the start of the block (`0x53be0`, the original `0x53be6`) and the other registers differ.
- BCC32 5.5 (c-core/expr, `-4 -O1 -v`, object file) and 4.52 (c-core/arena, `-3 -Od`, output and object file): each
  differed once and matched in two reruns. Cause not known. Both matched in the run of 2026-12-26.

Fixed the same day: VC 1.5 (25 of 120 random jobs) and one object each in BCC32 5.0, 5.02 and 5.5
([quirks.md](quirks.md)). C/C++ 7.0 and VC 1.5 had no differences on their quick sets afterwards.

After the 64 KB change to `VirtualAlloc`: every shared program up to each compiler's dialect with three option sets
matched (5.0, 5.02 and 5.5.1: 255 cases each, 228, 234 and 255 with an object; 4.0 and 4.52: 219 each). 240 generated
cases per release matched on 4.52, 5.0, 5.02 and 5.5.1, and 237 on 4.0. TLIB 4.5, IMPLIB 5.5 and CPP32 5.5 (40 each) and
TLINK32 (26) matched too.

VC 7.1 closed out (2026-12-25, 14:27): the shared programs matched 226 of 226, all 50 built by the recompiled CL and LINK
ran correctly at `/O2 /GX /GR`, and the windows-x86 relinks matched 12 of 12.
