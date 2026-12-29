# Advance Wars 1 QoL

A quality-of-life hack for Advance Wars (GBA, USA, Rev 0).

- **v0.1.1:** threat colours only on tiles the unit can move to.
- **v0.1: threat range.** Select a unit and press R to see where enemies could attack it on their next turn.
- **v0.2: turn rewind.** `Rewind 3` in the map menu restarts your current turn, 3 times per map. Not in Field Training.

![Threat range](docs/img/2-after-R.png)

The build is `python3 build.py "base/Advance Wars (USA).gba"`; the output goes to `out/`.

Base ROM: `Advance Wars (USA).gba`, CRC32 DBEF116C, SHA-1 d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65. No ROM is included in the repo.

| Read | For |
|---|---|
| `docs/1-overview.md` | what it does, in plain words |
| `docs/2-engineering.md` | how it works, for software engineers |
| `docs/3-technical.md` | addresses, hooks, build, dead ends (full map in `spec/`) |
| `docs/RESUME.md` | project state and commands |
| `local-suite/README.md` | the test suite |
| `spec/SPEC-v0.2.md` | the turn rewind design and test plan |
| `review/REVIEW-v0.1.md`, `review/REVIEW-v0.2.md` | the independent reviews |
