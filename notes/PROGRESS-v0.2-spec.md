# AW1 QoL v0.2 turn rewind: spec-phase progress (Fable spec agent)
Cloud scratch: /home/claude/aw1/spec02/ (not on the PC). Output: spec/SPEC-v0.2.md (cloud + PC).
If cut off: restart the spec agent; findings below are runtime-checked unless marked ST (static).

## 2026-12-28 start
- Read SPEC-v0.1 (section 16), PROGRESS*.md, test/README.md, RESUME.md. Cloud src = v0.1.1 (ROM SHA-1 f1c524a1...).
- Next: RNG location, RAM diff across real turns, free RAM proof, menu hook, redraw path.

## Checkpoint 1 (runtime findings on base.gba, all RT unless noted)
- RNG: u32 at 0x03001D30. Random() 0x08010A58: s=((4s+2)*(4s+3))>>2, returns s. SetSeed 0x08010A4C. Not consumed while idle (600 frames, 0 calls).
- The game's suspend save is a fixed 0xF38-byte blob built in RAM at 0x0202D000 by Pack 0x08016074(flag) (then written to Flash by
  0x0801A778(slot,buf,len)). Caller: SaveBattle 0x08015E44(slot, flag). slot = mode+1 (0x08015E10). Blob holds day, army, cursor, turn
  counters 0x03004880, armies, settings 0x03004310, units, script stack 0x03001D50, RNG (+0xDA8), terrain delta list (+0xDB8).
- Unpack 0x0801640C() reads the blob at 0x0202D000 back into RAM; Rebuild 0x080167F4() redraws the whole battle screen.
- DORMANT DEBUG "LOAD": map-menu handler 0x0802E0FC = close menu + 0x08015ECC(slot) = Flash read + Unpack + Rebuild. Not referenced by
  any menu table. Wired to the Options entry in a test ROM: loads mid-battle with no fade, game continues normally.
  => DESIGN: rewind = the game's own save blob kept in RAM at turn start + Unpack + Rebuild. No hand-made RAM list.
- Map menu table: 0x0828B6A8, 0x20-byte entries {id, hideFn, 0,0,0, selectFn, cancelFn, name}, 0xFF terminator; one reference
  (literal at 0x0802E620). Entries: Unit, Intel, Power, Save, Options, End. Adding an entry = relocated table + 4-byte literal patch.
- Experiments (Spann Island Vs, staged units): busy turn (capture, attack, kill, load into APC, build) then Load: screen and state back.
  Forward test: [busy turn, Load, X, End, AI turn] vs [X, End, AI turn]: units, map planes, armies, settings, RNG, day all identical.
- The Load itself calls Random() (weather init, 0x0803559A/0x080355B4) -> RNG must be re-written from the snapshot AFTER Rebuild.
- Whole-RAM equality after rewind is NOT achievable (about 28K bytes of scratch differ: gfx heap 0x02000000.., proc pool, flood work);
  acceptance = named state regions equal + forward equivalence.
- Still open: turn-start hook, design-map path (map ids 0xA4..0xAF use Flash slot 3), campaign/Field Training, fog, CO power, free RAM, prototype.

## Checkpoint 2 (working prototype in cloud scratch spec02/proto, ROM never copied to the PC)
- Phase machine u16 0x0300357C: 5 = human control, 6 = AI; turn change runs 1,2,3,4,0xB,0xC,(7),8,0xA. Phase 0xA handler 0x08035000
  switches on army+0x1B (1 = human) through the jump table at 0x08035034; entry 0 (0x0803504C) sets phase 5.
  Unpack also leaves phase 0xA, so the same point is reached after Continue and after a rewind.
- Hook H5 = the 4-byte table word at 0x08035034 -> veneer -> Rewind_OnHumanTurn (snapshot: Pack(0), copy 0xF38 bytes + tile plane).
- Menu: relocated 7-entry table (new entry between Save and Options, label in RAM "Rewind N"), literal 0x0802E620 repointed. Seven
  entries (with Power) draw correctly.
- Restore handler: CloseMenu 0x080195DC, blob -> 0x0202D000, Unpack, tile plane back, Rebuild, InstallFrameCallbacks 0x08038198,
  flag; at the next H5 the RNG is rewritten from the snapshot (Rebuild draws random numbers for the weather particles).
- FOUND: Rebuild (0x08020D40 inside it) clears the 16-slot per-frame callback list at 0x03000000; the dormant debug Load never
  re-installs it (palette cycles, camera, sprite callbacks stop). The Continue proc calls 0x08038198 after it; so must we.
- Design maps (map id 0xA4..0xAF): the blob has no terrain list; the game stores the tile plane in Flash slot 3. Our snapshot
  therefore carries the tile plane (gMap+0xA22, w*h u16) itself. Snapshot total 0xF38 + 1200 = 5096 bytes, any map size.
- Results so far (Spann Island Vs, fog off): rewind -> named state regions and callback list identical to the turn start;
  after rewind + same inputs + End + AI turn identical to the direct run, RNG included. CO power (Andy) activated then rewound: OK.
  Suspend save + reset + Continue: entry present, snapshot = resume point, uses back to 3 only on day 1.
- No CO power themes in AW1 (same song id 0xD1 before and after): no music call needed.
- Test tooling added in scratch: gbarun commands waitidle, goto X Y, waitfor8 (to be added to tools/gbarun.c by the implementer).

## Checkpoint 3 (prototype complete, all experiments done; next: write spec/SPEC-v0.2.md)
- Confirm step: selecting the entry opens a two-line menu ("No" first, "Restart") through the game's own submenu call
  0x08019394(table, x, 1, 1, index) the way Options does; B or "No" returns to the map menu (0x0802E624). Works.
- Rebuild is a blocking routine of about 14 frames (the game's own; screen redraws once, no fade). Snapshot at turn start costs
  134K..155K cycles (half a frame).
- Equivalence harness (rewind -> state equals turn start; rewind + same inputs -> same state; + End + AI turn -> same state):
  PASS on Spann Island Vs fog off, fog on (own tank destroyed by a counter, hidden enemies revealed), War Room, Campaign mission 1
  day 2 (mission script alive in slot 1), 30x20 four-army design map with a completed capture and two human armies.
- Vanilla comparison (rewind never used, 2-3 turns): hack and base differ only in the hack's RAM block, the 0x0202D000 scratch
  buffer, menu drawing buffers, frame counters, sound buffer, stack. All named state regions equal.
- H5 fires exactly once per human turn (not on Unit/Intel screens, fights, builds, Save, CO power). 3 uses then the entry disappears.
  Hot-seat: counters are per army. Field Training: map menu cannot be opened there at all in lesson 1; feature off in mode 0.
- v0.1 smoke 9/9 and fuzz 60/60 pass on the prototype; threat mask identical before/after a rewind. test/vanilla_equiv.sh fails
  by design (byte-compares all RAM) and must be redefined in v0.2.
- Coordinator rule (history rewrite in progress): no git writes from this agent; tracked files use repo-relative paths only.

## DONE: spec/SPEC-v0.2.md written (cloud + project spec/ folder, SHA-1 a2065ab078e70a715ee9795428bf7afc74d2d610)
- Nothing else was added to the project folder by this agent (this notes file and the spec). No ROM copied, no git command run.
- Next: Sonnet implements SPEC-v0.2 section 12 steps 1..11; reviewer reads sections 3, 5, 10, 11, 13.
- Decisions left to Andrew: R2 (3 uses per army vs shared), R5 (label wording), R6 (after Continue the resume point is the rewind point).
- Cloud scratch spec02/ holds the prototype and harness; the spec's section 14 reproduces the essential source.
