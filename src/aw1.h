/* aw1.h: what the hack knows about Advance Wars (USA) Rev 0. Addresses are from spec section 4; every one of
 * them is wrong for Rev 1. Function addresses live in link.ld.
 *
 * GBA background for C programmers: there is no operating system. 0x02xxxxxx and 0x03xxxxxx are RAM,
 * 0x04xxxxxx are hardware registers, 0x08xxxxxx is the cartridge ROM. The screen redraws 60 times a second,
 * one "scanline" at a time (228 per frame, 160 of them visible). A background "tilemap" is a grid of 16-bit
 * entries: tile number in the low 10 bits, palette bank (16 colours) in the top 4 bits. */
#ifndef AW1QOL_AW1_H
#define AW1QOL_AW1_H

typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef short s16;
typedef unsigned int u32;

/* ---- pointers to the game's main tables (ROM words that point into RAM) ---- */
#define MAP        (*(u8 **)0x08282C28)     /* map struct */
#define UNITS      (*(u8 **)0x08282C2C)     /* 256 unit records; unit id = ((army-1) << 6) | slot */
#define ARMIES     (*(u8 **)0x08282C30)     /* army structs, index 1..4 */
#define FLOODWORK  (*(u8 **)0x08285A30)     /* work area of the movement-range ("flood fill") routine */

/* ---- map struct ---- */
#define MAP_W      (*(u16 *)(MAP + 0x00))
#define MAP_H      (*(u16 *)(MAP + 0x02))
#define SCROLL_X   (*(s16 *)(MAP + 0x04))   /* pixels */
#define SCROLL_Y   (*(s16 *)(MAP + 0x06))
#define CAM_X      (*(u16 *)(MAP + 0x0C))   /* cells */
#define CAM_Y      (*(u16 *)(MAP + 0x0E))
#define UNIT_PLANE (MAP + 0x12)             /* unit id per cell, only the units the viewer can see */
#define TERRAIN    (MAP + 0x1432)           /* per cell: bits 0..4 terrain id, bits 5..7 owning army */
#define ROW_OFFSET ((u16 *)(MAP + 0x4682))  /* cell index = ROW_OFFSET[y] + x */
#define TILE_PLANE ((u16 *)(MAP + 0x0A22))  /* per cell: the tile drawn there (terrain is rebuilt from it) */
#define MAX_CELLS  0x508                    /* room in each map plane. Stock maps go up to 46 x 28 = 1288 cells */
#define DESIGN_MAP_CELLS 600                /* player-made maps are at most 30 x 20 */
#define CELL_PIXELS_SHIFT 4                 /* a map cell is 16 x 16 pixels */

/* ---- unit record ---- */
#define UNIT_SIZE       12
#define UNIT_ID_COUNT   256
#define UNIT_SLOT_MASK  63
#define UNIT_SLOTS      50                  /* slots 1..50 of each army are used */
#define U_TYPE          0                   /* 0 = empty slot */
#define U_FLAGS         1
#define U_X             2
#define U_Y             3
#define U_HP_AMMO       4                   /* u16: bits 0..6 HP, bits 7..10 primary ammo */
#define U_FUEL          6                   /* bits 0..6 */
#define UFLAG_DIVED     0x20
#define AMMO_SHIFT      7                   /* position of the ammo field in U_HP_AMMO */
#define AMMO_MASK       (0xF << AMMO_SHIFT)
#define UNIT_APC        7                   /* unit type id */

/* ---- unit type table ---- */
#define UNIT_TYPE(t)    ((const u8 *)(0x08282FCC + (t) * 0x70))
#define UT_MOVE         0x0C
#define UT_MAX_AMMO     0x0D
#define UT_MAX_FUEL     0x12
#define UT_CLASS        0x14
#define UT_SUPPLIED_BY  0x24                /* one flag per terrain id: an owned one resupplies this type */
#define UT_FUEL_BURN    0x38                /* fuel used per day, per terrain id */
#define CLASS_CAN_CRASH 0x30                /* air and sea: lost when the daily burn empties the tank */
#define DIVED_FUEL_BURN 5
#define UT_MIN_RANGE    0x10
#define UT_MAX_RANGE    0x11

/* ---- damage tables: (attacker-1) * TYPE_COUNT + (defender-1); 0 = cannot attack ---- */
#define TYPE_COUNT      24
#define PRIMARY_DMG     ((const u8 *)0x08283ABC)
#define SECONDARY_DMG   ((const u8 *)0x08283CFC)
#define DIVED_DMG       ((const u8 *)0x08283F3C)  /* primary vs a dived submarine, indexed by attacker-1 */

/* ---- army struct ---- */
#define ARMY_SIZE       0x68
#define ARMY_COUNT      4                   /* armies are numbered 1..4 */
#define A_CO            0x1D
#define A_POWER         0x1E                /* 1 = CO power active */
#define A_TEAM          0x26                /* same value = same side */

/* ---- CO table: per CO a 0x124 block holding one 0x80 sub-block per power state ---- */
#define CO_TABLE        0x08284980
#define CO_STRIDE       0x124
#define CO_POWER_STRIDE 0x80
#define CO_MODS         0x40                /* pointer[25] to the per-unit-type modifier record */
#define COMOD_MOVE      7                   /* s8 bonus */
#define COMOD_RANGE     9                   /* s8 bonus */
#define COMOD_FUEL_BURN 10                  /* s8, added to the daily burn */
#define CO_OLAF         3                   /* his power makes it snow */
#define SETTINGS        ((u8 *)0x03004310)
#define S_MODE          1                   /* 0 Field Training, 1 Campaign, 2 War Room, 3 Vs */
#define MODE_TRAINING   0
#define S_MAP_ID        2                   /* map number */
#define S_LINK          0x32                /* non-zero in link play (the game hides Save by it) */
#define DESIGN_MAP_FIRST 0xA4               /* player-made maps: their tiles are not in the suspend blob */
#define DESIGN_MAP_LAST  0xAF
#define S_CO_ENABLED    8
#define S_WEATHER       0x2C                /* now: 0 clear, 1 snow, 2 rain */
#define S_WEATHER_RULE  0x2D                /* match option */
#define S_WEATHER_BASE  0x2F                /* what a CO's weather change reverts to */
#define WEATHER_SNOW    1
#define WEATHER_RULE_FIXED 2                /* the game never reverts under this option */

/* ---- other game RAM ---- */
#define ROW_TABLE       ((u8 **)0x03003600) /* row pointers of the plane the game is currently working on */
#define ROW_TABLE_LEN   40                  /* up to 0x030036A0; the tallest map has 39 rows */
#define WORK_W          0x20                /* map size bytes inside FLOODWORK, set by SetWorkingMapPlane */
#define WORK_H          0x21
#define FLOOD_ARMY      (*(u16 *)0x03004870)
#define CURRENT_ARMY    (*(u16 *)0x030036AC)  /* whose turn it is */
#define CURSOR_STATE    (*(u16 *)0x030035EC)
#define STATE_SELECTED  1                   /* a unit is selected, its move range is shown */
#define SELECTED_UNIT   (*(u8 **)0x03004464)
#define KEY_STRUCT      (*(u16 **)0x030031B4)
#define KEYS_NEW        2                   /* index of the "newly pressed" word */
#define KEY_R           0x0100
#define FRAME_COUNT     (*(u32 *)0x03004358)
#define SFX_TICK        0x67
#define DAY             (*(u16 *)0x03004420)

/* ---- turn rewind (spec/SPEC-v0.2.md section 4) ---- */
#define RNG_STATE       (*(u32 *)0x03001D30)
#define CURSOR_X        (*(u16 *)0x030036A4)    /* cells */
#define BATTLE_BLOB     ((u8 *)0x0202D000)      /* the game's buffer for the suspend save */
#define BLOB_SIZE       0xF38                   /* same on every map */
#define BLOB_RNG        0xDA8                   /* offset of the random number state inside the blob */
#define BLOB_TERRAIN    0xDB8                   /* list of {x, y, u16 tile} changes, ended by tile 0xFFFF */
#define BLOB_TERRAIN_SLOTS 92                   /* 91 changes and the end mark fit before 0xF28 */

/* ---- video ---- */
#define VCOUNT          (*(volatile u16 *)0x04000006)   /* scanline now being drawn, 0..227 */
#define SCANLINES       228
#define BG0_MAP         ((u16 *)0x02012B40) /* RAM copy of the range overlay tilemap, 32 x 32 entries */
/* The game keeps RAM copies ("shadows") of video settings and uploads them during every vertical blank. */
#define PAL_SHADOW      ((u16 *)0x03001EF0)
#define BLEND_OVERLAY   (*(u16 *)0x03001E60)    /* BLDALPHA low byte: weight of the overlay (BG0) */
#define BLEND_MAP       (*(u16 *)0x03002F30)    /* BLDALPHA high byte: weight of what is under it */

#define PAL_BYTES       32                  /* one bank of 16 colours */
#define BANK_VANILLA    8                   /* the game's own blue/red range colours */
#define BANK_THREAT     10                  /* borrowed: red; constant content at PAL10_ROM */
#define BANK_SAFE       11                  /* borrowed: blue; not used by any tilemap in cursor state 1 */
#define PAL10_ROM       ((const u16 *)0x08094E2C)
#define CYCLE_LEN       15                  /* colours 1..15 of a bank rotate through the cycle */

#define TILE_STRIPES    0x170               /* four tiles 0x170..0x173 make one striped cell */
#define TILE_BLANK      0x174               /* fully transparent */
#define ENTRY(tile, bank) ((u16)((tile) | ((bank) << 12)))
#define RGB15(r, g, b)  ((u16)((r) | ((g) << 5) | ((b) << 10)))

/* ---- game functions (addresses in link.ld) ---- */
void SetWorkingMapPlane(u8 *plane);             /* point ROW_TABLE at another plane */
void GenerateUnitMovementMap(u8 *unit);         /* fill the working plane with move costs, 0xFF = unreachable */
u8   IsMapCursorSettled(void);
void ClearBg0Tilemap(void);
void SyncBg0(void);                             /* request upload of BG0_MAP */
void PalWrite(const void *src, u32 offset, u32 length);   /* into PAL_SHADOW, and schedule the upload */
void PlaySfx(u32 id);
int  GameMod(int a, int b);                     /* the game's signed modulo; we link no compiler library */

void Game_Pack(u32 flag);                       /* battle -> suspend blob at BATTLE_BLOB; 0 = player in control */
void Game_Unpack(void);                         /* suspend blob -> battle RAM */
void Game_Rebuild(void);                        /* terrain plane and the whole battle screen, from RAM; blocks ~14 frames */
void Game_InstallFrameCallbacks(void);          /* per-frame callbacks (palette cycles, camera, sprites) */
void Game_CloseMenu(void);
void Game_MenuRemember(void);                   /* keep the map menu cursor before opening a submenu */
void Game_HideMapHud(void);
void Game_OpenMenu(const void *table, u32 x, u32 a, u32 b, u32 index);
void Game_PauseMapAnim(void);
void Game_BackToMapMenu(void);                  /* reopen the map menu at the remembered entry */
void Game_Memcpy(void *dst, const void *src, u32 n);

#endif
