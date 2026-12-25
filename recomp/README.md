# Recompiled MS C/C++ 7.0 passes and matching workbench

## Parts
- recomp/gen32.py   lifts a pass (CL, C13216, C23216, C33216, C1XX3216) to C99; `--overlay` lifts the cold code
- recomp/host.py    runs the generated C natively, with a small Win32 layer and Unicorn as the fallback
- recomp/build.sh   builds the hot (static) and cold (profile-driven) libraries
- recomp/dos16.py   real-mode DOS host (Unicorn CPU, int 21h in Python); runs Q23.EXE for /Od builds
- recomp/corpus_test.py  compares native output with the original compiler under DOSBox
- recomp/gen.py, rt.h, difftest.c   16-bit lifter (not yet hosted)
- bin/match.py      list / show / try: matching workbench for 16-bit NE programs
- bin/libmatch.py   which runtime library modules are inside a program
- bin/mapsym.py     MAPSYM .SYM reader

## Build (bring your own toolset; no Microsoft files are included)
    export TOOLSET=/path/to/msc7 OUTDIR=$PWD/out PROFDIR=$PWD/profile
    sh build.sh hot CL C13216 C23216 C33216
    PROFILE=$PROFDIR python3 corpus_test.py /Ox     # records what still falls back
    sh build.sh CL C13216 C23216 C33216             # rebuilds only the cold overlay

## Reference compiler
Use a DOSBox built with the x87 assembly core (32-bit x86 build). The 64-bit build does x87 maths
in doubles and gets the last bit of some floating-point constants wrong.

## Matching
    python3 bin/match.py list --leaf --max 80
    python3 bin/match.py show TileIsVisible
    python3 bin/match.py try  TileIsVisible file.c --opts "/AM /G2 /Ox /Gs"
In file.c, {{a||b||c}} marks alternatives; every combination is compiled and scored.
simant-check/verify.sh recompiles the matched functions and checks them.

## Known limits
- Q23.EXE runs under dos16.py on an emulated CPU, not yet as generated C. LINK.EXE (DOSX16) is not hosted, so linking needs DOSBox.
- A lifted program still needs the original image for its data, and Unicorn for unlifted instructions.
- Matching compares single functions. It does not check link order or whole segments.
