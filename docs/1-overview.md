# What this hack does, in plain words

Two additions to Advance Wars: **threat range** (v0.1) and **turn rewind** (v0.2).

## Threat range

**What it does.** Select one of your units and press **R**. The map now shows where that unit could be attacked on the enemy's next turn.

| Colour | Meaning |
|---|---|
| Blue | You can move here, and no enemy you can see can hit you |
| Orange-red | You can move here, but at least one enemy you can see can hit you |

Press **R** again to switch it off. It stays on for the next units you select until you turn it off. It starts off each time you power on.

**It is about the selected unit.** Anti-air guns count against your copter. Artillery does not, because it can't shoot at aircraft. Select an infantry unit instead and the picture changes.

**Things to know**

- It never gives away hidden enemies. Units in Fog of War and dived submarines are left out, so a blue tile in fog is not a promise.
- It assumes everyone else stays where they are. If one enemy moves out of another's way, more tiles can be reached than shown.
- Units being carried are not counted.
- An enemy CO power that is active during your turn ends before that enemy moves again, so it is not counted. A power they could still use on their turn is not included either.
- An enemy that is out of ammo or fuel still counts if it will be resupplied at the start of its turn: it stands on its own city, base, airport or port, or next to its own APC.
- It uses today's weather. **With the Random weather setting, don't fully trust blue while it rains or snows:** the weather can clear before an enemy moves, and that enemy then reaches further than shown. Snow made by Olaf's power is handled: enemies who move after it ends are shown with their normal reach.
- A dived submarine of yours gets a few extra warnings. Cruisers and subs must first be next to it to see it. The view is careful and marks those tiles anyway.
- You can also select an enemy unit and press R. Then you see where your units could attack it.
- It is off during Field Training, so the lessons look and work as before.
- With very large armies the colours take a second or two to appear. You can keep playing while it works them out.

Everything else about the game is the same.

## Turn rewind

Made a mistake? Open the map menu (A or SELECT on an empty tile) and pick **Rewind**. After a `No` / `Restart` question, your turn starts over: your units are back where they were, money spent is returned, captured cities are uncaptured, a used CO power is available again.

The number after the word is how many rewinds you have left: **3 per map**. In a game with several human players, each has their own 3, and can only restart their own turn.

**Things to know**

- Luck: the rewind puts the game's luck back exactly as it was. But the original game keeps rolling while you are choosing a target, so the same attack can still come out a few points different, depending on how long that screen was open. That is how the original works, with or without a rewind.
- What you saw through fog stays in your head, not on the map.
- It goes back to the start of **this** turn only. There is no going back further.
- If you save, reset and continue, the point you continued from counts as the start of the turn, and you have 3 rewinds again if the power was off in between. Nothing about rewinds is written to your save.
- Options you changed during the turn (the Visual setting) go back too.
- It is not offered in Field Training or over the link cable.
- The screen redraws once, taking about a quarter of a second.
