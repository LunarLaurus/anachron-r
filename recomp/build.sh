#!/bin/sh
# build.sh [hot] NAME...   "hot" regenerates the base C; otherwise only the profile-driven cold overlay is rebuilt.
# env: TOOLSET (holds BIN/), OUTDIR, PROFDIR, COVER (optional DOSBox coverage used as extra seeds)
: "${TOOLSET:?set TOOLSET to the directory that holds BIN/ (the original C 7.0 toolset)}"
B=$TOOLSET/BIN; O=${OUTDIR:-out}; P=${PROFDIR:-profile}; CF="-std=c99 -O1 -fPIC -I."
HOT=0; [ "$1" = hot ] && { HOT=1; shift; }
mkdir -p $O $P
for n in "$@"; do
  if [ $HOT = 1 ] || [ ! -f $O/$n.o ]; then
    python3 gen32.py $B/$n.EXE $O/$n.c $COVER >/dev/null && gcc $CF -c $O/$n.c -o $O/$n.o || exit 1
  fi
  [ -f $P/$n.json ] || echo '{}' > $P/$n.json
  python3 gen32.py --overlay $B/$n.EXE $P/$n.json $O/$n.c.tab $O/$n.cold.c && gcc $CF -c $O/$n.cold.c -o $O/$n.cold.o \
  && gcc $CF -shared -Wl,-Bsymbolic $O/$n.o $O/$n.cold.o run.c -o $O/$n.run.so || exit 1
  echo "built $n"
done
