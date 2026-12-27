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
