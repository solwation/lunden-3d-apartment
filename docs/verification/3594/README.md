# A rider hits another player (#3594)

The existing wall-crash threshold of 4 m/s applies to moving bicycles and
scooters. The room chooses one contact, using the segment between two
accepted positions. It does not simulate the map. A gap over 600 ms, a
teleport, a backwards movement or a player on a different level should not
cause damage. Older clients omit the optional field and cannot take part.
See [how the room handles contact](../../development/interactions.md#colliding-with-another-player-3594).

## Checks

```sh
node --test cloudflare/players.test.mjs cloudflare/playerswire.test.mjs cloudflare/deploypaths.test.mjs src/ridecrash.test.mjs
node --test tools/bike1856finaltest.mjs tools/rideimpact3594test.mjs
node tools/changelogtest.cjs
node tools/unreal-engine/bicycle-contract.mjs --check
```

100 room, wire, deployment and crash checks, 11 riding and client checks and 22
changelog checks passed. The wire fixtures previously assumed a 640-character
limit. Two tests failed on unchanged ee5a60938. They now exercise the existing
limit of 768 and its first rejected length, 769. The Worker limit is unchanged.
The bicycle contract also tracks the shared landing function. Native Windows
play is tracked in [#3596](https://github.com/solwation/lunden-3d-apartment/issues/3596).
The public project has no shared player lives.

## Local room and game

Run the development room with `LUNDEN_DEV_LOOPBACK=1 node cloudflare/dev.mjs 8562`.
Connect two WebSockets to `ws://127.0.0.1:8562/players` and wait for both welcome
messages. Send the following positions to the room. A is riding a scooter
and B stands on the pavement. Wait 210 ms between A's two states.

```text
B  {"p":[20.8,-3,70.55],"r":0,"rc":1}
A  {"p":[19,-3,70.55],"r":-1.57,"sc":-1.57,"rc":2}
A  {"p":[20.1,-3,70.55],"r":-1.57,"sc":-1.57,"rc":2}
```

Both sockets received `life` with 9 and then `impact` with yaw 0, dead false
and their respective driver flag. The automated tests also cover the last
life, two riders meeting, a spectator, a simultaneous wall report, legacy
clients and near misses.

For the images, replay each socket's two messages in turn through
`__ghosts.message` in a single fresh game in Chromium on Linux with SwiftShader,
Three.js r170, 930 × 630, `?shot&test=lazy&time=13&month=6&day=15&freeze&weather=clear&mp=0&touch&quality=2`.
These are separate local views of the received events. Two browsers were
not running in lockstep. Use the same ride setup as tools/ridecrash3474browser.cjs,
with scooter 0 at A's final position, yaw 0 and speed 5.5 m/s, then a pedestrian at B.
Reset the local life counter to 10 before each. Check the outgoing state (2 then 1),
the absence of a ride after contact, and the shared lying direction. Step at 1/30 s,
draw at crash age 1.8 s, then advance until the camera is back at eye level.
Stop the renderer loop for manual stepping and wait for the local portrait.
At capture call `ghosts.update(1/60)`, hide visible children of the camera,
call `ghosts.showSelf(true)` and draw with `testMode.draw()`. Capture before
restoring visibility and calling `ghosts.showSelf(false)`. This mirrors the
third-person render block in main.js. A bare test draw omits the player.

Both players fell, with their feet at (19.8, −3, 69.65) and (21.1, −3, 71.45)
respectively. Both got up with 9 lives and the normal 1.62 m eye height.
The replay uses the same local appearance for both roles. Each image shows
one participant. The prone pose retains the wall crash's fixed body lift
over the support plane, including where the pavement meets the kerb.
All 77 checks in `node tools/unreal-engine/check-contracts.mjs` passed.

![Driver after leaving the scooter](driver.jpg)
![Pedestrian after contact](pedestrian.jpg)
