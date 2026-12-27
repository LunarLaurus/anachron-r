#!/bin/sh
# Recompile YOUR OWN Borland C++ BCC32.EXE into a native program. Nothing of Borland's ships with this toolkit.
# usage: ./build-borland.sh BORLAND_DIR [linux-x64|linux-x86|windows-x64|windows-x86]
#   BORLAND_DIR  the folder holding BIN/BCC32.EXE (an install, or a copy of the CD's BC45 folder)
# env: UC (an unpacked unicorn wheel for the target), BUILD (default ./build/bcc32-<target>),
#      PROFILE (addresses the lifter missed, from an earlier run with MSC7_PROFILE=dir)
set -e
cd "$(dirname "$0")"
[ -f "$1/BIN/BCC32.EXE" ] || { echo "usage: build-borland.sh BORLAND_DIR [target]  (BORLAND_DIR/BIN/BCC32.EXE not found)"; exit 2; }
BC=$(cd "$1" && pwd); T=${2:-linux-x64}; B=${BUILD:-build/bcc32-$T}
# the program is named after the compiler's version: bcc502-r, bcc551-r
NAME=$(python3 -I scripts/bcc_name.py "$BC/BIN/BCC32.EXE")
case $T in
  linux-x86)   CC="gcc -m32"; PLAT=manylinux2014_i686 ;;
  linux-x64)   CC="gcc -m64"; PLAT=manylinux2014_x86_64 ;;
  windows-x86) CC=i686-w64-mingw32-gcc; PLAT=win32 ;;
  windows-x64) CC=x86_64-w64-mingw32-gcc; PLAT=win_amd64 ;;
  *) echo "unknown target $T"; exit 2 ;;
esac
# ccache, if installed, makes rebuilds of unchanged generated code near instant (NO_CCACHE=1 turns it off)
[ -n "${NO_CCACHE:-}" ] || ! command -v ccache >/dev/null || { CC="ccache $CC"; export CCACHE_BASEDIR="${CCACHE_BASEDIR:-$(cd "$(dirname "$0")" && pwd)}" CCACHE_NOHASHDIR=1; }
if [ -z "$UC" ]; then
  UC=.deps/unicorn-$PLAT
  if [ ! -d $UC/unicorn ]; then mkdir -p $UC; pip download -q --no-deps --only-binary=:all: --platform $PLAT unicorn==2.1.4 -d $UC; (cd $UC && unzip -qo *.whl); fi
fi
case $T in
  linux-*)   EXE=$NAME; DLL=; LIBS="$UC/unicorn/lib/libunicorn.a -lpthread -lm"; EXTRA=-D_GNU_SOURCE ;;
  windows-*) EXE=$NAME.exe; DLL=$UC/unicorn/lib/unicorn.dll; LIBS=$DLL; EXTRA= ;;
esac
# Borland's run-time library reserves 64 MB for its heap at start-up, so give the guest 256 MB of address space
CF="-std=c99 -O1 -DMASK=0xfffffffu -DFASTMEM $EXTRA -Inative -Irecomp -I$UC/unicorn/include"
mkdir -p $B/gen
export GEN_BLOCKS=1        # basic blocks, several times faster than one dispatch per instruction
# BCC32 4.0 reads through a null pointer on some sources, and Borland's run-time library reports the access violation
# (exit code 1). Its build uses the host that keeps the first 64 KB unmapped and dispatches exceptions
# (native/modules.c), with the program at its own base so the report gives the original's addresses.
FAULTS=; PASSDEF=
if [ "$NAME" = bcc400-r ]; then FAULTS=$B/fault.o; PASSDEF=-DPE_MODULES; export GEN_BASE=10000; fi
python3 recomp/gen32.py "$BC/BIN/BCC32.EXE" $B/gen/BCC32.c
: > $B/gen/empty.addr
python3 recomp/gen32.py --overlay "$BC/BIN/BCC32.EXE" "${PROFILE:-$B/gen/empty.addr}" $B/gen/BCC32.c.tab $B/gen/BCC32.cold.c
if [ -n "$FAULTS" ]; then
  python3 -c 'import sys; sys.path[:0] = ["tools", "native"]; import recompile
recompile.module_tables(sys.argv[1], ["{\"BIN/BCC32.EXE\", 0x10000u, step_BCC32, step_cold_BCC32}"],
                        ["int step_BCC32(void *); int step_cold_BCC32(void *);"], dos16=False)' $B/tables.c
else
  PASS_NAMES=BCC32 python3 native/gen_tables.py "$BC" $B/tables.c
fi
$CC $CF -w ${OPT:--O2} -Dstep=step_BCC32 -c $B/gen/BCC32.c -o $B/BCC32.o
$CC $CF -w -Dstep_cold=step_cold_BCC32 -c $B/gen/BCC32.cold.c -o $B/BCC32.cold.o
$CC $CF -DHOST_HELPERS_ONLY -c native/host.c -o $B/host.o
$CC $CF $PASSDEF -c native/pass.c -o $B/pass.o
$CC $CF -c native/bcc32.c -o $B/bcc32.o
[ -z "$FAULTS" ] || $CC $CF -c native/fault.c -o $FAULTS
$CC $CF -c $B/tables.c -o $B/tables.o
$CC -static -o $B/$EXE $B/host.o $B/pass.o $B/bcc32.o $FAULTS $B/tables.o $B/BCC32.o $B/BCC32.cold.o $LIBS
[ -z "$DLL" ] || cp "$DLL" $B/
echo "built $B/$EXE"
