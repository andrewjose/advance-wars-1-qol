# Advance Wars 1 hex conversion: feasibility study (2026-12-26)

**Verdict: feasible, about the same method as Advance Wars 2. Rules easier, tooling harder.** Study only: nothing built.

## Route check
- 162 distinct maps found in the ROM (Rev 0), 15 distinct movement-cost rows, 2,430 checks per rule and row stagger.
- Naive hex opens new routes on 15 maps. With any corner rule (walls, cost 3+, cost 2+): 0 differences. PASS.
- The map list comes from a ROM scan. It includes multiplayer, War Room and campaign maps, but no completeness check against the game's menus was made.
- Trips get about 13 to 18% shorter with walls only. Per-type numbers: route_check.txt.

## Code
- 104 AW2 functions with an address were hooked for the AW2 hex build. Compared by opcodes with the AW1 disassembly:
  19 are at least 95% alike, 36 at least 80%, 52 at least 60% (match.txt). Low scores may be wrong matches or features AW1 lacks.
- Same 12-byte unit record, same map planes (0x508 bytes each), same terrain codes, same movement charts idea (7 x 20 here, 7 x 32 in AW2).
- AW1 has no C decompilation, only assembly. The AW2 hex C code must be re-pointed at AW1 addresses and structs, and each low-score function rewritten by hand.
- hook.py's method carries over (new code outside, old entry points jump to it). It has to be adapted: no matching C build to link against.
- Free ROM space inside the 4 MB: 33,920 bytes at 0x3F7B80. The ROM can be extended to 8 MB if needed.

## Easier than AW2
- No pipes, seams, silos, cannons, lasers, death ray or volcano: no square-only weapon shapes, except Sturm's meteor.
## Harder than AW2
- Struct and variable names have to be recovered. Campaign event scripts and Field Training are unchecked (scripted cursor and walking).

## Data (Rev 0 file offsets)
- Maps: LZ77, u16 width, u16 height, u16 tiles. Header records from 0x2873F0, 60 bytes apart. Tile to terrain: 0x0E39C8.
- Movement charts: 0x2844BC clear, 0x284548 rain, 0x2845D4 snow, further charts to 0x284804. 7 types (foot, mech, tread, tires, air, ship, lander) x 20 terrains, signed bytes.

## Rerun
gcc -O3 -o hs hexstats.c && python3 aw1_route_check.py "Advance Wars (USA).gba"
(hexstats.c and aw2_maps.py are copied from the tools/ folder of my Advance Wars 2 hex project.)

## Addendum 2026-12-26 22:25: scripts name squares (static scan of Rev 0)
- Event scripts are 16-byte records: u8 operation, u32 pointer at +4, s16 x at +8, s16 y at +10, u32 value at +12. Operation table 0x08281B14, 63 entries.
- Operation 20 (0x080180C0) sets the cursor to an absolute square: 28 records. Operation 21 (0x080180F0) moves it by an offset: two hits, both (0,0), probably false. Scripts therefore carry over to hex.
- Operation 17 (0x08017260) holds buttons (+8) for a number of frames (+12). About 150 records are A; about 30 are directions, 4 of them up or down. Check those 4 on hex.
- Same operations as AW2: EventOp_SetCursorCell, EventOp_MoveCursorCellBy, EventOp_HoldScriptedKeys.
- Not checked in play.
