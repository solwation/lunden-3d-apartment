# #3045: other players' bicycle pose, turning parts, lean and the bell (Unreal)

Built in the Windows clone `codex19-2898` on `d87d998a2` plus this change, UE 5.8.4 (`result.json` `engine`): the ordinary
`L_Lunden` map in PIE, `-WithRhi -FixedFps 20`, off screen. Test: `tools/unreal-engine/tests/test_peer_rides.py`
(#2704's test with the #3045 checks added), 20/20 checks passed.

## Pictures (14:00, 15 June, clear)

| Unreal sees the other player | The web sees the other player (#2704, same place and rows) |
|---|---|
| ![](unreal-sees-web-cycling.png) | ![](https://github.com/solwation/lunden-3d-apartment/blob/283fde533/docs/verification/2704/web-sees-rider-cycling.png?raw=true) |
| ![](unreal-sees-web-scooter.png) | ![](https://github.com/solwation/lunden-3d-apartment/blob/283fde533/docs/verification/2704/web-sees-rider-scooter.png?raw=true) |

- `unreal-sees-web-cycling.png`: the remote cyclist from #2704's place, now with the hands forward on the handlebar.
- `unreal-cyclist-close.png`: the same rider from 2.6 m to the side: the hands on the grips (row 10 of the gym hands,
  `bicycle-contract.json` `peer.hands`), the cut ghost bike with its frame, wheels, crank and pedals.
- `unreal-sees-cyclist-leaning.png`: from behind in a right-hand curve at 3 m/s (45 degrees a second): bike and rider
  lean right by 9 degrees (`RideRoll` 0.158 rad = atan(v x yawRate / g) x 1.1, eased).
- The web halves are #2704's pictures (`tests/peer-rides-web.cjs`), pinned to `283fde533`: the web side of this view has
  not changed since; it was not taken again.

![](unreal-cyclist-close.png)
![](unreal-sees-cyclist-leaning.png)

## Checks (`result.json`)

- `cyclist_hands_on_grips`: `GymAlpha` 1, both hands within 0 cm of the grip targets in the figure's component space.
- `bike_parts_turn`: rolling at 1.2 m/s the crank turns at 1.3 rad/s (the web's cadence through the gear), the wheel
  angle and the rear/crank pivots change between two samples 0.6 s apart, the six parts are shown and the pedals stay
  level with the frame (0 degrees).
- `bike_leans_into_curve`: `RideRoll` 0.158 rad, the bike's up vector toward the right of its heading (0.157) and the
  figure rolled the same (9.03 degrees).
- `peer_bell_heard`: the launcher's `snd ... bell` row through `BPC_LundenSharedRoom.ReadMouth` played the bell at the
  rider's head (160 cm over its feet) with gain 0.58 (`distanceGain` over 40 m).
- `own_bell_rings`: on our own e-scooter B rang once (`BellsRung` +1) and sent `bell` to the room once; the second press
  0.1 s later was within `SOUNDS.every` and did nothing.
- The #2704 / #3040 checks are unchanged and passed (old launcher, screwdriver, heading, seat, turn, scooter, off,
  reconnect, our own ride on the wire).
- `node --test tests/bicycles-export.test.mjs tests/scooter-contract.test.mjs tests/graph-literals.test.mjs`: pass.

## Not tested, deviations

- The bell's sound was not listened to; the checks count the plays and the gain. The voice cap and occlusion are not
  applied (`peer_bell.py`).
- Figures polish, in #3097: the cyclist's feet stay in the sitting pose instead of on the pedals (its knees cover the
  handlebar from the side), the bar and front wheel do not steer, no forward torso lean, no slope pitch or standing on a
  climb; the scooter rider keeps the upright standing pose (the web lowers the hips and leans).
