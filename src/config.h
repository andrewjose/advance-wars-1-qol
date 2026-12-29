/* config.h: every player-visible choice, one constant each. First the threat view, then turn rewind.
 * "Dn" refers to the decision table in spec/SPEC-v0.1.md section 3, "Rn" to spec/SPEC-v0.2.md section 3.
 * build.py and the tests read the numeric REWIND_ settings from this file, so keep them plain numbers. */
#ifndef AW1QOL_CONFIG_H
#define AW1QOL_CONFIG_H

#define THREAT_SELF_BLOCKS      0   /* D1: 1 = the selected unit's body blocks enemy movement          */
#define THREAT_STOP_ON_OCCUPIED 0   /* D4: 1 = an enemy may "stop" on a tile held by another unit      */
#define THREAT_ONLY_IN_RANGE    1   /* D10: 1 = no checker on threatened tiles outside your move range (v0.1.1) */
#define THREAT_DEFAULT_ON       0   /* D11: 1 = the view is on after power-on                          */
#define THREAT_BEEP             1   /* D13: 0 = R makes no sound                                       */
#define THREAT_ENEMY_POWER_EXPIRES 1 /* D8: 1 = an enemy CO power active now is ignored (see threat.c)   */
#define THREAT_RESUPPLY          1  /* 1 = an enemy the game will resupply next turn has full ammo and fuel */
#define THREAT_POWER_WEATHER_EXPIRES 1 /* 1 = Olaf's snow is ignored for enemies who move after it ends   */

/* Scanlines of computation allowed per frame before the rest is left for the next frame (228 lines = one frame). */
#define BUDGET_LINES            120

/* Colours while the view is on screen. The game draws the range overlay with additive blending
 * (result = overlay * OVERLAY/16 + map * MAP/16); vanilla is 6 and 16, which can only brighten and turns
 * both blue and red into pale yellow on grass. While the threat tiles are shown the map under the overlay
 * is dimmed instead. The balance keeps both readable on grass and sea while a red, a neutral and a blue
 * property can still be told apart under either colour. */
#define THREAT_BLEND_OVERLAY    10
#define THREAT_BLEND_MAP        10

/* Both overlay colour cycles: 15 steps from the deep colour to the light one and back (channels 0..31). */
#define THREAT_RED_CYCLE  \
    RGB15(31, 0, 0), RGB15(31, 1, 1), RGB15(31, 3, 1), RGB15(31, 4, 2), RGB15(31, 6, 2), RGB15(31, 7, 3), \
    RGB15(31, 9, 3), RGB15(31, 10, 4), RGB15(31, 9, 3), RGB15(31, 7, 3), RGB15(31, 6, 2), RGB15(31, 4, 2), \
    RGB15(31, 3, 1), RGB15(31, 1, 1), RGB15(31, 0, 0)
#define THREAT_BLUE_CYCLE \
    RGB15(0, 9, 31), RGB15(1, 10, 31), RGB15(2, 12, 31), RGB15(3, 13, 31), RGB15(5, 15, 31), RGB15(6, 16, 31), \
    RGB15(7, 18, 31), RGB15(8, 19, 31), RGB15(7, 18, 31), RGB15(6, 16, 31), RGB15(5, 15, 31), RGB15(3, 13, 31), \
    RGB15(2, 12, 31), RGB15(1, 10, 31), RGB15(0, 9, 31)

/* ------------------------------------------------------------------------------------- turn rewind (v0.2) */
#define REWIND_ENABLE           1   /* 0 = build without the feature (threat range only, v0.1.1 plus the map-size fix) */
#define REWIND_USES             3   /* R1: uses per map, 1..9 */
#define REWIND_USES_PER_ARMY    1   /* R2: 1 = each army has its own uses (hot seat), 0 = one shared counter */
#define REWIND_CONFIRM          1   /* R3: 1 = "No / Restart" question first */
#define REWIND_MENU_POS         4   /* R4: index among the 6 original map menu entries; 4 = between Save and Options */
#define REWIND_LABEL            "Rewind "       /* R5: at most 7 characters; the number of uses left follows */
#define REWIND_ICON             "\x8c"          /* R5: menu icon code (the flag that Yield uses) */
#define REWIND_IN_TRAINING      0   /* R7: 0 = never offered in Field Training */
/* R6 (after Continue the resume point counts as the start of the turn) needs no code; see spec section 13. */

#endif
