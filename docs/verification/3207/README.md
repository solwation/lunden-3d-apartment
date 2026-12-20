# #3207: the kiss's pout, head and hips (Unreal)

`tools/unreal-engine/tests/test_player_kiss.py` (PIE with RHI on L_Lunden, OLW-B-W11, UE 5.8.4, fixed 20 fps) passed all
17 checks after `build_avatar_rig.py --swim-only` and `build_avatar_looks.py`:

- `kiss_head_up`: Sarah's torso -27.8 degrees, her head -10.2 (+ up, against the rest pose): the head now tips up 17.6
  degrees against the lean (want `KISS.head` x reach 22.8, within 6; the rest is the gaze). Before #3207 the head went
  down to -51.5 (the sign of `GestureHeadPitch`). The material's `Kiss` parameter is 1 at contact.
- `kiss_lift`: Sarah (height scale 1.011 against our 1.0) lowers her hips by 1.71 cm (`KissLift`), we not.
- `pair_lift`: Olof B (195 cm, scale 1.114) against Sarah: `KissLift` 15.43 cm = the mouths' difference, Sarah 0, his
  hips bone 15.0 cm lower at contact.
- The #2995 checks (menu, packet, step, hearts, love, own figures, letting go) unchanged.

Pictures: `web-kiss-pair.jpg` / `web-kiss-close.jpg` (tools/avatarexpr.html, two figures 1.15 m apart, the second 10 %
taller, at contact) and `unreal-kiss-players.jpg`, `unreal-kiss-close.jpg`, `unreal-kiss-first-person.jpg`.
Not verified in a picture: the pout itself (the faces meet inside each other at this distance, see #3097).
