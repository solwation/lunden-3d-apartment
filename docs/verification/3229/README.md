# #3229: our car's lamps and steering wheel (web and Unreal)

- `web-car-steering.jpg` / `unreal-car-steering.jpg`: from the passenger seat as the car sets off from our door back to
  the garage, the steering wheel turned into the bend (web 30°, Unreal 28° at the capture). The web shows Olof at the
  wheel; Unreal does not have him yet (#3229).
- `web-car-night-driving.jpg` / `unreal-car-night-driving.jpg`: 22:30, the car 1.5 m off from our door towards the
  garage, seen from car-local (7 m ahead, 4 m to its left): the LED strips and tail lamps lit, the headlights on the road
  (the web's glow decal; in Unreal two spot lights, #2952).
- `web-key-cabinet-open.jpg` / `unreal-key-cabinet-open.jpg`: the hall's key cabinet after one E: the door open 110°, the
  house keys and the car key inside. The next E presses the car key.

Captured by `tools/unreal-engine/tests/test_car.py` (-WithRhi, -FixedFps 20) and a Playwright script driving
`window.__app.car` (car.js park / leave / update) at the same car-local views.
