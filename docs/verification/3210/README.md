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
- `unreal-react-camera.jpg` (#3265): our own laugh in the BIO through `BP_LundenMirror.ReactCam`, 1.3 m in front
  (`aheadCm` 130, `upCm` 141), the whole body shown. The first run of the check put the camera over our own head
  (`aheadCm` 0): `Multiply_VectorFloat`'s literal 130 and 25 were dropped (#3208); they are `MakeLiteralDouble` now.
  Our own figure has no hair in this view yet (open in #3210). `test_player_react.py` passed completely.

## Voice and hair (`voice-hair/`, the last slice)

`test_player_react.py` (PIE with RHI, `-WithSound` silent mixer, fixed 20 fps, OLW-B-W11) passed all 19 checks, among
them the new ones:

- `voice_waves`: `ReactVoices` are `SW_LundenReactVoiceCry` / `Laugh` / `Scream`, 1.165 / 1.266 / 0.954 s, the lengths
  of the baked `tools/unreal-engine/voice/react-<id>.wav` (Microsoft Bengt, sv-SE, pitch 0.9 / 1.2 / 1.4, rate 1.05).
- `own_voice`: a submix recording across our laugh has RMS 0.0267 (peak 0.47) against 0.0011 in the BIO's quiet the
  second before.
- `own_hair`: in the reaction camera our first-person body wears the mirror image's eleven pieces, the hair piece
  `SKM_LundenLookPiece_091` among them, all shown, the head bone neither hidden nor scaled, the hair morphs as the
  mirror's.

Pictures through the reaction camera: `unreal-react-hair-cry.jpg` (the head bowed: the blond hair on top),
`unreal-react-hair-scream.jpg` and `unreal-react-hair-laugh.jpg` (the head tipped back, seen from below the eyes: little
of the short style shows, which is what looked bald before).
