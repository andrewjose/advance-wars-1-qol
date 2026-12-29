/* New code goes into unused (0xFF filled) ROM. No .data/.bss: build.py rejects them. */
SECTIONS {
  . = 0x083F7B80;
  .text : { *(.text.entry) *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.comment) *(.ARM.attributes) *(.note*) }
}

/* RAM block of the hack (free EWRAM) */
gThreat = 0x0203E000;

/* Game functions, Rev 0. Bit 0 set = Thumb code. */
SetWorkingMapPlane           = 0x0801D11D;
GenerateUnitMovementMap      = 0x0801D93D;
IsMapCursorSettled           = 0x0802EF01;
ClearBg0Tilemap              = 0x080118E5;
SyncBg0                      = 0x080117D9;
PalWrite                     = 0x08011349;
PlaySfx                      = 0x0803D855;
GameMod                      = 0x0807B64D;
DrawRangeOverlayCellAt_Orig  = 0x080201AD;

/* Turn rewind (v0.2): its own part of the same free RAM block, and the routines of spec/SPEC-v0.2.md 4.1 */
gRewind = 0x0203EA80;
Game_Pack                    = 0x08016075;
Game_Unpack                  = 0x0801640D;
Game_Rebuild                 = 0x080167F5;
Game_InstallFrameCallbacks   = 0x08038199;
Game_CloseMenu               = 0x080195DD;
Game_MenuRemember            = 0x080199F1;
Game_HideMapHud              = 0x08021DCD;
Game_OpenMenu                = 0x08019395;
Game_PauseMapAnim            = 0x080351F5;
Game_BackToMapMenu           = 0x0802E625;
Game_Memcpy                  = 0x0807A841;
