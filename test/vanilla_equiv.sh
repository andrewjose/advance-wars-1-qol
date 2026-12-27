#!/bin/bash
# vanilla_equiv.sh PATCHED.gba : replays the cold-boot script (menus, battle, player move, AI turn) on base.gba and on the
# patched ROM with the feature never toggled, then compares all RAM (except the hack's own 0x0203E000..0x0203FFFF) and the last frame.
set -e; W="${TMPDIR:-/tmp}"
T="$(cd "$(dirname "$0")" && pwd)"; P="$(readlink -f "$1")"
grep -v state_save "$T/scripts/build_states.txt" | sed "s#@T@#$T#g" > $W/veq.txt
mkdir -p "$T/shots"
for n in base patched; do
  R="$T/../base.gba"; [ $n = patched ] && R="$P"
  { cat $W/veq.txt; echo "dump 0x02000000 0x3E000 $W/veq_${n}_e.bin"; echo "dump 0x03000000 0x8000 $W/veq_${n}_i.bin"; echo "shot $W/veq_${n}.ppm"; } > $W/veq_$n.txt
  "$T/../tools/gbarun" "$R" $W/veq_$n.txt > /dev/null
done
cmp $W/veq_base_e.bin $W/veq_patched_e.bin && cmp $W/veq_base_i.bin $W/veq_patched_i.bin && cmp $W/veq_base.ppm $W/veq_patched.ppm && echo "VANILLA-EQUIVALENT: OK"
