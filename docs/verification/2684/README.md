# The campus football shared between Unreal and the web (#2684)

Windows Unreal Engine 5.8.4-58902052, D3D12 (`run-tests.ps1 -WithRhi`), Play in Editor on `L_Lunden` with
`BPC_LundenFootball` rebuilt by `build_football.py --force`. The build is branch `issue-2684` on top of `4ac48ab8`. The web
pictures are the real app (`capture-football-shared.cjs`, Chrome on Windows): the same room snapshots in its football,
seen from the Unreal test's camera ([states](web-football-shared-states.json)).

## Launcher against a local Worker

`dotnet test unreal/Launcher.Tests --filter Football` passed 3 tests.

`FootballIsSharedWithTheWebLateJoinersAndAReconnectingGame` runs the launcher's real `PlayerBridge` against
`cloudflare/dev.mjs`. The web player runs the web's own wire and physics code with `Football`'s receive and request rules
(`tests/football-web-client.mjs`).

- **Both platforms hold a ball.** The game takes the first ball and the web the second. Both sides see the two owners.
  In the game's row, the web's ball sits at the web player's feet (u 150 cm, v 0).
- **Game goal.** The game dribbles to the near goal and shoots. After its own prediction it asks with `q`, and the
  room's goal arrives: 1-0 on both platforms, credited to the game's player.
- **Repeated kick.** The same kick sent again is refused, because the ball is no longer the game's. The score stays
  1-0.
- **Web goal.** The web dribbles to the far goal and scores: 1-1 in the game's row and on the web.
- **Late joiner.** A late joiner's welcome has the same epoch, 1-1 and two credits.
- **Reconnect after the goals.** The game drops its connection and comes back: same epoch, 1-1, still 1-1 a moment
  later.
- **No duplicates.** The web saw the scores 0-0, 1-0, 1-1 exactly once each, in order.

`FootballRowsMatchTheGameFixture` checks the rows the PIE test feeds the game: exactly what the launcher makes of the
real `RoomFootball`'s messages (`wire/football-shared.json`). The held ball is at the holder's feet as the room puts it.
`football-shared-fixture.mjs --check` passes.

`FootballCommandsAreTheRoomsOwn` checks that malformed commands are refused and that `n` rises.

## Game, through the real receiver

`test_football_shared.py` passed, 11 of 11 checks ([result](unreal-test-result.json)). The rows are written into the
bridge's `peers.csv` exactly as the launcher writes it. The game imports the file and `BPC_LundenSharedRoom` reads it;
the football takes its row from there.

- **Welcome match.** The welcome's match is shown: both balls home, 0-0, and the board says "Delat spel".
- **Ball at another player's feet.** The other player's ball is at their feet, and E on it neither takes it nor sends
  anything.
- **The other player's kick.** It flies on the game's own physics into the far goal. The game counts no goal (0-0) and
  asks the room (`shared ft q`).
- **The room's goal, once.** The room's goal gives 0-1 exactly once. It stays 0-1 when the same state arrives again,
  when a later state arrives, while offline, and after a reconnect's welcome. The ball comes home after the room's
  reset time.
- **Commands to the room.** E on the free first ball sends `shared ft take 0`. A click sends
  `shared ft kick 0 0 1 1 0` (shot, along +v, no loft).
- **Offline.** Out of the room the pitch is local again.

## Regressions

- **`test_football_air.py`** (#2683, every contract fixture exact and live air play) passed.
- **`test_gamepad_features.py`.** Its football section passed in two of three runs: pad take, pass 680 and 678 cm/s,
  kick 1274 and 1280 cm/s, out-of-play reset. In the second run, under load, most sections timed out. The fishing
  section ("the float in the river") failed in all three runs. It passed in the #2683 run before `4ac48ab8`, and this
  change does not touch fishing; see the report.
- **`test_football.py`** (#2351) is #3003.

| | Web | Unreal |
|---|---|---|
| The other player's kick on its way to the far goal | ![](web-peer-kick.png) | ![](unreal-peer-kick.png) |
| After the room's goal (0-1) | ![](web-room-goal.png) | ![](unreal-room-goal.png) |

**About the pictures**

- `HighResShot` renders a few frames after it is asked, so the Unreal kick picture shows the ball arriving at the goal
  rather than 1.4 m before it.
- The web capture runs without a room, so its board says "Lokalt". The Unreal board ("Delat spel") is part of the
  test's checks, not of the HighResShot pictures.
- The web shows its HUD and crosshair. The sky and the far touchline differ as in #2683 (#2952).
