/* threat.c: "threat view" for Advance Wars (USA) Rev 0.
 *
 * With a unit selected, R marks every tile on which a visible enemy could attack that unit next turn.
 * The code lives in unused ROM space and is entered through five redirected calls (spec section 6):
 *   ThreatTick         once per frame while a unit is selected: R key, computation, redraw, colours
 *   Threat_OnShowRange the game is about to draw a new range: our result is stale
 *   Threat_OnHideRange the range is going away: give borrowed colours back
 *   DrawCellHook       (hooks.s) redraws one row/column cell after the camera scrolled
 * "Enemy" means any army not on the selected unit's team. So selecting an ENEMY unit (which the game allows,
 * to look at its range) shows where your side could hit it: intended.
 * The view is off in Field Training, whose dialogue window draws with a palette bank the view borrows.
 * Nothing in the game's own state stays changed, nothing is saved, no random numbers are drawn.
 *
 * There is no heap and no .data/.bss (the game would not set them up); all state is in gThreat. */
#include <stddef.h>
#include "config.h"
#if THREAT_POWER_WEATHER_EXPIRES && !THREAT_ENEMY_POWER_EXPIRES
#error "THREAT_POWER_WEATHER_EXPIRES builds on THREAT_ENEMY_POWER_EXPIRES"
#endif
#include "aw1.h"

/* Our block of otherwise unused RAM at 0x0203E000 (link.ld). The layout up to `scratch` is fixed by spec
 * section 8 because hooks.s and the test kit rely on it. */
struct Threat {
    u32 magic;              /* anything but MAGIC = RAM not initialised yet (power-on garbage) */
    u8 pref;                /* threat view switched on */
    u8 valid;               /* mask is complete for the current selection */
    u8 shown;               /* overlay has been redrawn with the mask */
    u8 borrowed;            /* palette banks and blend weights currently hold our values */
    u8 active;              /* pref && valid; read by hooks.s at offset 8 */
    u8 pad[3];
    u16 nUnits, nFloods;    /* diagnostics: enemy units examined, movement fills run */
    u16 cur;                /* next unit id to examine; 0 = computation not started */
    u16 frames;             /* diagnostic: frames the computation took */
    u8 mask[MAX_CELLS];     /* 1 = threatened; same cell index as the map planes */
    u8 scratch[MAX_CELLS];    /* private movement plane for the enemy fills */
    u16 savedBlendOverlay;  /* what the borrowed things held before */
    u16 savedBlendMap;
    u16 savedSafeBank[16];
};
_Static_assert(offsetof(struct Threat, borrowed) == 0x07, "layout");
_Static_assert(offsetof(struct Threat, active) == 0x08, "hooks.s reads offset 8");
_Static_assert(offsetof(struct Threat, cur) == 0x10, "layout");
_Static_assert(offsetof(struct Threat, mask) == 0x14, "test kit reads the mask here");
_Static_assert(offsetof(struct Threat, scratch) == 0x51C, "layout");
_Static_assert(0x0203E000 + sizeof(struct Threat) <= 0x0203EA80, "runs into gRewind (link.ld)");

extern struct Threat gThreat;
#define T (&gThreat)
#define MAGIC 0x31524854u   /* "THR1" */

/* Lets anyone identify a patched ROM. */
__attribute__((used)) static const char kVersion[14] = "AW1QoL v0.2";    /* fixed size: the layout stays put */

/* The game reads 15 colours starting at a phase of 0..14, so the cycle is stored twice. */
static const u16 kRedCycle[2 * CYCLE_LEN] = { THREAT_RED_CYCLE, THREAT_RED_CYCLE };
static const u16 kBlueCycle[2 * CYCLE_LEN] = { THREAT_BLUE_CYCLE, THREAT_BLUE_CYCLE };

static void ensure_init(void)
{
    if (T->magic != MAGIC) {
        u32 *words = (u32 *)T;
        words[1] = words[2] = words[3] = words[4] = 0;      /* offsets 0x04..0x13 */
        T->pref = THREAT_DEFAULT_ON;
        T->magic = MAGIC;
    }
}

static void set_active(void)
{
    T->active = (T->pref && T->valid) ? 1 : 0;
}

/* ------------------------------------------------------------------------------------------------ colours */

/* Called every frame while threat tiles are on screen (the colours animate). */
static void apply_colours(void)
{
    u32 i, phase;
    if (!T->borrowed) {                     /* remember the originals once */
        T->savedBlendOverlay = BLEND_OVERLAY;
        T->savedBlendMap = BLEND_MAP;
        for (i = 0; i < 16; i++)
            T->savedSafeBank[i] = PAL_SHADOW[BANK_SAFE * 16 + i];
        T->borrowed = 1;
    }
    phase = GameMod(FRAME_COUNT >> 2, CYCLE_LEN);           /* same speed as the game's own animation */
    PalWrite(kRedCycle + phase, BANK_THREAT * PAL_BYTES + 2, CYCLE_LEN * 2);    /* colours 1..15 */
    PalWrite(kBlueCycle + phase, BANK_SAFE * PAL_BYTES + 2, CYCLE_LEN * 2);
    BLEND_OVERLAY = THREAT_BLEND_OVERLAY;
    BLEND_MAP = THREAT_BLEND_MAP;
}

/* Must do nothing when nothing was borrowed: even an extra palette upload shifts the game's timing. */
static void give_back_colours(void)
{
    if (!T->borrowed)
        return;
    T->borrowed = 0;
    PalWrite(PAL10_ROM, BANK_THREAT * PAL_BYTES, PAL_BYTES);
    PalWrite(T->savedSafeBank, BANK_SAFE * PAL_BYTES, PAL_BYTES);
    if (BLEND_OVERLAY == THREAT_BLEND_OVERLAY && BLEND_MAP == THREAT_BLEND_MAP) {   /* not rewritten since */
        BLEND_OVERLAY = T->savedBlendOverlay;
        BLEND_MAP = T->savedBlendMap;
    }
}

/* ------------------------------------------------------------------------------------------------ drawing */

/* Draws the 16x16 overlay cell of map cell (x, y). Replaces the game's routine at 0x080201AC on the scroll
 * path while the view is active, and is used by redraw(). One cell is 2 x 2 tilemap entries. */
void DrawRangeOverlayCellAt_C(u32 x, u32 y)
{
    u16 *p = BG0_MAP + ((x - CAM_X) & 15) * 2 + ((y - CAM_Y) & 15) * 64;    /* the map wraps every 16 cells */
    int reachable = (s8)ROW_TABLE[y][x] >= 0;   /* the game's own test (it also reads off-map cells) */
    int view, threatened = 0;
    u32 bank;

    ensure_init();
    view = T->pref && T->valid && T->shown && CURSOR_STATE == STATE_SELECTED;
    if (view && x < MAP_W && y < MAP_H)
        threatened = T->mask[ROW_OFFSET[y] + x];

    if (threatened && (reachable || !THREAT_ONLY_IN_RANGE))
        bank = BANK_THREAT;
    else
        bank = view ? BANK_SAFE : BANK_VANILLA;

    if (reachable) {                                        /* full striped cell */
        p[0] = ENTRY(TILE_STRIPES + 0, bank);
        p[1] = ENTRY(TILE_STRIPES + 1, bank);
        p[32] = ENTRY(TILE_STRIPES + 2, bank);
        p[33] = ENTRY(TILE_STRIPES + 3, bank);
    } else if (bank == BANK_THREAT) {                       /* checker: top-left and bottom-right only */
        p[0] = ENTRY(TILE_STRIPES + 0, bank);
        p[1] = TILE_BLANK;
        p[32] = TILE_BLANK;
        p[33] = ENTRY(TILE_STRIPES + 3, bank);
    } else {
        p[0] = p[1] = p[32] = p[33] = TILE_BLANK;
    }
}

/* Redraws every cell that can be on screen (the screen is 15 x 10 cells, plus one while scrolling). */
static void redraw(void)
{
    u32 x, y;
    for (y = 0; y <= 10; y++)
        for (x = 0; x <= 15; x++)
            DrawRangeOverlayCellAt_C((u16)(x + (SCROLL_X >> CELL_PIXELS_SHIFT)),
                                     (u16)(y + (SCROLL_Y >> CELL_PIXELS_SHIFT)));
    SyncBg0();
}

/* ------------------------------------------------------------------------------------------------ rules */

/* The CO's modifier record for this unit's type, as GenerateUnitMovementMap looks it up. */
static const u8 *co_modifiers(const u8 *unit, u32 army)
{
    const u8 *a = ARMIES + army * ARMY_SIZE;
    u32 co = SETTINGS[S_CO_ENABLED] ? a[A_CO] : 1;
    u32 offset = unit[U_TYPE] * 4 + a[A_POWER] * CO_POWER_STRIDE + co * CO_STRIDE;
    return *(const u8 **)(CO_TABLE + CO_MODS + offset);
}

/* D7: can `enemy` hurt `target`? Indirect units only have their primary weapon. */
static int can_damage(const u8 *enemy, const u8 *target, int indirect)
{
    u32 type = enemy[U_TYPE];
    u32 ammo = (*(const u16 *)(enemy + U_HP_AMMO) >> 7) & 0xF;
    u32 pair = (type - 1) * TYPE_COUNT + (target[U_TYPE] - 1);
    u32 primary = (target[U_FLAGS] & UFLAG_DIVED) ? DIVED_DMG[type - 1] : PRIMARY_DMG[pair];

    if (indirect)
        return ammo && primary;
    if (SECONDARY_DMG[pair])
        return 1;
    return UNIT_TYPE(type)[UT_MIN_RANGE] == 1 && ammo && primary;
}

/* Move points this turn, same formula as GenerateUnitMovementMap: type + CO bonus, limited by fuel. */
static u32 unit_move(const u8 *unit, u32 army)
{
    u32 fuel = unit[U_FUEL] & 0x7F;
    int move = UNIT_TYPE(unit[U_TYPE])[UT_MOVE] + (s8)co_modifiers(unit, army)[COMOD_MOVE];
    return (int)fuel < move ? fuel : (u32)move;
}

/* ------------------------------------------------------------------------------------------------ marking */

/* Indirect unit (D9): every cell at distance minRange..maxRange from where it stands. */
static void mark_ring(const u8 *unit, int minRange, int maxRange)
{
    int dx, dy;
    u32 x, y;
    for (dy = -maxRange; dy <= maxRange; dy++) {
        int ady = dy < 0 ? -dy : dy;
        y = unit[U_Y] + dy;
        if (y >= MAP_H)                 /* unsigned: also catches negative */
            continue;
        for (dx = -(maxRange - ady); dx <= maxRange - ady; dx++) {
            if ((dx < 0 ? -dx : dx) + ady < minRange)
                continue;
            x = unit[U_X] + dx;
            if (x < MAP_W)
                T->mask[ROW_OFFSET[y] + x] = 1;
        }
    }
}

/* Direct unit: after its movement fill is in T->scratch, mark the neighbours of every tile it can stop on. */
static void mark_next_to_stops(const u8 *unit, u32 id, int move)
{
    u32 w = MAP_W, h = MAP_H, x, y;
    int x0 = unit[U_X] - move, x1 = unit[U_X] + move;       /* it cannot get further than this box */
    int y0 = unit[U_Y] - move, y1 = unit[U_Y] + move;
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 > (int)w - 1) x1 = w - 1;
    if (y1 > (int)h - 1) y1 = h - 1;

    for (y = y0; y <= (u32)y1; y++) {
        u32 c = ROW_OFFSET[y] + x0;
        for (x = x0; x <= (u32)x1; x++, c++) {
            if (T->scratch[c] == 0xFF)                      /* unreachable (costs are unsigned) */
                continue;
            if (!THREAT_STOP_ON_OCCUPIED && UNIT_PLANE[c] != 0 && UNIT_PLANE[c] != id)
                continue;                                   /* D4 */
            if (x > 0) T->mask[c - 1] = 1;
            if (x < w - 1) T->mask[c + 1] = 1;
            if (y > 0) T->mask[c - w] = 1;
            if (y < h - 1) T->mask[c + w] = 1;
        }
    }
}

/* ------------------------------------------------------------------------------------------------ time slicing */

/* Scanlines since `start`. */
static u32 elapsed(u32 start)
{
    u32 d = VCOUNT + SCANLINES - start;
    return d >= SCANLINES ? d - SCANLINES : d;
}

/* Upper estimate, in scanlines, of one movement fill: about one scanline per cell of the move diamond, plus
 * clearing the plane (34 cycles per map cell, 1232 cycles per scanline). */
static u32 estimated_lines(u32 move)
{
    return 6 + (((u32)MAP_W * MAP_H) >> 5) + (2 * move * move + 2 * move + 1);
}

#if THREAT_RESUPPLY
/* True if the cell holds an APC of `army` that the viewer can see. A hidden one must not change the mask.
 * x and y are unsigned, so "one left of column 0" is also rejected by the size test. */
static int visible_apc(u32 x, u32 y, u32 army)
{
    u32 id;
    if (x >= MAP_W || y >= MAP_H)
        return 0;
    id = UNIT_PLANE[ROW_OFFSET[y] + x];
    return (id >> 6) + 1 == army && UNITS[id * UNIT_SIZE + U_TYPE] == UNIT_APC;
}

/* True if the game will refill this enemy's ammo and fuel when its owner's next turn starts. The turn starts
 * in this order: air and sea units burn fuel and crash if that empties them; then units on a supplying
 * property of their own army are refilled; then units next to an APC of their own army (whatever its fuel or
 * cargo). Both refills are free. */
static int will_resupply(const u8 *unit, u32 army)
{
    u32 x = unit[U_X], y = unit[U_Y];
    u32 terrain = TERRAIN[ROW_OFFSET[y] + x];
    const u8 *type = UNIT_TYPE(unit[U_TYPE]);

    if ((terrain >> 5) == army && type[UT_SUPPLIED_BY + (terrain & 0x1F)])
        return 1;                                   /* such a property also stops the daily burn */
    if ((type[UT_CLASS] & CLASS_CAN_CRASH) && !(DAY == 1 && army > CURRENT_ARMY)) {   /* no burn on day 1 */
        int burn = (unit[U_FLAGS] & UFLAG_DIVED) ? DIVED_FUEL_BURN : type[UT_FUEL_BURN + (terrain & 0x1F)];
        burn += (s8)co_modifiers(unit, army)[COMOD_FUEL_BURN];
        if ((unit[U_FUEL] & 0x7F) <= (burn > 0 ? burn : 0))
            return 0;                               /* it will be gone before any APC reaches it */
    }
    return visible_apc(x - 1, y, army) || visible_apc(x + 1, y, army) ||
           visible_apc(x, y - 1, army) || visible_apc(x, y + 1, army);
}
#endif

#if THREAT_POWER_WEATHER_EXPIRES
/* How many other armies move before `army` does: 0 for the next one, 3 for the one whose turn it is. */
static int turns_until(u32 army)
{
    return (army - CURRENT_ARMY - 1) & (ARMY_COUNT - 1);
}

/* Whether snow falling now is the kind that ends by itself: the match's own weather differs and the match
 * option does not freeze it. Olaf's power causes such snow until his next turn starts. */
static int snow_can_end(void)
{
    return SETTINGS[S_WEATHER] == WEATHER_SNOW && SETTINGS[S_WEATHER_BASE] != WEATHER_SNOW &&
           SETTINGS[S_WEATHER_RULE] != WEATHER_RULE_FIXED;
}
#endif

/* Adds one visible enemy's threat against `target` to the mask. Returns 0, having added nothing, when its
 * movement fill no longer fits in this frame. */
static int mark_enemy(u8 *unit, u32 id, u32 army, const u8 *target, u32 start, int *ranFill)
{
    int minRange = UNIT_TYPE(unit[U_TYPE])[UT_MIN_RANGE];
    int maxRange = UNIT_TYPE(unit[U_TYPE])[UT_MAX_RANGE];
    if (maxRange > 1)
        maxRange += (s8)co_modifiers(unit, army)[COMOD_RANGE];

    if (maxRange > 1) {                                 /* indirect: attacks without moving */
        if (can_damage(unit, target, 1))
            mark_ring(unit, minRange, maxRange);
    } else if (can_damage(unit, target, 0)) {           /* direct: moves, then attacks a neighbour */
        u32 move = unit_move(unit, army);
        if (*ranFill && elapsed(start) + estimated_lines(move) > BUDGET_LINES)
            return 0;
        FLOOD_ARMY = army;                              /* whose movement rules and blockers apply */
        GenerateUnitMovementMap(unit);
        T->nFloods++;
        *ranFill = 1;
        mark_next_to_stops(unit, id, move);
    }
    T->nUnits++;
    return 1;
}

/* Works through enemy units until the frame budget is used up. Returns 1 when the mask is complete.
 * Everything borrowed from the game is put back before returning, so it can run across many frames. */
static int compute_slice(void)
{
    const u8 *target = SELECTED_UNIT;
    u32 start = VCOUNT, i, targetId, targetTeam;
    int ranFill = 0;
    u8 *savedRows[ROW_TABLE_LEN];
    u8 savedW = FLOODWORK[WORK_W], savedH = FLOODWORK[WORK_H];
    u16 savedArmy = FLOOD_ARMY;
#if THREAT_ENEMY_POWER_EXPIRES
    u8 savedPower[ARMY_COUNT];
#endif
#if THREAT_POWER_WEATHER_EXPIRES
    u8 savedWeather = SETTINGS[S_WEATHER];
    /* turns_until() of the Olaf whose next turn ends the snow (the latest one to act, if there are two);
     * -1 when nothing will end it. Compared as unsigned below, so -1 is larger than any turns_until(). */
    int snowEnd = -1, snowEnds = snow_can_end();
#endif
#if !THREAT_SELF_BLOCKS
    u32 targetCell = ROW_OFFSET[target[U_Y]] + target[U_X];
    u8 savedCell = UNIT_PLANE[targetCell];
#endif

    targetId = ((u32)(target - UNITS) * 0xAAAB) >> 19;      /* divide by UNIT_SIZE without a library */
    targetTeam = ARMIES[((targetId >> 6) + 1) * ARMY_SIZE + A_TEAM];

    if (T->cur == 0) {                                      /* new computation */
        for (i = 0; i < MAX_CELLS; i++)
            T->mask[i] = 0;
        T->nUnits = 0;
        T->nFloods = 0;
        T->cur = 1;
    }
    for (i = 0; i < ROW_TABLE_LEN; i++)
        savedRows[i] = ROW_TABLE[i];
#if !THREAT_SELF_BLOCKS
    UNIT_PLANE[targetCell] = 0;                             /* D1: it will probably have moved away */
#endif
#if THREAT_ENEMY_POWER_EXPIRES
    /* A CO power lasts until the start of its owner's next turn, when the game clears the byte before any unit
     * moves. So for every enemy whose turn it is not, an active power will be gone when it attacks. The game's
     * fill and co_modifiers() both read this byte, so clear it while we compute and put it back below. */
    for (i = 0; i < ARMY_COUNT; i++) {
        u8 *a = ARMIES + (i + 1) * ARMY_SIZE;
        savedPower[i] = a[A_POWER];
#if THREAT_POWER_WEATHER_EXPIRES
        if (snowEnds && a[A_CO] == CO_OLAF && a[A_POWER] && turns_until(i + 1) > snowEnd)
            snowEnd = turns_until(i + 1);
#endif
        if (i + 1 != CURRENT_ARMY && a[A_TEAM] != targetTeam)
            a[A_POWER] = 0;
    }
#endif
    SetWorkingMapPlane(T->scratch);

    for (; T->cur < UNIT_ID_COUNT; T->cur++) {
        u32 id = T->cur, army = (id >> 6) + 1, slot = id & UNIT_SLOT_MASK;
        u8 *unit = UNITS + id * UNIT_SIZE;
        int marked;
#if THREAT_RESUPPLY
        u16 savedAmmo;
        u8 savedFuel;
#endif

        if (slot == 0 || slot > UNIT_SLOTS)
            continue;
        if (ARMIES[army * ARMY_SIZE + A_TEAM] == targetTeam) {
            T->cur |= UNIT_SLOT_MASK;                       /* D3: skip the rest of a friendly army */
            continue;
        }
        if (unit[U_TYPE] == 0 || unit[U_X] >= MAP_W || unit[U_Y] >= MAP_H)
            continue;
        if (UNIT_PLANE[ROW_OFFSET[unit[U_Y]] + unit[U_X]] != id)
            continue;                                       /* D5, D6: loaded, hidden or gone */

#if THREAT_POWER_WEATHER_EXPIRES
        /* The fill reads this for movement costs. */
        SETTINGS[S_WEATHER] = (u32)turns_until(army) >= (u32)snowEnd ? SETTINGS[S_WEATHER_BASE] : savedWeather;
#endif
#if THREAT_RESUPPLY
        /* Lend the unit a full load for as long as we look at it. The record has to be the real one: the
         * game's fill derives the army from its address. */
        savedAmmo = *(u16 *)(unit + U_HP_AMMO);
        savedFuel = unit[U_FUEL];
        if (will_resupply(unit, army)) {
            const u8 *type = UNIT_TYPE(unit[U_TYPE]);
            *(u16 *)(unit + U_HP_AMMO) = (savedAmmo & ~AMMO_MASK) | (type[UT_MAX_AMMO] << AMMO_SHIFT);
            unit[U_FUEL] = (savedFuel & 0x80) | type[UT_MAX_FUEL];
        }
#endif
        marked = mark_enemy(unit, id, army, target, start, &ranFill);
#if THREAT_RESUPPLY
        *(u16 *)(unit + U_HP_AMMO) = savedAmmo;
        unit[U_FUEL] = savedFuel;
#endif
        if (!marked)
            break;                                          /* resume with this unit next frame */
        if (elapsed(start) > BUDGET_LINES) {
            T->cur++;
            break;
        }
    }

#if !THREAT_SELF_BLOCKS
    UNIT_PLANE[targetCell] = savedCell;
#endif
#if THREAT_POWER_WEATHER_EXPIRES
    SETTINGS[S_WEATHER] = savedWeather;
#endif
    FLOOD_ARMY = savedArmy;
#if THREAT_ENEMY_POWER_EXPIRES
    for (i = 0; i < ARMY_COUNT; i++)
        ARMIES[(i + 1) * ARMY_SIZE + A_POWER] = savedPower[i];
#endif
    for (i = 0; i < ROW_TABLE_LEN; i++)
        ROW_TABLE[i] = savedRows[i];
    FLOODWORK[WORK_W] = savedW;
    FLOODWORK[WORK_H] = savedH;

    if (T->cur < UNIT_ID_COUNT)
        return 0;
    T->cur = 0;
    return 1;
}

/* ------------------------------------------------------------------------------------------------ hooks */

/* The work of one frame with a unit selected. */
static void threat_frame(void)
{
    if (KEY_STRUCT[KEYS_NEW] & KEY_R) {
        T->pref ^= 1;
        T->valid = 0;
        T->cur = 0;
        T->frames = 0;
#if THREAT_BEEP
        PlaySfx(SFX_TICK);
#endif
        set_active();
        if (!T->pref) {                     /* back to the plain range at once */
            give_back_colours();
            redraw();
        }
    }

    if (T->pref && T->valid && !T->shown) {
        /* Redraw on the frame after the last slice: doing both in one frame can overrun it. */
        set_active();
        T->shown = 1;
        redraw();
    } else if (T->pref && !T->valid) {
        T->frames++;
        T->shown = 0;
        if (compute_slice())
            T->valid = 1;
    }

    if (T->pref && T->valid && T->shown)
        apply_colours();
    set_active();
}

/* H1: called once per frame by the "unit selected" handler in place of IsMapCursorSettled(). */
u8 ThreatTick(void)
{
    ensure_init();
    if (SETTINGS[S_MODE] != MODE_TRAINING)  /* in training: no R, no computation, nothing borrowed */
        threat_frame();
    return IsMapCursorSettled();
}

/* H3: the game is about to show a (new) movement range. */
void Threat_OnShowRange(void)
{
    ensure_init();
    T->valid = 0;
    T->cur = 0;
    T->frames = 0;
    T->active = 0;
    give_back_colours();
    ClearBg0Tilemap();          /* the call this hook replaced */
}

/* H4: the range overlay is being removed (B, A, action menu, ...). */
void Threat_OnHideRange(void)
{
    ensure_init();
    T->valid = 0;
    T->cur = 0;
    T->active = 0;
    give_back_colours();
    ClearBg0Tilemap();          /* the call this hook replaced */
}

#if REWIND_ENABLE
/* Turn rewind has just put an earlier battle back: whatever was worked out for the view is stale. The on/off
 * preference stays. A rewind is only reachable from the map menu, where nothing is borrowed; guard anyway. */
void Threat_OnRewind(void)
{
    if (T->magic == MAGIC && !T->borrowed)
        T->valid = T->shown = T->active = 0;
}
#endif
