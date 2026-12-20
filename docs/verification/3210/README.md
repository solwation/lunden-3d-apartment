# #3210: the reaction camera and the hips' shake (Unreal), first slice

- `web-react-camera-cry.jpg`, `-laugh.jpg`, `-scream.jpg`: what the web's reaction camera frames
  (`src/main.js` startReactionCam: 1.3 m in front, 0.25 m right, 6 cm over the aim 1.35 m above the feet), the
  figure 0.9 s into each reaction (tools/avatarexpr.html, Windows Chrome). The Unreal camera uses the same numbers.
- `test_player_react.py` (PIE with RHI, OLW-B-W11, fixed 20 fps): `peer_heads` (head against the torso, measured on the
  bones: Sarah's cry -25.4 degrees, Anna's laugh +16.1, Olof B's scream +21.0), `peer_hips_shake` (Sarah's `ReactDy` up
  to 1.14 cm and `BP_LundenAvatar.KissDrop` = -dy / scale on every sampled frame), `peer_lines`, `peer_poses`,
  `peer_hands`, `react_ends` and `outside_bio` passed. Our own reaction and the new `react_camera` check could not run:
  the BIO does not stream in PIE in this checkout and the player falls through its floor (#3265). No Unreal picture.
- `test_player_kiss.py` still passes (the hips' channel is shared with the kiss's lift).
