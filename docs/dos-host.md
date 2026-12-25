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
- A fixed date, time and tick count, so output does not change from run to run.
- No double-byte lead bytes, DOS version 5.0, no XMS.

## What it does not provide

- Protected mode. DOS extenders that need DPMI do not run.
- Keyboard input: a tool that prompts gets an empty line.
- Devices other than the console and the null device behind AUX and PRN.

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
