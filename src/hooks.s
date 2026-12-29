@ hooks.s: H2 trampoline, placed first in the new code.
@ "bl 0x080201AC" (DrawRangeOverlayCellAt) in the two camera-scroll redraw loops is redirected here.
@ In: r0 = cell x, r1 = cell y, lr = the game's caller. r2 and r3 are free to use (call-clobbered).
@ Both exits are tail jumps (bx, not bl), so the target returns straight to the game.
    .syntax unified
    .thumb
    .section .text.entry,"ax"
    .global DrawCellHook
    .thumb_func
DrawCellHook:
    ldr   r2, =gThreat
    ldrb  r3, [r2, #8]                  @ gThreat.active
    cmp   r3, #0
    bne   1f
    ldr   r3, =DrawRangeOverlayCellAt_Orig   @ view not active: the untouched original
    bx    r3
1:  ldr   r3, =DrawRangeOverlayCellAt_C
    bx    r3
    .pool

@ H5 (turn rewind, spec/SPEC-v0.2.md section 6). Word 0 of the jump table at 0x08035034 ("a human army gets control")
@ points here instead of 0x0803504C. Entered by "mov pc, r0" in Thumb state, so that word has bit 0 clear; the
@ game function has pushed only lr. Does what the replaced code did (phase = 5, return) after calling the C hook.
    .ifdef REWIND
    .section .text.rewind,"ax"
    .global RewindTurnVeneer
    .thumb_func
RewindTurnVeneer:
    ldr   r0, =Rewind_OnHumanTurn
    bl    1f
    ldr   r1, =0x0300357C               @ turn phase
    movs  r0, #5                        @ 5 = the player is in control
    strh  r0, [r1]
    pop   {r0}
    bx    r0
1:  bx    r0
    .pool
    .endif
