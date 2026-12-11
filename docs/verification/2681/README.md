# The courtyard boule shared between Unreal and the web (#2681)

Windows Unreal Engine 5.8.4-58902052, D3D12 (`run-tests.ps1 -WithRhi`), Play in Editor on `L_Lunden` with the SiteWorld
rebuilt by `build_site.py`, branch `issue-2681` on top of `12db0ac5`. The web pictures are the real app
(`capture-boule-shared.cjs`, Chrome on Windows), given the same room messages through its own `BouleClient`
([states](web-shared-states.json)).

**Launcher against a local Worker** (`dotnet test unreal/Launcher.Tests --filter Boule`, 4 tests passed; the whole
suite has 118 passed and 7 skipped):

- `BouleIsSharedWithTheWebSpectatorsAndAReconnectingGame` runs the launcher's real `PlayerBridge` against `cloudflare/dev.mjs`.
  A web player is the web's own `BouleClient` on the real rules and physics (`tests/boule-web-client.mjs`).
  - A whole round is thrown in turn: Lag 1 from the game (`shared bl t …`) and Lag 2 from the web. After every throw the
    game's row and the web client agree on the phase, the turn, the balls left, the score and the round, and the game
    sees the running throw (`boulea`).
  - The web collects, and both sides see round 2 with the score.
  - A late spectator's welcome carries the same revision, score and round.
  - In round 2 the jack is thrown, the game drops its connection and comes back. The court is identical, and the old
    throw sent again is refused as `stale` with no second result.
  - Every revision arrives once, in order.
- `BouleThrowsLandWhereTheWebLandsThem`: the launcher's flight for the room's seed matches `playBoule`'s own replay
  within 0.01 cm. It covers the jack, a boule with others on the court, and a clamped aim.
- `BouleRowsMatchTheGameFixture`: the rows the PIE test feeds the game are exactly what the launcher makes of the real
  room messages in `wire/boule-shared.json`. `boule-shared-fixture.mjs --check` passes.
- `BouleCommandsAreTheRoomsOwn`: malformed commands are refused, and the aim goes from cm to metres.

**Game, through the real receiver** (`test_boule_shared.py` passed, [result](unreal-test-result.json)). The rows are
written into the bridge's `peers.csv` exactly as the launcher writes it. The game imports the file and
`BPC_LundenSharedRoom` reads its Shared rows; `BP_LundenBoule` takes them from there.

- The welcome's court is shown exactly: the jack out and Lag 1 to throw.
- E in the throwing circle sends `shared bl t 1 x y`, throws nothing locally, and a second E waits for the answer.
- Another player's boule flies (`SharedThrow`, ball at 207 cm after 0.25 s) and rolls on the court's own physics. It
  came to rest 0.01 to 0.02 cm from the room's point, then the court took the room's end state: Lag 2 to throw, 2 : 3
  left. E then sends a throw for revision 2.
- A refusal shows "Det andra laget ska kasta" in the chat line.
- A revision that does not follow is applied at once, even over a running throw (3 → 6). A reconnect's state-only
  welcome gives the same court.
- The lectern's "Ny omgång" sends `shared bl m 7` and leaves the court to the room.
- Out of the room, E throws locally again.

`test_boule_lectern.py` and `test_courtyard_boule.py` still pass on the rebuilt SiteWorld.

| | Web | Unreal |
|---|---|---|
| The other player's boule 0.25 s into its throw (high over the court, in front of house B) | ![](web-peer-throw-in-air.png) | ![](unreal-peer-throw-in-air.png) |
| At rest next to the jack | ![](web-peer-throw-landed.png) | ![](unreal-peer-throw-landed.png) |

**Known differences**

- Unreal's lit shadows are an intended difference (#2952).
- The web picture shows its HUD and crosshair; the Unreal shot has neither.
- The board's missing columns and message line are #3001.

**Not run:** a packaged Windows game, the launcher and a browser together in one session. Each link of that chain is
covered above, with the launcher and Worker live and the game through the bridge file.
