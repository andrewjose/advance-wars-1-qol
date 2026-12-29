# Independent review of v0.2 "turn rewind"

Date: 2026-12-28. Reviewed ROM: SHA-1 `ba1fafc2df30f957888a61c7764a9edbab6ab159`. After the review's fixes: `45f6f5beb8ecb0e629b2ddf727f1e7006ea8da5c`.

**Verdict: the build as delivered should not have shipped; the fixed build can go to playtest.** The rewind design is sound. The main defect was a wrong map-size limit that came from v0.1 and is also in v0.1.1.

## Findings

| # | Severity | Finding | Status |
|---|---|---|---|
| 1 | High (also in v0.1 and v0.1.1) | Threat view on maps with more than 20 rows. Only 20 of up to 40 row pointers were put back after the computation. Rows 20 and up then showed the last examined enemy's movement plane as the selected unit's own, so the unit's range gained tiles only the enemy could reach. 45 of 164 stock maps are that tall, among them Rival Islands, Land's End and the campaign's "The Final Battle!" | fixed |
| 2 | High (also in v0.1 and v0.1.1) | Threat view on maps with more than 600 cells (25 stock maps, up to 46x28). The mask and the movement plane overlapped: hundreds of false marks. On v0.2 the writes also ran into the rewind block and wiped it | fixed |
| 3 | High | Rewind was never offered on those 25 maps. The spec called such maps impossible; the run-time check hid the entry silently | fixed |
| 4 | Medium (documents) | "Same damage both times" cannot be relied on. The original draws a random number every frame while a target is being chosen, so luck depends on how long that screen is open. The random state itself is restored correctly: hack and base ROM agree frame for frame (`luck.py`) | documents and checklist corrected; whether to lock luck is the owner's decision |
| 5 | Low | A save of a different battle, continued after a soft reset with all uses spent, had no rewinds | fixed: another mode or map refills |
| 6 | Low (documents) | The soft reset (A+B+SELECT+START) keeps the counter; only power-off or an emulator reset refills it | corrected |
| 7 | Low | The Visual option is part of the suspend data, so a rewind sets it back if it was changed during the turn | documented |
| 8 | Low | The turn-start hook takes up to 324,000 cycles on the largest maps (a frame is 280,896), so one or two frames are lost once per turn | documented |
| 9 | Low (tests) | A random-input run without an idle map was skipped, which could have hidden a frozen game. A run that left the map and started another battle was compared with the wrong turn | fixed: frozen screens fail, a second snapshot is only excused if the battle map was left |

## What was changed

- `src/aw1.h`, `src/threat.c`: `MAX_CELLS` 1288 (the size of the game's own map planes), `ROW_TABLE_LEN` 40, plane clearing included in the time estimate.
- `src/rewind.c`, `src/link.ld`: block moved to `0x0203EA80`; tile plane kept for design maps only (other maps have their changes in the blob, as in the original's Continue); counters refilled for another battle.
- Tests: scenarios `tall`, `hq`, `join`, `snow`; state `tall_sel`; `fuzz-32x39` and `stress-32x39`; `fuzz_diff.py` checks the row pointer table. The old ROM fails the new fuzz job in every case.

## What was checked

- Rebuild from source gives the delivered SHA-1; both patches applied with an independent applier give the ROM.
- RAM: `gThreat` `0x0203E000..0x0203EA4F`, `gRewind` `0x0203EA80..0x0203FE87`, overlap excluded by static asserts. The battle graphics unpacked at `0x02038000` end exactly at `0x0203DFFF`. The suspend buffer at `0x0202D000` is only used by the save routines.
- Terrain list: room for 91 changes; the most properties on one map is 90. With 88 of them changed the snapshot is taken and the tiles come back.
- Rewind after: moving, capturing, building, joining, loading, dropping, CO power, Olaf's snow, a reveal in fog, an HQ capture that eliminates one of four armies. In each case the battle state equals the turn start, and the following CPU turns are the same as without the rewind.
- Save after a rewind, reset, Continue: the turn start, apart from what the original's own Continue changes.
- Normal menus with the playtest save: Vs, War Room and Land's End (32x27) show `Rewind 3`.
- Allow list of the vanilla comparison: only scratch areas; the named battle state must always be equal. The colour-set screen check is weak on position, so screenshots were also compared by eye.
- The 4-pixel shift of the terrain panel after a CO power happens on the base ROM too.
- No personal paths, device names or server details in tracked files.

## Test results on the fixed ROM

- Quick suite: 65 jobs, 62 pass, 2 known issues, 1 new entry: 150 Fighters on the 32x39 map (`stress-32x39-fighter`) lose 110 of 900 frames while the view computes, because one movement fill there takes 315,000 cycles. This worst case is now listed as a known issue; the mask still completes.
- By hand: vanilla comparison (6 scenarios), screen comparison (8), Continue, A held, ten-day game with a rewind every day: pass. `screen snow` first failed on the known panel shift and passes with that corner left out, as for `cpow`.
- 96 random-input runs of 400 inputs (12 seeds x 8 scenarios): 87 pass, 8 could not be judged because the random player kept ending the turn, 1 had left the map and started another battle (finding 9). No real failure.

## Not verified

Real hardware, other emulators, link play, the campaign after mission 1 with its real scripts (the large campaign map was only checked for size), later missions' mid-turn events, the full local suite end to end.
