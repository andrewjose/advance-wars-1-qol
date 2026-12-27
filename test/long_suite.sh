#!/bin/bash
# long_suite.sh PATCHED.gba [FUZZ_N=3000] [SOAK_STEPS=20000]
# Full local suite (about 15-30 minutes on a desktop PC with the default sizes). Writes a log to test/long_suite.log.
# Needs: tools/gbarun built (gcc -O2 -o tools/gbarun tools/gbarun.c -lmgba), python3 + pillow, base.gba next to tools/.
T="$(cd "$(dirname "$0")" && pwd)"; cd "$T"; P="$(readlink -f "$1")"; N=${2:-3000}; S=${3:-20000}
[ -f "$P" ] || { echo "usage: long_suite.sh PATCHED.gba [FUZZ_N] [SOAK_STEPS]"; exit 2; }
LOG="$T/long_suite.log"; : > "$LOG"; FAIL=0
run(){ echo "=== $*" | tee -a "$LOG"; "$@" 2>&1 | tail -n 40 | tee -a "$LOG"; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "*** FAILED: $*" | tee -a "$LOG"; FAIL=1; }; }
run ./make_states.sh
run python3 mkstates.py
run ./vanilla_equiv.sh "$P"
run python3 smoke.py "$P"
run python3 drawcheck.py "$P"
run env WAIT=200 python3 fuzz_diff.py "$P" 0x0203E014 "$N" 1
run env STATE=pyr_scn ENEMY=3,4 WAIT=400 python3 fuzz_diff.py "$P" 0x0203E014 "$N" 100001
run env STATE=big_sel ENEMY=2,3,4 WAIT=400 python3 fuzz_diff.py "$P" 0x0203E014 "$((N/3))" 200001
echo "=== stress matrix (informational; frames/max cycles; fighters and bombers may drop logic frames)" | tee -a "$LOG"
for a in "near1 16 19" "near1 17 1" "near1 19 1" "near1 5 1" "near1 6 1" "near1 1 1" "pyr_scn 16 19 50 3,4" "pyr_scn 17 1 50 3,4" "pyr_scn 19 1 50 3,4" "pyr_scn 5 1 50 3,4" "pyr_scn 6 1 50 3,4" "pyr_scn 1 1 50 3,4" "pyr_scn 5 1 12 3"; do
  python3 stress.py "$P" $a 2>&1 | tee -a "$LOG"; done
for a in "16 19" "17 1" "19 1" "5 1" "6 1" "1 1"; do FRAMES=900 python3 stress.py "$P" big_sel $a 50 2,3,4 2>&1 | tee -a "$LOG"; done
grep -q "valid=00" "$LOG" && { echo "*** FAILED: a stress run never finished" | tee -a "$LOG"; FAIL=1; }
for seed in 1 2 3; do run python3 soak.py "$P" "$S" $seed bat_nofog; done
run python3 soak.py "$P" "$S" 4 bat_fog
run python3 soak.py "$P" "$S" 5 pyr_idle
run env VIEW=1 MINSHOWN=1 python3 soak.py "$P" "$((S/4))" 6 bat_fog
run env VIEW=1 MINSHOWN=1 python3 soak.py "$P" "$((S/4))" 7 big_fog
run python3 ramfill.py --full
[ $FAIL -eq 0 ] && echo "LONG SUITE: ALL PASS" | tee -a "$LOG" || echo "LONG SUITE: FAILURES (see $LOG)" | tee -a "$LOG"
exit $FAIL
