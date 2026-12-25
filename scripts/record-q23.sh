#!/bin/sh
# Run the quick code generator (16-bit) under the generator DOSBox and keep the C it emits in .deps/q23.c
set -e
cd "$(dirname "$0")/.."; ROOT=$PWD; D=$ROOT/.deps; T=${TOOLSET:-$ROOT/toolset}; W=$(mktemp -d)
i=10; for f in recomp/corpus/*.c; do cp $f $W/T$i.C; i=$((i+1)); done
cp $T/BIN/HDPMI32.EXE $W/ 2>/dev/null || { echo "need HDPMI32.EXE (HX DOS extender) in $T/BIN; python3 scripts/fetch_hx.py $T/BIN downloads it"; exit 1; }
{ printf '[sdl]\noutput=surface\n[cpu]\ncore=normal\ncycles=max\n[autoexec]\nmount c %s\nmount d %s\nd:\nset PATH=C:\\BIN\nset INCLUDE=C:\\INCLUDE\nC:\\BIN\\HDPMI32.EXE -r\n' $T $W
  for f in $W/T*.C; do n=$(basename $f .C); for o in "/Od" "/Od /AL /Zi"; do printf 'C:\\BIN\\CL.EXE /c %s %s.C > %s.LOG\n' "$o" $n $n; done; done; echo exit; } > $W/g.conf
DOSBOX_GENC=$D/q23.c DOSBOX_GENC_PROG=Q23 DOSBOX_GENC_DB=$D/q23.db SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy ${DOSBOX:-$D/dosbox-gen} -conf $W/g.conf -exit
rm -rf $W; ls -l $D/q23.c
