# Compilers, their parts and their status

One row for each part of each toolchain. Update it whenever a part is added or its check changes.
`tools/test_checks.py` fails when a spec in `tools/` has no row here.

**Parity** means the recompiled program gave the same output as the original on inputs not used to build it, apart from
the clock and the leftover memory listed in [quirks.md](quirks.md). Counts are for linux-x64. "Windows" says what was
compared there.

## Microsoft C 6.00A

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL, C1, C2, C3 | `msc6-r` | Parity (`/c`) | 14 corpus objects, 240 random programs | corpus, x64 and x86 |
| LINK 5.10 | `ms-c-link-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| CVPACK 3.01 | `ms-c-cvpack-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| LIB | `ms-c-lib-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| IMPLIB | `ms-c-implib-6.0a-r` | Parity | 40 cases | x64, x86: same cases, all same |
| NMAKE | | Left out: it runs other programs | | |

## Microsoft C/C++ 7.0

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL and passes | `msc7-r` | Parity. C++ debug record order rests on a calibrated heap base | 1877 cases (201 MFC cases compare diagnostics only) | builds, not compared |
| LINK 5.30, CVPACK 4.00 | `link` | Parity | 79 links | x64, x86: 79 links, all same |
| LIB | `ms-c-lib-7.0-r` | Parity | 40 cases | x64, x86: same cases, all same |
| IMPLIB | `ms-c-implib-7.0-r` | Parity | 40 cases | x64, x86: same cases, all same |
| NMAKE | | Left out | | |

## Microsoft Visual C++ 1.5

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL and passes | `vc15-r` | Known difference: out-of-range constant conversions | 823 cases | not built |
| LINK 5.60 with CVPACK | `ms-vc-link-1.5-r` | Parity | 79 links | x64, x86: 79 links, all same |
| LIB | `ms-vc-lib-1.5-r` | Parity | 30 jobs | x64, x86: same cases, all same |
| IMPLIB | `ms-vc-implib-1.5-r` | Parity | 20 libraries | x64, x86: same cases, all same |
| RC 3.11 | `ms-vc-rc-1.5-r` | Parity for `/r`. Binding resources into a program is not checked | 40 cases | x64, x86: same cases, all same |
| NMAKE | | Left out | | |

## Microsoft Visual C++ 5.0 SP3

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL, C1, C1XX, C2 | `ms-vc-5.0-sp3-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| LINK, `/lib`, `/dump`, `/edit` | `ms-vc-link-5.0-sp3-r` | Parity, incremental linking included | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| CVPACK | (inside LINK) | Parity for `/PDB:NONE` apart from unused bytes. Not run on its own | 12 links | not built |
| CVTRES | `ms-vc-cvtres-5.0-sp3-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| RC | `ms-vc-rc-5.0-sp3-r` | Parity | 60 scripts | x64, x86: 60 scripts, all same |

## Microsoft Visual C++ 6.0

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL and passes, RTM | `ms-vc-6.0-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| CL and passes, SP4 | `ms-vc-6.0-sp4-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| CL and passes, SP5 | `ms-vc-6.0-sp5-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| CL and passes, SP5 Processor Pack | `ms-vc-6.0-sp5pp-r` | Parity | 240 jobs in 32-bit C and C++ (`tools/jobs/vc_jobs.py`, seeds 60713 and 90210), 109 earlier ones | x64, x86: the earlier jobs, before the last host change |
| LINK RTM, `/lib`, `/dump`, `/edit` | `ms-vc-link-6.0-r` | Parity, incremental linking included | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| LINK SP4 | `ms-vc-link-6.0-sp4-r` | Parity, incremental linking included | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| LINK SP5 | `ms-vc-link-6.0-sp5-r` | Parity, incremental linking included | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| LINK SP5 Processor Pack | `ms-vc-link-6.0-sp5pp-r` | Parity, incremental linking included | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| CVPACK | (inside LINK) | Parity for `/PDB:NONE` apart from unused bytes. Not run on its own | 12 links | not built |
| CVTRES RTM | `ms-vc-cvtres-6.0-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| CVTRES SP4 | `ms-vc-cvtres-6.0-sp4-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| CVTRES SP5 | `ms-vc-cvtres-6.0-sp5-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| CVTRES SP5 Processor Pack | `ms-vc-cvtres-6.0-sp5pp-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| RC with RCDLL | `ms-vc-rc-6.0-r` | Parity | 60 scripts | x64, x86: 60 scripts, all same |
| NMAKE | | Left out | | |
| BSCMAKE, MIDL | | Not started: no build has needed them | | |

## Microsoft Visual C++ 7.1 (.NET 2003)

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL, C1, C1XX, C2 13.10.3077 | `ms-vc-7.1-r` | Parity | 120 jobs from a seed not used to build it: 113 objects and 7 error reports. 120 earlier jobs, 24 with `/Zi`, `/ZI`, `/YX` or `/Yc`, 11 two-step builds with `/Yc` and `/Yu` | x64, x86: the 120 unseen jobs, all same. x86: the 24 debug and header jobs too |
| LINK 7.10.3077, `/LTCG` pass included | `ms-vc-link-7.1-r` | Parity, incremental linking included | 60 links from a seed not used to build it, 60 earlier ones, 18 with `/LTCG` or `/Zi` objects, 24 relinks | x64, x86: the 60 unseen links and the 18, all accounted for. Relinks not run |
| CVTRES 7.10.3052 | `ms-vc-cvtres-7.1-r` | Parity | 54 cases | not run |
| LIB, DUMPBIN, EDITBIN | (inside LINK: `/lib`, `/dump`, `/edit`) | Parity. `/edit /bind` and `/rebase` cannot be checked: Wine has no such calls | 76 cases, disassembly included | not run |
| RC, NMAKE | | RC of 6.0 serves: the toolkit has none. NMAKE is left out: it runs other programs | | |

**A correction for 5.0 and 6.0.** Earlier versions of this page said 209 cases. 100 of them came from a generator that
wrote 16-bit keywords, which the 32-bit compilers reject, so they compared an error report and no code. The 240 jobs
above replace them. They found two real faults, both fixed: 6.0 RTM ordered functions differently in 2 jobs, and SP5 PP
hung where the original reports an internal compiler error ([quirks.md](quirks.md)).

## Borland C++

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| BCC32 4.0 | `bcc400-r` | Parity | 120 cases, 18 with an object | not compared |
| BCC32 4.52 | `bcc452-r` | Parity | 150 cases, 69 with an object | not compared |
| BCC32 5.0 | `bcc50-r` | Parity | 120 cases, 75 with an object | not compared |
| BCC32 5.02 | `bcc52-r` | Parity | 120 cases, 45 with an object | not compared |
| BCC32 5.5.1 | `bcc551-r` | Parity | 96 cases, 15 with an object | not compared |
| BCC32 through the generic driver | `bcc32` | Parity | 30 sources of its training set only | not compared |
| TLINK32 1.50 (4.52) | `tlink32` | Parity | 26 links, 23 with output | x64, x86: 26 links, all same |
| TLINK32 of other releases | | Not started | | |
| TLIB 3.02 (3.1) | `borland-tlib-3.02-r` | Parity | 40 cases, 37 with output | x64, x86: same cases, all same |
| TLIB 4.5 | `borland-tlib-4.5-r` | Parity | 40 cases, 36 with output | x64, x86: same cases, all same |
| IMPLIB (3.1) | `borland-implib-3.1-r` | Parity | 40 cases | x64, x86: same cases, all same |
| IMPLIB (5.5) | `borland-implib-5.5-r` | Parity | 40 cases | x64, x86: same cases, all same |
| CPP32 (4.0) | `borland-cpp32-4.0-r` | Parity | 40 cases | x64, x86: same cases, all same |
| CPP32 (5.5) | `borland-cpp32-5.5-r` | Parity | 40 cases | x64, x86: same cases, all same |
| BRCC32 (5.5) with RW32CORE | `borland-brcc32-5.5-r` | Parity | 40 scripts | not run |
| BRC32 (5.5) | `borland-brc32-5.5-r` | Parity, BRCC32 and ILINK32 included | 40 scripts | not run |
| ILINK32 (5.5) with RLINK32 and LNKDFM50 | `borland-ilink32-5.5-r` | Parity. Incremental links (`-Gi`) not checked | 30 links | not run |
| TASM32 | | Missing input: `TASM32.EXE` | | |
| BCC and TLINK (3.1) | | Not working: DPMI programs, the DOS host is real mode only | | |
| TASM (3.1) | | Not started | | |

## Compared on the current code

The host changed with Visual C++ 7.1. What was rebuilt on it and compared again:

- **linux-x64, in full:** the 7.1 linker's 18 `/LTCG` and `/Zi` links, and the 5.0 and 6.0 linkers (60 links and 12 relinks
  each).
- **linux-x64, a sample:** 40 jobs of each Visual C++ compiler, 20 of each CVTRES and RC, 12 of the Borland tools, LIB, RC 3.11
  and TLINK32.
- **Windows x64, a sample:** the 7.1 compiler and linker and the 6.0 SP5 PP compiler and linker, 30 jobs each.
- **Not yet, on the last change:** Windows x86, and the other Windows builds. Their counts in the tables are from earlier builds.
- **Not rerun:** `bcc32` and the BCC32 releases, `msc7-r`, `msc6-r` and `vc15-r`, on any system, and `/PDB:NONE` links.
- Nothing has been run on a real Windows machine.
