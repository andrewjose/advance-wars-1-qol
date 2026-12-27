#!/bin/bash
# Rebuild every savestate used by the tests from a cold boot of base.gba (about 20 s).
# Usage: test/make_states.sh            (states land in test/states/)
set -e
T="$(cd "$(dirname "$0")" && pwd)"; cd "$T"
mkdir -p states shots
sed "s#@T@#$T#g" scripts/build_states.txt > "${TMPDIR:-/tmp}/build_states.txt"
python3 ../tools/run.py ../base.gba "${TMPDIR:-/tmp}/build_states.txt" | grep -E "state_save|checkfill"
# c_bat_nofog = Brace Range, day 1, fog OFF, cursor on HQ (0,8), map-cursor idle state
cp states/c_bat_nofog.st states/bat_nofog.st
# fog ON variant
python3 go.py c_rules bat_fog 'wait 10; tap A; wait 500' | grep state_save
# cursor on infantry A1 (1,6), idle
python3 go.py bat_nofog sel_cursor_inf 'wait 10; tap UP; wait 20; tap UP; wait 20; tap RIGHT; wait 30' | grep state_save
# infantry A1 selected (cursor state 1, move range shown)
python3 go.py sel_cursor_inf sel_inf_state1 'wait 10; tap A; wait 40' | grep state_save
# near1: enemy infantry B3 poked to (4,5), enemy tank B8 poked to (5,7), infantry A1 selected
A=$(python3 mv.py 2 3 4 5 13 4); B=$(python3 mv.py 2 8 5 7 12 2)
python3 go.py bat_nofog near1 "wait 5; $A; $B; tap UP; wait 20; tap UP; wait 20; tap RIGHT; wait 20; tap A; wait 40" | grep state_save
echo done-2p
# --- 3-player map Pyramid Cape (21x18, scrolls). Player 1 flag changed to B => armies 1+2 allied vs army 3.
python3 go.py c_mapsel pyr_rules 'wait 10; tap R; wait 40; tap A; wait 150; tap A; wait 100; tap DOWN; wait 30; tap A; wait 700' | grep state_save
python3 go.py pyr_rules pyr_idle 'wait 10; tap DOWN; wait 30; tap A; wait 700' | grep state_save
# pyr_scn: own infantry (10,3) selected; allied tank (9,9); enemy army 3: tanks (10,9) (12,10), artillery (10,7), B-copter (14,6)
P=$(python3 scn.py 21 1,1,1,10,3 2,1,5,9,9 3,1,5,10,9 3,2,5,12,10 3,3,10,10,7 3,4,19,14,6)
python3 go.py pyr_idle pyr_scn "wait 10; $P; tap DOWN; wait 20; tap A; wait 40; tap B; wait 40; tap A; wait 40" | grep state_save
echo done-pyr
