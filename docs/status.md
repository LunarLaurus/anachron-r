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
| CL, C1, C1XX, C2 | `ms-vc-5.0-sp3-r` | Parity | 209 cases | x64, x86: 209 cases, all same |
| LINK, `/lib`, `/dump`, `/edit` | `ms-vc-link-5.0-sp3-r` | Parity, incremental linking included | 120 links, 24 incremental and full relinks | x64, x86: 60 links, 12 relinks, incremental included |
| CVPACK | (inside LINK) | Parity for `/PDB:NONE` apart from unused bytes. Not run on its own | 12 links | not built |
| CVTRES | `ms-vc-cvtres-5.0-sp3-r` | Parity | 54 cases | x64, x86: 54 cases, all same |
| RC | `ms-vc-rc-5.0-sp3-r` | Parity | 60 scripts | x64, x86: 60 scripts, all same |

## Microsoft Visual C++ 6.0

| Part | Program | Status | Checked | Windows |
|---|---|---|---|---|
| CL and passes, RTM | `ms-vc-6.0-r` | Parity | 209 cases | x64, x86: 209 cases, all same |
| CL and passes, SP4 | `ms-vc-6.0-sp4-r` | Parity | 209 cases | x64, x86: 209 cases, all same |
| CL and passes, SP5 | `ms-vc-6.0-sp5-r` | Parity | 209 cases | x64, x86: 209 cases, all same |
| CL and passes, SP5 Processor Pack | `ms-vc-6.0-sp5pp-r` | Parity | 209 cases | x64, x86: 209 cases, all same |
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
| BRCC32 (5.5) | | Not working: needs structured exception handling in the host | | |
| BRC32 (5.5) | | Not working: waits on BRCC32 | | |
| ILINK32 (5.5) | | Not working: needs structured exception handling in the host | | |
| TASM32 | | Missing input: `TASM32.EXE` | | |
| BCC and TLINK (3.1) | | Not working: DPMI programs, the DOS host is real mode only | | |
| TASM (3.1) | | Not started | | |

## Compared on the current code

Every program in `tools/` that works was compared again. All were rebuilt on the final host code first, except the MS C,
Borland, LINK 5.30 and TLINK32 programs on linux-x64.

- **linux-x64:** every set in the tables. The LINK rows also cover the dump, disassembly and edit sets for 5.0, 6.0 RTM
  and SP5.
- **Windows x64 and x86, under Wine:** the side tools, the linkers with their relinks, RC and CVTRES on every set. The
  VC5/VC6 compilers ran all 209 cases on builds from just before a last tidy-up of the memory code and 79 of them on the final
  builds (SP5 PP on x64: 15).
- **Not rerun:** `bcc32` and the BCC32 releases, `msc7-r`, `msc6-r` and `vc15-r`. None of them has been compared on
  Windows since the host changed. `/PDB:NONE` links were not rerun either.
- Nothing has been run on a real Windows machine.
