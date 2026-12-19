# #3041: the jetpack in Unreal (hook, putting it on, flight, landing, standing it down)

Unreal 5.8.4 on OLW-B-W11, `-WithRhi`, `-FixedFps 20`, the ordinary game camera at 14:00 in June, on `1ee7fff6` with this
change. `build_jetpack.py` built the assets and placed the jetpack in `Level_kvarteret_interaction`; no export was needed
(the model comes from `jetpack-contract.json`). The web pictures are from Windows Chrome at the Unreal views (`?at=` from
`result.json` `views`).

## Pictures

| Picture | What it shows |
|---|---|
| `unreal-jetpack-hook.jpg` / `web-jetpack-hook.jpg` | The pack on its hook on the east wall of the portik's small room, under its sign. |
| `unreal-jetpack-in-the-air.jpg` / `web-jetpack-in-the-air.jpg` | About 24 m over the courtyard after the cruise, looking north over Hus L. |
| `unreal-jetpack-on-the-ground.jpg` / `web-jetpack-on-the-ground.jpg` | Stood down with E in the courtyard, 55 cm in front of where the feet were. |
| `unreal-jetpack-flames.jpg` | Thrusting, looking down: the two flames under the nozzles behind the feet. |

Differences between the pairs:
- The sign: the web's gull drawing is missing, and its bold canvas font is plainer in Unreal (#3232).
- The web shows the visitor card left of the centre (a HUD canvas left in the shot); Unreal casts the pack's shadow on
  the ground.
- The Unreal captures are 1014 × 630. The web captures were scaled from 1280 × 720.
- There is no web flames picture: the web's view straight down showed the smoke puffs, not the flames, so the pair
  would not compare like with like. The smoke is #3232.

## Results (`test_jetpack`, [result.json](result.json))

| Check | Result |
|---|---|
| On the hook at the start | 0.0 cm from the web's home pose |
| E on the pack | worn (`State` 1), off the hook, `JumpMaxCount` 0 |
| `climb` (Space 3 s, 1.5 s let go), 90 frames | feet at most 0.0 cm from the web's samples; heat the same |
| `cruise` (Space 2 s, Space and W 2 s), 80 frames | height at most 0.0 cm, distance forward at most 5.0 cm off |
| `hop` (Space 0.6 s) | impact 6.08 m/s (web 6.08), the player's fall drop 1.897 m (web 1.886), no damage, lives 10 → 10 |
| One take-off | `Flights` 1 |
| Flames | shown while it thrusts (k > 0.5, at the feet) |
| E on open ground | stood down 55 cm in front of the feet (`JETPACK.drop`), the jump back |
| E on the stood-down pack | worn again (`PutOns` 2) |
| Indoors (L1007), Space | no flight (0.8 cm off the floor), the hint "Här inne går det inte att flyga" once |
| A death (`Revive`) | home on its hook, 0.0 cm |

The forward distance is compared from the first frame the steering input is seen. W reaches the jetpack through the
player's Enhanced Input (`AddMovementInput`). With a console-pressed key it arrives one frame (50 ms) after the thrust's
direct key read, so `steerLagFrames` is 1. The vertical flight is compared frame by frame with no shift.

The node test `node --test tools/unreal-engine/tests/jetpack-contract.test.mjs` passes (the contract is current).
