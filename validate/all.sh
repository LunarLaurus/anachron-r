#!/bin/sh
# Build every target for C 7.0 (msc7) and C 6.00A (msc6), check each against the original compiler under DOSBox,
# and print one table. Exit status 1 if a build fails, a regression case fails, or any case differs.
# usage: validate/all.sh [quick|full]
#   quick (default): corpus and errors under the QUICK option sets; C 6.00A also 20 random programs
#   full:            corpus and errors under every option set; 300 random programs per compiler
# env: TOOLSET (C 7.0 toolset, default ./toolset), MSC6_TOOLSET (C 6.00A toolset, default ./toolset-msc6),
#      DOSBOX (32-bit x87 DOSBox), SAMPLES, Q23C, C16 (recorded C, see AGENTS.md),
#      UC_ROOT (unpacked unicorn wheels in uc64/lin, uc64/win, uc32/lin, uc32/win; default /tmp), JOBS (default 2)
cd "$(dirname "$0")/.." || exit 2; ROOT=$PWD
MODE=${1:-quick}; JOBS=${JOBS:-2}; UC_ROOT=${UC_ROOT:-/tmp}
case $MODE in quick|full) ;; *) echo "usage: validate/all.sh [quick|full]"; exit 2 ;; esac
export TOOLSET=${TOOLSET:-$ROOT/toolset} MSC6_TOOLSET=${MSC6_TOOLSET:-$ROOT/toolset-msc6}
export DOSBOX=${DOSBOX:-$ROOT/.deps/dosbox-x87} SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
W=$(mktemp -d "${TMPDIR:-/tmp}/allv.XXXXXX") || exit 2
echo "work directory $W"
if [ $MODE = full ]; then QFLAG=; RAND7=300; RAND6=300; else QFLAG=--quick; RAND7=0; RAND6=20; fi
RESULTS=$W/results.txt; : > $RESULTS; fail=0

uc_for() { case $1 in linux-x64) echo $UC_ROOT/uc64/lin;; linux-x86) echo $UC_ROOT/uc32/lin;;
  windows-x64) echo $UC_ROOT/uc64/win;; windows-x86) echo $UC_ROOT/uc32/win;; esac; }
# Windows binaries run under wine from a wrapper with a clean environment, so the checks can call one path
wrap() { # $1 = exe, $2 = wrapper to write
  printf '#!/bin/sh\nexec env -i HOME=/root PATH=/usr/bin:/bin TOOLSET="$TOOLSET" WINEDEBUG=-all wine "%s" "$@"\n' "$1" > "$2"
  chmod +x "$2"; }

for comp in msc7 msc6; do
  for T in linux-x64 linux-x86 windows-x64 windows-x86; do
    UC=$(uc_for $T); L=$W/$comp-$T
    if [ $comp = msc7 ]; then
      ( cd "$ROOT" && UC=$UC TOOLSET=$TOOLSET ./build.sh $T ) > $L.build 2>&1; b=$?
      BIN=$ROOT/build/$T/msc7-r; TS=$TOOLSET
    else
      ( cd "$ROOT" && UC=$UC ./build-msc6.sh $T ) > $L.build 2>&1; b=$?
      BIN=$ROOT/build/msc6-$T/msc6-r; TS=$MSC6_TOOLSET
    fi
    case $T in windows-*) BIN=$BIN.exe ;; esac
    if [ $b != 0 ] || [ ! -f "$BIN" ]; then
      echo "$comp $T build FAILED (log $L.build)" | tee -a $RESULTS; fail=1; continue
    fi
    case $T in windows-*) wrap "$BIN" $L.run; RUN=$L.run ;; *) RUN=$BIN ;; esac

    # regression cases: msc7 only, test_parity.py is written for C 7.0 (argv[1] is the binary)
    reg=n/a
    if [ $comp = msc7 ]; then
      if TOOLSET=$TS python3 -W ignore validate/test_parity.py "$RUN" > $L.parity 2>&1; then reg=ok
      else reg=FAILED; fail=1; fi
    fi
    # differential cases: validate.py against the DOSBox reference of this compiler's toolset
    TOOLSET=$TS python3 -W ignore validate/validate.py --native "$RUN" --suite corpus,errors --jobs $JOBS $QFLAG \
      --programs 0 > $L.diff 2>&1
    dstat=$?
    dsum=$(grep -E '^  (corpus|errors) ' $L.diff | sed 's/^  //; s/  */ /g' | tr '\n' ';')
    # random programs: msc7 through validate.py (progen.py); msc6 through msc6_validate.py (msc6_progen.py)
    rsum=-
    if [ $comp = msc7 ] && [ $RAND7 -gt 0 ]; then
      TOOLSET=$TS python3 -W ignore validate/validate.py --native "$RUN" --suite random --programs $RAND7 \
        --jobs $JOBS > $L.rand 2>&1
      rstat=$?; rsum=$(grep -E '^  random ' $L.rand | sed 's/^  //; s/  */ /g')
    elif [ $comp = msc6 ] && [ $RAND6 -gt 0 ]; then
      NATIVE=$RUN TOOLSET=$TS python3 -W ignore recomp/msc6_validate.py $RAND6 0 > $L.rand 2>&1
      rstat=$?; rsum=$(tail -1 $L.rand)
    fi
    # any DIFFERENT, no-reference or timeout count, or a non-zero exit, fails the run
    bad=$(grep -E 'DIFFERENT|no-reference|timeout' $L.diff $L.rand 2>/dev/null | grep -v 'DIFFERENT 0' | wc -l)
    [ "$dstat" = 0 ] || fail=1
    [ "$bad" = 0 ] || fail=1
    [ "$reg" = FAILED ] && fail=1
    [ "$rsum" = - ] || [ "${rstat:-1}" = 0 ] || fail=1
    echo "$comp $T build=ok regression=$reg diff: $dsum random: $rsum" | tee -a $RESULTS
  done
done
echo "--- table (also in $RESULTS)"; cat $RESULTS
if [ $fail = 0 ]; then echo "ALL OK"; else echo "FAILURES"; fi
exit $fail
