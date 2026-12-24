# #3221: Olof's computer lights follow its power, its screens ride on the secretary

Web on the left, Unreal (PIE, D3D12) on the right in `*-web-unreal.jpg`; top row off, bottom row on.

- `screens-web-unreal.jpg`: monitors, LED strip and mouse mark. Unreal without the room shows the local Klossar card
  while off (#3024); "on" in Unreal is another player's session (start page), on the web `media(true)`.
- `case-web-unreal.jpg`: the fan rings behind the lower left door.
- `powercut.jpg` (both Unreal): on in the room, then a power cut (the views differ). The strip, rings and portrait screen
  go dark; the Lime picture plane stays lit, as it did before this change.
- `result.json`: `tests/test_home_computers.py`, 33 of 33 checks.

Also run: `sync-import.ps1` with all builders, 43 of 43 final checks. Not tested: a real room with a web player, real
keyboard input, rearranging the secretary by hand (the test moves its root). The web's soft wash on the cavity's back
panel is not ported.
