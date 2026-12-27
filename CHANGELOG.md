# Changelog

## v0.1.1 (2026-12-27)
- Removed the checkerboard: only tiles the selected unit can move to are coloured (blue safe, orange-red threatened). `THREAT_ONLY_IN_RANGE` in `src/config.h` brings it back.

## v0.1 (2026-12-26)
- Threat range: with a unit selected, R shows where visible enemies could attack that unit on their next turn. Blue is safe, orange-red is threatened, checkerboard is threatened but out of reach.
- Looks ahead to the enemy's turn: expiring CO powers, resupply at the start of the turn, and the end of Olaf's snow.
- Off in Field Training.
