# #2704: other players on bicycles and e-scooters (Unreal)

Source revision: branch `issue-2704` (see the commit that adds this file); built in the Windows clone
`L2671-1209` with UE 5.8 (`result.json` `engine`), the ordinary `L_Lunden` map in PIE with `-WithRhi`.

## What travels

The web shares only the vehicle's heading on a rider's presence: `bk` (bicycle) or `sc` (e-scooter), `main.js` state,
read by `src/ghosts.js` `Ghost.push` / `setBike`. The vehicles stay local to each client: no seat is reserved, a parked
bike is not moved for the others, there are no driver or passenger roles. The Unreal port does the same: the game sends a
thirteenth frame row (`b,<yaw>` / `s,<yaw>`), the launcher sends `bk` / `sc`, and the game gets one `v` row per figure.

## Pictures (14:00, 15 June, clear; scooter-0, the same place in both versions)

| Unreal sees the other player | The web sees the other player |
|---|---|
| ![](unreal-sees-web-cycling.png) | ![](web-sees-rider-cycling.png) |
| ![](unreal-sees-web-scooter.png) | ![](web-sees-rider-scooter.png) |

- `unreal-sees-web-cycling.png`: a remote rider (`v` kind 1, heading = scooter + 30 degrees) on the web ghost's own bike
  model, seated with the hips at the saddle (41.5 cm lift = 41 cm x HeightScale 1.011), body turned to the bike.
- `unreal-sees-web-scooter.png`: the same player on an e-scooter (kind 2): the rental scooter model, standing 14 cm up on
  the deck.
- `unreal-seat-shared.png`: the remote rider's scooter where our own scooter is parked (the web reserves no seat); E then
  mounts ours anyway (check `own_ride_on_the_wire`).
- The web pictures are the real game page with the same rows fed into `Ghosts.message` (`tests/peer-rides-web.cjs`).

## Checks

- PIE `tests/test_peer_rides.py`: 13/13 checks passed (`result.json`): the templates in the level; the 13-row frame;
  an old launcher without `v` rows (standing, no vehicle); bike shown, bike and body at its heading (< 1 degree), seated
  (pose 1) at the lift, legs not walking while it moves; the bike turning; the scooter (pose 0, 14 cm); off (feet, look
  heading); a disconnect while cycling and the reconnect showing it on the bike at once; our own scooter ride sent as
  `s,<heading>`, a turn sent (-86.9 to -20.8 degrees), E off sending an empty row.
- Launcher `RideTests.cs`: the unit conversions both ways; the live test against `cloudflare/dev.mjs` with
  `tests/ride-web-client.mjs` (`launcher-live.log`): web rider on bike/turn/scooter/off as the game reads it, the game's
  rider as the web reads it, two riders on the same seat at once seen by a third player, a reconnect while riding, at
  most 4 states a second per player (budget 6), no identical game state within 2 s, and the web rider's row gone after
  it leaves. The full launcher suite: 161 passed, 7 skipped.

## Visible differences

- The web rider pedals with feet on the pedals, hands on the grips and leans; the web scooter rider holds the grips with
  the feet planted one behind the other. Unreal shows a plain sit pose (hands down) and a plain standing pose. Not
  ported in #2704 (needs a rider pose: IK or baked clips).
- The web's wheels and crank turn (`bikeshader.js`); the Unreal ghost bike is static.
- Name tags differ only because the web page here gets no join row (it shows "Anonym 0 p").
