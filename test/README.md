# AW1 threat range: test kit (written in a cloud workspace, /home/claude/aw1; the project folder has the same layout except base/)

Everything here drives `tools/gbarun` (headless libmgba runner). Rebuild it with
`gcc -O2 -o tools/gbarun tools/gbarun.c -lmgba` (Debian/Ubuntu/WSL: `apt install libmgba-dev gcc python3-pil`).
ROM under test is always passed as an argument; `base.gba` is Rev 0 (SHA-1 d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65).

## How to reach a battle (cold boot, no save file)
`./make_states.sh` replays `scripts/build_states.txt` and derives the other states (about 25 s). By hand the path is:
1. wait 300 frames, START (title), START, A (Nell: "Welcome"), A, A = letter "A" typed.
2. START jumps to OK!, A, "Is this correct?" A (Yes), A x3, "first time playing?" RIGHT + A (No), A until the Select Mode menu.
3. Select Mode opens on Field Training: UP, UP = Vs. Mode, A, A (New), map list (L/R change category: Pre-Deployed, 3P, 4P, War Room).
4. A = Teams (CO pick), A = Rules (3P/4P maps show a team-flag screen first), DOWN on Fog = OFF, A = battle starts (wait 500).
`First input after state_load may be dropped`: every script starts with `wait 5..10` before the first key.

## States (test/states/*.st, all made by make_states.sh from base.gba)
| state | what |
|---|---|
| c_name_A, c_modemenu, c_mapsel, c_teams, c_rules | checkpoints of the cold boot |
| bat_nofog (= c_bat_nofog) | Brace Range 15x10, Andy (human, army 1) vs Max (COM, army 2), fog off, day 1, cursor idle on HQ (0,8) |
| bat_fog | same with Fog ON |
| sel_cursor_inf | cursor on infantry A1 at (1,6), idle |
| sel_inf_state1 | infantry A1 selected (cursor state 1, move range shown) |
| near1 | like sel_inf_state1 but enemy infantry B3 poked to (4,5) and tank B8 to (5,7) |
| pyr_rules, pyr_idle | Pyramid Cape 21x18 (scrolls), 3 armies, player 1 flag set to B so armies 1+2 are allied against army 3 |
| pyr_scn | pyr_idle + poked units: own infantry (10,3) selected; allied tank (9,9); army 3 tanks (10,9),(12,10), artillery (10,7), B-copter (14,6) |

RAM pokes used to stage scenes (never part of the hack): unit records at 0x02019F34 + id*12, both occupancy planes
(map+0x12 visible, map+0x51A true), unit type/ammo/fuel/flags, weather 0x0300433C, army CO/power (army struct +0x1D/+0x1E).
`scn.py` and `mv.py` generate these pokes.

## Tools
| file | use |
|---|---|
| go.py IN OUT 'cmds' [--rom ROM] | load states/IN.st, run `;`-separated gbarun commands (`shot` auto-names), save states/OUT.st (`-` = none); contact sheet at /tmp/s.png |
| scn.py W 'army,slot,type,x,y[,ammo[,fuel[,flags[,hidden]]]]' ... | poke commands that create units |
| mv.py ARMY SLOT X Y OLDX OLDY [W] | poke commands that move an existing unit |
| threat_model.py EW.bin IW.bin | independent Python model of the threat mask from RAM dumps (the oracle) |
| smoke.py ROM | 9 fixed scenarios with literal expected masks (test/expected/*.txt) + invariants. ~10 s |
| fuzz_diff.py ROM 0x0203E014 [N] [seed0] | random scenarios, ROM mask vs model. Env STATE, ENEMY, WAIT |
| stress.py ROM STATE ETYPE STYPE [N] [ARMIES] | timing: frames to finish, max cycles of one tick, dropped logic frames |
| soak.py ROM [STEPS] [SEED] [STATE] | random-input soak with invariant checks |
| vanilla_equiv.sh ROM | feature never used: RAM and last frame identical to base.gba after menus + a player turn + an AI turn |
| long_suite.sh ROM [FUZZ_N] [SOAK_STEPS] | everything above, big sizes; log in test/long_suite.log (15-30 min) |
| scripts/ramfill_test.txt, ramfill_fight.txt | fill 0x0203E000..0x0203FFFF with 0xA5 on the UNPATCHED ROM and check it survives |

gbarun commands added for this work (see tools/gbarun.c): `fill ADDR LEN VAL`, `checkfill ADDR LEN VAL`, `loadbin ADDR FILE`,
`prof KEYS FRAMES OUT` (cycles per 256-byte PC page, per frame), `maxcycles FROM TO KEYS FRAMES`, `trace` now also counts IWRAM PCs,
`break` prints VCOUNT. Original file kept as tools/gbarun.c.orig. `tools/mkpatch.py SRC DST OUTBASE` writes and self-checks IPS + BPS.

## Added for v0.1 verification
| file | use |
|---|---|
| mkstates.py | (after make_states.sh) Design Maps 30x20 four-army states: dsn_saved, big_rules, big_nofog, big_fog, big_sel, big_fog_sel |
| ramfill.py [--full] [SCENE...] | on base.gba: 0x0203E000..0x0203FFFF keeps its fill pattern in 12 scenes; --full repeats with a second pattern (read check) |
| drawcheck.py ROM | overlay tiles match the mask after scrolling to all corners; palette banks 10/11 restored |

- `scripts/*.txt` use `@T@` for this folder; make_states.sh and vanilla_equiv.sh substitute it. Run states through those.
- Env: `soak.py` VIEW=1 (view on, mask compared with the model), MINSHOWN; `stress.py` FRAMES, SEED. Temp files go to TMPDIR.
- soak.py checks map and army invariants only while the battle map loop runs, and reloads the state every 200 inputs
  (random input quits battles and leaves stale map data behind).
- threat_model.py option `enemy_power_expires` (default True, matching the ROM).
- gbarun.c includes `mgba/flags.h` (struct layout must match the library) and accepts long dump paths.
- RAM block note: two flash-mirror routines at 0x0801B44C and 0x0801B4CC would sweep 0x02030000..0x0203FFFF, but they have
  no callers (found by the review).

## Rules the model applies on top of the movement fill (worked out from the game's code, checked on base.gba)
**Resupply** (option `resupply`). An evaluated enemy has full ammo and full fuel (unit table +0x0D, +0x12) if either
- it stands on a supplying property of its own army: byte `0x08282FCC + type*0x70 + 0x24 + terrain` is non-zero and terrain
  byte bits 5..7 equal its army (ally, foreign and neutral do not count). That table gives: ground units City 6 / HQ 8 /
  Base 14; planes and copters Airport 10; ships and Lander Port 11. Game: turn-start loop `0x0802A308`.
- or one of the 4 neighbours on the visible plane is a unit of its own army whose type has `0x08282E59[type] != 0` (APC).
  Every unit type can receive, APC included; diagonal, allied and foreign APCs do not count. Game: `0x0802A6D0`, `0x0802A65C`.
The refill is free (no funds needed); HP repair, which costs funds, does not change reach. The game skips units with
flags `& 0x09` (acted/loaded); enemies are assumed to have them clear when their turn starts.
Real-game check: 2670 random unit/terrain/owner/APC cases on base.gba, the predicate agreed with every one.

**Olaf's snow** (option `snow_expires`). Weather is 1 (snow), differs from the match's base weather (`0x0300433F`), the
weather setting (`0x0300433D`) is not 2, and army P has CO 3 with power byte 1 (CO effects on). An enemy E moves in the
base weather (clear, unless the match has fixed rain) only if EVERY such P's next turn starts no later than E's (a new
activation restarts the turn counters, so the latest one decides): `d(a) = (a - current) mod 4`, 0 counting as 4; base
weather if `d(P) <= d(E)` for all P. Game: per-army turn counters `0x03004884..87`, `0x080352C0`, `0x080353A8`.
Checked on base.gba with 3 armies: Olaf as army 1, as army 2, and both active at once.
Not modelled: random weather also lasts one round by the same counters, so its end is knowable too.

**Fuel crash** (option `crash`; the default `'count'` follows v0.1, which still marks tiles for such a unit), before the APC supply, so an APC does not save the unit. E is no threat if the day of its
next turn is above 1 (`u16 0x03004420`, plus 1 if its army comes before the current one), it is a plane, copter or ship
(unit table `+0x14 & 0x30`), flags `& 8` is clear, it is not on its home terrain of its own army
(`0x08282E72[type]`: Airport or Port), and `fuel <= burn`. `burn` = unit table `+0x38 + terrain` (planes 5, copters 2,
ships 1), 5 if dived, plus the CO's s8 modifier `+10` with power off (CO 8: -2 for air), not below 0. Game: `0x0802394C`.
Real-game check: 1200 cases on base.gba (days 1, 2, 7), all agree. Survivors lose `burn` fuel; that is not modelled (the
mask can only over-warn).

`fuzz_diff.py` prints in how many scenarios each of these three rules changes the expected mask.

## Quick smoke run
```
cd /home/claude/aw1 && test/make_states.sh && python3 test/smoke.py PATCHED.gba && test/vanilla_equiv.sh PATCHED.gba
```
The reference prototype (`proto/aw1_threat_proto.gba`, rebuilt by `python3 proto/build.py`) passes all of it.

## Turn rewind (v0.2)
| file | use |
|---|---|
| rw_tests.py ROM CHECK [ARGS] | the acceptance checks of `../spec/SPEC-v0.2.md` 11.3: eq, veq, ui, screen, training, continue, garbage, monkey, long, hold, place, timing |
| rw_debugload.py | negative control: the game's unused debug load on the base ROM shows what a bare load gets wrong |
| rw_states.py | scenario states rw_* (run after make_states.sh and mkstates.py) |
| rw_lib.py, rw_scen.py, rw_cmp.py | scripted player, the scenarios, named RAM regions |

    test/make_states.sh && python3 test/mkstates.py && python3 test/rw_states.py
    python3 test/rw_tests.py out/aw1-qol-v0.2-turn-rewind.gba eq sp

The state `tall_sel` (South Cape, 32x39) is for maps beyond 20 rows and 600 tiles:
`STATE=tall_sel ENEMY=2,3,4 WAIT=900 python3 test/fuzz_diff.py ROM 0x0203E014 40`.
While a target is being chosen the game draws a random number every frame: pin the state (`rw_scen.fire`) before comparing two runs.

The settings are read from `src/config.h`, which must match the ROM. `vanilla_equiv.sh` is now `rw_tests.py ROM veq boot`.
New gbarun commands: `waitidle MAX [N]`, `idleb MAX` (press B until idle), `goto X Y` (move the cursor and check it got there).
