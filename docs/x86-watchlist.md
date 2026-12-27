# Old x86 features to watch for

A checklist for a new target: which oddities of the 1980s and 1990s PC can trip a recompiled program, and what this
toolkit does about each. The list came from a survey of the period; the right-hand column is what the code here does.
Read it before starting a tool of a new kind, and add a row when one of these bites. A quirk that has been met and has a
test belongs in [quirks.md](quirks.md).

The general rule: **an instruction the lifter does not know is not guessed.** It goes to the interpreter (Unicorn), which
runs it exactly but slowly. `recompile.py build` prints what was left over as `unlifted`. What cannot be caught that way
is the environment: memory layout, control words, services and hardware.

## Processor

| Feature | Why it bites | Here |
|---|---|---|
| x87 (80-bit registers, a stack, rounding set by a control word) | the same source gives another last bit | always interpreted, never turned into C `double`. The control word a program starts with matters: Windows gives 53-bit precision, a DOS extender 64. Getting that wrong changed folded constants in BCC32 (`host_windows_x87` in `native/pass.c`). After a reset Unicorn's control word reads as 0 although it computes with 64 bits, so every host sets it |
| MMX, which shares the x87 registers and needs `EMMS` | a pipeline that keeps them apart loses state | interpreted, so they share registers, but Unicorn does not report a stack overflow: an x87 instruction without `EMMS` first gives a number where the CPU gives a NaN. No target has used it itself: the compilers only write such code |
| 3DNow! | AMD only, late 1990s games | not known to work: Unicorn's support has not been checked |
| SSE and SSE2 | single and double steps, unlike x87 | interpreted. `MXCSR` starts at 1F80h; Unicorn does not set its exception status bits. The processor type a program sees through `CPUID` can change its path: a C run-time picks its copy routines by it |
| `BOUND`, `ARPL`, `SALC`, `AAM`/`AAD` with another base, `DAA`, `XLAT` | rare, some undocumented | `XLAT` is lifted in 32-bit code, the rest interpreted. Many hits in the `unlifted` line are data that was read as code |
| `ENTER`, `LEAVE` | stack frames | lifted, except `ENTER` with a nesting level |
| `FSTENV`, `FLDENV`, `WAIT` | they expose the x87 instruction pointer and flags | interpreted. The saved instruction pointer is right only within an interpreted run |
| `REP` prefixes, the direction flag | overlapping copies behave in their own way, byte by byte | lifted with the overlap kept. The direction flag is cleared before exception handlers |
| Trap flag, `LOCK`, memory order | debuggers and threads | one thread, no single stepping |
| Self-modifying code, and an `INT` whose number is written at run time | lifted code no longer matches memory | 16-bit: each generated case checks the instruction bytes first, so changed code goes to the interpreter. 32-bit: lifted code is **not** checked, so a 32-bit tool that patches itself would need its addresses kept out of the lifter. The interpreter sees the new bytes |

## Compiler and calling conventions

| Feature | Why it bites | Here |
|---|---|---|
| `cdecl`, `stdcall`, `fastcall`, `thiscall`, Borland `register`, Watcom registers | wrong guesses give wrong arguments | nothing to guess when recompiling: registers and stack are carried as they are. Only host calls need a size (`recomp/kernel32.py`). It matters for **decompiling** a target built with these tools |
| Structure packing, bit-field order | layouts differ by compiler | the original's own code decides |
| `setjmp`, exceptions, unwinding | control leaves by another door | a run loop between lifted blocks, so any address can be jumped to. `native/modules.c` dispatches `RaiseException` and null pointer accesses to the program's handlers. Processor faults (divide by zero, `INT3`, undefined instruction, `BOUND`) end the run instead, and single-image hosts dispatch nothing |
| Null pointers | Windows raises an exception, a flat array does not | in programs split into DLLs the first 64 KB is protected (`native/fault.c`). The BCC32 4.0 build uses that host and base `0x10000` (`build-borland.sh`), because it reads address 8. Other single-image Win32 hosts do **not** catch it. DOS programs read what is there: the interrupt table |
| Thread-local storage in the image | Borland's run-time reads it at start | set up by `make_tls` in `native/modules.c` |
| Stack probes, large frames | touch pages in order | harmless: the whole stack is there |
| Uninitialised memory in output | old compilers write it to files | see [quirks.md](quirks.md). Addresses, stack and heap placement show up in debug files |
| Compiler fingerprints | tell which tool to use for a target | not part of this toolkit |

## Memory

| Feature | Why it bites | Here |
|---|---|---|
| Real-mode segments, overlapping and huge pointers | one byte has many addresses | 16-bit code computes segment * 16 + offset on every access. A word at offset FFFFh wraps to offset 0 in generated C (8086) and reads on in the interpreter |
| The 1 MB line, A20, the high memory area | addresses wrap or do not | memory is 0x110000 bytes with no wrap, as with A20 on |
| EMS, XMS | bank switching, copies through a driver | reported as absent. The tools met so far then use disk or conventional memory |
| DPMI, VCPI, DOS extenders | a DOS program that runs in protected mode | **not supported** by `native/dos16.c`. LINK 5.30 runs without its extender (`reference_carve`). Borland C++ 3.1 `BCC` and `TLINK` need it and wait on this |
| Unreal mode, virtual 8086 | mixed limits | not supported |

## Operating system and hardware

| Feature | Why it bites | Here |
|---|---|---|
| DOS and BIOS calls | answers the manuals leave out | recorded from DOSBox and compared (`tools/dosprobe`, [dos-host.md](dos-host.md)) |
| Hooked interrupts, resident programs | code runs from the side | a tool may set and read vectors. No hardware interrupt arrives |
| Ports, VGA planes and latches, palettes, DMA, AdLib, Sound Blaster | reads and writes with side effects | none. Compilers and linkers do not need them. A game would, and is not a goal here |
| Self-relocating programs, overlays | code moves | the MZ loader relocates, and overlays load through DOS function 4B |

The processor rows are tested by `recomp/test_watchlist.py`: the CPU, the lifted C and the shipped interpreter run the same
hand-encoded snippets.

## Before starting a new target

1. `recompile.py inspect`: file type, extender, imports.
2. Look at `unlifted` in the build. Real code there costs time, not correctness.
3. Does it use the x87? Then compare floating-point constants on purpose. `validate/programs` has programs for it.
4. Does the output hold addresses, times or leftover memory? Run the original twice with only its environment changed.
5. Does it start other programs, use temporary names or read the date? Each has a rule in quirks.md.
