#!/bin/sh
# Build every shared program with today's gcc, run it and compare what it prints. usage: validate/programs/check.sh
# Only the dialects gcc can take are built: c89, cxx-early, cxx98. c89-msext programs get msext.h, which maps the
# Microsoft keywords to nothing. Other dialects (c89-msasm, ...) are skipped: they need the original compilers.
cd "$(dirname "$0")" || exit 2
W=$(mktemp -d) || exit 2; bad=0; n=0; skipped=0
M=-m32; echo 'int main(void){return 0;}' > "$W/t.c"; gcc -m32 -o "$W/t" "$W/t.c" 2>/dev/null || M=
for d in */*/; do
  if [ -f "$d/main.c" ]; then f="$d/main.c"; else f="$d/main.cpp"; fi
  need=$(sed -n 's/.*needs: *\([^ ]*\).*/\1/p' "$f" | head -1)
  case "$need" in
    c89|cxx-early|cxx98) inc= ;;
    c89-msext) inc='-include msext.h' ;;
    *) skipped=$((skipped + 1)); continue ;;
  esac
  n=$((n + 1))
  if [ -f "$d/main.c" ]; then gcc $M $inc -std=c89 -pedantic -Wall -Werror -O2 -o "$W/p" "$d"*.c -lm; else g++ $M -std=c++98 -pedantic -Wall -Wno-non-virtual-dtor -O2 -o "$W/p" "$d"*.cpp -lm; fi \
    && "$W/p" > "$W/out" && cmp -s "$W/out" "$d/expected.txt" || { echo "FAILED $d"; bad=$((bad + 1)); }
done
rm -rf "$W"; echo "$n programs, $bad failed, $skipped skipped (not gcc dialects)"; [ $bad = 0 ]
