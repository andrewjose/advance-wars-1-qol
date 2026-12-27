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
