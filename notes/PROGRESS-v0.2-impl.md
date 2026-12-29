# AW1 QoL v0.2 implementation progress (Sonnet)
Cloud work tree: /home/claude/aw1 (PC project folder is the master; files are copied here at milestones).
Restart: read spec/SPEC-v0.2.md section 12, then continue at the first step not marked done.

## 2026-12-28
- Read spec, prototype, harness, test kit. PC tree = public clone (md5 equal). Synced cloud work tree from it.
- Next: step 1 (gbarun commands, rw_lib/rw_cmp/rw_states).

- Steps 1-8 done in the cloud work tree; sources and tests copied here (src/, build.py, tools/gbarun.c, test/rw_*.py, test/vanilla_equiv.sh). v0.2 ROM SHA-1 ba1fafc2df30f957888a61c7764a9edbab6ab159. All rewind checks pass in the cloud.
- Next: step 9 (suite integration, broken-variant runs), step 10 (quick + full suite), step 11 (docs), build folder, playtest save copies.
- Restart: python3 build.py; test/make_states.sh; python3 test/mkstates.py; python3 test/rw_states.py; python3 test/rw_tests.py <check> ...
- Step 9 done: rewind jobs in local-suite/suite_runner.py; quick suite on the v0.2 ROM 58 jobs, 56 pass + 2 known, 3m43s on 2 cores. Broken variants go red: no RNG write-back (18 new failures), no frame callbacks (18), no tile plane copy (2: rw-eq-big, rw-monkey-big-2). All code and tests are now on this PC.
- Now: step 10 (full suite in the cloud, reduced monkey sizes), then docs, build folder, saves.
- Docs (3 levels, README, CHANGELOG, AGENTS, docs/RESUME.md), build folder "Advance Wars 1 QoL v0.2 turn rewind/" and named playtest saves are on this PC.
- Running in the cloud: full-size rewind checks (monkey 10 seeds x400). If lost, rerun with local-suite/run_suite.sh --full.
- DONE. Rewind checks at full size (10 monkey seeds x400): 88 runs pass, 4 of the 60 monkey runs skipped themselves. v0.1 jobs run at quick size only. Left: independent review, commit, playtest, full local suite on this PC.
