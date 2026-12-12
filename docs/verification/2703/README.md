# #2703: the rental e-scooters in Unreal (slice: one vehicle family)

The web's 22 Ryde-style rental e-scooters (`src/scooters.js`, placed by `src/scootermotion.js` scooterSpots) stand on
the pavements round the block in the Windows game and can be ridden with the ordinary controls. Unreal 5.8.4,
OLW-B-W11, `-WithRhi`, the ordinary game camera at 14:00 in June. Export from `04cd4bee` with this branch's changes:
`check-export.mjs` passed (71 files, 12059 nodes); the new `scooter-model` zone (one node) and
`interaction.scooters` (22 scooters by the web's own placement) were imported (`import_world.py --zones scooter-model`)
and built (`build_scooters.py`, then `--check`).

## Pictures

| Picture | What it shows |
|---|---|
| `unreal-scooter-choice.png` / `web-scooter-choice.png` | `scooter-0` on the pavement from 1.3 m behind it, the same eye and view in Unreal and on the web (in Unreal the basketball is in the hand, about to be stowed). |
| `unreal-scooter-riding.png` | Riding along the pavement after coasting (another parked scooter ahead on the left). |
| `unreal-scooter-left.png` | Left where the rider stepped off after the obstacle test, with the ball back in the hand. |

## Results (`test_scooters`, [result.json](result.json))

Speeds are measured on the ride's own clock, which is the sum of its steps clamped to `BICYCLE.maxDt`, the same as the
web. An editor hitch longer than that loses game time in both versions. The web values come from `scooter-contract.json`
(`bicycleSpeed` with `SCOOTER.untuned` at 60 steps a second).

| Check | Unreal | Web |
|---|---|---|
| Mount: E with the stock pick | at its place (0.0 cm); the ball left the hand | mounts where it stands (no rack) |
| W from rest (cm/s at 0.5 … 4 s) | 100.0, 199.7, 299.0, 397.8, 495.7, 554.3, 553.3, 554.2 | 100, 199.7, 299.1, 397.8, 495.8, 555.1, 555.1, 555.1 |
| Letting go (cm/s at 0.5 … 2 s) | 491.6, 429.4, 367.8, 306.7 | 492.4, 430.2, 368.6, 307.5 |
| S from full speed to a stop | 0.99 s, 278 cm | 0.93 s, 257 cm (the Unreal clock starts at the last full-speed frame, up to one step early) |
| A block in the way | stops with its feet 77.0 cm from it, speed 0 | the hull: front 46 + radius 31 = 77 cm |
| Dismount: E | 90 cm beside it, the ball back in the hand; the scooter does not move (0.0 cm); W walks 28.9 cm | `BICYCLE.stand` 0.9 m |
| Restart | back at its place (0.0 cm), the player standing with movement | parked scooters start at their places |

Also checked:

- `build_scooters.py --check`: 22 scooters.
- `build_yard_bicycle.py --check`: the bicycle builder was made reusable (`use_blueprint`) and its 9 yard bikes were rebuilt; `test_bicycles` (#2702) passed again on this build.
- `node --test tools/unreal-engine/tests/scooter-contract.test.mjs`: 2 passed (the contract is current and its fixtures follow `scooterSpeed`).

## Families and what remains

- **E-scooter: this slice.** Not ported yet:
  - tuning at the hatch with the screwdriver (`SCOOTER.tuned`, 90 km/h);
  - the jump slow motion and chase camera;
  - the speedometer;
  - the standing rider's higher eye (1.72 m; the ride keeps the walking camera);
  - other players' scooters.
- **Car.** The player never drives the web's car: our Megane (`src/car.js`) is called with the key in the hall and
  drives its fixed routes with Olof at the wheel, and the visitor can sit beside him. It needs its own port: the call,
  the route, the parking, the seats and the doors. Parked cars stay scenery (#2374).
- **Bicycles.** The yard bikes are done (#2702). The courtyard and bike-room bikes wait for #3032.
- **Storage merging.** The scooters are not merged nodes: one model mesh, placed per scooter in the builder.
