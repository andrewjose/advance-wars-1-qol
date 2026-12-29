# How it works, for software engineers

## Threat range (v0.1)

No GBA knowledge needed. Exact addresses are in `3-technical.md`.

### The problem
The game can already show where one enemy could attack: hold B on it. To judge a move you have to do that for every enemy and remember the results. We want the union of all of them, limited to enemies that can hurt the unit you picked.

### What we had to work with
There is no source code for this game, only the compiled ROM: think of patching a stripped binary. A community disassembly gave us labelled assembly, and a decompilation of the sequel helped to guess what each routine does. Every address was then confirmed by running the game in a scripted emulator.

### Approach
- **Hooks.** Five function calls in the original program now point at our code. This is monkey-patching at the machine-code level. No original function is moved or rewritten.
- **New code** is under 3 KB of C, placed in empty space at the end of the ROM.
- **Reuse instead of reimplement.** For each enemy we call the game's own path-finding routine, which already handles terrain costs, fuel, weather and commander bonuses. We point its output at our own buffer, then restore every global it changed. The game runs one main loop, so nothing else sees the temporary values.
- **The rule check** reads the game's damage tables: a unit counts only if it has a weapon, with ammunition, that does damage to the selected unit type.
- **Predicting the next turn, not copying this one.** The game's routines answer "what can this unit do now?", but the player asks "what can it do on its turn?". Three things change in between: an active commander power ends, empty units on a friendly base are refilled, and special weather can end. The first version got the first two wrong. The review found this by playing the enemy turn in the original game and comparing. We now adjust those inputs for the duration of the call, then put them back.
- **Output** is one byte per map tile. The game's range overlay is then redrawn using it.

### Trade-offs
- **Speed.** The console runs at 16.78 MHz and draws a frame every 280,896 cycles. One path-finding call can cost a whole frame for a fast aircraft. The work is therefore cut into slices, a few enemies per frame, like cooperative multitasking. A normal battle takes about ten frames. Three armies of 50 units take about 2.5 seconds, and the cursor stays responsive.
- **No leaks.** The game keeps two unit maps: the true one and the one the player may see. We only read the second, so hidden units cannot influence the result.
- **Colours.** The game draws ranges by adding light to the map. Red and blue light on yellow-green grass both came out yellow. While the view is on we dim the map under the overlay and use our own reds and blues, then put the original settings back.
- **Timing sensitivity.** Even a needless palette update shifted one of the game's animation counters. The hooks do nothing unless there is something to do, and a test compares the whole memory with the original game.

### How it was tested
An independent Python model works out the threatened tiles from a memory dump. Hundreds of random battles are compared tile by tile with the ROM. Because a model can share the same wrong assumption, the reviewer also let the enemy take its real turn in the unmodified game and checked where it could go and attack. Other tests press random buttons for thousands of steps, check that borrowed state is restored, and confirm that the memory we use is untouched by the original game.

## Turn rewind (v0.2)

### The problem
"Undo my turn" means restoring every piece of state the turn changed. In a game without source code, nobody has a list of that state. Miss one item and you get a bug that shows up several turns later.

### Reuse the suspend save
The game lets you save in the middle of a battle and continue after switching the console off. So it already contains a serialiser and a deserialiser for a battle: a fixed-size blob of about 4 KB, built in RAM before it is written to the save chip. The original developers have to keep that complete, or their own Continue would break. Think of it as using an application's own session serialiser instead of dumping selected globals.

- At the start of each human turn we call the game's "pack" routine and keep a copy of the blob.
- On rewind we put the copy back, call "unpack", then the routine that redraws the battle from memory.

The retail ROM even holds an unused debug menu item that loads the suspend save during a battle, which showed this path was workable.

### What the game's load path does not cover
Testing found four things, each fixed:

- **Random numbers.** Redrawing the screen consumes random numbers (weather particles). We write the saved generator state back afterwards.
- **Per-frame callbacks.** The redraw empties the list of functions run every frame, so animations and the camera stop. We reinstall the list, as the game's own Continue does.
- **Player-made maps.** The blob does not carry their tiles (the game keeps them elsewhere on the save chip). We keep a copy of the tile layer with the blob.
- **An overflow in the original.** The list of changed tiles has room for 91 entries and is written without a length check. If it does not fit, no snapshot is taken that turn. No map in the game can reach that by captures alone: the most properties on one map is 90.

### Hooks
Instead of patching a call, v0.2 replaces two pointers: one entry in the turn state machine's jump table (the moment a human gets control), and the pointer to the map menu's table, which is moved to free space with one extra entry. The new code is under 1 KB.

### Trade-offs
- **One turn only.** A snapshot takes about 5 KB of the 8 KB of RAM known to be unused, and the threat view needs most of the rest. A history of turns would need RAM nobody has proven free.
- **Nothing in the save file.** The save format is untouched, so saves stay compatible both ways. The price: the use counter is forgotten at power-off.
- **The menu, not a button.** Every button already does something on the map. A menu entry also shows how many uses remain.

### A wrong assumption about map size
Both features first assumed that no map is larger than 30x20, the limit of the game's map editor. The built-in maps go up to 46x28. On maps with more than 20 rows the threat view (v0.1 and v0.1.1 too) restored only half of a table of row pointers, and a selected unit could then move where an enemy could. On maps over 600 tiles its buffers overflowed, and rewind was never offered. The review found this by listing the map sizes in the ROM. The buffers now have the size of the game's own map arrays, and the tests include a 32x39 map.

### Luck
Restoring the random-number state is necessary but does not freeze luck. While the player chooses a target, the original recalculates the damage every frame and draws a new random number each time. The result depends on how many frames that screen was open. Frame-exact replays give identical results; human ones may not.

### How it was tested
The main check is equivalence: record the state at the start of a turn (T0), play a messy turn, rewind, and compare with T0. Then play a fixed set of moves and the computer's turn, and compare with the same moves played without any rewind. Comparing all memory is useless here (about 28,000 bytes of scratch buffers differ), so the tests compare named regions: units, map layers, armies, scripts, random state and so on. Random-input players try to find a turn that does not come back. Three deliberately broken builds (no random-number fix, no callbacks, no tile copy) confirm that the tests notice each omission.
