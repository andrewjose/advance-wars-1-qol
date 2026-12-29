# Advance Wars 1 QoL v0.2: turn rewind ("restart this turn"). Implementation spec

Base: Advance Wars (USA) Rev 0, SHA-1 `d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65`. Builds on v0.1.1 (threat range,
ROM SHA-1 `f1c524a1585d3a95e7b341ac345f004fee5ece4b`); everything in `spec/SPEC-v0.1.md` stays valid unless this
file says otherwise. Addresses are Rev 0 only.

Marks: **RT** = confirmed at runtime in `tools/gbarun` (mGBA core) during the spec phase. **ST** = read from the
disassembly only. Paths are relative to the project folder.

Roles: Sonnet implements sections 6 to 12 in the order of section 12. The reviewer checks sections 3, 5, 10, 11, 13.

**Corrections after the review (they win over the text below; reasons in `../review/REVIEW-v0.2.md`):**

- Maps are not limited to 30x20. Stock maps go up to 46x28 (1288 cells) and 39 rows; only design maps stop at 600 cells.
- `gRewind` is at `0x0203EA80` (section 8 says `0x0203E500`), because `gThreat` had to grow. It ends at `0x0203FE87`.
- The tile plane is saved and written back on design maps only. Other maps rely on the blob's list, as the original's Continue does.
- `uses` is also refilled when mode or map id differ from the last snapshot (another battle was continued).
- Section 1 and 2.4 on luck: the original draws a random number every frame while a target is being chosen, so luck does depend on how long that screen is open, also after a rewind.
- The refill after Continue needs a power cycle; the soft reset keeps the RAM.
- `REWIND_ENABLE 0` no longer equals v0.1.1: the map-size fix is in the threat view itself.
- H5 costs up to 324,000 cycles on the largest maps.

---

## 1. Summary

The map menu gets one new entry, `Rewind N`. Choosing it and confirming puts the battle back to the moment the
current player's turn began: units, funds, properties, fog, CO power, weather, cursor, mission scripts and the
random number generator. Each army has 3 uses per map. Nothing is written to the save file; the history is one
snapshot in RAM and is gone at power-off.

The design does not copy a hand-made list of RAM. The game already has a complete, fixed-size description of a
battle: the **suspend save**. It is built in RAM by one routine (`Pack`), read back by another (`Unpack`), and a
third (`Rebuild`) redraws the battle screen from RAM. The retail ROM even contains an unreferenced debug menu
handler that loads the suspend save in the middle of a battle with exactly these calls (RT: wired to a menu entry
in a test ROM, it works). v0.2 is therefore:

- at the start of every human turn: call `Pack`, keep the 0xF38-byte result (plus the map's tile plane) in the
  hack's RAM block;
- on rewind: put the bytes back, call `Unpack`, `Rebuild`, re-install the frame callbacks that `Rebuild` drops,
  and re-write the RNG seed.

What the player can do with it is what Save + reset + Continue already allows in the original game, minus the
trip through the title screen and limited to 3 times. In particular the original also restores the RNG seed from
the save, so luck cannot be re-rolled there either.

A working prototype exists (section 14). It passed every experiment listed in section 5.

---

## 2. Player-visible behaviour

### 2.1 The menu entry

- Map menu (A or SELECT on an empty tile). New order: `Unit, Intel, Power, Save, Rewind N, Options, End`
  (`Power` only when the game shows it). `N` is the number of uses the current army has left (3, 2, 1).
- The entry is **not shown** when: no snapshot of this turn exists, the army has 0 uses left, Field Training,
  link play.
- A on `Rewind N` opens a two-line menu in the same place: `No` (cursor starts here) and `Restart`.
  B or `No` returns to the map menu with the cursor on `Rewind N`. `Restart` performs the rewind.
- The rewind: the screen redraws once (about a quarter of a second, no fade), the cursor returns to where it was
  when the turn began, the day/HUD are as at turn start. `N` is one lower.
- Icon: the flag used by `Yield` (icon code 0x8C). No new graphics, no new sound.

### 2.2 What "start of the turn" means

The snapshot is taken at the instant the game hands control to a human army: after income, repairs, supply,
fuel burn, crashes, the day banner and any start-of-day mission dialogue. A rewind returns to exactly that state.

### 2.3 Rules by situation

| Situation | Behaviour |
|---|---|
| Vs, War Room, Campaign | on |
| Field Training | off (entry never shown, no snapshot taken). Lessons force every input; lesson 1 does not even open the map menu (RT) |
| Link play (`settings+0x32 != 0`) | off, same test the game uses to hide `Save`. Not testable headlessly (ST) |
| Fog of war | allowed. After a rewind the fog is as at turn start; what the player saw in between stays in the player's head. Same as Save/Continue in the original |
| Several human players (hot seat) | each human army gets its own snapshot at its own turn start (the previous one is replaced) and its own 3 uses. A player can only rewind their own current turn (RT, army 2 made human) |
| CPU turns | no snapshot, no menu |
| After Continue (suspend save loaded) | the snapshot is the moment of resuming, not the true turn start, until the next turn begins. Uses: 3 again if RAM was lost (power cycle) or it is day 1; otherwise unchanged (RT) |
| After battle end | nothing to do. A new battle starts on day 1, which refills the uses; its first human turn replaces the snapshot before any menu can open |
| Soft reset, quitting a map | RAM survives but the entry also checks day and army against the snapshot, and the next human turn start replaces it |
| Uses exhausted | entry disappears for that army until the next map |
| Threat range | unchanged. The on/off preference survives a rewind; the view is recomputed on the next selection (RT: same mask before and after) |

### 2.4 Known limits (accepted)

- The order of attacks can still change luck, as in the original (each attack draws from the same generator).
  Repeating the same inputs after a rewind gives the same results (RT).
- A power cycle or Save/reset/Continue refills the 3 uses. Closing that needs a save-format change, which is out
  of scope by decision.
- During the redraw (about 14 frames) the game does not react to input. It is the game's own routine.

---

## 3. Decisions (defaults chosen by the spec author; each is one constant in `src/config.h`)

| # | Decision | Default | Constant |
|---|---|---|---|
| R1 | Uses per map | 3 | `REWIND_USES 3` |
| R2 | Uses counted per army (hot seat: 3 each) or shared | per army | `REWIND_USES_PER_ARMY 1` |
| R3 | Confirm step (`No` / `Restart`) | on | `REWIND_CONFIRM 1` |
| R4 | Position in the map menu (index among the 6 original entries) | 4 = between Save and Options | `REWIND_MENU_POS 4` |
| R5 | Label and icon | `"\t\x8cRewind "` + digit | `REWIND_LABEL`, `REWIND_ICON` |
| R6 | After Continue the resume point counts as the turn start | yes | none (alternative costs one more hook, section 13) |
| R7 | Field Training | off | `REWIND_IN_TRAINING 0` |

R2, R5 and R6 are the ones Andrew may want to overrule.

---

## 4. What the game gives us (addresses, Rev 0)

### 4.1 Routines

| Address (Thumb, call with bit 0 set) | Name here | What it does | |
|---|---|---|---|
| `0x08016074` | `Game_Pack(u32 flag)` | battle state to a 0xF38-byte blob at `0x0202D000`. `flag` 0 = "saved while the player has control" | RT |
| `0x0801640C` | `Game_Unpack(void)` | blob at `0x0202D000` back to RAM. Reloads the stock map from ROM and applies the blob's terrain list (not on design maps, 4.3). Sets phase `0x0300357C` to `0xA` (flag 0) | RT |
| `0x080167F4` | `Game_Rebuild(void)` | rebuilds the terrain plane from the tile plane and re-initialises the whole battle screen (`0x08020D40` inside). Blocks for about 14 frames. Draws random numbers (weather particles, `0x0803559A`, `0x080355B4`). Empties the per-frame callback list | RT |
| `0x08038198` | `Game_InstallFrameCallbacks(void)` | fills the 16-slot per-frame callback list at `0x03000000` (9 callbacks: palette cycles, camera, sprites). The Continue proc calls it after loading; the debug load does not | RT |
| `0x080195DC` | `Game_CloseMenu(void)` | closes the open menu | RT |
| `0x080199F0` | `Game_MenuRemember(void)` | remembers the map menu cursor before a submenu opens | RT |
| `0x08021DCC` | `Game_HideMapHud(void)` | called by the game before opening a menu | RT |
| `0x08019394` | `Game_OpenMenu(table, x, 1, 1, index)` | opens a menu from a table; 5th argument on the stack. `x` = 0x14 if `cursorX - (scrollX >> 4) <= 6`, else 1 | RT |
| `0x080351F4` / `0x08035204` | pause / resume map animation | counter `0x030043C8` (u16). The game calls pause after opening a menu; closing a menu decrements | RT |
| `0x0802E624` | `Game_BackToMapMenu(void)` | reopens the map menu at the remembered entry | RT |
| `0x0807A840` | `Game_Memcpy(dst, src, n)` | byte copy | RT |
| `0x08010A58` / `0x08010A4C` | `Random()` / `SetSeed(u32)` | `s = ((4s+2)*(4s+3)) >> 2`; state u32 at `0x03001D30`. 0 calls in 600 idle frames | RT |
| `0x08015E44` | `SaveBattle(slot, flag)` | Pack + Flash write (`0x0801A778(slot, 0x0202D000, 0xF38)`); slot = mode + 1 | RT |
| `0x08015ECC` | debug load | Flash read + Unpack + (design maps: Flash slot 3) + Rebuild. Called only from the unreferenced handler `0x0802E0FC` | RT |
| `0x080168BC` | Continue proc step | `0x0801F02C`, `0x08015ECC`, `0x08024D5C`, `0x08020D40`, `0x08038198`, `0x0801BE5C(army)` | ST |

### 4.2 The blob (0xF38 bytes, fixed size on every map)

| Offset | Content | Source |
|---|---|---|
| 0x000 | day u16, current army u16, cursor (4) | `0x03004420`, `0x030036AC`, `0x030036A4` |
| 0x008 | turn counters (12) | `0x03004880` |
| 0x014 | army structs 0..4 (5 x 0x68) | `0x0201AB34` |
| 0x21C | settings (0x48) | `0x03004310` |
| 0x264 | unit records, 4 armies x 51 x 12 | `0x02019F34` |
| 0xBF4 | 10 script slots x 24 (the Save dialog's own script is stored as empty) | `0x03001D50` |
| 0xCE4..0xDA7 | script variables and event state | `0x03002F44`, `0x03000DA4`, `0x03003200` (40), `0x030031E0` (8), `0x03004280` (128), `0x03003580` (8), `0x030031F8`, `0x03001D44` |
| 0xDA8 | RNG state u32 | `0x03001D30` |
| 0xDAC | flag (0 = resume in phase 0xA, else 0xB) | argument of Pack |
| 0xDAE | map width, height, scroll, +0x10 | map struct |
| 0xDB8 | list of {x u8, y u8, tile u16} for tiles that differ from the stock map, ended by tile 0xFFFF. Room for 91 entries + end mark before 0xF28. **Not written on design maps** | tile plane `gMap+0xA22` |
| 0xF28 | 12 bytes | ST, not identified |

### 4.3 Design maps (map id `settings[2]` in 0xA4..0xAF)

Pack and Unpack skip the terrain list for these ids. The original stores the whole tile plane separately in Flash
slot 3 (`0x0803F32C`, 0x4C5 bytes) and reads it back in the debug load and Continue. A RAM-only restore must
therefore carry the tile plane itself: `gMap+0xA22`, one u16 per cell, `width*height` cells (cell index
`y*width + x`), at most 1200 bytes. Writing it back after Unpack and before Rebuild is correct on every map, so
v0.2 does it always. RT: 30x20 design map, a city captured during the turn is neutral again after the rewind
(tile 0x1C7 back to 0x1C2, terrain 0x26 back to 0x06).

### 4.4 Turn phases (u16 `0x0300357C`) RT

5 = a human has control, 6 = CPU turn, 0x11 = full-screen list open. A turn change runs 1, 2, 3, 4 (army
switches, CO power cleared), 0xB, 0xC, 7 (fuel; skipped on day 1), 8 (supply), 0xA. The handler of phase 0xA
(`0x08035000`) calls `0x08026F9C(0)` and then jumps through a table indexed by `army+0x1B - 1`
(controller: 1 = human, 2 = CPU or link partner, 3..6 = CPU):

```
0x08035034: .word 0x0803504C   ; controller 1: phase = 5        <- hook H5 replaces this word
0x08035038: .word 0x08035058   ; controller 2
0x0803503C..: 0x0803506C x4    ; phase = 6
0x0803504C: ldr r1,=0x0300357C ; movs r0,#5 ; b 0x08035088 (strh r0,[r1] ; pop {r0} ; bx r0)
```

The function has pushed only `lr`. Unpack leaves phase 0xA, so this same point is passed once at every real turn
start, once after Continue, and once after each rewind. It is not passed at any other time (RT: 0 hits while
opening Unit and Intel lists, fighting with animation, building, saving, using a CO power).

### 4.5 Map menu RT

Table at `0x0828B6A8`, 0x20 bytes per entry, ended by an entry whose first word is 0xFF. One reference: the
literal at `0x0802E620` (in the opener `0x0802E5D4`, which calls `0x08019580(table, x, 1, 1)`).

| Offset | Field |
|---|---|
| +0x00 | u32, 0x22 / 0x27 / 0x2A / 0x25 / 0x15 / 0x29 for Unit / Intel / Power / Save / Options / End. Meaning not established (ST). The prototype copies Save's 0x25 |
| +0x04 | state function: returns 0 = shown, 1 = hidden, 2 = (ST) greyed. `0x0801921D` always returns 0 |
| +0x14 | select handler `(r0, r1 = entry index, r2 = flags; bit 1 set = entry greyed)` |
| +0x18 | cancel handler (`0x0802D6F9` = close menu) |
| +0x1C | pointer to the label: optional `0x09, iconCode`, then text, NUL. May point to RAM (RT) |

Seven entries draw correctly; the box grows with the longest label (RT with Power shown). UP on the first entry
wraps to the last one (`End`), which makes test scripts independent of the entry count (RT).

### 4.6 Other RAM used

| Address | Meaning |
|---|---|
| `0x0202D000` (0xF38) | blob buffer. Only transient use: differs from the base ROM run by the blob bytes and nothing breaks (5.4) |
| `0x03000000` (0x40) | per-frame callback list, 16 pointers |
| `0x030035EC` | cursor state (0 idle, 1 unit selected) |
| `0x030043C8` | map animation pause counter; 0 when no menu or dialog is open |
| `0x03001D50` | script slots, word 0 of each = script pointer, 0 = free. Campaign keeps a mission script waiting in a slot during play (RT: `0x082CAF58`), Field Training too |
| `0x03004311` / `0x03004312` | mode (0 Field Training, 1 Campaign, 2 War Room, 3 Vs) / map id |
| `army + 0x1B` | controller (4.4); `army + 0x20` u32 CO meter (max 0x7530) |

---

## 5. Runtime findings behind the design

### 5.1 What a turn changes, and why a hand-made list was rejected

Full EWRAM + IWRAM dumps were compared before and after real turns (capture, direct attack with animation and
luck, a kill, loading into an APC, building, CO power, an own unit lost to a counter-attack, fog reveal, End turn
with a CPU turn). Changed bytes fall into three groups:

1. **Battle state**: map planes (`gMap` unit planes `+0x12`/`+0x51A`, tiles `+0xA22`, terrain `+0x1432`, vision
   `+0x1E42`), unit records, army structs (funds, meter `+0x20`, power `+0x1E`), settings, turn counters, RNG,
   day, army, cursor, script slots and variables. All of it is in the blob or rebuilt by Unpack/Rebuild.
2. **Scratch and presentation**, about 28,000 bytes that differ after a rewind compared with a rewind of an
   untouched turn: graphics heap `0x02000000..0x02005FFF` and `0x02020000..0x02023FFF` (battle animation),
   `0x02008000..0x02008A4F` (menu/list drawing), tilemap buffers `0x02012B40..`, movement work planes
   (`gMap+0x2852`, `0x030036C0`, `0x03003C5C`), battle calculation scratch `0x030044A0`, sprite/proc pools
   `0x03000E00..0x03001700`, palette shadow `0x03001EF0`, sound `0x03005540..0x0300618F`, stack.
3. Nothing else was found.

Whole-RAM equality after a rewind is therefore not a usable acceptance test. The tests compare the named state
regions of group 1 and check behaviour going forward (5.3).

### 5.2 Things the bare debug load gets wrong (all fixed in this design)

| Finding | Evidence | Fix |
|---|---|---|
| The RNG after a load is not the saved value: Rebuild draws numbers | watch on `0x03001D30` during the load | H5 writes `blob+0xDA8` back on the pass that follows a rewind |
| Per-frame callbacks stop (list at `0x03000000` is all zero): palette cycles freeze (CO meter bar turns magenta), camera and sprite callbacks gone. They only return after the next battle animation | breakpoints on the 9 callbacks: 4 hits in 4 frames before, 0 after | call `Game_InstallFrameCallbacks` after Rebuild; list then equals the turn-start list byte for byte |
| Design maps: tile plane not restored | 4.3 | snapshot carries the tile plane |
| Terrain list can overflow on a stock map with more than 91 changed tiles (original bug, would also break the original's Continue) | ST | after Pack, look for the 0xFFFF end mark inside the blob; if missing, no snapshot this turn |

### 5.3 Equivalence experiments (prototype ROM, all PASS)

For each scenario, three comparisons of the named regions (section 11.2 list):
`T0 = R` (turn start vs after a busy turn + rewind), `A1 = B1` (inputs X played directly vs played after
busy turn + rewind), `A2 = B2` (the same, after End and the following CPU turns, i.e. including everything the
AI and the RNG did with the state).

| Scenario | Content |
|---|---|
| Spann Island, Vs, fog off, day 2 | capture, tank attack with luck, load into APC, build |
| same, CO meter full | Andy's Hyper Repair, then fights, then rewind: power byte 0, meter and `Power` entry back |
| Spann Island, Vs, fog on | infantry reveals hidden units, own damaged tank attacks and is destroyed by the counter |
| War Room, day 1 | builds; entry present on day 1 |
| Campaign mission 1, day 2 | two attacks, a move; mission script alive in slot 1; dialogue advanced with B |
| 30x20 design map, 4 armies, armies 1 and 2 human | capture completed this turn, attack, camera scrolled across the map |

Also RT: three rewinds in one turn (entry gone after the third); a rewind right after a rewind; rewind in army 2's
turn leaves army 1's counter alone; Save, reset, Continue with the hack (entry present, state equal to the saved
one); v0.1 smoke 9/9 and fuzz 60/60 on the prototype; threat mask identical before and after a rewind.

### 5.4 The hack is invisible until used

Same inputs on the base ROM and on the prototype for 2 to 3 turns including CPU turns (five scenarios): the RAM
differs only in the hack's block `0x0203E000..`, the blob buffer `0x0202D000..0x0202DF37`, menu drawing buffers
(`0x02008010..0x020081DA`, `0x02010F28`, `0x02011A24..0x02011A4E`, `0x03002F90..0x03002FA5`: one more menu line),
frame and animation counters (`0x03004358`, `0x030035E0`, `0x030047E0`, `0x030043D4`, `0x03000054`,
`0x030021EC`), palette cycle phase `0x03002100..0x0300210F`, sound buffer, stack. Every named state region is
equal. The counters differ because the snapshot costs part of a frame at turn start.

### 5.5 Size, room and time

- Snapshot: 0xF38 + 1200 = 5096 bytes on every map, 30x20 with 4 armies included (the blob is fixed size).
- RAM: the v0.1 block `0x0203E000..0x0203FFFF` was proven unused in 12 scenes covering all modes
  (`PROGRESS-test.md`, Part A). v0.1.1 uses `0x0203E000..0x0203E4EF`. v0.2 adds `0x0203E500..0x0203F91F`
  (section 8). 0x6E0 bytes stay free. One snapshot fits, a second does not.
- ROM: prototype adds 809 bytes of code and a 0x100-byte table after the v0.1.1 code; the free area ends at
  `0x083FFFFF` (about 30 KiB left).
- Time: snapshot at turn start 134,000 to 155,000 cycles (a frame is 280,896). Restore: about 14 frames inside
  the game's Rebuild.

---

## 6. Hooks and patches (exact)

v0.1.1's five `bl` hooks H1..H4 stay as they are. New:

| Name | Where | Original | New |
|---|---|---|---|
| H5 | word at `0x08035034` | `0x0803504C` | address of `RewindTurnVeneer` with bit 0 **clear** (it is loaded into `pc` with `mov pc, r0` in Thumb state) |
| H6 | word at `0x0802E620` | `0x0828B6A8` | address of the relocated map menu table |
| T1 | new data in free ROM, 16-byte aligned, after the code | 0xFF | the 6 original entries + end entry copied from the base ROM (`0x0828B6A8`, 7 x 0x20 bytes) with the new entry inserted at index `REWIND_MENU_POS` |

New entry (8 words): `0x25, Rewind_MenuState|1, 0, 0, 0, Rewind_MenuSelect|1, 0x0802D6F9, &gRewind.label`.

`build.py` must: check the original word at both sites, check the 7 x 0x20 base table bytes against a SHA-1 or
literal copy, add the three ranges to the "allowed to differ" list, and keep the rule that nothing else differs.

`RewindTurnVeneer` (in `src/hooks.s`):

```
RewindTurnVeneer:              @ entered by "mov pc, r0"; the caller has pushed only lr
    ldr   r0, =Rewind_OnHumanTurn
    bl    1f
    ldr   r1, =0x0300357C
    movs  r0, #5
    strh  r0, [r1]
    pop   {r0}
    bx    r0
1:  bx    r0
    .pool
```

---

## 7. Build

- New file `src/rewind.c`; `hooks.s`, `link.ld`, `config.h`, `aw1.h`, `build.py` extended. Same compiler flags
  and the same "no .data/.bss, no libgcc" checks for the new object.
- `link.ld` additions: `gRewind = 0x0203E500;` and the game routines of 4.1 with bit 0 set.
- `NAME = 'aw1-qol-v0.2-turn-rewind'`, `VERSION_TEXT = b'AW1QoL v0.2\0'`.
- With `REWIND_ENABLE 0` in `config.h` the build must reproduce v0.1.1 byte for byte except the version text
  (keeps the two features separable for bisecting).

---

## 8. RAM layout (fixed; the test kit reads it)

```c
struct Rewind {                 /* at 0x0203E500 */
    u32 magic;                  /* 0x00  "RWD1" = 0x31445752; anything else = not initialised */
    u8  valid;                  /* 0x04  a snapshot of the current turn exists */
    u8  restoring;              /* 0x05  set by the restore, cleared by the next H5 pass */
    u8  snapArmy;               /* 0x06 */
    u8  rewinds;                /* 0x07  diagnostic: rewinds done since power-on (wraps) */
    u16 snapDay;                /* 0x08 */
    u8  snapMode, snapMap;      /* 0x0A, 0x0B  settings[1], settings[2] at snapshot time */
    u8  uses[4];                /* 0x0C  uses left, index army-1 */
    u8  snaps;                  /* 0x10  diagnostic: snapshots taken since power-on (wraps) */
    u8  pad[3];
    char label[12];             /* 0x14  "\t\x8cRewind N" */
    u8  blob[0xF38];            /* 0x20 */
    u16 tiles[600];             /* 0xF58 */
};                              /* size 0x1408, ends 0x0203F907 */
```

`_Static_assert` the offsets 0x04, 0x0C, 0x14, 0x20, 0xF58 and that the struct ends below `0x0203F920`.
`gThreat` (v0.1) is untouched.

---

## 9. Algorithm

### 9.1 `Rewind_OnHumanTurn` (H5)

```
if magic != RW_MAGIC: magic = RW_MAGIC; valid = restoring = rewinds = snaps = 0; uses[0..3] = REWIND_USES
a = (CUR_ARMY - 1) & 3
if restoring:                       # this pass follows our own restore
    restoring = 0
    RNG = *(u32 *)(blob + 0xDA8)    # undo the numbers Rebuild drew
    set_label(); return             # snapshot stays as it is
valid = 0
if mode == 0 (and !REWIND_IN_TRAINING) or settings[0x32] != 0: return
if !REWIND_USES_PER_ARMY: a = 0                      # one shared counter in uses[0], here and in 9.2 / 9.4
if DAY == 1 and (REWIND_USES_PER_ARMY or not (wasValid and snapDay == 1 and snapMode == mode and snapMap == map id)):
    uses[a] = REWIND_USES                            # wasValid = value of `valid` on entry; shared: only the first human army of day 1 refills
Game_Pack(0)
if map id not in 0xA4..0xAF and no entry with tile 0xFFFF at 0x0202D000+0xDB8+4*i+2 for i in 0..91: return
Game_Memcpy(blob, 0x0202D000, 0xF38)
Game_Memcpy(tiles, MAP + 0xA22, MAP_W * MAP_H * 2)        # MAP_W * MAP_H <= 600, assert at run time, else return
snapDay = DAY; snapArmy = CUR_ARMY; snapMode = mode; snapMap = map id
snaps++; valid = 1; set_label()
```

Note for the day-1 refill with a rewind on day 1: the `restoring` branch returns before the refill, so a rewind
on day 1 does not give the use back (RT).

### 9.2 `Rewind_MenuState` (table +0x04)

Return 1 (hidden) unless all hold: `magic` ok, `valid`, `snapDay == DAY`, `snapArmy == CUR_ARMY`,
`snapMode == mode`, `snapMap == map id`, mode allowed, `settings[0x32] == 0`, `uses[a] > 0`. Otherwise refresh the
label and return 0. It is called when the menu is built; it must not have side effects other than the label.

### 9.3 `Rewind_MenuSelect` (table +0x14), with `REWIND_CONFIRM`

```
x = ((int)CURSOR_X - (SCROLL_X >> 4) <= 6) ? 0x14 : 1
Game_MenuRemember(); Game_CloseMenu(); Game_HideMapHud()
Game_OpenMenu(kRewindConfirmMenu, x, 1, 1, 0)
Game_PauseMapAnim()
```

`kRewindConfirmMenu` (const, same entry format):
`{0, Always0, 0,0,0, Rewind_ConfirmNo,  Rewind_ConfirmNo, "No"}`,
`{0, Always0, 0,0,0, Rewind_ConfirmYes, Rewind_ConfirmNo, "\t\x8cRestart"}`, end entry.
`Rewind_ConfirmNo`: `Game_CloseMenu(); Game_BackToMapMenu();`.
Without `REWIND_CONFIRM`, the table entry's select handler is `Rewind_ConfirmYes` directly.
Labels longer than about 9 characters after the icon are clipped at the right edge of the box in the two-line
menu (RT: "Restart turn" lost its last letter).

### 9.4 `Rewind_ConfirmYes` (the restore)

```
Game_CloseMenu()
if Rewind_MenuState() != 0: return
uses[a]--; rewinds++
Game_Memcpy(0x0202D000, blob, 0xF38)
Game_Unpack()
Game_Memcpy(MAP + 0xA22, tiles, MAP_W * MAP_H * 2)     # width/height just restored by Unpack; same map, same values
Game_Rebuild()
Game_InstallFrameCallbacks()
if gThreat.magic is valid and !gThreat.borrowed: gThreat.valid = gThreat.shown = gThreat.active = 0
restoring = 1
```

The order Unpack, tiles, Rebuild, callbacks is the order of the game's own Continue path. Do not add anything
between `Game_Unpack` and `Game_Rebuild` except the tile copy. Do not call the music routine: AW1 has no CO power
themes; the song id before and after is the same (RT, 0xD1 for Andy).

---

## 10. Failure and edge cases

| Case | Handling |
|---|---|
| RAM garbage at power-on | `magic` check in every entry point (`OnHumanTurn`, `MenuState`, `ConfirmYes`) |
| Entry selected while greyed (`r2 & 2`) | cannot happen (we return only 0 or 1), still: `ConfirmYes` re-checks `MenuState` |
| Stale snapshot from another battle | `MenuState` compares day, army, mode, map id; H5 replaces the snapshot before a human can open a menu |
| H5 pass after our restore is the only place `restoring` is cleared | if the restored army were not human the flag would stick; cannot happen (same army), still clear `restoring` whenever a new snapshot would be taken: treat `restoring && (snapArmy != CUR_ARMY || snapDay != DAY)` as a normal pass |
| Terrain list overflow | 5.2: no snapshot, entry hidden that turn |
| Design map larger than 600 cells | impossible; run-time check, no snapshot |
| The 0x0202D000 buffer holds something at H5 time | it is the save buffer, used only transiently (5.4); the original overwrites it from the same idle context when the player picks Save |
| Player holds A through the redraw | the game's Rebuild waits; nothing else observed. Covered by a test (11.3 K) |
| Threat view | rewind is only reachable from the map menu (cursor idle), where v0.1 holds no borrowed palettes or blend values. Guard anyway (9.4) |

---

## 11. Test plan

### 11.1 Tooling to add

`tools/gbarun.c` (three commands, prototype code exists):

- `waitidle MAX [N]`: run until phase `0x0300357C == 5`, cursor state `0x030035EC == 0` for N (default 30)
  consecutive frames; print `ok` or `TIMEOUT`.
- `idleb MAX`: the same with pause counter `0x030043C8 == 0`, 60 frames, tapping B every 24 frames while not
  idle (advances campaign dialogue; B on the idle map is harmless).
- `goto X Y`: move the map cursor by reading `0x030036A4` (x u16, y u16) and tapping the d-pad until it matches;
  print `FAILED` after 120 steps. Blind tap counting broke repeatedly once animations moved the cursor.

`test/rw_lib.py`: a small player on top of these (`go`, `a`, `b`, `menu(index)`, `end_turn()` = open menu, UP, A,
`rewind()` = pick the entry by index, DOWN, A, `waitidle`, `dumpall NAME` = EWRAM 0x40000 + IWRAM 0x8000).
Find the entry index from the table in the ROM under test rather than hard-coding it. A power animation needs a
fixed wait (700 frames) before `waitidle`; phase and cursor state do not show it.

`test/rw_states.py` (after `make_states.sh` and `mkstates.py`): builds the scenario states. Staging recipe that
gives a consistent battle from pokes: poke units with `scn.py` (and cells: tile u16 at `gMap+0xA22+2c`, terrain
at `+0x1432+c`, property byte at `+0x193A+c`; neutral city = 0x1C2 / 0x06 / 0x02), then in-game Save, then let
the game load it (on the base ROM: reset, START, START, A, A = Continue), then End turn so that the next human
turn takes a snapshot. "Save over existing data?" defaults to No: press LEFT before A. Army 2 becomes human with
`poke8 army2+0x1B 1`; a full CO meter with `poke32 army+0x20 0x7530` (do it one turn earlier so the snapshot
contains it).

### 11.2 The comparison ("named regions")

`test/rw_cmp.py A B`: byte-compare these in two dumps and name the first difference:

`gMap+0x00..0xA21` (header, both unit planes), `gMap+0xA22..0x1E41` (tiles, terrain, property), `gMap+0x1E42`
(0x508, vision), units `0x02019F34` (0xC00), armies `0x0201AB34` (0x208), `0x0201AD3C` (0x400),
`0x0201226C` (0x1D4), settings `0x03004310` (0x48), `0x03004880` (12), RNG `0x03001D30` (4), day, army, cursor,
script slots `0x03001D50` (240), `0x03003200` (40), `0x03002F44` (2), `0x03000DA4` (2), `0x030031E0` (8),
`0x03004280` (128), `0x03003580` (8), `0x030031F8` (4), `0x03001D44` (4), phase, cursor state, pause counter,
flood army `0x03004870`, frame callbacks `0x03000000` (0x40), threat header `0x0203E000` (0x14).

For hack-vs-base comparisons leave out the threat header; everything else must match.

### 11.3 Checks

| Id | Check | Pass condition | Quick | Full |
|---|---|---|---|---|
| A | rewind-equivalence, 6 scenarios of 5.3 | `T0 = R`, `A1 = B1`, `A2 = B2` on the named regions; no TIMEOUT/FAILED | all 6 | all 6 |
| B | vanilla-equivalence (replaces the byte-exact `vanilla_equiv.sh`) | hack vs base, same inputs, 2 turns with CPU turns, 5 scenarios: named regions equal; whole-RAM differences only inside the ranges of 5.4 (allow list in the script) | 2 scenarios | 5 |
| C | counter and visibility | entry absent in a state loaded mid-turn with zeroed block; present after the next turn start; `Rewind 3/2/1`; absent after 3; `uses` per army in hot seat; `snaps` rises by exactly 1 per human turn and by 0 during Unit/Intel lists, a fight, a build, Save, CO power | yes | yes |
| D | confirm menu | B and `No` return to the map menu with nothing changed (named regions + `uses`); pause counter back to 0 after closing | yes | yes |
| E | screen (not prototyped as a script; done by eye in the spec phase) | after a rewind, with the cursor moved back to the same cell, some frame within the next 64 equals the turn-start screenshot outside unit cells; HUD power bar colour equal; callbacks list equal (in A already) | 1 scenario | 6 |
| F | Field Training | lesson 1 played with fixed inputs: hack vs base named regions equal, `valid == 0` throughout | yes | yes |
| G | Continue | Save, reset, Continue on the hack: entry present, named regions (minus RNG, which the original's Continue also changes) equal to the saved turn; then check A's `A1 = B1` from there | - | yes |
| H | garbage RAM | fill `0x0203E500..0x0203F91F` with 0xA5 in a mid-turn state: no entry, no crash, next turn works | yes | yes |
| I | random turns | per seed: from a scenario state, N random inputs (d-pad, A, B) while day and army are unchanged and the battle still runs, `waitidle`, B until no menu, rewind, compare with T0; then a fixed X and `A1 = B1`. Seeds where the monkey ended the turn or used all rewinds are reported as skipped, not failed | 3 seeds x 150 inputs | 60 seeds x 400, all 6 scenarios |
| J | long game | 10 days on Spann Island vs CPU, rewind once per day at a random point: each rewind `T0 = R`; final state equal to a run with the same effective inputs and no rewinds | - | yes |
| K | A held | hold A for 120 frames starting on `Restart`: game idle afterwards, `T0 = R` | - | yes |
| L | v0.1 suite | smoke, fuzz, drawcheck, soak, stress, ramfill unchanged; ramfill range reduced to `0x0203F920..0x0203FFFF` on the hack, full range on base | as today | as today |
| M | timing | `maxcycles RewindTurnVeneer..+6` per scenario below 250,000 | yes | yes |

`local-suite/suite_runner.py` gets jobs `rw-states`, `rw-eq-<scenario>`, `rw-veq-<scenario>`, `rw-ui`,
`rw-screen`, `rw-training`, `rw-continue`, `rw-garbage`, `rw-monkey-<scenario>-<seed>`, `rw-long`, `rw-hold`,
`rw-timing`. Target: quick mode stays under 5 minutes on 2 cores (the six equivalence scenarios took about 90 s
in the spec phase). Update `local-suite/README.md`, `known-issues.txt`, `TEST_CHECKLIST.txt`.

The implementer must show that the suite can fail: build three broken variants from a copy of `src/` and confirm
at least one job fails for each: (1) no RNG write-back in H5, (2) no `Game_InstallFrameCallbacks`, (3) no tile
plane copy.

### 11.4 Playtest checklist for Andrew (short)

1. Vs battle: move, attack, build; map menu, `Rewind 3`, `Restart`. Everything back, entry says `Rewind 2`.
2. Attack the same way twice with a rewind between: same damage.
3. Campaign mission with dialogue at day start: rewind mid-turn, the dialogue does not replay, later events do.
4. Fog map, design map, a CO power, then rewind.
5. Use all 3; entry gone. Next map: 3 again.
6. R on a selected unit still shows the threat view.

---

## 12. Implementation steps (in order; each has an accept criterion)

1. **Tooling.** Add `waitidle`, `idleb`, `goto` to `tools/gbarun.c`; write `test/rw_lib.py`, `rw_cmp.py`,
   `rw_states.py`. Accept: on `base.gba`, the six scenario states build from a cold boot; a scripted turn
   (capture, attack, End, CPU turn) run twice gives equal named regions.
2. **Reproduce the finding on the base ROM.** Test ROM = base with the word at `0x0828B73C` set to `0x0802E0FD`
   (Options runs the debug load). Accept: Save, play, "Options": state back; frame callback list all zero
   afterwards. This is the negative control for check A; keep it as a script, never ship the ROM.
3. **Skeleton.** `src/rewind.c` with the struct, `magic` handling, H5 veneer and patch, snapshot only (no menu).
   Accept: `snaps` +1 per human turn; `valid`, `snapDay`, `snapArmy` right in all six scenarios; check B passes
   (the hack with no menu entry is behaviourally the base game); check M.
4. **Menu entry.** Relocated table, H6, label, `MenuState`; select handler does nothing but close the menu.
   Accept: check C (visibility part), 7-entry menu screenshot with `Power`, v0.1 suite (L).
5. **Restore** without confirm (`REWIND_CONFIRM 0`). Accept: check A, E, H, K.
6. **Confirm menu.** Accept: check D; A again through the confirm path.
7. **Modes.** Field Training, link flag, Continue. Accept: F, G.
8. **Config switches** R1..R5, R7 and `REWIND_ENABLE 0`. Accept: each variant builds from a copy of `src/` and
   its matching check passes; `REWIND_ENABLE 0` equals v0.1.1 except the version text.
9. **Suite integration** and the three broken-variant runs (11.3). Accept: quick suite green, each broken ROM red.
10. **Full suite once in the cloud** with reduced sizes (I: 10 seeds), then hand the real full run to Andrew.
11. **Docs and version** (section 15), build folder, patches, changelog.

Stop and report instead of improvising if: check A fails in a way that is not a script timing problem; any game
routine of 4.1 behaves differently from its description; the menu table bytes in the base ROM differ.

---

## 13. Risks and open points

| # | Risk | Assessment | Mitigation |
|---|---|---|---|
| 1 | A piece of battle state that is neither in the blob nor rebuilt, and that the original's Continue resets through `0x0801F02C` / `0x08024D5C` | none found in six scenarios including CPU turns (`A2 = B2`), but the campaign has 20+ missions with their own scripts | checks I and J; Andrew's campaign playtest; step 12 stop rule |
| 2 | Campaign scripted events: a script that keeps state outside the 10 slots and the variables of 4.2 | the original's own mid-turn Save relies on the same blob, so such a script would also break Save/Continue | mission 1 tested; later missions are playtest items (list them in the checklist as they are tried) |
| 3 | Field +0x00 of the menu entry is not understood | copied from Save (0x25), entry behaves correctly in all tests | if a help text or sound turns out to hang on it, pick the value by test |
| 4 | Link play cannot be tested | feature off by the same flag that hides Save | none possible headlessly; say so in the README |
| 5 | Real hardware and other emulators | no timing tricks, no new hardware access, only game routines; H5 costs half a frame once per turn | Andrew's handheld playtest |
| 6 | 14-frame redraw without fade may look abrupt | it is one clean redraw (screenshots) | option: wrap the restore in the game's fade procs (`0x0800F729` steps in the Continue proc script at `0x08281ABC`); not in scope |
| 7 | Uses refill by power cycle or Save/reset/Continue | inherent to "no save-format change" | documented |
| 8 | Rev 1 | unsupported, as in v0.1 | `build.py` refuses it |
| 9 | Shared-counter variant (R2 = 0) and R6 alternative are specified but were not prototyped | small | variant builds in step 8 |

**Fallback if the menu entry had proved too risky** (it did not; the entry is a table copy plus one literal):
the simplest alternative would be a button chord in the idle state (for example SELECT+L) through a new `bl` hook
in the idle handler `0x0802EFBC`. v0.1 section 2.1 showed that state has no free single button, a chord is easy
to hit by accident, and there is no place to show the remaining uses. Not recommended.

**Option, not in scope: stepping back to earlier turns.** Each snapshot is 5096 bytes; the proven-free block has
room for one. A second or third needs new free RAM, and the candidates noted in v0.1 section 16
(`0x0201FD9D..`, `0x02028BC9..`) are unproven and partly used (5.1 group 2 touches `0x02020000..0x02023FFF`).
A cheaper variant is storing only blob differences, but the benefit is small next to the risk. Not cheap, so not
proposed.

**R6 alternative.** To make Rewind unavailable after Continue until a real turn start: hook the `bl 0x0801640C`
at `0x08015EE0` to set a "resumed" flag that H5 turns into `valid = 0`. One more hook; decide only if Andrew
wants it.

---

## 14. Reference prototype (non-normative)

Cloud scratch `spec02/proto/` (`src/rewind.c`, 809 bytes of code; `build_proto.py`; ROM SHA-1
`5f7cab93490ccd9311b591df2bdf75910b3a5b81`, never copied out of the cloud workspace) with the harness scripts
`spec02/eq.py` (check A), `veq.py` (check B), `play.py`, `stage.py`, `st_big.py`, `gbarun2.c`. The scratch folder
may be deleted; the essential source is reproduced here.

```c
void Rewind_OnHumanTurn(void)
{
    u32 a = (CUR_ARMY - 1) & 3;
    init();                                   /* magic check */
    if (R->restoring) {
        R->restoring = 0;
        RNG = *(u32 *)(R->blob + 0xDA8);
        set_label();
        return;
    }
    R->valid = 0;
    if (SETTINGS[1] == 0 || SETTINGS[0x32]) return;
    if (DAY == 1) R->uses[a] = RW_USES;
    Game_Pack(0);
    Game_Memcpy(R->blob, BLOB, BLOB_SIZE);
    Game_Memcpy(R->tiles, TILES, MAP_W * MAP_H * 2);
    R->snapDay = DAY; R->snapArmy = CUR_ARMY; R->mode = SETTINGS[1]; R->mapId = SETTINGS[2];
    R->valid = 1;
    set_label();
}

void Rewind_ConfirmYes(void)
{
    Game_CloseMenu();
    if (Rewind_MenuHidden()) return;
    R->uses[(CUR_ARMY - 1) & 3]--;
    R->count++;
    Game_Memcpy(BLOB, R->blob, BLOB_SIZE);
    Game_Unpack();
    Game_Memcpy(TILES, R->tiles, MAP_W * MAP_H * 2);
    Game_Rebuild();
    Game_InstallFrameCallbacks();
    R->restoring = 1;
}
```

Differences between prototype and spec (the spec wins): struct layout (section 8), the terrain-list end-mark
check, the mode/map check in `MenuState`, the `snaps` counter, the threat-state reset, config constants.

Lessons that cost time: (1) the debug load looks perfect on a small map and silently kills the frame callbacks;
compare the callback list, not the screen. (2) "Save over existing data?" defaults to No. (3) After a CO power
animation the cursor is elsewhere; never count taps. (4) Entry indices shift when `Power` is shown; End = UP
from the top. (5) States staged with the raw debug load carry an empty callback list until the next battle
animation; stage with Continue instead.

---

## 15. Docs and bookkeeping to update with the implementation

- `docs/1-overview.md`, `docs/2-engineering.md`, `docs/3-technical.md`: new rewind section at each level
  (level 2: what a suspend save is and why reusing it beats copying RAM; level 3: sections 4 to 6 of this file,
  the debug-load finding, dead ends).
- `README.md`, `CHANGELOG.md` (v0.2), `TEST_CHECKLIST.txt` (11.4), `AGENTS.md` (one line: rewind restores through
  the game's Pack/Unpack/Rebuild; never add hand-copied RAM), `RESUME.md` after every step.
- `local-suite/README.md`, `local-suite/known-issues.txt`, `test/README.md` (new tools, states, checks).
- `spec/SPEC-v0.1.md` section 16: add a pointer to this file (the RNG and free-RAM notes there are superseded).
- Project tracker, online sheet and the Context status doc are for the coordinator session.
- Tracked files use repo-relative paths only; no ROMs or saves in the repository.
