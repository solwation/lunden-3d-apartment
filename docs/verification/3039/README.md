# #3039: our car in Unreal (called by the key, garage route, parking, doors, front seats)

Unreal 5.8.4 on OLW-B-W11, `-WithRhi`, `-FixedFps 20`, the ordinary game camera at 14:00 in June. The export is
from the working tree on `46826792` with this change (`export-world.mjs`: dirty sources). The new `car-model` zone
(41 nodes: 17 on the body, 4 on each door, 2 on each wheel) and `interaction.car` were imported with
`sync-import.ps1 -ImportOnly` and built with `build_car.py`.

## Pictures

| Picture | What it shows |
|---|---|
| `unreal-car-pair-view.jpg` / `web-car-pair-view.jpg` | The car parked at our door, seen from the corner of the house (web `?at=8,0,43.4,-6.4&car`, the same eye in Unreal). |
| `unreal-car-pair-view-door.jpg` / `web-car-pair-view-door.jpg` | The same view with the passenger door open. |
| `unreal-car-at-our-door.jpg`, `unreal-car-door-open.jpg` | Beside the passenger door, before and after E. |
| `unreal-car-seated.jpg` | Seated in the passenger seat at our door: the dashboard, the screen's map and the open door. |
| `unreal-car-riding.jpg` | Riding back towards the garage in the passenger seat. |

Differences between the pairs:
- On the web Olof sits at the wheel, and his portrait card stands beside the car. Both belong to #3229.
- The Unreal capture is 1014 × 630. The web capture was scaled from 1280 × 720.

## Results (`test_car`, [result.json](result.json))

| Check | Result |
|---|---|
| The car in its stall at the start | 0.0 cm from the web's stall (the end of `departure` via the garage) |
| E on the key cabinet | `Calls` 1, the car arriving |
| The garage door | opened for the car (`TargetOpen` seen 11 m along the way out) |
| Stop at our door | 0.0 cm from the web's last point of `arrival` |
| E on the passenger door | opened (angle 1.0 of `CAR.doorOpen`) |
| E on the passenger seat | seated (rest spot 172, the car's second seat) |
| The key again | the door shut, then the drive back into the stall with the passenger aboard |
| Riding | the camera at most 0.0 cm from the seat's eye the whole way |
| Back in the stall | 0.0 cm, `Returns` 1 |
| Space | up and out of the car: 2.7 m behind it, because a wall stands beside the stall's passenger side |
