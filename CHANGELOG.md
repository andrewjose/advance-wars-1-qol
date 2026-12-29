# Changelog

## v0.2 (2026-12-28)
- Turn rewind: the map menu has a new entry, `Rewind N`. It restarts the current turn: units, funds, properties, fog, CO power, weather, cursor, mission scripts and the random number state go back to the moment you got control.
- 3 uses per army and map, with a `No` / `Restart` question first. Kept in RAM only: nothing is added to the save file.
- Not available in Field Training or link play.
- `test/vanilla_equiv.sh` now compares named battle-state regions with the original game (the menu has one more line, so RAM is no longer byte-identical).
- The local suite has rewind checks (`rw-*` jobs).
- Fixed (bug since v0.1): threat range on large maps. On maps with more than 20 rows, pressing R could let the selected unit move to tiles only an enemy could reach; on maps with more than 600 tiles the marks were wrong. Found in review.

## v0.1.1 (2026-12-27)
- Removed the checkerboard: only tiles the selected unit can move to are coloured (blue safe, orange-red threatened). `THREAT_ONLY_IN_RANGE` in `src/config.h` brings it back.

## v0.1 (2026-12-26)
- Threat range: with a unit selected, R shows where visible enemies could attack that unit on their next turn. Blue is safe, orange-red is threatened, checkerboard is threatened but out of reach.
- Looks ahead to the enemy's turn: expiring CO powers, resupply at the start of the turn, and the end of Olaf's snow.
- Off in Field Training.
