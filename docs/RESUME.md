# Advance Wars 1 QoL - resume notes

## State
- v0.1.1 (threat range) passed playtest. ROM SHA-1 f1c524a1585d3a95e7b341ac345f004fee5ece4b.
- v0.2 (turn rewind) implemented, tested headlessly and reviewed (review/REVIEW-v0.2.md), not yet playtested. ROM SHA-1 45f6f5beb8ecb0e629b2ddf727f1e7006ea8da5c.
- v0.1 and v0.1.1 have a map-size bug (threat view on maps with more than 20 rows or 600 tiles); fixed in v0.2.
- Next: the owner's playtest (checklist in the build folder) and a full run of the local suite.

## How to resume
- Base ROM (not in the repo): base/Advance Wars (USA).gba, Rev 0, SHA-1 d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65. Rev 1 is unsupported.
- Build (needs gcc-arm-none-eabi): python3 build.py "base/Advance Wars (USA).gba" (output in out/).
- Test: bash local-suite/setup.sh once, then bash local-suite/run_suite.sh --quick (or --full).
- One rewind check by hand: see test/README.md.

## Rules and decisions
- Base game is Advance Wars 1, not 2.
- Threat range shows only tiles where visible enemies could hit the selected unit. Hidden enemies never influence it.
- Colour only tiles the unit can move to (no checkerboard). R toggles it, off at power-on, off in Field Training.
- Rewind: restart this turn from the map menu, 3 uses per army and map, confirm first, session only, RNG restored, off in Field Training and link play.
- Defaults the owner may still change (src/config.h): uses counted per army (REWIND_USES_PER_ARMY), label and icon (REWIND_LABEL, REWIND_ICON). After Continue the resume point counts as the turn start (changing that needs one more hook, spec section 13).
- Never commit ROMs or saves. No releases unless the owner says so.

## Known issues
- Weather that clears before an enemy moves makes that enemy reach further than shown.
- A plane or ship about to run out of fuel still marks tiles (over-warns).
- Massed fighters drop a few frames while it computes; a dived sub is over-warned.
- Rewind: switching the power off refills the uses (the soft reset does not); luck still depends on how long the target screen is open, as in the original; the Visual option goes back with the turn; after the first CO power the terrain panel stays 4 pixels higher (the original does this too).
- Not tested: real hardware, link cable, later campaign.
