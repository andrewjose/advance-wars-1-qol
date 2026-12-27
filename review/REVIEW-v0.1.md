# Independent review: Advance Wars 1 QoL v0.1 (threat range)

Reviewed ROM: `out/aw1-qol-v0.1-threat-range.gba`, SHA-1 `b7027bcd24bddfe223ad9bde049ab26745ad44d7`.
All reviewer files are in `/home/claude/aw1/review/`. Commands below run from that folder.
Nothing in `src/ out/ spec/ proto/ test/ local-suite/` was changed. Test states were read from `test/states/` only.

## Verdict: APPROVE WITH FIXES

No blocker and no major defect found. Three minor items should be fixed or written into the player docs before release (M1 to M3).

## What was checked and passed

| # | Check | Result | Command |
|---|---|---|---|
| 1 | Rebuild from a private copy of `src/` + `build.py` | same SHA-1 `b7027bcd...`; IPS and BPS byte-identical to `out/` | `cd rebuild && python3 build.py` |
| 1 | ROM diff against base | exactly 5 runs of 4 bytes (`0x2035A, 0x203BE, 0x217E4, 0x2180C, 0x2F1BA`) + 2168 bytes at `0x3F7B80` (was all `0xFF`) | inline diff in the session; same result as build.py's own assert |
| 1 | Own IPS and BPS appliers (written from the format descriptions) | both give SHA-1 `b7027bcd...` | `python3 apply.py ../base.gba ../out/aw1-qol-v0.1-threat-range.bps` (and `.ips`) |
| 3 | Own rules model (`mymodel.py`: Dijkstra + team test, not the game's flood, not `test/threat_model.py`) vs the ROM | 950 random scenes, 0 mismatches (15x10 2 armies, 21x18 with allies, 30x20, 30x20 fog; all unit types, 0/1/full ammo, 0..full fuel, 3 weathers, COs 1..11, power 0/1, 15 % hidden units, sea/reef/shoal/port patches, dived subs) | `python3 fuzz_rv.py 400 2 near1; python3 fuzz_rv.py 250 3 pyr_scn; python3 fuzz_rv.py 150 4 big_sel; python3 fuzz_rv.py 150 5 big_fog_sel` (log `tmp/fuzz_rv.log`) |
| 3 | **Real game** (unpatched ROM, human vs human battle, P1 ends the turn, P2 really moves the enemy unit and picks Fire) | **140 cases: 134 agree (56 attacks really executed where the mask said threatened, 78 refusals where it said safe), 6 disagree, all the same cause (M1). Never an attack on a tile the mask called safe.** | `python3 realsuite.py` (log `tmp/realsuite.log`), harness `realgame.py` |
| 4 | Hidden-unit leak | 100 scenes, 396 hidden units: whole RAM block, BG0 tilemap and screenshot identical with the hidden units present or absent; frames to finish identical; cost 81 CPU cycles per hidden unit (5 microseconds, not observable). Blocking uses the visible plane only (`0x0801CF78`), so a blocked path cannot reveal a hidden unit. Real fog battle: 8 enemy units on the true plane, 0 on the visible plane, 0 examined | `python3 fogleak.py 40 1 near1; python3 fogleak.py 30 2 pyr_scn; python3 fogleak.py 30 3 big_fog_sel` |
| 5 | Vanilla equivalence, same inputs on base and patched: never used / used then off / left on through the CPU turn | all EWRAM below `0x0203E000`, all IWRAM, last frame and the 64 KiB save file written afterwards identical (only dead stack bytes differ in one run) | `python3 equiv.py bat_nofog` and the `near1` variant in the session |
| 2 | Exit paths (R off, B, A + Wait, menu shown, menu cancel twice, R+A, R+B, R five times, START/SELECT/L, Intel, Options, fog, 21x18 and 30x20 scroll; clear and both bad weathers) | palette shadow, hardware palette, BLDCNT/BLDALPHA, frame identical to base in all 29 runs | `python3 exits.py` |
| 2 | Soft reset with tiles shown, then a new battle | RAM identical to base at battle start (bank 11 is reloaded by `0x08019944` after the hide hook); preference stays on as the spec says | soft-reset script in the session |
| 2 | Garbage RAM | random bytes in the block before H1 / H3 / H4: frame and RAM identical to base, struct initialised | garbage script in the session |
| 2 | Hooks | H2 only uses r2/r3; callers keep their loop state in r4..r6. H1 returns `IsMapCursorSettled()`. C path equals the original cell drawer when the view is off | disassembly `0x080201AC`, `0x080217D0`, `0x0802F164` |
| 2 | Stack | flood runs 116 bytes deeper than in the game's own call (`sp 0x03007AD8` vs `0x03007B4C`); static IWRAM ends at `0x03006EB3` | `break 0x0801CEF0` on both ROMs |
| 2 | Interrupts | code run inside the IRQ handler (own tracer `gbarun2`, command `irqtrace`) never loads the row table, map pointer, flood army, palette shadow, blend shadows or BG0 buffer; palette and tilemap uploads are done by the main loop, so the borrowed row table and palettes cannot be seen half-changed | `./gbarun2 ROM -` with `irqtrace R 80 tmp/irq.txt` |
| 2 | Buffers | flood writes only cells that pass its width/height test (`0x0801CFA8`), fill loop is `y<H, x<W`: highest write is `scratch+599` of 608. Mask neighbours `c-w`/`c+w` verified by the fuzz on three map sizes | static + fuzz |
| 2 | CPU turn | the H1 site is never executed during the CPU's turn (0 hits in 900 frames) | `break 0x0802F1BA` after End |

## Findings

### M1 (MINOR, rules): a dived submarine is shown as threatened where the game refuses the attack
Evidence: 6 real-game cases. Dived sub (flag `0x20`) vs one enemy Cruiser or Sub that is not next to it at the start of the enemy turn: the mask marks every tile the enemy can reach a neighbour of, but the unpatched game offers no Fire (the sub is not on the enemy's visible plane until a unit stands next to it; moving next to it reveals it only after the move). With the enemy already adjacent the attack is offered and was executed (4 cases).
Reproduce: `python3 realsuite.py divedsub_vs_cruiser divedsub_vs_sub` (lines `BAD ... mask=1 real=none`).
Effect: over-warning only (safe side). It conflicts with "could actually hit" for this one unit state. Fix options: document it, or mark for a dived target only tiles adjacent to a visible enemy's current position plus tiles reachable when two enemy units can reach neighbours. The same over-warning exists under fog for tiles where the enemy could not see the unit; that cannot be known and should just be documented.

### M2 (MINOR, visual): Field Training dialogue arrow turns red while threat tiles are shown
Palette bank 10 is not unused in cursor state 1: the tutorial's dialogue window uses it for the "more" arrow. With the preference already on (it survives leaving a battle and a soft reset; R itself is filtered in the guided lesson), selecting the lesson unit shows the view and every "No, not there" dialogue then has a solid red arrow instead of the yellow one. Colours come back when the range is hidden.
Reproduce: Field Training lesson 1, after the unit is selected: `poke32 0x0203E000 0x31524854; poke32 0x0203E004 1`, close the dialogues, move the cursor up, press A. Screens `tmp/fysheet.png`, `tmp/fycrop.png` (top = patched, bottom = base); hardware palette banks 10 and 11 differ from base during the dialogue.
Fix options: switch the view off (or do not borrow) when the game mode is Field Training, or give the colours back whenever the state-1 handler has not run for a frame.

### M3 (MINOR, readability)
Judged at 1x and 2x on grass, forest, mountain, road, city, river, sea, shoal and fogged tiles (`tmp/view_1x.png`, `tmp/view2_2x.png`, `tmp/sea.png`, colour-blind simulation `tmp/view_cb_2x.png`, `tmp/view2_cb_2x.png`).
- Good: red vs blue on grass, forest, road, river; the checker is clear at 1x also on fogged tiles; under deuteranopia/protanopia simulation blue vs orange stay clearly apart (the checker on grass loses contrast but the pattern remains).
- Weak: safe in-range tiles on **sea** are blue on blue (air and naval units), much less visible than the vanilla highlight.
- Weak: the saturated overlay recolours **properties**: a red or neutral city under the blue overlay looks blue-owned, under red looks red-owned. Ownership cannot be read while the view is on.

### N1 (NOTE): the view also works when an ENEMY unit is selected
A on an enemy unit enters cursor state 1 (vanilla behaviour), R then marks where the player's and other visible armies' units could hit that enemy. No hidden information is used. Not in the spec ("one of the player's units"); decide whether to keep and document it. Screens `tmp/enA.png`, `tmp/enA2.png`.

### N2 (NOTE): RAM block evidence
- Agree with PROGRESS-test Part A for everything exercised; in my own base-ROM runs (CPU turn, save, attack, soft reset) the block stayed zero.
- The static sentence "no code literal above 0x0203C800" is true but incomplete: `0x0801B44C` and `0x0801B4CC` copy all 16 flash sectors through `0x02030000 + n*0x1000`, n = 0..15, which covers `0x0203E000..0x0203FFFF`. Their only callers are the wrappers `0x0803D2A0/2AC/2B8`, which have no `bl` and no pointer anywhere in the ROM (searched aligned and unaligned), so they look like dead debug code. Worth one line in the docs.
- The battle tile buffers are LZ77 data with fixed sizes `0x8000` + `0x6000` from `0x02030000`, ending exactly at `0x0203E000`; they cannot grow.
- Single-pak path: the copied image is a self-contained EWRAM program (header game code `AWRJ`, own pointers to `0x0203E3F0..0x0203FFB8`), so no hooked ROM code runs while it owns the block; on return the magic check re-initialises. Static only, no link in the harness.

### N3 (NOTE): one logic frame is lost when B follows R within a frame or two
`0x03004432` (a per-frame cursor counter) ends one behind base; nothing else differs. A 16 ms hitch, no gameplay effect. Plain R in ordinary scenes loses none (300 handler calls in 300 frames).
Reproduce: `near1`, `hold R 1; hold B 4; wait 200`, compare IWRAM with base.

### N4 (NOTE): off-screen overlay row differs from vanilla
On 10-row maps row-table entry 10 is NULL, so the off-map row reads open bus; the game's drawer and the C drawer get different garbage. Row 10 is below the screen and never visible. (`exits.py`, weather cases "R on, R off".)

### N5 (NOTE): documents out of date
SPEC sections 2.2 and 8 still describe additive blending, `palDirty` and a struct ending at `0x4CC`; the shipped code borrows banks 10 and 11 and both blend weights and ends at `0x4F0`. Only PROGRESS-impl records it.

### N6 (NOTE): bank 10 is restored from the ROM constant, bank 11 from a saved copy
Correct in every battle scene I ran. If a later feature shows the range on a screen where bank 10 is not the constant, saving it like bank 11 would be safer.

## Not checked
- Real hardware, link play (two-pak and single-pak), Rev 1.
- CO power really activated by the enemy (only the poked power byte, 950 fuzz cases); whether an active enemy power expires before its next turn (would make the mask an over-estimate).
- Day-start fuel burn and supply on later days, weather change at the enemy's turn start (the hot-seat weather stayed clear in all 140 cases).
- Campaign missions, War Room, 4-army real battles (only fuzz on poked scenes), Design Maps beyond the 30x20 states of the test agent.
- "H2 before any other hook" with garbage RAM could not be reached (battle init always runs H4 first); checked by reading only.
- Tritanopia simulation was produced but not judged.

---

# Re-check (ROM SHA-1 `f4f162b1a00e6d44a1dc75d8bbe9b0e70029e0a0`, 2292 bytes of new code)

## Verdict: APPROVE WITH FIXES. The three changes are correct; one new MAJOR rules gap (R1) was found while answering the weather/fuel question. It is not caused by the changes.

## Changed parts: all pass

| Check | Result | Command |
|---|---|---|
| Rebuild in `rebuild2/` | SHA-1 `f4f162b1...`; IPS/BPS identical to `out/`; own appliers give the same SHA-1; ROM differs only at the 5 `bl` sites and `0x3F7B80..0x3F8474` (was `0xFF`) | `cd rebuild2 && python3 build.py`; `python3 apply.py ...` |
| `army+0x1E` restore paths | saved and cleared once before the unit loop, restored once after it; the loop has only `break`/`continue`, no `return`, so every path reaches the restore. Runtime: all four army structs byte-identical on each of 12 frames around a computation with Max's power really active. IRQ code does not load the army pointer | diff of `threat.c`; script in session |
| Own model with the new power rule | 600 random scenes (15x10, 21x18 allies, 30x20 fog; power byte random on every army): 0 mismatches | `python3 fuzz_rv.py 300 12 near1; ... 200 13 pyr_scn; ... 100 14 big_fog_sel` (`tmp/recheck_bg.log`) |
| Expiry claim, unpatched ROM, power really activated from the menu (meter poked full) | Max and Olaf as army 2: power byte 1 through army 1's whole turn, 0 at the start of army 2's next turn. 3 armies, army 1 activates: byte stays 1 through armies 2 and 3, cleared when army 1's next turn starts | scripts in session, states `tmp/states/pw_*.st`, `pwmax_p1.st` |
| Real game after a really active power (Max, tank and recon, rain) | the mask equals, tile for tile, the neighbours of every tile the unpatched game lets the unit stop on in its next turn (46/46 and 60/60 tiles, 0 differences). 4 attacks executed on boundary tiles; 4 tiles the old rule would have marked: enemy cannot reach, no attack. Old rule would have added 7 and 8 false tiles | script in session |
| Mode gating | Field Training (mode 0): my M2 repro now gives frame and hardware palette identical to base, struct untouched. Campaign mission 1 (mode 1): view works on a real unit (17 units examined), palette and frame equal base after B. War Room (mode 2): works, restores. Vs (mode 3): all other tests | scripts in session, states `tmp/states/camp_a.st`, `war_a.st`, `ft_b.st` |
| Leak, vanilla equivalence, exit paths | fogleak 50 scenes / 217 hidden units: 0 differences. equiv never / used-off / left-on: RAM, frame and save file identical. exits: 22 OK, the same 4 known DIFFs (N3, N4) | `fogleak.py`, `equiv.py`, `exits.py` |
| Readability 1x | sea: safe tiles are now light-blue stripes clearly brighter than open water. Properties: red, neutral and blue-owned buildings differ under either colour, but a red-owned city under blue reads violet; fine at 2x, subtle at 1x. Red vs blue and the checker still clear, also in the deuteranopia simulation | `tmp/recheck_1x.png`, `tmp/recheck_3x.png`, `tmp/recheck_cb.png` |

## New findings

### R1 (MAJOR, rules, not caused by the changes): an enemy that is resupplied at the start of its turn attacks tiles the mask calls safe
The mask uses the enemy's ammo and fuel as they are now. The game refills both at the start of the enemy's turn when the unit stands on a property of its own army or next to its own APC.
Evidence, unpatched ROM, 8 of 8 cases: artillery with 0 ammo on its HQ and next to an APC, tank with 0 fuel on its HQ and next to an APC. Mask = 0 everywhere; at the enemy's turn start the record shows full ammo and fuel and the attack is executed (for example artillery on HQ (14,1): infantry on (12,1) goes 100 -> 27 HP).
Reproduce: `realgame.py` scenes `E=[(10,14,1,0)]`, `E=[(5,14,1,9,0)]`, `E=[(10,8,8,0),(7,8,7)]`, `E=[(5,8,8,9,0),(7,8,7)]` (script in session).
Fix: treat an enemy as having full ammo and fuel when it stands on a supplying property owned by its army (city/base/HQ for ground, airport for air, port for ships; terrain owner bits `map+0x1432` bits 5..7) or next to a visible APC of its army. Must change `threat.c`, both models and add real-game cases.

### R2 (MINOR, weather): cases where the mask's weather is not the weather the enemy moves in
Measured on the unpatched ROM.
- Random weather changed 8 times in 70 turns, always at the start of army 1's turn (new day), never mid-day. So for the first army in turn order the mask's weather is exact. For a later army, enemies that move before it in the next round can get different weather: rain or snow now and clear then means the enemy reaches further than shown (a safe tile can become attackable); the other way round the mask over-warns. Cannot be known; document.
- Olaf: see below. One knowable error remains in 3 or 4 army games.
- Fuel: no burn was seen at the enemy's day start in my cases; burn can only shorten the enemy's reach (over-warning). The unsafe direction is R1.

### R3 (NOTE)
- Campaign mission 1 also opens Nell's dialogue window in mode 1. Every dialogue I saw came with no unit selected; if one opens while tiles are shown the red-arrow effect of M2 would come back. Not observed.
- Mode byte in link battles not observed (implementer's note); if it reads 0 the view is silently off there.

## Olaf's snow
Activating the power sets weather to snow at once. It stays through every other army's next turn and ends at the start of Olaf's own next turn, in the same turn-start sequence that clears his power byte (2 armies: snow during the opponent's turn, clear when Olaf's turn begins; 3 armies with Olaf first: snow through armies 2 and 3, clear at army 1).
- Olaf is the enemy: his units use the clear cost table in snow (CO 3, weather 1 -> `0x082844BC`), and he will move in clear weather: the mask is exact.
- Olaf (you or an ally) has just used it: the enemies move in snow, which is what the mask uses: exact.
- 3 or 4 armies, an enemy that is not Olaf and moves after Olaf's next turn has begun (order: you, Olaf, that enemy): it will move in clear weather but the mask uses snow. Error direction: the enemy reaches further than shown. Size: in snow air units and ships pay 2 per tile, foot and treads pay 2 on plains and 2 or 3 on woods, tyres 3 on plains; so up to about twice the shown reach (Fighter 4 tiles shown, 9 real). This one is knowable (Olaf's power byte is set and his turn comes first) and could be fixed by using the clear table for those armies.

## Real-game confirmations in the re-check
18 more (8 for the power rule, 10 for resupply and fuel), plus two exact tile-for-tile range comparisons. Total with the first review: 158.

---

# Final check (ROM SHA-1 `d1a4bc3418d503098c2c98ee69d38bb4a47b1c1c`, 2772 bytes of new code)

## Verdict: SHIP v0.1, with one limit written into the player docs (F1). R1 and the knowable Olaf case are fixed and confirmed in the real game.

## Changed parts: all pass

| Check | Result |
|---|---|
| Rebuild (`rebuild3/`), patches, diff | SHA-1 `d1a4bc34...`; IPS/BPS identical to `out/`, own appliers agree; only the 5 `bl` sites and `0x3F7B80..0x3F8654` differ |
| Restore paths (reading) | ammo/fuel are lent and put back around one `mark_enemy()` call per unit, unconditionally, before the `break`; the weather byte and power bytes are restored once after the loop, which has no `return`. Nothing borrowed survives a slice, so B, End, Save or dropping the view between slices cannot see it |
| Restore paths (runtime) | 44 enemy units, real Olaf snow, 7-frame computation: unit table, army structs and settings byte-identical on all 40 frames sampled and after B (only the selected unit's flag byte changes, as in vanilla). Code run inside the interrupt handler loads none of settings, unit table or day counter; uploads are done by the main loop |
| Own model with resupply + Olaf rules (my code) | 650 random scenes with properties of every kind and owner under units, APCs next to units (20 % hidden), day 1/2/7, base weather and weather rule varied: 0 mismatches. The resupply rule changed the answer in 151 scenes, the Olaf rule in 2 |
| R1 in the real game (unpatched ROM) | 22 of 22 agree: my 8 cases now marked and attacked; bomber on own airport and battleship on own port marked and attacked; the PLAYER's APC next to it, own airport under a ground unit, own city under a bomber, player's city, neutral city: not marked, no resupply, no attack |
| 3 armies, order "you, Olaf, other enemy", played for real (three humans, army 2 as Olaf really activates the power) | B Copter of army 3: mask 112 tiles = the game's real reach on its turn, 0 differences (previous ROM: 41 tiles, 71 wrong). Two attacks executed on tiles only the new ROM marks (infantry 100 -> 54 and 100 -> 35) |
| Leak | hidden APCs next to an empty-ammo artillery and an empty-fuel tank: struct and frame identical to "no APC" (15x10 and real fog 30x20); visible APCs change the mask as they should. A property under a visible unit is on a visible tile; a fogged property elsewhere changing owner changes nothing. General fogleak 50 scenes / 238 hidden units: 0 differences |
| Vanilla equivalence, exits, smoke | save file, EWRAM and frame identical in all three variants; exits 22 OK + the 4 known DIFFs; smoke 9/9 on a private copy of `test/`. One change: the used/left-on runs now also show the N3 one-frame counter (`0x03004432`), so an ordinary 8-unit scene loses one logic frame while computing. Cosmetic |

## Other things at the start of an enemy turn

- **Newly built unit: cannot act.** Unpatched War Room battle: bought infantry has the "acted" flag set and A on it does not select it.
- Joins and unloads end the unit's action (game rule; not replayed). Repairs only change damage.
- Fuel burn and crashes only shorten reach (over-warning). Supply is now modelled.
- **F1 (MINOR, new, unsafe direction): random weather that ends before the enemy moves.** This corrects my earlier R2 note. With the Vs rule Weather = Random, rain or snow starts at the beginning of some army's turn and lasts exactly one round (3 armies: runs of 3 turns starting at army 3, 1 or 2; 2 armies: runs of 2). If it is raining on your turn and it began on another army's turn, enemies that move at or after that army's next turn move in clear weather and reach further than marked. Played for real: 3 humans, rain began on army 3's turn; on army 1's turn the mask for an army-3 tank has 67 tiles; on army 3's turn the weather is clear and the game's reach is 81 tiles; 14 tiles shown safe are attackable, and an attack on one was executed (100 -> 54). No start-turn counter was found in RAM, so the hack cannot know which enemies are affected. Options: document it, or under Weather = Random compute enemy movement with the clear table whenever the weather is bad (over-warns, never under-warns). The same random start explains the 14-tile over-warning I saw for a tank in the Olaf run (rain began on that enemy's turn).
- Olaf's snow on top of random snow reverts to the random snow, not to `settings+0x2F`; the mask then over-warns. Rare, safe side.
- Still by design (spec D2/D4, D6, D8): an enemy unit that moves away and frees a stop tile for another, a blocker of yours that is destroyed first, hidden units and APCs, a power the enemy activates on its turn.

Real-game confirmations in this pass: 22 (resupply) + 2 exact reach comparisons + 3 executed attacks (Olaf order, random rain). Total 183.
