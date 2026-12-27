#!/bin/sh
# Build the self-contained C 6.00 compiler.  usage: ./build-msc6.sh [linux-x64|linux-x86|windows-x64|windows-x86]
# env: UC (an unpacked unicorn wheel for the target), C16 (directory of recorded CL.c C1.c C2.c C3.c,
#      default .deps/msc6; a missing one is interpreted), BUILD (default ./build/msc6-<target>)
set -e
cd "$(dirname "$0")"; T=${1:-linux-x64}; B=${BUILD:-build/msc6-$T}; C16=${C16:-.deps/msc6}
case $T in
  linux-x86)   CC="gcc -m32"; PLAT=manylinux2014_i686 ;;
  linux-x64)   CC="gcc -m64"; PLAT=manylinux2014_x86_64 ;;
  windows-x86) CC=i686-w64-mingw32-gcc; PLAT=win32 ;;
  windows-x64) CC=x86_64-w64-mingw32-gcc; PLAT=win_amd64 ;;
  *) echo "usage: build-msc6.sh linux-x64|linux-x86|windows-x64|windows-x86"; exit 2 ;;
esac
# ccache, if installed, makes rebuilds of unchanged generated code near instant (NO_CCACHE=1 turns it off)
[ -n "${NO_CCACHE:-}" ] || ! command -v ccache >/dev/null || { CC="ccache $CC"; export CCACHE_BASEDIR="${CCACHE_BASEDIR:-$(cd "$(dirname "$0")" && pwd)}" CCACHE_NOHASHDIR=1; }
if [ -z "$UC" ]; then
  UC=.deps/unicorn-$PLAT
  if [ ! -d $UC/unicorn ]; then mkdir -p $UC; pip download -q --no-deps --only-binary=:all: --platform $PLAT unicorn==2.1.4 -d $UC; (cd $UC && unzip -qo *.whl); fi
fi
case $T in
  linux-*)   EXE=msc6-r; DLL=; LIBS="$UC/unicorn/lib/libunicorn.a -lpthread -lm"; EXTRA=-D_GNU_SOURCE ;;
  windows-*) EXE=msc6-r.exe; DLL=$UC/unicorn/lib/unicorn.dll; LIBS=$DLL; EXTRA= ;;
esac
CF="-std=c99 -O1 $EXTRA -Inative -Irecomp -I$UC/unicorn/include"
mkdir -p $B
# recorded C is shared by every clone on the machine (RECORD_STORE moves it): record once, never interpret again
S=${RECORD_STORE:-$HOME/.cache/anachron-recorded}/msc6
for n in CL C1 C2 C3; do
  if [ -f $C16/$n.c ]; then mkdir -p $S; [ -f $S/$n.c ] && ! [ $C16/$n.c -nt $S/$n.c ] || cp -p $C16/$n.c $S/$n.c
  elif [ -f $S/$n.c ]; then mkdir -p $C16; cp -p $S/$n.c $C16/$n.c; fi
done
objs=""
for n in Q23 CL C1 C2 C3 LINK CVPACK; do
  if [ -f $C16/$n.c ]; then $CC $CF -w -Dstep16=step16_$n -c $C16/$n.c -o $B/$n.o
  else case $n in CL|C1|C2|C3) echo "warning: no recorded $C16/$n.c: $n will be interpreted, about 30 times slower (scripts/record-msc6.sh)" >&2;; esac
       printf '#include "rt.h"\nint step16_%s(CPU*c,uint16_t l){(void)c;(void)l;return 0;}\n' $n > $B/$n.c; $CC $CF -w -c $B/$n.c -o $B/$n.o; fi
  objs="$objs $B/$n.o"
done
$CC $CF -DHOST_HELPERS_ONLY -c native/host.c -o $B/host.o
for f in dos16 msc6; do $CC $CF -c native/$f.c -o $B/$f.o; done
$CC -static -o $B/$EXE $B/host.o $B/dos16.o $B/msc6.o $objs $LIBS
[ -z "$DLL" ] || cp "$DLL" $B/
echo "built $B/$EXE"
