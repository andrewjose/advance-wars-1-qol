# Advance Wars 1 QoL - resume notes

## State
- v0.1.1 (threat range) passed playtest. ROM SHA-1 f1c524a1585d3a95e7b341ac345f004fee5ece4b.
- v0.2 (turn rewind) in progress: spec first (spec/SPEC-v0.2.md), then implementation, then review. Progress: notes/PROGRESS-v0.2*.md.

## How to resume
- Base ROM (not in the repo): base/Advance Wars (USA).gba, Rev 0, SHA-1 d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65. Rev 1 is unsupported.
- Build (needs gcc-arm-none-eabi): python3 build.py "base/Advance Wars (USA).gba" (output in out/).
- Test: bash local-suite/setup.sh once, then bash local-suite/run_suite.sh --quick (or --full).

## Rules and decisions
- Base game is Advance Wars 1, not 2.
- Threat range shows only tiles where visible enemies could hit the selected unit. Hidden enemies never influence it.
- Colour only tiles the unit can move to (no checkerboard). R toggles it, off at power-on, off in Field Training.
- Rewind: restart this turn from the map menu, 3 uses per map, session only, RNG restored.
- Never commit ROMs or saves. No releases unless the owner says so.

## Known issues
- Weather that clears before an enemy moves makes that enemy reach further than shown.
- A plane or ship about to run out of fuel still marks tiles (over-warns).
- Massed fighters drop a few frames while it computes; a dived sub is over-warned.
- Not tested: real hardware, link cable, later campaign.
