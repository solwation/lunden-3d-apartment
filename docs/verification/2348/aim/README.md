# #2348: aiming a weapon (Windows)

The web's `aimPose` (`src/avataraim.js`) on another player's figure and on our own mirror figure.

- `web-held-aim-*.png`: the web figure at a gaze of 35 degrees up, from its right side (`capture-avatar-held.cjs`).
- `unreal-aim-*.png`: another player in PIE at the river, same look code and gaze (`test_peer_aim.py`).
- `unreal-mirror-nerf.png`: our own Nerf blaster in the hall mirror (`test_own_held.py`; the cup in front of the camera
  stands in for the thing in hand, as the test only changes which id is held).

Checks: `test_peer_aim` (rifle, Nerf, bow, wand, saber, ball at -35, 0 and 35 degrees: wrists within 0.1 cm of the web's
targets, prop in the hand and along the gaze, torso lean, the saber's cut), `test_own_held`, `test_peer_held`,
`avatar-aim.mjs --check`. Not tried: two real game clients.
