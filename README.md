# Advance Wars 1 QoL

A quality-of-life hack for Advance Wars (GBA, USA, Rev 0).

- **v0.1.1:** threat colours only on tiles the unit can move to.
- **v0.1: threat range.** Select a unit and press R to see where enemies could attack it on their next turn.
- **Later: turn rewind.** Limited rewinds per map, back to the start of your turn.

![Threat range](docs/img/2-after-R.png)

Base ROM: `Advance Wars (USA).gba`, CRC32 DBEF116C, SHA-1 d0a0a4cfe9b95ac7118f7ef476f014ca0242eb65. No ROM is included in the repo.

| Read | For |
|---|---|
| `docs/1-overview.md` | what it does, in plain words |
| `docs/2-engineering.md` | how it works, for software engineers |
| `docs/3-technical.md` | addresses, hooks, build, dead ends (full map in `spec/`) |
| `docs/RESUME.md` | project state and commands |
| `local-suite/README.md` | the test suite |
| `review/REVIEW-v0.1.md` | the independent review |
