/* rewind.c: turn rewind, "restart this turn" from the map menu (spec/SPEC-v0.2.md).
 *
 * The game already has a complete description of a battle: the suspend save. Pack() builds it in RAM, Unpack()
 * reads it back, Rebuild() redraws the battle from RAM. We keep one such blob, taken when a human army gets
 * control, and play it back on request. No list of "RAM to copy" is maintained here, and none must be added:
 * the only extra data is the tile plane of player-made maps, which the blob does not carry.
 *
 *   Rewind_OnHumanTurn  H5: take the snapshot (or, right after a rewind, put the random number state back)
 *   Rewind_MenuState    map menu: is "Rewind N" shown?
 *   Rewind_MenuSelect   map menu: open the "No / Restart" question
 *   Rewind_ConfirmYes   restore
 *
 * No .data/.bss: all state is in gRewind, in free RAM, and may be garbage at power-on (hence `magic`). */
#include <stddef.h>
#include "config.h"
#include "aw1.h"

#if REWIND_ENABLE

struct Rewind {                     /* at 0x0203EA80, after gThreat; the tests read this layout */
    u32 magic;
    u8 valid;                       /* a snapshot of the current turn exists */
    u8 restoring;                   /* set by the restore, cleared by the next pass through H5 */
    u8 snapArmy;
    u8 rewinds;                     /* diagnostic: rewinds since power-on (wraps) */
    u16 snapDay;
    u8 snapMode, snapMap;
    u8 uses[4];                     /* uses left, index army - 1 (only [0] when the counter is shared) */
    u8 snaps;                       /* diagnostic: snapshots since power-on (wraps) */
    u8 pad[3];
    char label[12];                 /* the menu entry's text, "\t<icon>Rewind N" */
    u8 blob[BLOB_SIZE];
    u16 tiles[DESIGN_MAP_CELLS];     /* player-made maps only */
};
_Static_assert(offsetof(struct Rewind, valid) == 0x04, "layout");
_Static_assert(offsetof(struct Rewind, uses) == 0x0C, "layout");
_Static_assert(offsetof(struct Rewind, label) == 0x14, "build.py points the menu entry here");
_Static_assert(offsetof(struct Rewind, blob) == 0x20, "layout");
_Static_assert(offsetof(struct Rewind, tiles) == 0xF58, "layout");
_Static_assert(0x0203EA80 + sizeof(struct Rewind) <= 0x02040000, "beyond the end of RAM");
_Static_assert(REWIND_USES >= 1 && REWIND_USES <= 9, "one digit in the label");
_Static_assert(1 + sizeof REWIND_ICON - 1 + sizeof REWIND_LABEL - 1 + 2 <= 12, "label too long");

extern struct Rewind gRewind;
#define R (&gRewind)
#define RW_MAGIC 0x31445752u        /* "RWD1" */

void Threat_OnRewind(void);

/* which counter the current army uses */
static u32 slot(void)
{
#if REWIND_USES_PER_ARMY
    return (CURRENT_ARMY - 1) & 3;
#else
    return 0;
#endif
}

static void set_label(void)
{
    static const char text[] = "\t" REWIND_ICON REWIND_LABEL;
    u32 i;
    for (i = 0; i < sizeof text - 1; i++)
        R->label[i] = text[i];
    R->label[i++] = (char)('0' + R->uses[slot()]);
    R->label[i] = 0;
}

static u32 mode_allowed(void)
{
    if (SETTINGS[S_MODE] == MODE_TRAINING && !REWIND_IN_TRAINING)
        return 0;
    return SETTINGS[S_LINK] == 0;
}

static u32 is_design_map(void)
{
    return SETTINGS[S_MAP_ID] >= DESIGN_MAP_FIRST && SETTINGS[S_MAP_ID] <= DESIGN_MAP_LAST;
}

/* Pack() lists the tiles that differ from the stock map without checking for room (an original bug). If the end
 * mark is not inside the blob, the blob is not a complete description of this battle. */
static u32 terrain_list_fits(void)
{
    u32 i;
    for (i = 0; i < BLOB_TERRAIN_SLOTS; i++)
        if (*(const u16 *)(BATTLE_BLOB + BLOB_TERRAIN + 4 * i + 2) == 0xFFFF)
            return 1;
    return 0;
}

/* H5: the turn machine is about to hand control to a human army. That happens once at the start of every human
 * turn, once after Continue, and once after each of our restores; never at any other time. */
void Rewind_OnHumanTurn(void)
{
    u32 wasValid, a, i, cells;

    if (R->magic != RW_MAGIC) {
        R->magic = RW_MAGIC;
        R->valid = R->restoring = R->rewinds = R->snaps = 0;
        for (i = 0; i < 4; i++)
            R->uses[i] = REWIND_USES;
    }
    if (R->restoring) {
        R->restoring = 0;
        if (R->snapArmy == CURRENT_ARMY && R->snapDay == DAY) {
            /* Rebuild() drew random numbers (weather particles): give the battle its saved state back */
            RNG_STATE = *(const u32 *)(R->blob + BLOB_RNG);
            set_label();
            return;                     /* the snapshot stays as it is */
        }
    }
    wasValid = R->valid;
    R->valid = 0;
    if (!mode_allowed())
        return;
    a = slot();
    /* Another battle's counters (a different save was continued): start afresh. */
    if (R->snapMode != SETTINGS[S_MODE] || R->snapMap != SETTINGS[S_MAP_ID])
        for (i = 0; i < 4; i++)
            R->uses[i] = REWIND_USES;
    /* A new battle starts on day 1. With one shared counter only its first human army refills it. */
    if (DAY == 1 && (REWIND_USES_PER_ARMY || !(wasValid && R->snapDay == 1 && R->snapMode == SETTINGS[S_MODE]
                                               && R->snapMap == SETTINGS[S_MAP_ID])))
        R->uses[a] = REWIND_USES;

    Game_Pack(0);
    cells = (u32)MAP_W * MAP_H;
    if (is_design_map() ? cells > DESIGN_MAP_CELLS : !terrain_list_fits())
        return;
    Game_Memcpy(R->blob, BATTLE_BLOB, BLOB_SIZE);
    if (is_design_map())                /* any other map: the blob lists the changed tiles */
        Game_Memcpy(R->tiles, TILE_PLANE, cells * 2);
    R->snapDay = DAY;
    R->snapArmy = (u8)CURRENT_ARMY;
    R->snapMode = SETTINGS[S_MODE];
    R->snapMap = SETTINGS[S_MAP_ID];
    R->snaps++;
    R->valid = 1;
    set_label();
}

/* Map menu entry state: 0 = shown, 1 = hidden. No side effect except refreshing the label. */
u32 Rewind_MenuState(void)
{
    if (R->magic != RW_MAGIC || !R->valid || R->snapDay != DAY || R->snapArmy != CURRENT_ARMY)
        return 1;
    if (R->snapMode != SETTINGS[S_MODE] || R->snapMap != SETTINGS[S_MAP_ID] || !mode_allowed())
        return 1;
    if (R->uses[slot()] == 0)
        return 1;
    set_label();
    return 0;
}

/* The restore. The order Unpack, tiles, Rebuild, callbacks is that of the game's own Continue. */
void Rewind_ConfirmYes(void)
{
    Game_CloseMenu();
    if (Rewind_MenuState() != 0)
        return;
    R->uses[slot()]--;
    R->rewinds++;
    Game_Memcpy(BATTLE_BLOB, R->blob, BLOB_SIZE);
    Game_Unpack();
    if (is_design_map())
        Game_Memcpy(TILE_PLANE, R->tiles, (u32)MAP_W * MAP_H * 2);  /* same map: same size as at the snapshot */
    Game_Rebuild();
    Game_InstallFrameCallbacks();       /* Rebuild empties the list; without this animations and camera stop */
    Threat_OnRewind();
    R->restoring = 1;                   /* H5 runs again next frame and finishes the job */
}

#if REWIND_CONFIRM
static void confirm_no(void)
{
    Game_CloseMenu();
    Game_BackToMapMenu();
}

static u32 always_shown(void)
{
    return 0;
}

/* game menu format, 8 words per entry: id, state, 0, 0, 0, select, cancel, label; ended by id 0xFF */
static const u32 kRewindConfirmMenu[] = {
    0, (u32)always_shown, 0, 0, 0, (u32)confirm_no, (u32)confirm_no, (u32)"No",
    0, (u32)always_shown, 0, 0, 0, (u32)Rewind_ConfirmYes, (u32)confirm_no, (u32)("\t" REWIND_ICON "Restart"),
    0xFF, 0, 0, 0, 0, 0, 0, 0,
};

/* map menu entry: open the two-line question the way the game opens its own submenus, cursor on "No" */
void Rewind_MenuSelect(void)
{
    u32 x = ((int)CURSOR_X - (SCROLL_X >> 4) <= 6) ? 0x14 : 1;
    Game_MenuRemember();
    Game_CloseMenu();
    Game_HideMapHud();
    Game_OpenMenu(kRewindConfirmMenu, x, 1, 1, 0);
    Game_PauseMapAnim();
}
#endif

#endif /* REWIND_ENABLE */
