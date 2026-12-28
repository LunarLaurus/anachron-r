# Work plan (agreed 2026-12-25)

Rules: a tool may merge with differences left, as long as docs/status.md lists them honestly. A new zip after each
milestone. Full runs stay on the development machine for now.

1. **Faster tooling** (milestone 1)
   - Parallel builds and verify jobs.
   - One reusable Wine prefix.
   - Cached originals for the C 6.00A check.
   - Test tiers: smoke per change, full before a merge, only for tools whose inputs changed.
   - One command that runs the checks and writes the status table.
   - CI tests without vendor files (host calls, masks, lifter).
   - A report of instructions that fall back to the interpreter.
   - Alongside: a Visual C++ 8 investigation spike that ends in go or no-go.
2. **Remaining old targets** (milestone 2): Borland 3.1 BCC and TLINK, TASM 3.1, other TLINK32 releases. TASM32 waits
   for TASM32.EXE.
3. **Parity gaps** (milestone 3): BCC32 and VC 1.5 differences, watch-list runtime fixes (branch lane-watch), Windows runs.
4. **Visual C++ 8 recompile** (milestone 4), if the spike says go.

## Side tools (decided 2026-12-25)

- MIDL is worth handling as a target eventually. Its output is compiled into programs that define their own COM interfaces. It normally runs CL to preprocess, so that step needs handling.
- NMAKE and BSCMAKE are not planned. They change no byte of a compiled program. A contribution would be accepted.

## Gaps in the tools from before VC 5 (agreed 2026-12-25)

Oldest pieces are finished before new versions are started. A step is done when it matches the original on inputs not
used to build it, with docs, a status row and tests.

1. First, together:
   - Borland 3.1 DPMI tools (BCC, TLINK, TASMX).
   - Thin checks, oldest first: C 6.00A driver builds that link, C/C++ 7.0 MFC cases that compare messages only and its
     calibrated heap base, VC 1.5 RC binding resources into a program.
2. Turbo Assembler 4.0: TASM32, then its TLINK32 and its TASM and TASMX. `TASM32.EXE` was found on the four-floppy
   set (archive.org, `compiler-tasm-4.0-msdos`).
3. Windows builds, nice to have: C/C++ 7.0, VC 1.5, TASM 3.1.

Not planned, contributions welcome: Visual C++ 2.x and 4.x, NMAKE.

## Later compilers (agreed 2026-12-25, not scheduled)

Ours, in this order, after the gaps above:

1. MASM 5.x and 6.x. ML 6.15 is added ([status.md](status.md)).
2. Watcom C/C++ 9 to 11.
3. Microsoft C 5.x and QuickC.
4. Turbo C and C++.

Contributions welcome, not planned by us: Turbo Pascal and Delphi, CodeWarrior (Win32), Zortech and Symantec C++,
MetaWare High C.

## Checking downloaded media (2026-12-25)

Results so far, with a report link for each program, are in [verification.md](verification.md).

Before a download link is approved, the archive and every program inside it are looked up by hash, with
`scripts/vt_check.py`. The basis is CIRCL hashlookup, which includes NIST's NSRL (`--known`, no key), and VirusTotal
(a free account's key, or the website by hand). No files are sent. A hash a service has never seen counts as unknown,
not as clean.

## Later: macOS

A macOS port, then its full unseen comparisons on a private Gitea runner. No work has started.
