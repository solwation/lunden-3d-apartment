# #2356: the bow's draw towards the eye and the right-click tap shot in Unreal

Web (`src/bow.js`, the real page, 13:00 on July 10, clear; the box opened, the bow taken, `Bow.trigger(true)` for 25
frames of 0.05 s) against Unreal (`tests/test_bow.py`, `-WithRhi -FixedFps 20`, Unreal 5.8.4), both from the eye
(4.45, 1.61, 25.70) m, yaw -90°, 8 m from the Nerf target.

| View | Web | Unreal |
|---|---|---|
| Held, relaxed | ![web](web-held.jpg) | ![unreal](unreal-held.jpg) |
| Fully drawn: the bow 4 cm nearer the eye | ![web](web-drawn.jpg) | ![unreal](unreal-drawn.jpg) |

Checks (`result.json` `play`): `towards the eye`: the bow's place in the view goes from 70.0 to 66.0 cm ahead of the eye at
full draw (`bow.toEye` 0.04 m × draw 1; 0 cm sideways) and back to 70.0 on the loose; `right click`: one arrow at
`BOW.tap` 0.5 (2800 cm/s), not drawing, and a second right click within `tapGuard` 0.4 s looses nothing. The earlier
steps (lid, take, full draw into the target, click without a draw, sky, wall, back in the box) are unchanged and green.

Differences: capture conditions only (the web's overcast sky against Unreal's clear one, the web avatar's bare arm against
Unreal's default sleeve, the picture's shape). Not ported: the box as a seat.
