#!/bin/sh
# Your own CD image or installer in, a native bcc32 out. Needs 7z, gcc (or mingw-w64), python3 with capstone, pip.
# usage: scripts/borland-from-iso.sh IMAGE OUTDIR [target]
#   IMAGE   a Borland C++ 4.5x or 5.x CD image (.iso), or the free command line tools 5.5.1 (freecommandLinetools.exe)
#   OUTDIR  gets toolset/ (BIN, INCLUDE, LIB copied from IMAGE; point BORLAND at it) and the built bcc32
# Borland C++ 4.0 came on floppies: install it yourself (or unpack its .PAK files) and use build-borland.sh.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ $# -ge 2 ] && [ -f "$1" ] || { echo "usage: borland-from-iso.sh IMAGE OUTDIR [target]"; exit 2; }
command -v 7z >/dev/null || { echo "7z is needed to read the image"; exit 2; }
IMG=$1; mkdir -p "$2"; OUT=$(cd "$2" && pwd); T=${3:-linux-x64}
X=$OUT/extract; rm -rf "$X" "$OUT/toolset"; mkdir -p "$X" "$OUT/toolset/BIN"
7z x -y -o"$X" "$IMG" -ir'!BCC32.EXE' -ir'!bcc32.exe' >/dev/null
BCC=$(find "$X" -iname bcc32.exe | head -1)
[ -n "$BCC" ] || { echo "no BCC32.EXE in $IMG"; exit 1; }
rel=${BCC#"$X"/}; top=$(dirname "$(dirname "$rel")")          # BC45, BC5 or "." for the 5.5.1 installer
[ "$top" = . ] && top= || top=$top/
for d in INCLUDE Include LIB Lib; do 7z x -y -o"$X" "$IMG" "$top$d" >/dev/null 2>&1 || true; done
cp "$BCC" "$OUT/toolset/BIN/BCC32.EXE"
for d in INCLUDE LIB; do
  src=$(find "$X/$top" -maxdepth 1 -iname "$d" -type d | head -1)
  [ -n "$src" ] && cp -r "$src" "$OUT/toolset/$d"
done
rm -rf "$X"
BUILD="$OUT/build" "$ROOT/build-borland.sh" "$OUT/toolset" "$T"
echo "use:  BORLAND=$OUT/toolset $OUT/build/$(python3 -I "$ROOT/scripts/bcc_name.py" "$OUT/toolset/BIN/BCC32.EXE") -c '-IC:\\INCLUDE' file.c"
