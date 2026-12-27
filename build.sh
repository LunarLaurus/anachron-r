#!/bin/sh
# Build the self-contained compiler.  usage: ./build.sh [linux-x64|linux-x86|windows-x64|windows-x86]
# build time: gcc or mingw-w64, python3 with capstone, pip (to fetch Unicorn). run time: the toolset directory.
# env: TOOLSET (default ./toolset), PROFILES (default profiles/c700), Q23C (default .deps/q23.c if present),
#      UC (an unpacked unicorn wheel for the target), BUILD (default ./build/<target>)
set -e
cd "$(dirname "$0")"; ROOT=$PWD; T=${1:-linux-x64}
TOOLSET=$(cd "${TOOLSET:-toolset}" && pwd); B=${BUILD:-build/$T}; : "${Q23C:=.deps/q23.c}"
# standard PE32 passes (VC 1.5) have their own addresses: the C 7.0 profiles do not apply to them
if python3 -I -c "import sys; sys.path.insert(0, 'recomp'); from earlype import is_standard; sys.exit(0 if is_standard('$TOOLSET/BIN/CL.EXE') else 1)" 2>/dev/null; then PROFILES=${PROFILES:-profiles/vc15}; fi
: "${PROFILES:=profiles/c700}"
# the program is named after the compiler it is made from: msc7-r (C 7.0) or vc15-r (VC 1.5)
case $PROFILES in *vc15*) NAME=vc15-r ;; *) NAME=msc7-r ;; esac
case $T in
  linux-x86)   CC="gcc -m32"; PLAT=manylinux2014_i686 ;;
  linux-x64)   CC="gcc -m64"; PLAT=manylinux2014_x86_64 ;;
  windows-x86) CC=i686-w64-mingw32-gcc; PLAT=win32 ;;
  windows-x64) CC=x86_64-w64-mingw32-gcc; PLAT=win_amd64 ;;
  *) echo "usage: build.sh linux-x64|linux-x86|windows-x64|windows-x86"; exit 2 ;;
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
CF="-std=c99 -O1 $EXTRA -Inative -Irecomp -I$UC/unicorn/include"
mkdir -p $B/gen
python3 native/gen_tables.py "$TOOLSET" $B/tables.c
objs=""
QEXTRA=; if python3 -I -c "import sys; sys.path.insert(0, 'recomp'); from earlype import is_standard; sys.exit(0 if is_standard('$TOOLSET/BIN/Q23.EXE') else 1)" 2>/dev/null; then QEXTRA=Q23; fi
for n in CL C13216 C1XX3216 C23216 C33216 $QEXTRA; do
  # VC 1.5's front ends run where the original has them (native/passlayout.h); the C 7.0 layout ignores this
  case $n in C13216|C1XX3216) export GEN_BASE=5e000 ;; *) unset GEN_BASE ;; esac
  # lifted C is for one address: lift again if a kept file was made for another
  [ "$(cat $B/gen/$n.base 2>/dev/null)" = "${GEN_BASE:-}" ] || rm -f $B/gen/$n.c $B/$n.o
  echo "${GEN_BASE:-}" > $B/gen/$n.base
  [ -f $B/gen/$n.c ] || python3 recomp/gen32.py $TOOLSET/BIN/$n.EXE $B/gen/$n.c >/dev/null
  [ -f $PROFILES/$n.addr ] || : > $B/gen/$n.empty
  P=$PROFILES/$n.addr; [ -f $P ] || P=$B/gen/$n.empty
  python3 recomp/gen32.py --overlay $TOOLSET/BIN/$n.EXE $P $B/gen/$n.c.tab $B/gen/$n.cold.c >/dev/null
  [ $B/$n.o -nt $B/gen/$n.c ] || $CC $CF -w -Dstep=step_$n -c $B/gen/$n.c -o $B/$n.o
  $CC $CF -w -Dstep_cold=step_cold_$n -c $B/gen/$n.cold.c -o $B/$n.cold.o
  objs="$objs $B/$n.o $B/$n.cold.o"
done
if [ -f "$Q23C" ]; then $CC $CF -w -Dstep16=step16_Q23 -c "$Q23C" -o $B/q23.o
else echo "note: no $Q23C; Q23 will be interpreted (same output, see scripts/record-q23.sh)"
  printf '#include "rt.h"\nint step16_Q23(CPU*c,uint16_t l){(void)c;(void)l;return 0;}\n' > $B/q23.c; $CC $CF -w -c $B/q23.c -o $B/q23.o; fi
# dos16.c also knows the C 6.00 passes (build-msc6.sh); msc7 has none of them
printf '#include "rt.h"\n' > $B/stubs.c
for n in CL C1 C2 C3 LINK CVPACK; do printf 'int step16_%s(CPU*c,uint16_t l){(void)c;(void)l;return 0;}\n' $n >> $B/stubs.c; done
$CC $CF -w -c $B/stubs.c -o $B/stubs.o
for f in host pass dos16; do $CC $CF -c native/$f.c -o $B/$f.o; done
$CC $CF -c $B/tables.c -o $B/tables.o
$CC -static -o $B/$EXE $B/host.o $B/pass.o $B/dos16.o $B/tables.o $B/q23.o $B/stubs.o $objs $LIBS
[ -z "$DLL" ] || cp "$DLL" $B/
[ $T = linux-x64 ] && mkdir -p build && cp $B/$EXE build/$NAME
echo "built $B/$EXE"
