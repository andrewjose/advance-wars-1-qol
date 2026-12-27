# AW1 QoL v0.1 threat range - spec work PROGRESS (newest first at bottom of each section)

## How to resume
- Workspace /home/claude/aw1. ROM base.gba (Rev0). Disassembly: `python3 re/disasm_all.py` -> re/dis.txt (linear thumb, BL targets, literals).
- Interactive stepping: `python3 test/go.py IN OUT 'cmd; cmd'` (states in test/states/*.st; sheet at /tmp/s.png).
- States: name_A -> menu_try -> menu_try2 -> modesel -> modemenu -> vs_mapsel -> vs1 (Teams) -> rules -> bat_nofog / bat_fog (Brace Range 15x10, Andy vs Max COM, day 1, cursor at 0,8).

## Findings (runtime-confirmed unless noted)
- ROM global pointer block: 0x08282C28 -> gMap 0x020157F8 ; 0x08282C2C -> gUnits 0x02019F34 ; 0x08282C30 -> 0x0201AB34 ; 0x08282C34 -> 0x0201AD3C ; 0x08282C38 -> 0x03004500
- Unit record 12 bytes same as AW2 (type,flags,x,y,hp:7 ammo:4,fuel:7...). unit(a,i) = gUnits + ((a-1)*64+i)*12, i=1..50.
- Map struct: width u16 @0, height u16 @2; planes of 0x508 bytes: unit @0x12, unit2 @0x51A, tile(u16) @0xA22, terrain @0x1432, property @0x193A, visible @0x1E42, @0x234A, move @0x2852, @0x2D5A, @0x3262, @0x376A, @0x3C72, extra @0x417A; rowOffset u16[] @0x4682 (= y*width). unit map byte = ((army-1)<<6)|slot.
- Coordinator supplied static AW2->AW1 name matches in /home/claude/aw1hex/match.txt (READ ONLY, do not modify that dir). Verify each before relying.
- Movement flood = 0x0801CCD4 (runtime-confirmed: writes move plane map+0x2852 on unit select). Called through fn pointer at 0x03000D8C (set by 0x0801CCC4). Step helper 0x0801CEF0. Work struct ptr at ROM 0x08285A30.
- Terrain plane map+0x1432: low 5 bits terrain code, high 3 bits owner army (0x28 = army1 HQ, 0x48 = army2 HQ).
- Unit type table 0x08282FCC stride 0x70: +0 name ptr,+4 wpn1 name,+8 wpn2 name,+0xC move,+0xD maxAmmo,+0xE vision,+0x10 minRange,+0x11 maxRange,+0x12 maxFuel,+0x13 hasSecondary(1),+0x14 class,+0x18 cost/10 u16,+0x60 movement type (0 inf,1 mech,2 tread,3 tires,4 air,5 ship,6 lander).
- Damage tables (index (att-1)*24+(def-1)): primary 0x08283ABC, secondary 0x08283CFC, vs-dived-sub primary 0x08283F3C[att-1]. Damage fn 0x08022BD0; attack outcome 0x08023524 (wrapper 0x0802385C); same-team 0x08025420.
- CO table 0x08284980: block 0x124 per CO; +0x34 ptr[weather] -> move cost [movetype*20+terrain]; +0x40 ptr[powerState*32+unitType] -> per-unit mods (+5 atk%, +6 def%, +7 move bonus s8, +9 range bonus s8).
- **Movement cost table**: via CO block: *(0x08284980 + co*0x124 + 0x34 + weather*4) -> u8[movetype*20 + terrain] ; co index = army.+0x1D if settings[8] else 1.  (terrain = map+0x1432 byte & 0x1F)
- Army struct base *0x08282C30=0x0201AB34 stride 0x68, index = army (1..4): +0 funds, +0x1D CO, +0x1E power state, +0x26 team, +0x27 army bit, +0x28 enemy-army bitmask.
- Settings 0x03004310: [8] CO effects on, [0xD] fog on, [0x2C] weather. Current army u16 0x030036AC; flood army u16 0x03004870. Cursor s16 x,y at 0x030036A4. Key struct ptr 0x030031B4 (+0 held,+4 new).
- Unit plane map+0x12 holds only units VISIBLE to viewer (fog test); map+0x51A is the true occupancy. vis count plane map+0x1E42.
- Cursor state u16 0x030035EC; dispatcher 0x0802EF34: 0 idle 0x0802EFBC, 1 unit-selected 0x0802F164, 2 0x0802F244, 6 held-B range view 0x0802F314.
- Idle keys: A select/menu, B range (0x0802F61C), L next unit, R intel, START minimap, SELECT menu: ALL USED. State 1: only A/B read; L,R,START,SELECT do nothing (runtime-confirmed in Vs).
- held-B path 0x0802F61C: IsDirectArmed 0x080256E8, IsIndirectArmed 0x0802579C, SetWorkingPlane 0x0801D11C (row ptr table 0x03003600), GenerateUnitMovementMap 0x0801D93C, MarkAdjacentToReach 0x0801D394(0x40), FillPlane 0x0801D01C, PaintAttackRange 0x0801D78C(x,y,unit), ShowRangeOverlay 0x08020354(x,y,palAnim), DrawOverlayCell 0x080201AC, HideOverlay 0x080203BC.
- Overlay: BG0 tilemap buffer 0x02012B40, tiles 0x8170..0x8173 (pal 8), blank 0x174.
- Free ROM: 0x083F7B80..0x083FFFFF (0xFF fill, 33,920 bytes).
