# AGENTS.md
Advance Wars 1 (GBA, USA Rev 0) quality-of-life hack. Read docs/RESUME.md, then docs/ and spec/.
- Base game is AW1 Rev 0. Do not mix in Advance Wars 2 addresses.
- Threat range applies to the selected unit only, and never reveals enemies the player cannot see.
- A rule change needs both src/threat.c and test/threat_model.py, written independently, plus a check in the original game. The model alone missed three rule errors.
- Everything borrowed (unit fuel and ammo, weather, power byte, palettes) is restored within the same slice.
- Rewind restores through the game's own Pack / Unpack / Rebuild. Never add hand-copied RAM to it.
- Never commit ROMs or saves. No public release unless Andrew says so. Commit author: "AW1 QoL" with the GitHub no-reply email.
- Update docs/RESUME.md after every step. Clean up your own temp files. End with a FOR CLAUDE / ANDREW block.
