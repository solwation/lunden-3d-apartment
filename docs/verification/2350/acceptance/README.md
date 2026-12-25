# #2350: one boule end and one billiard rack between the web and Windows

Revision `30922c744`, Windows UE 5.8.4 (PIE from the editor, not a packaged build), a real browser on the real game page,
the launcher's `PlayerBridge` and a private local room (`cloudflare/dev.mjs`). Driver:
`tools/unreal-engine/tests/games-live.cjs` with `test_games_live.py` and `Launcher.Tests/GamesLiveBridge.cs`. The Windows
player throws and strikes with ordinary E; the web player through the page's own boule and table commands. After each
throw and stroke the two courts and tables are compared. Log: [games-live.log](games-live.log).

| | Web | Windows |
|---|---|---|
| Boule: Lag 1 gets 3 points after 4 web and 3 Windows throws | ![](web-boule-end.png) | ![](unreal-boule-end.png) |
| Billiards: player 2 (web) pots the 8 early, player 1 (Windows) wins after 2 + 2 strokes | ![](web-billiards-end.png) | ![](unreal-billiards-end.png) |

The figure in front of the web's camera is the Windows player, and the one across the Windows table is the web player.

- Turn, score, message and ball places were the same after every throw and stroke, and after the reconnects: boule with
  both gone at once, billiards one at a time (the room drops the table when the last player leaves the children's room).
- Each game saw the other's cue taken from the rack.
- While the web player stands in the throwing circle, Windows' E greets that figure instead of throwing, as the web's focus
  would; the web player steps aside between throws.
- The editor run logs Blueprint errors from `BP_LundenOven`: the clone's generated levels predated #2341's fries servings.
