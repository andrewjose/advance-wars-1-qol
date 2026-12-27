# Threat range, deep technical

Target: Advance Wars (USA) Rev 0, SHA-1 `d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65`. The full address map, structures, pseudocode and measurements are in `../spec/SPEC-v0.1.md`. This page covers what differs from the spec and what you need to reproduce the build.

## Hooks (all `bl` operand patches)
| Site | Was | Now |
|---|---|---|
| `0x0802F1BA` | `bl 0x0802EF00` IsMapCursorSettled, in the unit-selected handler | `ThreatTick` |
| `0x080217E4` | `bl 0x080201AC` in the overlay row redraw | `DrawCellHook` |
| `0x0802180C` | `bl 0x080201AC` in the overlay column redraw | `DrawCellHook` |
| `0x0802035A` | `bl 0x080118E4` in ShowRangeOverlay | `Threat_OnShowRange` |
| `0x080203BE` | `bl 0x080118E4` in HideRangeOverlay | `Threat_OnHideRange` |

New code starts at `0x083F7B80` (33,920 bytes of `0xFF`). State lives at `0x0203E000`. The text `AW1QoL v0.1.1` (or an earlier version number) identifies a build.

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
