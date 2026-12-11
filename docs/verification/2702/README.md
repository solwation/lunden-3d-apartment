# #2702: the other yard bicycles in Unreal (slice), with the bike room and courtyard rack in view

All nine yard bikes by Hus L (the web's `src/streetlife.js` racks `parked_yard_rack_68` / `_69`) can now be ridden in
the Windows game, not only #2357's `yard-0-2`. Unreal 5.8.4, OLW-B-W11, `-WithRhi`, the ordinary game camera at 14:00 in
June. Export from `3f984fc3` (`interaction.bicycles`, 58 bikes: yard 9, courtyard 5, garage bike rooms 44); every
exported GLB was byte-identical to the previous import, only `measurements.json` gained `interaction.bicycles`, and
`check-export.mjs` passed (70 files, 12052 nodes).

## Pictures

| Picture | What it shows |
|---|---|
| `unreal-yard-a-bike-choice.png` / `web-yard-a-bike-choice.png` | A bike that was not rideable before (`yard-1-4`, rack 69) from the aisle behind it, the same eye and view in Unreal and on the web. |
| `unreal-yard-a-bike-riding.png` | Riding it: the handlebars in the ordinary first-person view. |
| `unreal-yard-a-bike-parked.png` | Left where the rider stopped; the rider stands 90 cm beside it. |
| `unreal-yard-b-bike-riding.png` | `yard-0-4` after the courtyard ramp by Hus L's east gable (the ramp test below). |
| `unreal-yard-c-bike-riding.png` / `unreal-yard-c-bike-parked.png` | `yard-0-5` mounted with the basketball in the hand: no ball while riding; the ball back in the hand after the dismount. |
| `unreal-garage-bike-room.png` / `web-garage-bike-choice.png` | The bike room's rack in the garage (`garage-0-3`), the same view in Unreal and on the web. The scene matches; riding these bikes is not bound yet (below). |
| `unreal-courtyard-rack.png` / `web-courtyard-bike-choice.png` | The courtyard rack (`courtyard-2`), the same view. Not rideable yet either. |

## Checks

- `test_bicycles` (PIE, `-WithRhi`): [result.json](result.json). For three yard bikes other than #2357's:
  - The stock view pick hits the bike and E mounts. The bike is at its measured rack exit within 1.6 cm, only its own
    four parts move, and none is left at the rack.
  - W rides it 450–491 cm, with ground traces under both wheels every frame. The largest gap between a wheel's bottom
    and the ground is 0.22 cm on the yard paving.
  - E puts the rider down 90 cm beside the bike (`BICYCLE.stand` 0.9 m). The bike does not move afterwards (0.0 cm),
    and W walks again.
  - The ramp: `yard-0-4` was moved to the top of the courtyard ramp (x 12.55 m, 0.9 m drop) and ridden down it. It went
    55.9 cm down with the frame pitched to −3.96°, the largest wheel gap was 1.57 cm, and E between the ramp's retaining
    walls kept the rider on the bike (no safe side, as on the web).
  - The held item: `yard-0-5` was mounted with the basketball held. `Held` was −1 and the ball hidden while riding, and
    the same item was back in the hand after the dismount.
  - Restart: a new play session put all three ridden bikes back at their racks (0.0 cm).
- `test_yard_bicycle` (#2357, the Hus L bike's route and profile restore): passed on this build.
- `node --test tools/unreal-engine/tests/bicycles-export.test.mjs`: 2 passed. These check the exit and pick against a
  rack backwards for yaw π and π/2, the no-rack case, and that `bicycle-contract.json` is current.
- `build_yard_bicycle.py --check`: `bikes=9 areas={"yard": 9} waiting=49`.

## Differences from the web and what remains

- The courtyard rack's 5 bikes and the bike rooms' 44 cannot be ridden yet. They are exported inside merged rack-row
  meshes: one node per row, holding the web's per-bike vertex ranges. Riding one would carry its whole row (an early
  run did exactly that). They need an export that splits those rows into one node per bike. The storage cages' bikes
  (cage doors, `restoreOnDismount`) wait as well.
- Wheels and pedals do not turn, because the exported parked parts are whole meshes. Jumps off crests
  (`bicycleTakeoff`) are not ported. The "Här finns ingen säker plats att kliva av." line is not shown.
- The ground under the yard rack is paved in smaller tiles in Unreal than on the web (scenery, not this change).
