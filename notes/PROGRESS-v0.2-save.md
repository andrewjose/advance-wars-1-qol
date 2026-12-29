# v0.2 playtest save "Andrew" (2026-12-28)
- Done: `Advance Wars 1 QoL v0.2 playtest saves/Andrew.sav` = `Andrew.srm` (64 KiB flash, MD5 25348f3947a7a391739982d73990988a). Rebuild: `python3 tools/make_andrew_save.py OUT.sav BASE.gba` (needs tools/gbarun).
- Rank: A on all 14. S is impossible in Field Training: `0x0803978C` returns 5 (S) only for score > 949 and mode byte `0x03004311` != 0; a perfect 100/100/100 shows A in game.
- Save block `0x0201226C`: +0x00 name, +0x10/+0x14 coins/total, +0x1D progress (1 = training, 2 = training done, opens Campaign/War Room/Design), +0x1E last listed mission, +0x1F current mission, +0x1C0..3 suspended-battle flags, +0x1C4..0x1D1 Field Training ranks (0xFF none, 4 = A). Written by `0x0801698C` / `0x08039F30`. Map ids 0x74..0x81.
- Method: battles were not played out. In each mission enemy armies are marked defeated and control state `0x0300357C` = 0xE (battle over); the game then does Victory, rank, progress and flash. The save question defaults to No after the first save (LEFT first).
- Check: a really played mission 1 win gives the same records, progress block and settings as the forced one (only the name differs).
- Verified after power cycle on base and v0.1.1: 14 A ranks, menu, Campaign New reaches mission 1, War Room list and records empty, 0 coins. Not done: v0.2 ROM, other emulators, real hardware.
