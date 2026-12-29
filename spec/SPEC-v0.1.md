> Written before the build. The shipped v0.1 differs in several points: see "Shipped behaviour that differs from the spec" in docs/3-technical.md.

# Advance Wars 1 QoL v0.1: threat range. Implementation spec

Target ROM: Advance Wars (USA) **Rev 0**, game code AWRE, 4 MiB,
SHA-1 `d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65`, MD5 `27f322f5cd535297ab21bc4a41cbfc12`, CRC32 `DBEF116C`.
Rev 1 (`base_rev1.gba`) has different code at every address below and is **not** supported; the build must refuse it.

Workspace: `/home/claude/aw1` (cloud). Evidence labels used throughout:
**[RT]** runtime-confirmed in the emulator harness, **[ST]** static only (read from disassembly, not exercised).

Read order for an implementer with no other context: sections 2, 3, 5, 6, 8, 9, then 12 (steps). Section 13 is a working
reference prototype that already passes the test kit; section 4 is the lookup table for every address.

---------------------------------------------------------------------------------------------------------------------

## 1. Summary

While one of the player's units is selected (blue movement range on screen), pressing **R** switches a "threat view" on or off.
With it on, the game marks every map tile on which a currently visible enemy unit could attack the selected unit during the
next enemy turn. The marks are specific to the selected unit: an anti-air gun threatens a copter, an artillery piece does not.

How it works, in one paragraph: three 4-byte `bl` instructions and two more `bl` call sites in the original code are redirected
to about 2 KB of new code placed in unused ROM space at `0x083F7B80`. Each frame the new code runs the game's own
movement-range function for a few enemy units into a private scratch buffer, marks the tiles next to every tile each enemy can
stop on (or the firing ring for indirect units), and ORs that into a mask in unused RAM at `0x0203E000`. When all enemies are
done, the range overlay is redrawn: tiles in the mask get a red palette. Nothing in the game's own state is changed, nothing is
saved, no random numbers are drawn.

Turn rewind is out of scope (notes in section 16).

---------------------------------------------------------------------------------------------------------------------

## 2. Player-visible behaviour

### 2.1 Controls (exact)

| Situation | Input | Result |
|---|---|---|
| Unit selected, movement range shown (cursor state 1) | **R** (new press) | Toggle threat view. Plays the menu tick sound (sfx `0x67`). The setting is sticky: it stays on for later selections until R is pressed again or the console is powered off. Default after power-on: off. |
| Threat view on, a unit gets selected (A on own unit), or the action menu is cancelled back to the movement range | none | Threat tiles appear by themselves after the computation finishes (a few frames in ordinary positions, up to about 2.5 s with 150 enemy units, see section 10). Until then the normal blue range is shown. |
| Threat view on, B (cancel) or A (confirm destination) | as original | Overlay is removed by the original code; the borrowed palette is given back. |
| Anything else (map cursor idle, held B range view, menus, enemy turn, link wait) | as original | No change at all. |

Why R, and why only in the unit-selected state:
- Map cursor idle state: every button is taken **[RT]**. A = select / menu, B on a unit = held attack-range view, B on empty
  terrain = the game's own B action there (`0x0802F608`, not examined), L = jump to next unit, R = Intel on unit or terrain, START = overview map, SELECT = menu.
- Unit-selected state (handler `0x0802F164`): the handler reads only A (`0x0001`) and B (`0x0002`) from the new-press word
  **[ST]**; L, R, START, SELECT do nothing visible and leave the state at 1 **[RT]** (Vs. Mode, screenshots + state peek).
  R and SELECT are both free; R is chosen because R already means "information" in the idle state.
- Held B on a unit keeps working exactly as before (cursor state 6 is not touched; checked **[RT]** with the prototype).

Hovering without selecting is **not** in v0.1, because the idle state has no free button. Section 12 step 9 lists an optional
follow-up (R while B is held on one of your own units).

### 2.2 What is drawn

The range overlay is the game's own layer (BG0, 2x2 8-pixel tiles per map cell, tiles `0x170..0x173`, palette 8).

| Tile is ... | Drawn as |
|---|---|
| in movement range, not threatened | unchanged (blue stripes, palette 8) |
| in movement range **and** threatened | the same four tiles with **palette 10**, which the hack fills with the game's red cycle (same animation phase as the blue one) |
| threatened but not in movement range | "checker": only the top-left and bottom-right 8x8 quarters, palette 10 |
| neither | blank (tile `0x174`) |

Prototype screenshots: reachable-and-threatened tiles read as pink/red next to the cyan safe tiles; the checker is clearly
different from both. The layer is alpha-blended additively by the game in this state (BLDCNT `0x1841`, BLDALPHA `0x1006`), so
colours can only brighten; tuning the 15 colours is step 7.

---------------------------------------------------------------------------------------------------------------------

## 3. Decision table (each is one constant in `config.h`; defaults chosen by the spec author, for Andrew to overrule)

| # | Question | Default | Reason | Alternative and how to switch |
|---|---|---|---|---|
| D1 | Does the selected unit's own body block enemy movement? | **No.** It is treated as absent. | It will usually have moved; this also shows whether a choke point holds only because the unit stands in it. | `THREAT_SELF_BLOCKS 1`: skip the temporary zeroing of its cell (model option `self_blocks`). |
| D2 | Do the player's other units (and allies) block enemy movement? | **Yes**, where they stand now. | Same rule the game uses when you hold B on an enemy. | none planned |
| D3 | Which armies are "enemy"? | Every army whose team byte (`army+0x26`) differs from the selected unit's army. | Covers 2 to 4 players, Vs. teams, campaign allies. | none |
| D4 | Can an enemy stop on a tile occupied by another visible unit (its own side)? | **No** (the unit's own tile always counts). | Identical to the game's held-B display, so the two views agree. Slight under-estimate when enemy units could shuffle. | `THREAT_STOP_ON_OCCUPIED 1`: drop the occupancy test in the marking loop (model option `stop_on_occupied`). |
| D5 | Units inside transports | **Ignored.** | A unit dropped from a transport cannot attack in the same turn. They are not on the visible unit plane, so they are skipped automatically. | none |
| D6 | Hidden units (Fog of War, dived submarines, units in woods/reefs under fog) | **Ignored**, and they do not block either. | The visible unit plane (`map+0x12`) contains exactly the units the viewer may see **[RT]**; using only that plane cannot leak. | none |
| D7 | Weapon rule | Enemy counts if `secondary[enemy][target] != 0`, or it is a direct unit with primary ammo > 0 and `primary[enemy][target] != 0`. Indirect units need ammo > 0 and a non-zero primary entry. A dived submarine target uses the dived table for the primary. | Same table reads as the game's damage routine `0x08022BD0` **[ST]**; 1 % entries count. | none |
| D8 | Weather and CO powers | **Current** weather, current CO, current power state of each enemy army. Fuel limits movement as in the game. | The game's own function computes this. Next turn's random weather or a power the enemy has not used yet cannot be known. | none |
| D9 | Indirect units | Ring `minRange..maxRange (+CO range bonus)` around where they stand; they never move. | Game rule. | none |
| D10 | Which tiles are marked | All threatened tiles on the map, also outside the movement range (checker). | Andrew: "every tile". | `THREAT_ONLY_IN_RANGE 1`: do not draw the checker. **Set to 1 in v0.1.1 at Andrew's request.** |
| D11 | Sticky toggle vs one-shot | Sticky, default off, RAM only (never saved). | No save-format change; vanilla look until asked for. | `THREAT_DEFAULT_ON 1` |
| D12 | Enemy turn / CPU / link partner's turn | Feature inactive. | "Player turn only": cursor state 1 exists only on a human turn of the local player. | none |
| D13 | Toggle sound | sfx `0x67` | Feedback that R did something while the computation runs. | `THREAT_BEEP 0` |

Things that follow from the defaults and should be said to the player in the plain-language docs: the view assumes every other
unit stays where it is; it does not count a unit that is being carried; it cannot see into fog.

---------------------------------------------------------------------------------------------------------------------

## 4. Address and structure map (Rev 0)

All ROM functions are Thumb (call with bit 0 set). "ketsuban name" = label in `ref/ketsuban_advancewars/asm/libraries.s`.
AW2 names are from the aw2bhr decompilation and were only used as a map; every AW1 address here was read in the AW1
disassembly, and the ones marked [RT] were exercised.

### 4.1 Global pointer block (ROM data, each word points to RAM)

| ROM word | Points to | Meaning | Ev. |
|---|---|---|---|
| `0x08282C28` | `0x020157F8` | `gMap` (struct below, size `0x473C`) | RT |
| `0x08282C2C` | `0x02019F34` | `gUnits` (256 records x 12 bytes = `0xC00`) | RT |
| `0x08282C30` | `0x0201AB34` | army structs, 5 x `0x68` (index 1..4 used) | RT |
| `0x08282C34` | `0x0201AD3C` | unknown | ST |
| `0x08285A30` | `0x030036C0` | movement-flood work struct | RT |

### 4.2 Unit record (12 bytes). Unit id = `((army-1) << 6) | slot`, slot 1..50, `unit = gUnits + id*12`

| Off | Field | Ev. |
|---|---|---|
| 0 | type (0 = empty slot); ids: 1 Inf, 2 Mech, 3 Md Tank, 5 Tank, 6 Recon, 7 APC, 10 Artillery, 11 Rockets, 14 Anti-Air, 15 Missiles, 16 Fighter, 17 Bomber, 19 B Copter, 20 T Copter, 21 B Ship, 22 Cruiser, 23 Lander, 24 Sub | RT |
| 1 | flags: bit 0 = has acted this turn (ST, from handler `0x0802F244`); `0x20` = dived / stealth (ST from `0x08022BD0`, RT: a unit poked to type 24 + flag `0x20` disappears from the visible plane) | mixed |
| 2, 3 | x, y | RT |
| 4 (u16) | bits 0..6 HP (0..100), bits 7..10 primary ammo | RT |
| 6 | bits 0..6 fuel | RT |
| 7, 8 | cargo unit ids (transports) | ST (AW2 analogy) |
| 9..11 | unknown | - |

### 4.3 Map struct `gMap` (planes are `0x508` bytes, cell index = `rowOffset[y] + x`, `rowOffset[y] = y*width`)

| Off | Field | Ev. |
|---|---|---|
| `0x00`, `0x02` | width, height (u16). Brace Range 15x10, Pyramid Cape 21x18; maximum 30x20 = 600 cells **(wrong, only the map editor's limit: stock maps go up to 46x28 and 39 rows, see `../docs/3-technical.md`, "Map sizes")** | RT |
| `0x04`, `0x06` | scroll x, y in pixels (s16) | ST |
| `0x0C`, `0x0E` | camera x, y in cells (used by the overlay cell drawer) | ST+RT (prototype scroll test) |
| `0x12` | **visible unit plane**: unit id per cell, only units the viewer may see | RT (fog on: enemy ids absent; dived sub absent) |
| `0x51A` | true unit plane (all units) | RT |
| `0xA22` | tile ids (u16) | RT |
| `0x1432` | terrain: bits 0..4 terrain id, bits 5..7 owning army | RT |
| `0x193A` | property index (`0xFF` = none) | RT |
| `0x1E42` | vision count per cell (0 = fogged) | RT |
| `0x2852` | **movement plane** of the selected unit: cost to reach, `0xFF` = not reachable. The overlay and the path arrow read it through the row table | RT |
| `0x2D5A`, `0x3262`, `0x376A`, `0x3C72`, `0x417A` | AI / other work planes (not used by this hack) | ST |
| `0x4682` | `rowOffset` u16[] | RT |

Terrain ids (table `0x082840E4`, stride `0x14`, name pointer first): 0 Out, 1 Plain, 2 River, 3 Mt, 4 Wood, 5 Road, 6 City,
7 Sea, 8 HQ, 10 Airport, 11 Port, 12 Bridge, 13 Shoal, 14 Base, 19 Reef. [ST, consistent with RT terrain dumps]

### 4.4 Army struct (`0x0201AB34 + army*0x68`)

| Off | Field | Ev. |
|---|---|---|
| `0x00` | funds (u32) | RT |
| `0x1D` | CO id (1 Andy, 2 Max; blocks 0..11 exist in the CO table) | RT (Max artillery range 2..2 seen) |
| `0x1E` | CO power state (0 normal, 1 power active) | ST + RT (fuzz pokes it; game flood follows) |
| `0x26` | team id; equal = same side | RT (3-player game with armies 1+2 allied) |
| `0x27` | army bit (1, 2, 4, 8) | RT |
| `0x28` | bit mask of armies that block this army's movement | RT |

### 4.5 Other RAM

| Address | Meaning | Ev. |
|---|---|---|
| `0x03004310` | settings struct: `[1]` game mode, `[8]` CO effects enabled, `[0x0D]` fog on, `[0x2C]` weather (0..2) | RT for 8, 0x0D, 0x2C |
| `0x030036AC` (u16) | army whose turn it is | RT |
| `0x03004870` (u16) | "flood army": army the movement flood works for. Normally equal to the current army | RT |
| `0x030036A4` (s16 x, s16 y) | map cursor cell | RT |
| `0x030031B4` | pointer to key struct: `+0` held, `+4` newly pressed (u16, GBA key bits: A 1, B 2, SELECT 4, START 8, R `0x100`, L `0x200`) | RT |
| `0x030035EC` (u16) | cursor state: 0 idle, 1 unit selected, 4 action menu, 6 held-B range view (2, 3, 5, 7, 8 other) | RT for 0, 1, 4, 6 |
| `0x03004464` | pointer to the selected unit record (valid in state 1) | RT |
| `0x030041F8` (u8) | selected unit id | RT |
| `0x03003600` | **row pointer table**, 40 words (corrected; 20 was wrong): `plane + rowOffset[y]` of the current working plane. Used by more than 100 functions | RT |
| `0x030036C0` | flood work struct: `+0..+0x13` terrain costs, `+0x18` move points, `+0x1A` "units block" flag, `+0x1C..0x1F` army bits, `+0x20/+0x21` map width/height, `+0x22` blocking mask, `+0x24` queue A, `+0x59C` queue B (ends `0x030041D4`) | RT |
| `0x0300446C`, `0x03004300`, `0x03004224`, `0x0300443C` | flood queue counters / pointers | RT |
| `0x03000D8C` | function pointer to the flood (`0x0801CCD5`) | ST |
| `0x03004358` (u32) | frame counter | RT |
| `0x03001EF0` | palette shadow, `0x400` bytes (BG 0..15, then OBJ); copied to palette RAM by the game | RT |
| `0x02012B40` | BG0 tilemap buffer (range overlay), copied to VRAM `0x06007000` | RT |
| `0x03000071` | "range overlay shown" flag | ST |
| `0x030035E0`, `0x030047E0` | unit idle-animation tick counters (see section 11, timing) | RT |

### 4.6 ROM data tables

| Address | Content | Ev. |
|---|---|---|
| `0x08282FCC` | unit type table, stride `0x70`: `+0x0C` move points, `+0x0D` max ammo, `+0x0E` vision, `+0x10` min range, `+0x11` max range, `+0x12` max fuel, `+0x13` 1 = has a secondary weapon, `+0x14` class, `+0x18` cost/10 (u16), `+0x60` movement type (0 foot, 1 mech, 2 tread, 3 tires, 4 air, 5 ship, 6 lander) | RT (model built on these fields matches the game on 400+ random cases) |
| `0x08283ABC` | primary base damage, `u8[24][24]`, index `(attacker-1)*24 + (defender-1)` | RT via model + ST |
| `0x08283CFC` | secondary base damage, same layout | same |
| `0x08283F3C` | primary damage against a dived submarine, `u8[24]`, index `attacker-1` (only Cruiser 90 and Sub 55 non-zero) | ST |
| `0x08284980` | CO table, block `0x124` per CO: `0x24` header, then two `0x80` sub-blocks (power state 0 and 1): `+0x34` pointer[3] to movement cost tables (index = weather), `+0x40` pointer[25] per unit type to a modifier record (`+5` attack %, `+6` defence %, `+7` move bonus s8, `+9` range bonus s8). CO index = `army[0x1D]` if `settings[8] != 0`, else 1 | RT via model |
| `0x082844BC`, `0x08284548`, `0x082845D4` | movement cost tables `u8[7][20]` (movement type x terrain id), 255 = impassable; clear and two bad-weather variants (which of weather 1/2 is snow or rain was not determined and does not matter here). CO 3 maps weather 1 to the clear table, CO 4's power state uses `0x08284660..`, COs 10/11 use `0x08284804` | RT via model |
| `0x080A4A7A` | red overlay colour cycle (30 x u16); `0x080A4ABA` blue cycle. The game copies 15 colours starting at `((frame >> 2) % 15)` | ST, RT for red (prototype) |
| `0x08094E2C` | the constant content of BG palette 10 (16 colours) | RT |
| `0x080A4638` | overlay tile graphics (8 fade-in frames x `0x80` bytes), loaded to VRAM `0x06002E00` = tiles `0x170..0x173` | ST |

### 4.7 ROM functions

| Address | Name used here (AW2 / ketsuban) | Signature and notes | Ev. |
|---|---|---|---|
| `0x0801CCD4` | movement flood (`sub_801CCD4`) | `(x, y, unitType, movePoints, [sp] unitsBlock)`. Fills the working plane with `0xFF`, then writes costs. Reads terrain, the **visible** unit plane, the blocking mask of the flood army. Helpers `0x0801CEF0` (one step), `0x0801D01C` (fill plane), `0x0801D06C` (load cost row). Calls nothing else | RT |
| `0x0801D93C` | **GenerateUnitMovementMap** | `(unit*)`. `move = min(fuel, type.move + CO bonus)`, then calls the flood through `0x03000D8C` with `unitsBlock = 1`. Uses `0x03004870` for the cost table and blocking mask | RT |
| `0x0801D11C` | **SetWorkingMapPlane** | `(u8 *plane)`. Rebuilds the row table for that plane and stores width/height in the work struct | RT |
| `0x0801D01C` | FillMovementMap | `(u8 value)` over the working plane | RT |
| `0x0801D394` | MapMarkAdjacentToReach | `(0x40)`; the game's "tiles next to where it can stop" pass (not called by the hack, its rule is reproduced, see D4) | ST |
| `0x0801D78C` | PaintUnitAttackRange | `(x, y, unit*)` indirect ring (not called; rule reproduced) | ST |
| `0x080256E8` / `0x0802579C` | IsDirectFireUnitArmed / IsIndirectFireUnitArmed | `(unit*)` | ST |
| `0x08022BD0` | damage selection | source of rule D7 | ST |
| `0x08023524` (wrapper `0x0802385C`) | attack outcome | not used: writes battle structs | ST |
| `0x08025420` | AreUnitsOnSameTeam | `(idA, idB)` compares `army+0x26` | ST |
| `0x0802EF34` | cursor state dispatcher | jump table on `0x030035EC` | ST |
| `0x0802EFBC` | state 0 handler (map cursor idle) | key reads as listed in 2.1 | ST+RT |
| `0x0802F164` | **state 1 handler** (unit selected) | hook H1 lives here | RT |
| `0x0802F314` | state 6 handler (held B) | untouched | RT |
| `0x0802F61C` | B pressed in idle (`MapCursor_OnPressB`) | the game's own per-unit threat code path; model for this hack | ST |
| `0x0802EF00` | IsMapCursorSettled | `() -> u8` | RT |
| `0x080201AC` | **DrawRangeOverlayCellAt** | `(u16 x, u16 y)`: writes 4 tilemap entries for one cell from the row table. Callers: `0x08020380` (ShowRangeOverlay), `0x080217E4` (row redraw on scroll), `0x0802180C` (column redraw) and no others | RT |
| `0x08020354` | **ShowRangeOverlay** | `(x, y, mode)`: clears BG0, draws 16x11 cells, starts the palette proc (`mode` 0 blue, 1 red) | RT |
| `0x080203BC` | HideRangeOverlay | clears BG0, ends the proc | RT |
| `0x080118E4` | ClearBg0Tilemap | | RT |
| `0x080117D8` | SyncBg0 (request copy of the BG0 buffer to VRAM) | | RT |
| `0x08011348` | PalWrite | `(src, byteOffset, byteLen)`: copy into the palette shadow and schedule the upload | RT |
| `0x0803D854` | PlaySfx | `(id)` | RT |
| `0x0807B64C` | signed modulo (libgcc `__modsi3`) | `(a, b)` | RT |

### 4.8 Free space

- **ROM**: `0x083F7B80..0x083FFFFF` is `0xFF` fill, 33,920 bytes **[ST]**. The prototype uses 1,960 bytes of it. All `bl`
  hooks are within the +-4 MiB Thumb `bl` range of this area (all distances are below `0x3E0000`; `build.py` asserts it).
- **RAM**: `0x0203E000..0x0203FFFF` (8 KiB at the top of EWRAM).
  - Static: the highest EWRAM address in any code literal pool is `0x0203C800`; that buffer's data ends at `0x0203DFFF` in a
    battle dump and `0x0203E000..` is zero.
  - Runtime: filled with `0xA5` 40 frames after reset and found unchanged after the intro dialogue, mode menus, Vs. setup,
    battle start, a player move, a full CPU turn, and a battle animation (`test/scripts/ramfill_test.txt`,
    `ramfill_fight.txt`). **Not** exercised: Campaign, Field Training battles, Design Maps, War Room, Battle Maps shop, link
    modes, saving. The long suite repeats the fill test; step 8 adds the missing scenes.
  - The game does not clear this area after frame 40 of boot, so the hack must not assume zeroes (magic word, section 8).
- **CPU**: in cursor state 1 the main loop idles for about **190,000 of the 280,896 cycles of a frame** (profile over 60
  frames, two maps). The state 1 handler runs at about scanline 209; the frame's remaining work after it is about 20 lines.
  The sound mixer (IWRAM `0x03000900..0x03000CFF`, about 26,000 cycles per frame) runs from the VBlank interrupt: its time per
  frame is the same while logic frames are being dropped **[RT]**, so a late logic frame does not disturb the music.

---------------------------------------------------------------------------------------------------------------------

## 5. Architecture

```
            original code                                   new code at 0x083F7B80 (free ROM)
 state-1 handler 0x0802F164
   ... bl IsMapCursorSettled  --H1-->  ThreatTick()         R toggle, one time slice of the computation,
                                         returns IsMapCursorSettled()   redraw when finished, palette 10 animation
 ShowRangeOverlay 0x08020354
   bl ClearBg0Tilemap         --H3-->  Threat_OnShowRange() mask invalid, restart; then ClearBg0Tilemap()
 HideRangeOverlay 0x080203BC
   bl ClearBg0Tilemap         --H4-->  Threat_OnHideRange() mask invalid, give palette 10 back; then ClearBg0Tilemap()
 row / column redraw on scroll
   bl DrawRangeOverlayCellAt  --H2-->  DrawCellHook (asm)   T.active == 0: jump to the untouched original
        (0x080217E4, 0x0802180C)                            else: C replacement that knows the threat mask
```

Design points that must be kept:

1. **Only `bl` operands are patched** (5 sites, 20 bytes). No original function is moved or overwritten; the original
   `DrawRangeOverlayCellAt` stays intact and is still used by `ShowRangeOverlay`.
2. **`ShowRangeOverlay` is deliberately not slowed down.** An earlier prototype replaced `DrawRangeOverlayCellAt` at its
   entry; the extra ~8,000 cycles on the frame of a unit selection (which already contains a movement flood and sits at the
   edge of the frame budget) shifted the game's unit-animation counter by one tick. With the call-site design the
   vanilla-equivalence test is bit-exact. At the time `ShowRangeOverlay` draws, the mask is always invalid (H3 runs first), so
   it never needs to draw threat tiles; they are drawn later by `ThreatTick`'s own redraw and by the scroll hooks.
3. **The game's flood is reused**, called through `GenerateUnitMovementMap(enemyUnit)` after `SetWorkingMapPlane(scratch)`
   and `floodArmy = enemy army`. That is exactly what the game does when the player holds B on an enemy unit
   (`0x0802F6B0..0x0802F6E4`), so fuel, weather, CO movement bonus, CO power and blocking are the game's own.
4. **Everything shared is put back before returning to the game, every frame**: the 20 row-table words, work struct bytes
   `+0x20/+0x21`, `0x03004870`, and the one byte of the visible unit plane that is zeroed for D1.
5. Language: C compiled with `arm-none-eabi-gcc -mthumb -mcpu=arm7tdmi -Os -ffreestanding -fno-builtin -nostdlib -mlong-calls`
   plus one small assembly trampoline. No libgcc (no `/` or `%` on variables: use shifts, the multiply trick shown in the
   prototype, or the game's `__modsi3` at `0x0807B64C`). No `.data`/`.bss`: all state lives in the fixed RAM struct.

---------------------------------------------------------------------------------------------------------------------

## 6. Hooks (exact bytes)

`bl` encoding (Thumb, little-endian halfwords): `off = target - (site + 4)`; first halfword `0xF000 | ((off >> 12) & 0x7FF)`,
second `0xF800 | ((off >> 1) & 0x7FF)`. The build script must assert the original bytes before patching.

| Id | Site | Original instruction | Original bytes | New instruction |
|---|---|---|---|---|
| H1 | `0x0802F1BA` | `bl 0x0802EF00` (IsMapCursorSettled), inside the state 1 handler, right after `bl 0x0803B324` | `FF F7 A1 FE` | `bl ThreatTick` |
| H2a | `0x080217E4` | `bl 0x080201AC` in RedrawRangeOverlayRow (`0x080217D0`) | `FE F7 E2 FC` | `bl DrawCellHook` |
| H2b | `0x0802180C` | `bl 0x080201AC` in RedrawRangeOverlayColumn (`0x080217F8`) | `FE F7 CE FC` | `bl DrawCellHook` |
| H3 | `0x0802035A` | `bl 0x080118E4` (ClearBg0Tilemap), first call in ShowRangeOverlay | `F1 F7 C3 FA` | `bl Threat_OnShowRange` |
| H4 | `0x080203BE` | `bl 0x080118E4`, first call in HideRangeOverlay | `F1 F7 91 FA` | `bl Threat_OnHideRange` |

Contracts:

- **H1 `u8 ThreatTick(void)`**: must return exactly what `IsMapCursorSettled()` returns (call it last). The caller tests the
  result with `lsls r0,#24; cmp r0,#0`. Runs every frame while the cursor state is 1, before the handler looks at A and B.
- **H2 `DrawCellHook`** (assembly, `r0 = x`, `r1 = y`, `lr` = caller; `r2`, `r3` free):
  ```
  ldr  r2, =0x0203E000
  ldrb r3, [r2, #8]        @ T.active
  cmp  r3, #0
  bne  1f
  ldr  r3, =0x080201AD     @ original, untouched
  bx   r3
  1: ldr r3, =DrawRangeOverlayCellAt_C
  bx   r3
  ```
  `T.active` may hold garbage before the first initialisation; then the C path runs, which initialises the struct and draws
  the vanilla result. That is correct, only slower.
- **H3 / H4** `void f(void)`: do the bookkeeping, then call `ClearBg0Tilemap()` (the instruction they replace). The callers
  have already saved what they need (H3: `r7` = mode, set before the call; H4: nothing).
- No hook may touch `r4..r11` beyond normal AAPCS callee-save behaviour (plain C functions satisfy this).

---------------------------------------------------------------------------------------------------------------------

## 7. Build

Files to create (step 1): `src/threat.c`, `src/hooks.s`, `src/config.h`, `src/link.ld`, `build.py`, output in `out/`.

`link.ld`:
```
SECTIONS {
  . = 0x083F7B80;
  .text : { *(.text.entry) *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.comment) *(.ARM.attributes) *(.note*) }
}
SetWorkingMapPlane      = 0x0801D11D;
GenerateUnitMovementMap = 0x0801D93D;
IsMapCursorSettled      = 0x0802EF01;
ClearBg0Tilemap         = 0x080118E5;
SyncBg0                 = 0x080117D9;
PalWrite                = 0x08011349;
PlaySfx                 = 0x0803D855;
GameMod                 = 0x0807B64D;
```

`build.py` (Python 3, no third-party modules) must:
1. Check `base.gba` SHA-1 = `d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65`; stop otherwise.
2. Compile and link (`arm-none-eabi-gcc` flags in section 5, `arm-none-eabi-as -mcpu=arm7tdmi`, `arm-none-eabi-ld -T link.ld`),
   `objcopy -O binary`. Fail if the link needs any libgcc symbol or produces `.data`/`.bss`.
3. Assert the code fits (`0x083F7B80 + len <= 0x08400000`) and that the destination bytes are all `0xFF`.
4. Read symbol addresses with `arm-none-eabi-nm`; patch H1..H4 after asserting the original bytes of section 6.
5. Assert that the patched ROM differs from the base **only** at the five 4-byte sites and inside `0x003F7B80..` (file offsets).
6. Write `out/aw1-qol-v0.1-threat-range.gba`, then `python3 tools/mkpatch.py base.gba out/...gba out/aw1-qol-v0.1-threat-range`
   (writes `.ips` and `.bps` and re-applies both as a self-check). Print the base CRC32/MD5/SHA-1 and the output SHA-1.

`proto/build.py` already does 2, 3 (partly), 4; use it as the starting point.

---------------------------------------------------------------------------------------------------------------------

## 8. RAM layout (fixed addresses; the test kit depends on them)

`struct Threat` at `0x0203E000` (EWRAM, little-endian):

| Off | Type | Name | Meaning |
|---|---|---|---|
| `0x00` | u32 | magic | `0x31524854` ("THR1"). Anything else: zero bytes `0x04..0x13`, then store the magic. Checked at the start of H1, H3, H4 and the C draw path |
| `0x04` | u8 | pref | threat view on (1) / off (0) |
| `0x05` | u8 | valid | mask is complete for the current selection |
| `0x06` | u8 | shown | overlay has been redrawn with the current mask |
| `0x07` | u8 | palDirty | BG palette 10 in the shadow currently holds the hack's colours |
| `0x08` | u8 | active | `pref && valid`; the only byte the assembly fast path reads. **Offset 8 is part of the H2 contract** |
| `0x09` | u8[3] | pad | zero |
| `0x0C` | u16 | nUnits | diagnostic: visible enemy units examined in the last computation |
| `0x0E` | u16 | nFloods | diagnostic: movement floods run |
| `0x10` | u16 | cur | next unit id to examine; 0 = computation not started |
| `0x12` | u16 | frames | diagnostic: frames (slices) the last computation took |
| `0x14` | u8[600] | **mask** | 1 = threatened; index `y*width + x` (same index as the map planes). `smoke.py`, `fuzz_diff.py` read it at `0x0203E014` |
| `0x26C` | u8[`0x260`] | scratch | movement plane for enemy floods (608 bytes) |
| `0x4CC` | | end | `0x0203E4CC`; the rest up to `0x0203FFFF` stays free (kept for the rewind feature) |

Why 608 bytes of scratch are enough: the flood only **writes** cells that passed its bounds check against the width/height
stored by `SetWorkingMapPlane` (`0x0801CFA8..0x0801CFBE`), and row pointers are `scratch + y*width`, so the highest write is
`scratch + 599`. It does *read* through row pointers of out-of-range rows before the bounds check; those are reads of stale
pointers and harmless (the original game does the same).

Game memory the hack writes, and how it is put back:

| What | When | Restored |
|---|---|---|
| row table `0x03003600..0x0300364F` | `SetWorkingMapPlane(scratch)` each slice | same slice, verbatim copy of the 20 saved words |
| work struct `+0x20`, `+0x21` | same call | same slice, saved bytes |
| `0x03004870` flood army | before each flood | same slice, saved value |
| one byte of `map+0x12` (selected unit's cell) for D1 | start of each slice | end of the same slice, saved byte |
| flood work struct `0x030036C0..0x030041D3` and the four flood globals | by the game's flood | **not restored, proven private**: the only code that references `0x08285A30`, `0x0300446C`, `0x03004300`, `0x03004224`, `0x0300443C` is the flood itself (`0x0801CCD4..0x0801D130`) and `SetWorkingMapPlane`, and every flood re-initialises all of it on entry [ST, full literal search of the disassembly] |
| BG0 tilemap buffer `0x02012B40` | redraw | owned by the overlay; cleared by the game's Show/Hide |
| palette shadow BG palette 10 (`0x03001EF0 + 0x140`, 32 bytes) | every frame while threat tiles are shown | `PalWrite(0x08094E2C, 0x140, 0x20)` when the view is switched off or the overlay is hidden, only if `palDirty` |

Measured **[RT]**: with the beep disabled, the complete RAM of a run that pressed R differs from a control run only in the
struct, the BG0 buffer, palette 10 in the shadow, the flood work area and globals listed above, and dead stack. With the beep,
sound-engine state (`0x0300060C..0x03000649`, `0x030063B0..0x030063D2`) differs as well.

---------------------------------------------------------------------------------------------------------------------

## 9. Algorithm

Names: `S` = selected unit (`*(u8**)0x03004464`), `E` = an enemy unit, `T` = the struct of section 8,
`vis` = `gMap + 0x12`, `rowOff` = `(u16*)(gMap + 0x4682)`, `W`, `H` = map size, `UT(t)` = `0x08282FCC + t*0x70`.

### 9.1 Helpers

```
comod(E, army):                       # CO modifier record of E's type
    a   = armies + army*0x68
    off = E.type*4 + a[0x1E]*128 + (settings[8] ? a[0x1D]*0x124 : 0x124)
    return *(u8**)(0x08284980 + 0x40 + off)

can_damage(E, S, indirect):           # rule D7
    ammo = (u16 at E+4 >> 7) & 15
    idx  = (E.type-1)*24 + (S.type-1)
    pri  = (S.flags & 0x20) ? DIVE[E.type-1] : PRI[idx]
    if indirect: return ammo != 0 and pri != 0
    if SEC[idx] != 0: return true
    return UT(E.type)[0x10] == 1 and ammo != 0 and pri != 0

unit_move(E, army):                   # same formula as 0x0801D93C, used only for the time estimate and the scan box
    m = UT(E.type)[0x0C] + (s8)comod(E, army)[7];  fuel = E[6] & 0x7F
    return fuel < m ? fuel : m

elapsed(start) = (VCOUNT - start) mod 228          # VCOUNT = u16 at 0x04000006
est_lines(mv)  = 10 + (2*mv*mv + 2*mv + 1)         # one scanline (1232 cycles) per cell of the move diamond
```

### 9.2 One time slice (called once per frame from `ThreatTick` while `pref && !valid`)

```
compute_slice() -> done:
    start = VCOUNT; done_any = false
    sid   = id of S;  sarmy = (sid >> 6) + 1;  steam = armies[sarmy].team;  scell = rowOff[S.y] + S.x
    if T.cur == 0:  clear mask[0..599];  nUnits = nFloods = 0;  T.cur = 1
    save rowTable[0..19], work[0x20], work[0x21], floodArmy, sbyte = vis[scell]
    if !THREAT_SELF_BLOCKS: vis[scell] = 0                                    # D1
    SetWorkingMapPlane(T.scratch)
    for ( ; T.cur < 256; T.cur++):
        id = T.cur; army = (id >> 6) + 1; slot = id & 63; E = gUnits + id*12
        if slot == 0 or slot > 50: continue
        if armies[army].team == steam: T.cur |= 63; continue                 # skip the rest of a friendly army (D3)
        if E.type == 0: continue
        if E.x >= W or E.y >= H: continue
        if vis[rowOff[E.y] + E.x] != id: continue                            # hidden, loaded, dead (D5, D6)
        maxr = UT(E.type)[0x11]; minr = UT(E.type)[0x10]
        if maxr > 1: maxr += (s8)comod(E, army)[9]
        if maxr > 1:                                                         # indirect (D9)
            nUnits++
            if can_damage(E, S, indirect=true):
                for every cell (x, y) on the map with minr <= |x-E.x| + |y-E.y| <= maxr: mask[rowOff[y]+x] = 1
        else:                                                                # direct
            if !can_damage(E, S, indirect=false): nUnits++; continue
            mv = unit_move(E, army)
            if done_any and elapsed(start) + est_lines(mv) > BUDGET_LINES: break      # resume with this unit next frame
            nUnits++; floodArmy = army
            GenerateUnitMovementMap(E); nFloods++; done_any = true
            for every cell c=(x, y) in the box [E.x-mv .. E.x+mv] x [E.y-mv .. E.y+mv] clipped to the map:
                if T.scratch[c] == 0xFF: continue                            # not reachable
                if !THREAT_STOP_ON_OCCUPIED and vis[c] != 0 and vis[c] != id: continue     # D4 (S's cell is 0 here: D1)
                mark the up to four orthogonal neighbours of c that are on the map: mask[n] = 1
        if elapsed(start) > BUDGET_LINES: T.cur++; break
    vis[scell] = sbyte;  floodArmy = saved;  restore rowTable, work[0x20], work[0x21]
    if T.cur >= 256: T.cur = 0; return true
    return false
```

`BUDGET_LINES = 120`. The first candidate of a slice is always processed (progress guarantee).
Note that the reachable test is `!= 0xFF`, not a signed compare: the flood stores costs as unsigned bytes.

### 9.3 `ThreatTick` (H1)

```
ThreatTick():
    ensure_init()
    if (newKeys & 0x0100):                         # R
        pref ^= 1; valid = 0; cur = 0; frames = 0; beep
        set_active()                                # active = pref && valid
        if !pref: restore_pal(); redraw()           # back to the plain blue range at once
    if pref && valid && !shown:   set_active(); redraw(); shown = 1          # on the frame AFTER the last slice
    else if pref && !valid:       frames++; shown = 0; if compute_slice(): valid = 1
    if pref && valid:             palDirty = 1; PalWrite(0x080A4A7A + 2*GameMod(frame >> 2, 15), 0x142, 0x1E)
    set_active()
    return IsMapCursorSettled()

redraw():       for y in 0..10, x in 0..15: DrawRangeOverlayCellAt_C(x + (scrollX >> 4), y + (scrollY >> 4));  SyncBg0()
restore_pal():  if palDirty: palDirty = 0; PalWrite(0x08094E2C, 0x140, 0x20)
```

The redraw is on its own frame because it costs about 46,000 cycles; putting it on the frame of the last flood caused one
dropped frame in the stress runs.

### 9.4 Cell drawing (C path of H2, also used by `redraw`)

```
DrawRangeOverlayCellAt_C(x, y):                    # x, y are u16 cell coordinates, exactly like the original
    ensure_init()
    p   = BG0BUF + ((x - camX) & 15)*2 + ((y - camY) & 15)*64          # u16 entries; the cell is p[0], p[1], p[32], p[33]
    inr = (s8)rowTable[y][x] >= 0                                       # original test, unchanged (reads may be off-map,
                                                                        #   exactly as in the original)
    th  = pref && valid && cursorState == 1 && x < W && y < H && mask[rowOff[y] + x]
    th && inr : p[0..]  = 0xA170, 0xA171, 0xA172, 0xA173               # palette 10
    th        : p[0]=0xA170, p[1]=0x0174, p[32]=0x0174, p[33]=0xA173   # checker (skip when THREAT_ONLY_IN_RANGE)
    inr       : 0x8170, 0x8171, 0x8172, 0x8173                          # original
    else      : 0x0174 x4                                               # original
```

### 9.5 H3 and H4

```
Threat_OnShowRange(): ensure_init(); valid = 0; cur = 0; frames = 0; active = 0; ClearBg0Tilemap()
Threat_OnHideRange(): ensure_init(); valid = 0; cur = 0; active = 0; restore_pal(); ClearBg0Tilemap()
```

`restore_pal()` must do nothing when `palDirty == 0`: an unconditional palette write on every hide queued an extra palette
upload, which changed the timing of the game's unit animation (found by `vanilla_equiv.sh`).

---------------------------------------------------------------------------------------------------------------------

## 10. Performance (all numbers measured with `tools/gbarun`, mGBA core, cycles at 16.78 MHz; 280,896 per frame)

Budget: about 190,000 idle cycles per frame in state 1 (4.8).

Cost of the pieces:

| Piece | Cycles |
|---|---|
| `ThreatTick` when nothing is to be done (view off) | 284 (the call it replaces costs 90, so +194 per frame in state 1) |
| H3 on each ShowRangeOverlay / H4 on each hide (view off) | +170 / +126 |
| `ThreatTick` while showing (palette write) | 1,340 |
| game flood, infantry or tank hemmed in by units | 22,000 to 40,000 |
| game flood, B Copter (6 move, 85 cells) | 79,752 |
| game flood, Fighter covering a whole 15x10 map | 112,896 |
| game flood, Fighter (9 move) in the open on 21x18 | up to about 270,000 (a full frame; the original game pays the same when the player selects that unit) |
| plane fill inside every flood | 34 per map cell (5,155 on 15x10; about 20,600 on 30x20) |
| full overlay redraw (176 cells, C) | about 46,500 |
| unpatched all-at-once computation, 8 units on 15x10 | 418,908 (1.5 frames): the reason for slicing |

Stress runs with the reference prototype (`test/stress.py`; one enemy type, full fuel and ammo, random positions).
"Dropped" = logic frames lost out of the first 300 after pressing R:

| Map | Enemy units | Frames until shown | Max cycles in one tick | Dropped |
|---|---|---|---|---|
| 15x10 | 50 Infantry | 13 | 133,149 | 0 |
| 15x10 | 50 Tanks | 44 | 78,600 | 0 |
| 15x10 | 50 Recons | 50 | 94,812 | 0 |
| 15x10 | 50 B Copters | 50 | 120,805 | 0 |
| 15x10 | 50 Bombers | 50 | 141,235 | 0 |
| 15x10 | 50 Fighters (target: B Copter) | 50 | 169,592 | 0 |
| 21x18 | 12 Tanks (ordinary game) | 10 | 104,130 | 0 |
| 21x18 | 2 armies x 50 Infantry | 29 | 143,729 | 0 |
| 21x18 | 2 armies x 50 Tanks | 83 | 111,525 | 0 |
| 21x18 | 2 armies x 50 Recons | 99 | 121,848 | 0 |
| 21x18 | 2 armies x 50 B Copters | 99 | 124,011 | 0 |
| 21x18 | 2 armies x 50 Bombers | 99 | 156,363 | 0 |
| 21x18 | 2 armies x 50 Fighters | 99 | 272,993 | 19 |

Reading: the cursor stays live the whole time; there is never a freeze. Ordinary positions finish in well under a quarter
second. The extreme case the task names (3 enemy armies x 50 units) is about 150 frames = 2.5 s until the tiles appear when
every unit needs its own frame. Only massed Fighters (9 move points in open sky) make single floods longer than a frame; then
the game logic runs at half speed while they are processed (about 1 in 5 frames lost in the run above), the music is not
affected (mixer time per frame unchanged while frames drop).

Not measured: a 30x20 map (no such Vs. map is unlocked on a fresh save). Expected difference to 21x18: about +9,000 cycles per
flood for the larger fill, and the same 181-cell worst case for 9 move points. Step 8 asks for this measurement.

If Andrew wants the Fighter case smoothed, the only real fix is an own, faster flood (the game's costs 750 to 1,500 cycles per
reachable cell). That is deliberately not part of v0.1: it would stop reusing the game's function.

---------------------------------------------------------------------------------------------------------------------

## 11. Failure and edge cases

| Case | Required behaviour |
|---|---|
| RAM at `0x0203E000` holds garbage (real hardware power-on, soft reset, other hack) | magic check zeroes the header; view starts off |
| Soft reset (A+B+START+SELECT) with the view on | magic survives, so the view stays on. Acceptable; documented |
| R pressed while the computation is running | restart from scratch or switch off; no stale tiles |
| A or B pressed while the computation is running | original handler runs in the same frame; Hide (H4) resets `cur`/`valid` |
| Action menu cancelled back to the movement range | game calls ShowRangeOverlay again (H3): mask recomputed, then shown [RT] |
| Camera scrolls while tiles are shown | rows/columns redrawn through H2 with the mask [RT on 21x18] |
| Held B on a unit (state 6), enemy turn, CPU, map scroll with the view on but no selection | `active == 0`: original drawing [RT for held B] |
| No visible enemy, or none can hurt the unit | empty mask, plain blue range, no palette write needed (harmless if done) |
| Selected unit is a dived submarine | dived table for the primary weapon [smoke S8] |
| Enemy with 0 primary ammo | secondary weapon only [smoke S5]; indirect unit with 0 ammo: no ring |
| Enemy with 0 fuel | threatens only its 4 neighbours [smoke S7] |
| Unit on the visible plane whose record is empty, or coordinates outside the map (corrupt data) | skipped by the type/coordinate checks |
| Map smaller than the screen | cells outside the map: `th` is false because of the `x < W && y < H` test |
| Fog of War | only units on the visible plane are used; fog run shows 0 units examined [RT] |
| More than one enemy army, allies | team byte decides [RT, 3 players with 1+2 allied] |
| Timing | With the view off the hack adds 194 cycles per frame in state 1, 170 on each range display and 126 on each hide (measured). The game's unit idle animation counter (`0x030035E0`) depends on whether a frame's VRAM upload queue was flushed in time, so in principle any added cycle can shift that purely visual counter by a tick. The test replay is bit-identical; this is noted so nobody is surprised if another replay is not |
| Link play | untested (no link in the harness). The hack sends nothing, reads no link state, and changes no game data; the only possible effect is frame timing on the local console |

---------------------------------------------------------------------------------------------------------------------

## 12. Implementation steps (do them in order; each has an acceptance check)

Work only in `/home/claude/aw1`. Do not modify `base.gba`, `ref/`, or `/home/claude/aw1hex`. Update `PROGRESS.md` after each
step.

1. **Reproduce the reference build.** Copy `proto/threat.c`, `proto/hooks.s`, `proto/link.ld`, `proto/build.py` to `src/` and
   the project root as described in section 7; adjust paths; output to `out/`.
   *Accept:* output SHA-1 = `87649022c041aa634b7fb7e107202fa2f6fd41f9` (identical to `proto/aw1_threat_proto.gba`), and
   `test/make_states.sh && python3 test/smoke.py out/<rom>` prints `SMOKE ALL PASS`.
2. **Harden `build.py`** to the full list in section 7 (base SHA-1 check, original-byte asserts, "only these bytes differ"
   assert, no libgcc, patches via `tools/mkpatch.py`).
   *Accept:* running it on `base_rev1.gba` fails with a clear message; `out/*.ips` and `out/*.bps` exist and the tool's
   self-check prints OK; changing one expected original byte in the script makes it fail.
3. **Introduce `src/config.h`** with `THREAT_SELF_BLOCKS 0`, `THREAT_STOP_ON_OCCUPIED 0`, `THREAT_ONLY_IN_RANGE 0`,
   `THREAT_DEFAULT_ON 0`, `THREAT_BEEP 1`, `BUDGET_LINES 120`, and replace the magic numbers in `threat.c` by named constants
   taken from section 4 (one header `aw1.h`). Keep the struct layout of section 8 byte for byte.
   *Accept:* with default config the output SHA-1 may change, but `smoke.py`, `vanilla_equiv.sh` and
   `WAIT=200 python3 test/fuzz_diff.py out/<rom> 0x0203E014 300 1` all pass.
4. **Decision switches.** Implement D1 and D4 alternatives and D10, D11, D13 behind the constants.
   *Accept:* build with `THREAT_SELF_BLOCKS 1` and run the fuzz with the model option changed the same way
   (`DEFAULT['self_blocks']=True` in `threat_model.py`, temporarily): passes. Same for `THREAT_STOP_ON_OCCUPIED 1` /
   `stop_on_occupied`. Restore the defaults afterwards and re-run step 3's checks.
5. **Review the hooks against section 6** by disassembling the output (`arm-none-eabi-objdump -D -b binary -marm
   -Mforce-thumb --adjust-vma=0x08000000 --start-address=...`) at the five sites and at `DrawCellHook`.
   *Accept:* each site shows a `bl` to the right symbol; `DrawCellHook` reads offset 8 of `0x0203E000`; nothing else in
   `0x08000000..0x083F7B7F` differs from the base.
6. **Robustness.** Confirm the garbage-RAM case: `python3 test/go.py near1 - "wait 5; fill 0x0203E000 0x600 0xA5; wait 5;
   tap R; wait 60; peek32 0x0203E000; peek32 0x0203E004" --rom out/<rom>`.
   *Accept:* `peek32 0x0203E000` reads `31524854`; the three low bytes of `peek32 0x0203E004` are `01 01 01` (pref, valid,
   shown); the screenshot shows threat tiles (no crash, no stray tiles before R).
7. **Visual tuning** (optional but recommended): replace the red cycle source by an own 30-entry table in `.rodata` if the
   reachable-and-threatened tiles are not distinct enough from blue on grass, road, sea, and under fog. Keep 15 colours written
   at palette offset `0x142`.
   *Accept:* contact sheet (`go.py ... shot`) of `near1` and `pyr_scn` with the view on, on at least plain, road, river/sea
   and mountain tiles; the three tile classes of 2.2 are distinguishable at 1x scale. Attach the sheet to the hand-over.
8. **Long suite and missing coverage.** Run `test/long_suite.sh out/<rom>` (it is also what Andrew runs locally).
   Add to the suite, using new states made the same way as `make_states.sh` does: (a) a 30x20 or the largest available map
   for `stress.py`; (b) the RAM-fill test on the unpatched ROM through a save from the map menu, a Field Training battle, and
   a CO power activation; (c) a soak run on a fog map with the view on.
   *Accept:* `LONG SUITE: ALL PASS`; every `checkfill` line says `0 changed`; stress lines show `valid=01`; dropped frames only
   in Fighter/Bomber rows. If the fill test fails in any scene, stop and report: the RAM block must move.
9. **Optional, only if asked: hover view.** In cursor state 6 (handler `0x0802F314`, entered by holding B on a unit) nothing
   but "B still held" is read. A second hook on its `bl 0x08020CE8` could switch the display to the threat mask for the unit
   under the cursor when R is pressed while B is held on an own unit. Not specified further here; needs its own decision on
   unarmed units (B on them currently only plays the buzzer `0x68`).
10. **Hand-over package**: `out/` (ROM for testing, IPS, BPS with base hashes), `src/`, `build.py`, the test kit, updated
    `PROGRESS.md`, and a note of anything that deviates from this spec.

---------------------------------------------------------------------------------------------------------------------

## 13. Reference prototype (non-normative, but it works)

`/home/claude/aw1/proto/`: `threat.c` (about 190 lines), `hooks.s`, `link.ld`, `build.py`, output `aw1_threat_proto.gba`
(SHA-1 `87649022c041aa634b7fb7e107202fa2f6fd41f9`, 1,960 bytes of new code). It implements sections 6, 8, 9 with the default
decisions and passed, at the time of writing:

- `test/smoke.py`: 9/9;
- `test/fuzz_diff.py`: 0 differences in more than 400 random scenarios across both maps (enemy types, positions, ammo, fuel,
  CO 1..11, power state, weather 0..2, hidden units, selected unit type, dived flag);
- `test/vanilla_equiv.sh`: RAM and final frame identical to the unpatched game after menus, a player turn and a CPU turn;
- `test/soak.py`: 1,500 random inputs on three states without an invariant violation;
- a shortened `test/long_suite.sh`: ALL PASS.

Known shortcuts in the prototype that the final code should clean up: constants are inline; no `config.h`; the decision
switches of step 4 are missing; `build.py` lacks the SHA-1 and "only these bytes differ" checks.

---------------------------------------------------------------------------------------------------------------------

## 14. Test plan

Harness: `tools/gbarun` (libmgba), states and tools in `test/` (see `test/README.md`). The oracle is
`test/threat_model.py`, an independent Python implementation of section 9 that works from RAM dumps and ROM tables
(Dijkstra instead of the game's flood). It has been checked against the game's own flood through the prototype, so a mismatch
between a new build and the model is a bug in the build unless a decision was changed on purpose.

### 14.1 Quick smoke tests (about 30 s, run after every build)

```
test/make_states.sh                      # once
python3 test/smoke.py out/<rom>          # 9 scenarios + invariants
test/vanilla_equiv.sh out/<rom>          # must print VANILLA-EQUIVALENT: OK
WAIT=200 python3 test/fuzz_diff.py out/<rom> 0x0203E014 60 1
```

Scenarios in `smoke.py` (`#` = threatened; coordinates are x across, y down, origin top-left; all on Brace Range 15x10 from
state `near1` unless noted; the selected unit is the infantry at (1,6), its type is poked where stated):

**S1 `near1`**, stock position: Blue Moon in the north-east plus an infantry at (4,5) and a tank at (5,7).
```
..........#####
..........#####
.......#.######
...##.#########
..#############
..#######.#####
...############
....###########
.....##########
.....##########
```
Note (1,6), the unit's own tile, is not marked: all four neighbours are occupied by friendly units, so no enemy can stand
next to it.

**S2 `pyr_scn`** (Pyramid Cape 21x18; armies 1 and 2 allied; enemy army 3: tanks (10,9), (12,10), artillery (10,7),
B Copter (14,6); the allied tank at (9,9) must not add anything):
```
.............###.....
............#####....
..........########...
.........##########..
........############.
.......##############
.......##############
......###############
.....###############.
.....##############..
....################.
.....##############..
......##.....#####...
.............####....
.............###.....
..............#......
.....................
.....................
```

**S3**: selected unit poked to B Copter. Enemies: Anti-Air (6,4), Artillery (10,5), Infantry (12,8), Fighter (13,1),
Mech with 0 ammo (9,1). The artillery adds nothing (it cannot hit a copter); the others do.
```
...############
..#############
.##############
..#############
...#.##########
......#########
.....##########
.....##########
......#########
.......########
```

**S4**: same enemies, selected unit is the infantry. Now the artillery ring (distance 2..2, Max's range penalty) counts and
the Fighter does not.
```
...#########...
..###########..
.###########...
..#########....
...#.#####.#...
......###..###.
.....##########
.....##########
......#########
.......########
```

**S5**: Artillery (6,5) with 0 ammo, Tank (10,2) with 0 ammo, APC (12,8), Lander (13,5). Only the tank's machine gun counts.
```
..........#####
..........#####
.........######
..........#####
..........#####
...........####
...............
...............
...............
...............
```

**S6**: Tank (5,5) present only on the true unit plane (stands for fogged, dived, loaded); Infantry (12,2) visible. Only the
infantry counts.
```
..........#####
..........#####
.........######
..........#####
..........#####
...........###.
...............
...............
...............
...............
```

**S7**: Tank (6,2) with fuel 0; Tank (11,7) with fuel 2.
```
...............
......#........
.....#.#.......
......#........
...............
...........##..
.........#####.
........#######
.........#####.
..........###..
```

**S8**: selected unit poked to a dived Submarine (type 24, flag `0x20`). Cruiser (6,5) and Sub (11,5) threaten it (they stand
on land in this staged scene and cannot move, so only their neighbours are marked); Battleship (8,1) and Bomber (12,8) do not.
```
...............
...............
...............
...............
......#....#...
.....#.#..#.#..
......#....#...
...............
...............
...............
```

**S9**: Max's Artillery at (7,4): ring at distance exactly 2.
```
...............
...............
.......#.......
......#.#......
.....#...#.....
......#.#......
.......#.......
...............
...............
...............
```

Invariants checked in every smoke scenario after the computation: both unit planes and all unit records unchanged; row table
equals `map+0x2852 + y*W`; flood army equals current army; `valid == 1`; after B: palette-10 shadow equals ROM `0x08094E2C`
and the cursor state is 0.

Manual look (once per build, 2 minutes): `python3 test/go.py pyr_scn - "wait 10; shot; tap R; wait 30; shot; taps DOWN 2;
wait 20; shot; taps RIGHT 12; wait 30; shot; tap B; wait 40; shot; hold B 40; shot" --rom out/<rom>` and open `/tmp/s.png`:
blue range, then pink reachable tiles and a red checker, both still correct after the camera scrolled, plain map after B, and
the normal red attack range while B is held.

### 14.2 Long suite (Andrew runs it locally; 15 to 30 minutes)

`test/long_suite.sh out/<rom> [FUZZ_N=3000] [SOAK_STEPS=20000]`, log in `test/long_suite.log`. Needs Linux or WSL with
`libmgba-dev`, `gcc`, `python3`, `python3-pil`; build the runner once with `gcc -O2 -o tools/gbarun tools/gbarun.c -lmgba`.
Contents: state rebuild from cold boot; vanilla equivalence; smoke; 3,000 fuzz cases on each map (two enemy armies on the
larger one); the stress matrix of section 10; five soak runs of 20,000 random inputs (fog off, fog on, 3-player map) with
liveness and invariant checks; the RAM-fill checks on the unpatched ROM. Last line must be `LONG SUITE: ALL PASS`.

Not automated, for Andrew's playtest checklist: a Campaign mission with the view on for a whole turn; a CO power turn
(enemy power active while you look); snow and rain; a naval map with dived submarines next to and away from your units; a
save and reload with the view on; Field Training lesson 1 still plays normally.

---------------------------------------------------------------------------------------------------------------------

## 15. Risks and open questions

1. **Free RAM is proven only for the scenes listed in 4.8.** If some untested mode (Design Maps editor, link, credits) uses
   `0x0203E000..`, the hack would corrupt it or be corrupted. Mitigation: step 8 widens the fill test; the block can be moved
   by changing one constant (and the address in `hooks.s` and the test kit).
2. **Fighter-heavy enemy armies halve the logic frame rate** while the view is computed (section 10). Music is unaffected.
   Open for Andrew: accept, or invest in an own flood later.
3. **Timing sensitivity of a cosmetic counter** (section 11). Not a gameplay risk; mentioned for reviewers.
4. **Link play and real hardware are untested.** The emulator is mGBA; the cycle numbers are emulator numbers.
5. **Rev 1 is unsupported**; every address differs.
6. **Colours** are a first choice; whether pink-on-cyan is clear enough for Andrew is a taste question (step 7).
7. **BPS/IPS writer** (`tools/mkpatch.py`) is checked only by its own applier. Before release, apply the patches with an
   independent tool (Flips, or an online patcher) and compare SHA-1.
8. **Sticky view survives a soft reset** (not a power cycle). Harmless, but it is state the player did not set in that session.
9. **D4 under-estimates** when enemy units could clear a tile for each other; D1 slightly over-estimates on the unit's own
   tile in choke points. Both are one constant away; Andrew decides after playing.
10. Open: should the tick sound be different for on and off? Should the view switch itself off at the start of each turn?

---------------------------------------------------------------------------------------------------------------------

## 16. Notes for the later turn-rewind version (found on the way, nothing verified beyond what is stated)

**Superseded:** turn rewind is designed in `SPEC-v0.2.md`. The notes below on the RNG and free RAM are out of date.

- State that defines a battle and would have to be snapshotted: `gMap` (`0x020157F8`, `0x473C` bytes, of which the planes at
  `+0x12`, `+0x51A`, `+0xA22`, `+0x1432`, `+0x193A`, `+0x1E42`, `+0x234A` matter), `gUnits` (`0x02019F34`, `0xC00`), the army
  structs (`0x0201AB34`, `0x208`), the block at `0x0201AD3C`, the settings struct `0x03004310`, current army `0x030036AC`,
  plus RNG state (address not found; an LCG constant search found nothing).
- Free RAM known so far is only the 8 KiB at `0x0203E000` (this hack uses `0x4CC` of it). One snapshot of units + armies +
  terrain/owner + unit planes is roughly 3 + 0.5 + 0.6 + 1.2 = 5.3 KiB at 30x20, so at most one turn fits there. More turns
  need another home (larger zero regions seen in a battle dump: `0x0201FD9D..0x02028BC7`, `0x02028BC9..0x0202D31F`,
  `0x02008A36..0x02010273`; none of them tested for being unused).
- Save/suspend code: the game reads Flash (64 KiB, 16 sectors) through a 4 KiB buffer at `0x0202F000`; boot-time sector scan
  at `0x0801B2C0`; save-related routines reference `0x02030000` from `0x0801B468..0x0801B7AE`. The map menu has a "Save" entry
  in Vs. Mode (SELECT or A on empty terrain). `ref/sp00nznet_advancewars/docs/architecture.md` has the Flash notes (Rev 1).
- The cursor state dispatcher (`0x0802EF34`) and the idle handler's key reads (section 2.1) show where a rewind command would
  have to live: there is no free button in the idle state, so it would go into the map menu.
