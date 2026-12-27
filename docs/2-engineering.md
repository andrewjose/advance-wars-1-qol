# Threat range for software engineers

No GBA knowledge needed. Exact addresses are in `3-technical.md`.

## The problem
The game can already show where one enemy could attack: hold B on it. To judge a move you have to do that for every enemy and remember the results. We want the union of all of them, limited to enemies that can hurt the unit you picked.

## What we had to work with
There is no source code for this game, only the compiled ROM: think of patching a stripped binary. A community disassembly gave us labelled assembly, and a decompilation of the sequel helped to guess what each routine does. Every address was then confirmed by running the game in a scripted emulator.

## Approach
- **Hooks.** Five function calls in the original program now point at our code. This is monkey-patching at the machine-code level. No original function is moved or rewritten.
- **New code** is under 3 KB of C, placed in empty space at the end of the ROM.
- **Reuse instead of reimplement.** For each enemy we call the game's own path-finding routine, which already handles terrain costs, fuel, weather and commander bonuses. We point its output at our own buffer, then restore every global it changed. The game runs one main loop, so nothing else sees the temporary values.
- **The rule check** reads the game's damage tables: a unit counts only if it has a weapon, with ammunition, that does damage to the selected unit type.
- **Predicting the next turn, not copying this one.** The game's routines answer "what can this unit do now?", but the player asks "what can it do on its turn?". Three things change in between: an active commander power ends, empty units on a friendly base are refilled, and special weather can end. The first version got the first two wrong. The review found this by playing the enemy turn in the original game and comparing. We now adjust those inputs for the duration of the call, then put them back.
- **Output** is one byte per map tile. The game's range overlay is then redrawn using it.

## Trade-offs
- **Speed.** The console runs at 16.78 MHz and draws a frame every 280,896 cycles. One path-finding call can cost a whole frame for a fast aircraft. The work is therefore cut into slices, a few enemies per frame, like cooperative multitasking. A normal battle takes about ten frames. Three armies of 50 units take about 2.5 seconds, and the cursor stays responsive.
- **No leaks.** The game keeps two unit maps: the true one and the one the player may see. We only read the second, so hidden units cannot influence the result.
- **Colours.** The game draws ranges by adding light to the map. Red and blue light on yellow-green grass both came out yellow. While the view is on we dim the map under the overlay and use our own reds and blues, then put the original settings back.
- **Timing sensitivity.** Even a needless palette update shifted one of the game's animation counters. The hooks do nothing unless there is something to do, and a test compares the whole memory with the original game.

## How it was tested
An independent Python model works out the threatened tiles from a memory dump. Hundreds of random battles are compared tile by tile with the ROM. Because a model can share the same wrong assumption, the reviewer also let the enemy take its real turn in the unmodified game and checked where it could go and attack. Other tests press random buttons for thousands of steps, check that borrowed state is restored, and confirm that the memory we use is untouched by the original game.
