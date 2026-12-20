# #3062 verification: the Nerf target moves after 50 points, and the day score, in Unreal

Unreal: `tools/unreal-engine/tests/test_nerf.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`, `move` and `play`).
Web: the real page (`?shot&time=13&year=2026&month=6&day=15&weather=clear`) with `__app.target` placed at the same spot
and turn, from the Unreal capture's eye and field of view.

- `pair3062-moved.jpg`: the park, eye (13.62, −1.39, 72.02) m looking north 2.9° down (left web, right Unreal). After a
  hit one point short of `TARGET.moveEvery` the target sank at home and rose at the park spot (14, 76), 50.3 m away,
  its face turned to the shooter (0.8° off), its home splashes gone; both ground heights agree (web `groundY` −2.990 m,
  Unreal root −298.96 cm). The web picture shows no score board on the post: the capture places the target without the
  page's own update loop (the board shows in ordinary play, `docs/verification/2714/web-hit.jpg`). The left road sign
  differs (#3244), and the web picture has no blaster in the hand.
- `result.json` `move`: `credits` (five `creditTarget` cases: 2, 10, 18 to the 30 cap, 0 over it, 4 the next day),
  `picks` (180 `ChooseSpot` picks from four old spots, each one of the web's choices with its `facesShooter` turn),
  `advance` (four `advanceTarget` cases), the real hit (12 points: the day score +1.2 and the statistics counter
  `target` +12), the new spot, and `thereBullseye` (20 from the face's new centre at 3 m).
- Not hit by a real dart in the park: a dart shot from the park stops at once on the web and in Unreal (`nerfFloor`
  knows no terrain, #3241).
