# v0.2 independent review: progress
- Started. Reading spec, sources, diff. Next: rebuild and SHA-1 compare, patches, suite, adversarial tests.
- Rebuild from source = ba1fafc2...; both patches verified with an independent applier.
- FOUND (critical, also in v0.1.1): the hack assumes maps are at most 30x20. 25 stock maps have over 600 cells (up to 46x28 = 1288) and 38+ have more than 20 rows (War Room, Vs, "Captain Drake!" and "The Final Battle!" in the campaign).
  R (threat view) saves only 20 of up to 40 row pointers: on maps over 20 rows the selected unit can afterwards move to tiles that belong to an ENEMY's reach. On maps over 600 cells mask/scratch overflow into each other and into the rewind block; rewind is never offered there.
- Plan: MAX_CELLS 1288, ROW_TABLE_LEN 40, gRewind moved to 0x0203EA80, tile plane copied only for design maps (stock maps use the blob's own list). Then rebuild, retest, update docs/build folder.
- FIXED in the cloud tree (candidate ROM SHA-1 45f6f5be...): see plan above; also the use counter starts afresh when a save of a DIFFERENT battle is continued.
- Own scenarios pass on it: 32x39 four-army map, HQ capture that eliminates an army, join/load/drop, Olaf snow, all 90 properties of the largest-property map changed hands, save after rewind + reset + Continue.
- FOUND (docs/checklist wrong, not a code bug): the original draws a random number every frame while a target is being chosen, so luck depends on how long that screen is up. "Same damage both times" cannot be reproduced by hand. Same on the base ROM.
- FOUND (docs wrong): the A+B+SELECT+START soft reset does NOT refill the uses; only power-off or an emulator reset does.
- Running: quick suite on the candidate. Next: monkey skips, docs, build folder, REVIEW-v0.2.md.
- DONE. Fixed ROM SHA-1 45f6f5beb8ecb0e629b2ddf727f1e7006ea8da5c in the build folder with patches, checklist and docs updated. Quick suite: 62 pass, 2 known, 1 (150 Fighters on a 32x39 map drop frames) now listed as known. 96 random runs of 400 inputs: no real failure. Report: review/REVIEW-v0.2.md. Left: commit, playtest, full local suite.
