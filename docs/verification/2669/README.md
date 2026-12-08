# #2669: own body walking, sitting and getting up; long sit; stair lean (Unreal)

Source base `24e5b7a9` (web revision of the comparison, `src/avatarselfview.js`, `src/avatarstairs.js`,
`src/remote-pose.js` pose 3 unchanged there). Unreal Engine `5.8.4-58902052+++UE5+Release-5.8`, hidden D3D12 PIE on
`/Game/Lunden/Maps/L_Lunden` (editor, not a packaged build), look code `495374113`, isolated save.

Checks:

- `build_avatar_rig.py --long-sit-only`, then `--check`: green. `build_avatar_looks.py --mirror-only`, then `--check`: green.
  `avatar-contract.mjs --check` (710 rays) and `avatar-looks.mjs` (4000 random looks and 16 samples agree with the web): green.
- `tests/test_avatar_selfbody.py`: every assertion passed (`LUNDEN_SELFBODY_PIE_OK`, values in `result.json`):
  - standing: own body visible, pose 0, same look code, 20.0 cm behind the eye (`SELF_STAND.back` × height 1.0), 0.0 cm sideways;
  - walking: own body and mirror both 160.0 cm/s, `Moving`, flat-floor climb gradient 0.0;
  - sitting on the bed: own body visible in pose 1, mirror pose 1, 0.0 cm between their anchors;
  - getting up: hips 63.8 cm over the feet seated, 61.9 cm 0.08 s after E (the 0.3 s blend), 88.2 cm standing, still visible;
  - a peer in pose 3 (long sit): feet 83.1 cm ahead of the hips at +0.9 cm height, head 63.7 cm up;
  - a peer on an 18/28 cm stair: gradient +0.643 → spine lean −15.47° (`upLean` 0.27 rad), hips 2.0 cm down;
    −0.643 → +7.45° (`downLean` 0.13 rad), 3.5 cm down.
  The automation result was nevertheless Fail: `BPC_LundenAudio` `PlayPeerStep` logs "Accessed None" Blueprint errors
  for the walking peer under `-nosound` (pre-existing, reported separately).

Pictures (original PNGs from the run):

- `first-person-standing.png`: looking down while standing: trousers and shoes below the eye; chest, arms and head hidden.
- `first-person-seated.png`: sitting on the bed's edge looking down: the lap edge and the shoe tips, not the shirt.
- `mirror-standing.png`: the hall mirror from the web's mirror camera; its glass renders black in this hidden PIE.

Not covered: Unreal's own rest spots do not export `legsUp`, so the local player sits ordinarily where the web
long-sits; the stair gait's step lift, shorter stride, handrail hand and foot IK; a live web-to-Windows comparison.
