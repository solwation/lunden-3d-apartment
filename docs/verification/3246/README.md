# #3246 verification: the lightsaber's burn marks, smoke, target and cups, in Unreal

Unreal: `tools/unreal-engine/tests/test_saber.py` (PIE `-WithRhi`, fixed 20 fps) green, with the steps `burn`, `smoke`,
`target`, `cup` and `target-sink`. Completion comment: [#3246](https://github.com/solwation/lunden-3d-apartment/issues/3246#issuecomment-8121857575).

- `unreal-burn-marks.png`: the burn marks with their hot edge on the pegboard's wall (`20009dce0`).
- `unreal-target-cut.png`, `unreal-cup-break.png`: a cut in the lawn target scores; the blade breaks a cup (`7beeb06e9`).
- `pair3246-smoke.jpg` (`5583d6aaa`): left web, right Unreal. The web is the real page
  (`?shot&quality=4&res=full&time=13&weather=clear&freeze&at=3.362,9.800,90,11.51,3.25`) with `__app.saber` taken, the camera
  at the Unreal capture's eye (3.362, 4.87, 9.80) m with its 90° horizontal field of view, and one `marks.burn` at the
  Unreal mark (2.752, 5.035, 10.015) m 0.1 s before the shot. Unreal shows the test's three marks with their smoke
  0.1–0.5 s old. The hot edge's tint and the wall's tone differ (#3095).
