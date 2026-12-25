#!/bin/sh
# Build every shared program with today's gcc, run it and compare what it prints. usage: validate/programs/check.sh
cd "$(dirname "$0")" || exit 2
W=$(mktemp -d) || exit 2; bad=0; n=0
M=-m32; echo 'int main(void){return 0;}' > "$W/t.c"; gcc -m32 -o "$W/t" "$W/t.c" 2>/dev/null || M=
for d in */*/; do
  n=$((n + 1))
  if [ -f "$d/main.c" ]; then gcc $M -std=c89 -pedantic -Wall -Werror -O2 -o "$W/p" "$d"*.c -lm; else g++ $M -std=c++98 -pedantic -Wall -Wno-non-virtual-dtor -O2 -o "$W/p" "$d"*.cpp -lm; fi \
    && "$W/p" > "$W/out" && cmp -s "$W/out" "$d/expected.txt" || { echo "FAILED $d"; bad=$((bad + 1)); }
done
rm -rf "$W"; echo "$n programs, $bad failed"; [ $bad = 0 ]
