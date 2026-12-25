#!/bin/sh
# Run C 6.00 under the generator DOSBox and keep the C it emits, one file per pass, in .deps/msc6.
# env: TOOLSET, DOSBOX (the "gen" build), RANDOM_CASES (seeded programs on top of the corpus, default 30)
# Runs accumulate in the .db files, so calling it again only adds coverage.
set -e
cd "$(dirname "$0")/.."; D=$PWD/.deps/msc6; T=${TOOLSET:-$PWD/toolset}; W=$(mktemp -d); mkdir -p $D
i=10; for f in recomp/corpus/*.c; do cp $f $W/T$i.C; i=$((i+1)); done
python3 - $W ${RANDOM_CASES:-30} <<'PY'
import random, sys
sys.path.insert(0, 'recomp'); import msc6_progen
for n in range(int(sys.argv[2])):
    open(f'{sys.argv[1]}/R{n}.C', 'w', newline='\r\n').write(msc6_progen.program(random.Random(500000 + n)))
PY
DEFS='/D__far=_far /D__huge=_huge /D__pascal=_pascal /D__near=_near'
{ echo 'set PATH=C:\BIN'; echo 'set INCLUDE=C:\INCLUDE'
  i=0; for f in $W/*.C; do n=$(basename $f .C)
    for o in /Od /Ox /Os /Ot "/AL /Od" "/AL /Ox" "/G2 /Ox" "/Zi /Od" /W4 "/Oi /Ol"; do
      # every corpus file at every option set, each random program at one of them
      case $n in T*) ;; *) [ $((i % 10)) = $(( ${n#R} % 10 )) ] || { i=$((i+1)); continue; } ;; esac
      echo "C:\\BIN\\CL.EXE /c $o $DEFS $n.C > $n.LOG"; i=$((i+1))
    done; i=0
  done; } | sed 's/$/\r/' > $W/RUN.BAT
printf '[sdl]\noutput=surface\n[cpu]\ncore=normal\ncycles=max\n[autoexec]\nmount c %s\nmount d %s\nd:\ncall RUN.BAT\nexit\n' $T $W > $W/g.conf
for p in ${PASSES:-CL C1 C2 C3}; do    # C3 is the optimiser pass, run for /Ox and friends
  DOSBOX_GENC=$D/$p.c DOSBOX_GENC_PROG=$p DOSBOX_GENC_DB=$D/$p.db SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy $DOSBOX -conf $W/g.conf -exit 2>&1 | grep genc: || echo "$p: not run"
done
rm -rf $W; ls -l $D/*.c 2>/dev/null
