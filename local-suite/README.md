# Local test suite: Advance Wars 1 QoL (threat range)

Runs the hack in a headless mGBA under WSL2 and checks it. No window, no emulator GUI.

## Layout it expects

    C:\path\to\advance-wars-1-qol\
      local-suite\                  this folder
      test\                         test scripts
      tools\                        gbarun.c, run.py
      base\Advance Wars (USA).gba   SHA-1 d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65
      Advance Wars 1 QoL v*\*.gba   the build to test (the newest file by date is used)
      results\                      written by the suite

The originals are only read. Everything is copied to `~/aw1-qol-suite` inside WSL and runs there.

## One-time setup (needs network; asks for your sudo password)

PowerShell:

    wsl bash "/path/to/advance-wars-1-qol/local-suite/setup.sh"

WSL:

    bash "/path/to/advance-wars-1-qol/local-suite/setup.sh"

It installs only what is missing from: build-essential, python3, python3-pil, libmgba-dev. After that the suite runs offline.

## Run

PowerShell:

    & "C:\path\to\advance-wars-1-qol\local-suite\run_suite.ps1" -Quick
    & "C:\path\to\advance-wars-1-qol\local-suite\run_suite.ps1" -Full

If PowerShell refuses to run scripts on this PC, use the WSL form from PowerShell instead:

    wsl bash "/path/to/advance-wars-1-qol/local-suite/run_suite.sh" --quick
    wsl bash "/path/to/advance-wars-1-qol/local-suite/run_suite.sh" --full

WSL:

    bash "/path/to/advance-wars-1-qol/local-suite/run_suite.sh" --quick
    bash "/path/to/advance-wars-1-qol/local-suite/run_suite.sh" --full

Options: `--rom PATH`, `--base PATH`, `--jobs N` (default: all cores). In PowerShell: `-Rom`, `-Base`, and `-NoPause` (skip the "press Enter" at the end).

To test a particular build:

    bash "/path/to/advance-wars-1-qol/local-suite/run_suite.sh" --quick --rom "/path/to/advance-wars-1-qol/Advance Wars 1 QoL v0.1.1 - no checkerboard/aw1-qol-v0.1.1-threat-range.gba"

(Adjust the folder and file name to the build you have.)

## What each mode covers

| Check | What it does | Quick | Full |
|---|---|---|---|
| setup-states | builds the save states from the base ROM | yes | yes |
| vanilla-equivalence | with the view unused, the hack leaves game RAM and screen like the base ROM | yes | yes |
| smoke | the main behaviours of the feature | yes | yes |
| draw-scroll | overlay tiles match the mask after scrolling to all four corners; palettes restored | yes | yes |
| fuzz | random unit layouts (incl. enemies resupplied at turn start, Olaf's snow), the ROM's mask against an independent Python model | 220 cases | 32,000 cases |
| stress | 50 units per enemy army: tick cost and dropped frames | fighter, tank; 3 map sizes | 7 unit types, 3 map sizes, 4 seeds |
| soak | random button input, game-state invariants | 4 runs, 7,000 inputs | 40 runs, 800,000 inputs |
| ramfill | on the BASE ROM: nothing else writes the hack's RAM block (0x0203E000..0x0203FFFF) | 12 scenes, 1 fill pattern | 12 scenes, 2 patterns (also shows it is not read) |

Time:

* Quick: about 2 to 3 minutes on a multi-core PC.
* Full: estimated 30 to 60 minutes on 8 cores / 16 threads. This is extrapolated from single jobs timed on a 2-core cloud machine. Full mode has not been run end to end.

## Reading the summary

The end of the run prints a summary, also saved as `results\suite-<time>-summary.txt`, with `suite-<time>-logs.tgz` beside it.

* `PASS`: jobs with no findings.
* `NEW FAILURES`: something to look at. Each line names the job; its log is `logs/<job>.log` inside the .tgz.
* `KNOWN ISSUES`: matches an entry in `known-issues.txt`. Does not fail the run.
* `TIMING`: worst tick in CPU cycles and dropped logic frames. One frame is 280,896 cycles.
* Last line: `RESULT: PASS` or `RESULT: FAIL`.

Exit code: 0 = no new failures, 1 = new failures, 2 = the suite could not run (missing file or package, wrong base ROM, compile error).

To accept a behaviour as known, add `regular expression ## explanation` to `known-issues.txt`.

## Not covered

A real link-cable transfer, later Campaign missions, weather variants, real hardware. In a soak, map and army checks run only at checkpoints where the battle map is live.

Single-Pak link: when a second GBA connects, the original game wipes all of EWRAM and runs a separate program. This was found by reading the code and has not been run.

## libmgba version

Built and tested with libmgba 0.10.2 (Ubuntu 24.04). Ubuntu 22.04 packages 0.9.3; it has **not** been tested there. If `gbarun` fails to compile, the suite stops and says so.
