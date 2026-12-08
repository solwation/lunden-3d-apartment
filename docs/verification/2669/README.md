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

## Second round: local long sit, stair gait on the real stair

Same engine and setup. The export ran locally from the working tree on top of `8685f27f` (`export-world.mjs`, 6.0 GB peak). `check-export.mjs`
on it: current, 69 files, 11 977 unique node ids, 437 sources, schema valid. `spawn.restLegsUp` marks 10 of 159 spots: the
sofa's chaise (3), sitting up in bed (18, 19) and the sun loungers (108, 109, 114, 122, 127, 131, 132). `spawn.rest` is
unchanged, so the player and rest-exit specs stay. Builders: `build_avatar_rig.py --long-sit-only` + `--check`,
`build_avatar_looks.py --mirror-only` + `--check` and `build_network.py` + `--check` all green.

`test_avatar_selfbody.py` (all assertions passed, `LUNDEN_SELFBODY_PIE_OK`; `result.json`, `stair-samples.json`):

- sitting up in the real bed (spot 18): own body, mirror figure and the presence frame other players receive are all in
  pose 3; the feet lie 83.1 cm ahead of the hips at +0.9 cm (the web's `avatarLegsReach` 0.9 m, `avatarLegsUp` 0.08 m);
- walking up the flat's own winder stair with W (325 cm climbed, 35 samples, 28 climbing): gradient up to 1.046, lean
  −15.47° (`upLean`), stride 0.95 (`upShrink`), swing lift 9.0 cm (`upLift`), foot offsets from −52.4 to +9.0 cm
  (a trailing foot one or two treads under the root), −2.1 cm on the flat floor (the capsule's floor gap);
- getting up: hips 64.3 → 59.2 (0.08 s) → 87.1 cm; standing, walking and the peer checks as in the first round.

The automation result is still Fail only because of #2973 (`PlayPeerStep` "Accessed None" under `-nosound`, 72 lines).

- `first-person-long-sit.png`: sitting up in bed looking down: the shoes stretched out on the duvet.
- `first-person-stair.png`: on flight A looking down while walking (motion blur): a shoe on the tread.

Not delivered: the three external-camera pictures (own figure on the stair, long sit from the side, a long-sitting peer
on the floor) — the fixed camera offset landed inside the stairwell walls, too close over the bed and facing the façade;
the handrail hand (the web's rails are not exported) and the sole's slope pitch.

The own body's actor now has collision off (it walks with the player). `test_avatar_selfbody.py` reran against that
mirror asset: `LUNDEN_SELFBODY_PIE_OK` again, only #2973's errors. `test_avatar_lie.py` (expectations updated for the
standing body and the bed's long sit; the presence frame's trailing newline tolerated): lying, the presence anchor, the
peer and standing up pass. It then stops at "E did not enter the ordinary sitting spot". A probe with the pre-#2669
assets (`24e5b7a9`) gave the same result, so this is not caused by #2669: the first E after walking up to the bed's
sit spot is dropped and the second one sits (`[[18, -1], [18, 18]]`), reported separately.
