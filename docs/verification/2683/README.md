# Two footballs, flight, bounce and headers on the Unreal campus pitch (#2683)

Windows Unreal Engine 5.8.4-58902052, D3D12 (`run-tests.ps1 -WithRhi`), Play in Editor on `L_Lunden` with
`BPC_LundenFootball` rebuilt by `build_football.py --force`. The build is branch `issue-2683` on top of `db95fcf2`. The
web pictures are the real app (`capture-football-air.cjs`, Chrome on Windows): its two local balls are put in the
contract's states and played on by `advanceFootball`, with the Unreal test's cameras ([states](web-football-states.json)).

`node tools/unreal-engine/football-contract.mjs --check` passes. The contract has ten fixtures and four kicks, played by
the real `src/footballphysics.js`.

`test_football_air.py` passed ([result](unreal-test-result.json)):

- **Fixtures.** Every contract fixture runs on the component's own 10 ms ticks: roll, two collisions, lofted shot under
  the bar, shot over the bar, crossbar, post, header, ball over the head, and bounce. At every checkpoint the positions,
  velocities, heights, climbs, reset and header times, and score match the web exactly (worst difference 0.000000 cm).
- **Two balls.** The second ball stands at the web's second home spot, tagged `football:campus-ball-2`.
- **Collision.** Ball 1 is taken with E and passed with a right click into ball 2, which rolled 5.8 m.
- **Under the bar.** Ball 1 is dribbled 9 m out and shot with a click, the view 17.5° up (loft 0.3). The whole ball
  crossed the line at 12 cm height: a goal (0–1). It came home after the goal pause.
- **Over the bar.** The same shot at 37° (loft 0.6) was 206 cm and then 195 cm high at the line. That is above the
  bar plus the ball radius, so no goal and no bounce off the bar. It left the run-off at v 14.04 m and came home with
  the score unchanged.
- **Header.** A ball dropping onto the standing player at head height left along the player's view at 8 m/s, climbing
  at 3.4 m/s.

`test_gamepad_features.py` still passes; its football part covers pad take, pass, kick and out-of-play reset.

`test_football.py` (#2351) fails at its readiness check, before the ball is taken, because the hand holds item 3. It
fails the same way with main's own football assets and test (`db95fcf2`), so this is not caused by this change. Its
earlier steps passed with the two balls: the occupied-hand gate, the measuring gate, and a click without a ball.

| | Web | Unreal |
|---|---|---|
| Two balls just after they meet | ![](web-two-balls.png) | ![](unreal-two-balls.png) |
| Lofted shot under the bar at the goal line | ![](web-under-bar-goal.png) | ![](unreal-under-bar-goal.png) |
| Shot over the bar at the goal line | ![](web-over-bar.png) | ![](unreal-over-bar.png) |
| A headed ball in the air | ![](web-header.png) | ![](unreal-header.png) |

**About the pictures**

- The Unreal pictures are live play, so their moments differ slightly from the web's fixture states. In the
  collision, the Unreal shot is from the player behind ball 1.
- The web shows its HUD and crosshair; the Unreal shots have neither.
- The web sky has its painted clouds and Unreal its own sky. This is an intended difference (#2952).
- The far touchline breaks into dashes on the web, a 7 cm line aliased at a distance, while Unreal draws it whole.
  This is rendering quality, not a difference in the pitch (#2952).
