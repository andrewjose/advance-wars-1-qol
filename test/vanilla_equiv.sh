#!/bin/bash
# vanilla_equiv.sh PATCHED.gba : with neither feature used, the hack plays like the original. Replays the cold-boot script
# (menus, battle, a move, a CPU turn) on base.gba and on the patched ROM and compares the named battle-state regions; any
# other RAM difference must lie in the allow list of rw_tests.py (spec/SPEC-v0.2.md 5.4 and 11.3 B). Since v0.2 the two
# are no longer byte-identical: the map menu has one more line and the turn-start snapshot costs part of a frame.
# The other scenarios: rw_tests.py PATCHED.gba veq {sp,fog,wr,cp,big}.
T="$(cd "$(dirname "$0")" && pwd)"
if python3 "$T/rw_tests.py" "$(readlink -f "$1")" veq boot; then echo "VANILLA-EQUIVALENT: OK"; else exit 1; fi
