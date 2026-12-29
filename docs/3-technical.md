# Deep technical: threat range (v0.1) and turn rewind (v0.2)

Target: Advance Wars (USA) Rev 0, SHA-1 `d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65`. The full address map, structures, pseudocode and measurements are in `../spec/SPEC-v0.1.md`. This page covers what differs from the spec and what you need to reproduce the build.

## Hooks (all `bl` operand patches)
| Site | Was | Now |
|---|---|---|
| `0x0802F1BA` | `bl 0x0802EF00` IsMapCursorSettled, in the unit-selected handler | `ThreatTick` |
| `0x080217E4` | `bl 0x080201AC` in the overlay row redraw | `DrawCellHook` |
| `0x0802180C` | `bl 0x080201AC` in the overlay column redraw | `DrawCellHook` |
| `0x0802035A` | `bl 0x080118E4` in ShowRangeOverlay | `Threat_OnShowRange` |
| `0x080203BE` | `bl 0x080118E4` in HideRangeOverlay | `Threat_OnHideRange` |

These five are v0.1's; rewind adds two pointer patches (below). New code starts at `0x083F7B80` (33,920 bytes of `0xFF`). State lives at `0x0203E000`. The text `AW1QoL v0.2` (or an earlier version number) identifies a build.

## Shipped behaviour that differs from the spec
`src/config.h` holds every choice; `../review/REVIEW-v0.1.md` has the evidence. Spec sections 2.2 and 8 and decision D8 are superseded by this list.
- **Colours.** While tiles are shown, blend weights are 10/16 overlay and 10/16 map (original 6/16 and 16/16). Safe tiles use BG palette bank 11, threatened tiles bank 10. Bank 8 cannot be recoloured because the game's own animation rewrites it after our hook.
- **RAM structure** is longer, to hold the saved blend weights and bank 11.
- **Field Training.** Inactive when the mode byte `0x03004311` is 0 (Campaign 1, War Room 2, Vs 3). The lesson dialogue draws its arrow with bank 10 and would turn red.
- **CO power (D8).** `army+0x1E` counts as 0 for every army except the one whose turn it is. The game clears it at the start of the owner's next turn (`0x0801BFCA`), before that army moves. The byte is borrowed around the flood and restored.
- **Resupply.** An enemy that the game will refill at the start of its turn is evaluated with full ammo and fuel. Exact rule: `../test/README.md`. Only visible APCs count, so nothing leaks through fog.
- **Olaf's snow.** With three or four armies, enemies who move after the Olaf player's next turn has started are evaluated with the match's base weather (settings byte +0x2F).
- **Crashing units.** An air or sea unit that will run out of fuel and crash at the start of its turn is not refilled, but its tiles are still marked. Over-warns; candidate for v0.2 (skip the unit in `threat.c`, set `crash=True` in the model).
- **Random weather (open limit, unsafe direction).** Rain or snow lasts one round from the army's turn on which it began. No start-turn counter was found in RAM, so enemies who move after it ends are under-shown (example: 67 tiles marked, 81 real). Alternative: use the clear table for enemies whenever the weather is bad under this rule, which over-warns.
- **Enemy units.** The view also works on a selected enemy unit and then shows where your side could attack it.
- **Dived submarine.** Tiles are over-marked for a Cruiser or Sub that is not yet next to it. The game offers no Fire in that case. Safe side, kept.

## Map sizes (corrected in v0.2)
v0.1 and v0.1.1 assumed at most 30x20 cells and 20 rows. That is only the map editor's limit. Header of the packed map (`0x082873EC + id * 0x3C + 4`): width u16, height u16. 25 stock maps have more than 600 cells and 45 have more than 20 rows (`../review/map_sizes.py` lists them); the largest are Traitor River 46x28 (1288 cells, exactly the room in each map plane) and South Cape 32x39 (39 rows). The row pointer table at `0x03003600` has 40 entries.
- More than 20 rows: rows 20 and up kept pointing at the enemy's movement plane after the computation, so the selected unit could move to an enemy's reachable tiles.
- More than 600 cells: `mask` and `scratch` overlapped, false marks, writes past `gThreat`.
- Now `MAX_CELLS` is `0x508` and `ROW_TABLE_LEN` 40. `gThreat` is `0x0203E000..0x0203EA4F`.

## Build
`python3 build.py "<Advance Wars (USA).gba>"` with `gcc-arm-none-eabi` installed. It refuses any other ROM, checks the original bytes at each hook, checks that nothing else changed, and writes the ROM, IPS and BPS to `out/`.

## Dead ends
- Replacing the overlay cell drawer at its entry slowed the frame in which a unit is selected and shifted the unit animation counter `0x030035E0`. Hook the two scroll call sites instead.
- An unconditional palette restore in the hide hook had the same effect.
- Palette tuning alone could not separate red from blue on grass, because the blend is additive.

## RAM evidence for `0x0203E000..0x0203FFFF`
Filled with a pattern and unchanged through menus, Vs, Campaign mission 1, Field Training lesson 1, War Room, the map editor, CO powers, battle animations, saving and reloading, and a 30x20 battle with four armies. The one code path known to use the area is single-cartridge link play. It wipes all of EWRAM and replaces the running game, so the hack is no longer active there.

## Not tested
Real hardware, link play, later campaign missions and the credits.

Two flash-mirror routines at `0x0801B44C` and `0x0801B4CC` would sweep `0x02030000..0x0203FFFF`. Neither has a caller.

---

# Turn rewind (v0.2)

Design, full address tables and algorithm: `../spec/SPEC-v0.2.md` (sections 4 to 10). Code: `../src/rewind.c`.

## Hooks and data
| Name | Where | Was | Now |
|---|---|---|---|
| H5 | word at `0x08035034` (controller 1 case of the phase `0xA` jump table) | `0x0803504C` | `RewindTurnVeneer`, bit 0 clear (`mov pc, r0`) |
| H6 | word at `0x0802E620` | `0x0828B6A8` (map menu table) | the relocated table |
| T1 | free ROM after the code, 16-byte aligned | `0xFF` | 6 original entries, the new one at index `REWIND_MENU_POS`, the end entry |

H5 is passed once per real human turn start, once after Continue and once after each rewind, never otherwise.

## Game routines used
| Address | Routine |
|---|---|
| `0x08016074` | Pack(0): battle to a `0xF38`-byte blob at `0x0202D000` |
| `0x0801640C` | Unpack: blob to RAM, leaves phase `0x0300357C` = `0xA` |
| `0x080167F4` | Rebuild the battle screen (about 14 frames; draws random numbers; empties the callback list) |
| `0x08038198` | install the 16-slot per-frame callback list at `0x03000000` |
| `0x080195DC`, `0x080199F0`, `0x08021DCC`, `0x08019394`, `0x080351F4`, `0x0802E624` | close / remember / hide HUD / open menu, pause map animation, back to map menu |

Order of the restore: copy blob, Unpack, on design maps copy the tile plane (`gMap+0xA22`, `width*height` u16; other maps have the changed tiles in the blob), Rebuild, install callbacks, drop the threat mask. The next pass through H5 writes `blob+0xDA8` to the RNG state at `0x03001D30`.

## RAM
`struct Rewind` at `0x0203EA80`, `0x1408` bytes: magic `RWD1`, flags, snapshot day/army/mode/map, `uses[4]` at +`0x0C`, menu label at +`0x14`, blob at +`0x20`, tiles (design maps only, 600 cells) at +`0xF58`. Ends at `0x0203FE87`; `0x178` bytes of the block stay free.

The use counters are refilled on day 1 and when mode or map id differ from the last snapshot (another battle was continued). The soft reset (A+B+SELECT+START) does not clear this RAM.

## Luck
While a target is being chosen the damage routine at `0x0802330E` calls Random() every frame. The final damage uses the state at the moment of confirming, so it depends on how many frames the screen was open. The hack and the base ROM give identical results frame for frame.

## Cost of the turn-start hook
134,000 to 155,000 cycles on small maps, up to 324,000 (just over one frame of 280,896) on the largest: Pack unpacks the stock map to compare it.

## Settings (`../src/config.h`)
`REWIND_ENABLE`, `REWIND_USES` (1..9), `REWIND_USES_PER_ARMY`, `REWIND_CONFIRM`, `REWIND_MENU_POS` (0..6), `REWIND_LABEL`, `REWIND_ICON`, `REWIND_IN_TRAINING`. With `REWIND_ENABLE 0` the build is v0.1.1 plus the map-size fix. The `rw-ui` check assumes the default menu position; `rw_tests.py place` covers the others.

## The debug-load finding
The ROM has an unreferenced menu handler at `0x0802E0FC` that reads the suspend save from Flash and calls Unpack and Rebuild mid-battle. Wired to a menu entry (word `0x0828B73C` in a test ROM) it restores units, but leaves the callback list empty (palette cycles freeze, the CO meter turns magenta) and the RNG different. `../test/rw_debugload.py` reproduces this as a negative control.

## Dead ends and pitfalls
- The settings block is part of the blob, so the Visual option goes back with the turn.
- Comparing whole RAM after a rewind: about 28,000 bytes of scratch differ. Compare named regions (`../test/rw_cmp.py`).
- A hand-made list of RAM to copy: rejected, the suspend save is the game's own complete list.
- Menu labels longer than about 9 characters after the icon are clipped in the two-line menu (`Restart turn` lost a letter).
- Single-frame screen comparison cannot work: water, smoke and palette cycles each have their own phase. `rw_tests.py screen` compares the set of colours each pixel takes over 192 frames.
- After the first CO power of a session the original game draws the terrain panel 4 pixels higher, also on later turns. That is display state outside the save, so a rewind keeps it.
- The original's own Save and Continue does not give back the RNG state, script slots or `0x030031E0` unchanged; the Continue check allows what the base ROM itself changes.

## Where the rewind-unused hack differs from the base ROM
Named battle-state regions are equal. Other RAM differs only in the hack's block, the blob buffer, menu drawing buffers (one more line: including `0x03000E4E..50`, `0x03002F90..FAB`, `0x030030BE..C6`), animation counters, palette phase, sound buffer and stack. The list is `ALLOW` in `../test/rw_tests.py`.

## Not tested
Real hardware, other emulators, link play (the feature is off there, by the same flag that hides Save), campaign missions after the first.
