# Local test suite: Advance Wars 1 QoL (threat range, turn rewind)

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

    bash "/path/to/advance-wars-1-qol/local-suite/run_suite.sh" --quick --rom "/path/to/advance-wars-1-qol/archived/Advance Wars 1 QoL v0.1.1 - no checkerboard/aw1-qol-v0.1.1-threat-range.gba"

(Adjust the folder and file name to the build you have.)

## What each mode covers

| Check | What it does | Quick | Full |
|---|---|---|---|
| setup-states | builds the save states from the base ROM | yes | yes |
| vanilla-equivalence | with neither feature used, the named battle state stays equal to the base ROM's | yes | yes |
| smoke | the main behaviours of the feature | yes | yes |
| draw-scroll | overlay tiles match the mask after scrolling to all four corners; palettes restored | yes | yes |
| fuzz | random unit layouts (incl. enemies resupplied at turn start, Olaf's snow), the ROM's mask against an independent Python model | 220 cases | 32,000 cases |
| stress | 50 units per enemy army: tick cost and dropped frames | fighter, tank; 3 map sizes | 7 unit types, 3 map sizes, 4 seeds |
| soak | random button input, game-state invariants | 4 runs, 7,000 inputs | 40 runs, 800,000 inputs |
| rw-eq | rewind gives back the turn start, and the same moves afterwards give the same game | 10 scenarios | 10 scenarios |
| fuzz-32x39, stress-32x39 | the same as fuzz and stress on a map with more than 20 rows and 600 tiles; runs with the rewind checks | 40 cases | 1,000 cases |
| rw-veq | with rewind unused the game stays in step with the base ROM | 2 scenarios | 6 scenarios |
| rw-screen | after a rewind the screen is that of the turn start | 1 scenario | 6 scenarios |
| rw-ui, rw-training, rw-garbage, rw-place, rw-timing, rw-debugload | menu entry and counters, confirm menu, Field Training, power-on garbage, hook cost, negative control | yes | yes |
| rw-continue, rw-hold, rw-long | Save and Continue, A held through the redraw, ten days with a rewind each day | - | yes |
| rw-monkey | random inputs, then rewind | 3 seeds x 150 inputs, 3 scenarios | 60 seeds x 400 inputs, 6 scenarios |
| ramfill | on the BASE ROM: nothing else writes the hack's RAM block (0x0203E000..0x0203FFFF) | 12 scenes, 1 fill pattern | 12 scenes, 2 patterns (also shows it is not read) |

Time:

* Quick: under 4 minutes on a 2-core cloud machine.
* Full: the v0.1 jobs took 81 minutes in one run on a PC. The rewind jobs add about 7 minutes on 2 cores with 10 monkey seeds; the suite runs 60 seeds, so expect roughly half an hour or more. The full suite with v0.2 has not been run end to end.

The rewind checks (`rw-*`) run only if the ROM under test has the rewind hooks. To run one by hand, see `../test/README.md`.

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

A real link-cable transfer (rewind is switched off there, untested), later Campaign missions, weather variants, real hardware. In a soak, map and army checks run only at checkpoints where the battle map is live.

Single-Pak link: when a second GBA connects, the original game wipes all of EWRAM and runs a separate program. This was found by reading the code and has not been run.

## libmgba version

Built and tested with libmgba 0.10.2 (Ubuntu 24.04). Ubuntu 22.04 packages 0.9.3; it has **not** been tested there. If `gbarun` fails to compile, the suite stops and says so.
