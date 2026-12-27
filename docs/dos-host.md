# The DOS host

`native/dos16.c` is the DOS that a rebuilt 16-bit tool runs on. It loads the original program, runs the generated C where
there is some and the Unicorn interpreter elsewhere, and answers int 21h itself. It is not a general DOS: it provides
what the tools in this repository have been seen to use, and stops with a message on an unimplemented service.

## What it provides

- MZ programs, overlays, child programs (ah=4B) and programs bound with the family API (an OS/2 program with a DOS
  loader, such as C 6.00A LINK and CVPACK).
- Files and directories of the host, find first and next, rename, delete, truncate by a zero-length write.
- A per-program handle table of 20 entries, raised by ah=67. Handles 3 and 4 start open as AUX and PRN.
- Conventional memory with the control blocks DOS keeps before each block.
- A fixed date, time and tick count, so output does not change from run to run. The time of a file (ah=57) is the file's
  own, apart from files the program created, which have the fixed time. Find first gives the file's own time too, apart
  from files changed since the run began.
- No double-byte lead bytes, DOS version 5.0, no XMS.

## What it does not provide

- Protected mode for tools whose spec does not say `"dpmi": true`. For those, see below. DOS extenders that are their
  own DPMI server or need a 32-bit client do not run.
- Keyboard input: a tool that prompts gets an empty line.
- Devices other than the console and the null device behind AUX and PRN.

## DPMI

With `"dpmi": true` in a spec the build is also a DPMI 0.9 server for 16-bit clients (`native/dpmi16.h`): descriptors in
one LDT, ring 3, 16 MB of memory, interrupt and exception vectors, raw mode switches, calls into real mode, and
`int 21h` from protected mode with selector:offset pointers. Unicorn does the protected mode, so selectors are loaded
and checked by the emulated CPU. Two things about Unicorn 2.1.4 shape the code: writing DS, ES or SS through
`uc_reg_write` does not load a descriptor (a stub of guest instructions does it), and after one fault a second is
reported as a double fault (the CPU state saved before the first is restored).

It is what Borland's 3.1 loader has been seen to use. Not there: 32-bit clients, callbacks (0303), starting a program
from protected mode, and a second client. It stops with a message on each.

Protected-mode code is recorded by offset alone and lifted with `recomp/emit16.py`: every case checks its bytes, so it
is right in whatever segment it finds them. Instructions that load DS, ES or SS stay interpreted.

Lifted protected-mode code takes a segment's base from the descriptor table and checks no limits, so it is looser than
the CPU. `DOS16_INTERP=all` turns it off with the rest.

`tools/selftest_dpmi.py` (in CI) runs a client assembled from `tools/dosprobe/dpmi.asm` and compares its answers with the
specification. `MSC7_TRACE=1` also prints the protected-mode calls.

## Checking it

`tools/dosprobe/probe.asm` asks the services that tools depend on and writes the answers to a file.
`tools/selftest.py` (in CI) runs it on the host and compares the answers with `PROBE_WORDS`, a list in that file with
one commented line per answer, recorded under DOSBox. (There is no committed binary: when a question is added to the
probe, add its answers to the list.) With `DOSBOX` set it also compares the two live. nasm is needed. When a tool behaves differently from the
original, add the question that explains it to the probe.

## Debugging a difference

- `MSC7_TRACE=1` prints every int 21h call with its result.
- `DOS16_INTERP=all` turns the generated code off. A fault that remains is in the host, not in the translation.
- DOSBox-X with `int21=true` and `fileio=true` under `[log]` shows the calls the original makes.

## Faults found this way

| Seen as | Cause |
| --- | --- |
| C 6.00A LINK could not find a library it never opened | the lead-byte table (ah=63) pointed at program memory |
| C 6.00A CVPACK reported Invalid Exe | handles 3 and 4 were free, and closed handles answered ioctl as open |
