# #2709: New Year on the TVs, champagne flutes and fireworks in Unreal

Web revision: `b9819a4c4` (branch `issue-2709`; `src/newyear.js`, `src/fireworks.js` and `NEW_YEAR` / `FIREWORKS` are
unchanged on `origin/main` 254e18770). Windows build: UE 5.8.4-58902052 editor PIE (`-WithRhi`, D3D11) on OLW-B-W11, stock
`/Game/Lunden/Maps/L_Lunden`, through the ordinary Sky clock with #2349's world-time anchor
(`-LundenPlayersBridge=` with a private directory, as `test_season_world_clock.py`).

## Pictures (web left, Unreal right; the same civil time)

| | Web | Unreal |
|---|---|---|
| 23:59:45, before the countdown | ![](web-before.jpg) | ![](unreal-before.jpg) |
| 23:59:55.5, the countdown at 5, the flutes out | ![](web-count5.jpg) | ![](unreal-count5.jpg) |
| 00:00:02, the greeting | ![](web-cheer.jpg) | ![](unreal-cheer.jpg) |
| The fireworks from the courtyard | ![](web-fireworks.jpg) | ![](unreal-fireworks.jpg) |
| 00:01:05, after the greeting (flutes still out) | ![](web-after.jpg) | ![](unreal-after.jpg) |
| 04:00:05, the flutes gone | ![](web-gone.jpg) | ![](unreal-gone.jpg) |

The web starts with every TV off. The Unreal test first switches the living-room TV on (its own `Toggle`, as E does), so
the takeover of a set that is already on is also checked. Its programme stays on after the greeting, while the web's TV
goes back off. The web's pictures come from `tools/unreal-engine/tests/newyear-web.cjs`, which sets the page's own
DayCycle; `web-newyear.json` has the phase, number, flutes and TVs for each picture. The web's fireworks picture is
6.4 s into the show and the Unreal one is about 3 s in.

## Checks

- `node tools/unreal-engine/newyear-contract.mjs --check` and `node --test tools/unreal-engine/tests/newyear-contract.test.mjs`: 4/4.
- `tests/test_new_year.py` (PIE `-WithRhi`), `unreal-result.json`, 24/24:
  - **Phases:** phase, number, year and flutes match the web's `newYearPhase` / `glassesOut` at 23:59:45, 23:59:49.5,
    23:59:55.5, 23:59:59.5, 00:00:30, 00:01:05, 03:59:50, 04:00:05 and on 2 January 00:00:30.
  - **The takeover:** the countdown switches the two bedroom sets on (forced) and keeps the living room's.
    "Nyårsafton 2026" and "5" show on every set, with the overlay material on the screen.
  - **The greeting and the fireworks:** running over midnight brings "Gott nytt år!" and "2027" and starts one show.
    Bursts follow (3 bursts and 7 launches at the check).
  - **Afterwards:** the forced sets go off with their programme index back, the living room keeps its own programme
    material, and there is no second show.
  - **Midnight passed again:** jumping back and running over midnight starts one more show. A pause over midnight
    (23:59:59, then 00:00:20) starts one more, and staying in the greeting (00:00:40) starts none.
  - **Restart:** a game restarted at 00:00:30 switches all sets on and starts a show. Its release switches them off.
    A restart on 2 January has no phase, no flutes and no show.
  - **The ordinary path afterwards:** the set's `Toggle` switches it on with its programme material and off with its
    standby material.

## Mode changes tried

- Paused anchors before, in and after each phase.
- Running anchors over midnight.
- A jump back and over midnight again.
- A pause over midnight.
- PIE closed and reopened, both in the greeting and outside the window.

Late joins via the shared room are the same Sky clock path (#2349). They are not tested here with a second client.

## Not ported / differences

- The fireworks' bangs and crackles: there is no sound.
- The flutes are decor, not glasses you can take (#1222).
- No mains or furniture-hidden gate.
- No toast lines.
- The overlay's words use the engine's Roboto distance-field font in regular weight. The web uses bold system-ui, so
  the Unreal words are thinner and a little dimmer.
- The fireworks' flash is a real point light at each burst (#2952), not a lift of the hemisphere light.
