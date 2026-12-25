#!/bin/sh
# Recompile every matched source and check it against SIMANTW.EXE.
: "${PROGRAM:?path to SIMANTW.EXE (with SIMANTW.SYM beside it)}"
cd "$(dirname "$0")"; ok=0; n=0
for f in matched/*.c; do name=$(basename $f .c); n=$((n+1))
  if python3 ../bin/match.py try $name $f | grep -q '^MATCH'; then echo "match    $name"; ok=$((ok+1)); else echo "DIFFERS  $name"; fi
done; echo "$ok of $n match"; [ $ok = $n ]
