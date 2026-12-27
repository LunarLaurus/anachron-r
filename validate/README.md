# Differential validation

The original compiler, run under a 32-bit DOSBox (real 80-bit x87), is the reference. A recompiled build must
produce the same files byte for byte, the same stdout and the same exit code for every case.

    python3 validate/validate.py --native build/linux-x64/msc7-r
    python3 validate/validate.py --native "wine build/windows-x64/msc7-r.exe" --suite corpus,errors

Needs: the toolset with BIN/HDPMI32.EXE (HX DOS extender; `python3 scripts/fetch_hx.py TOOLSET/BIN` downloads and checks it) and a 32-bit
DOSBox with C_FPU_X86 (DOSBOX=path; a 64-bit DOSBox does x87 maths in doubles and gives wrong references).

**HX version.** `scripts/fetch_hx.py` pins HX 2.18 (the publisher's GitHub release, checked by sha256). The reference runs in
this directory were first checked with HX 2.17, the version whose `HDPMI32.EXE` used to be committed. HX 2.24 was tried
and produced no reference output under DOSBox (0 of 763 cases), so it is not used. `prebuilt/dos/HXRT.TXT` is the notice
that came with 2.17; the download also writes the 2.18 notice beside the executable.

| suite   | contents |
|---------|----------|
| corpus  | recomp/corpus under every option set |
| tricks  | validate/tricks: 1990-1993 programmer tricks, seven option sets |
| errors  | programs the compiler rejects or warns about |
| random  | seeded random C from progen.py, three option sets each (--programs, --seed) |
| samples | Microsoft's C samples from the install disks |
| mfc     | Microsoft's C++ Foundation Class sources and samples (the C++ pass) |

**MFC needs `windows.h`.** The C/C++ 7.0 disks have none, and without it the mfc suite only compares error messages.
Any 16-bit `windows.h` serves, since both sides read the same one: the checked set is Borland C++ 3.1's `WINDOWS.H`,
`COMMDLG.H`, `PRINT.H`, `SHELLAPI.H`, `TOOLHELP.H`, `WINDOWSX.H`, `OLE.H`, `PENWIN.H`, `PENWOEM.H`, `MMSYSTEM.H` and
`DLGS.H`, copied into `TOOLSET/INCLUDE`. Some sources want `SYS\TYPES.H`: it belongs in `INCLUDE/SYS`. The disks' `AFX.IN$` and `AFXWIN.IN$` must unpack as `.INL` (some unpackers guess `.INI`).

Reference results are cached in validate/work/refcache; reports are validate/work/report*.json.
Status `same-no-obj` means both refused the input the same way. `no-reference` means the original did not
finish, so nothing was compared.
