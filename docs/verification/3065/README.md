# #3065 verification: the bow and its arrows in Unreal

Unreal: `tools/unreal-engine/tests/test_bow.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`). Web: the real page
(a Playwright capture: the lid opened, the bow taken and drawn with `Bow.setString(1)`, one arrow loosed with
`Arrows.fire` along the same aim) from the Unreal pictures' eyes. Left web, right Unreal.

- `pair3065-box-open.jpg`: the cushion box at the foot of Hus C's NW stair with its lid up, eye (-71.52, 0.61, 11.45) m,
  67° down: the bow and the quiver with its arrows on the bottom on both.
- `pair3065-draw.jpg`: the courtyard landing 8 m from the Nerf target, the bow held at BOW.heldScale and fully drawn: the
  string back to the nock, the nocked arrow's red fletch at the hand, the target risen.
- `pair3065-target.jpg`: the same arrow, loosed at full draw (42 m/s), stuck in the target's face just under the gold and
  scored 24 on both boards ("Poäng: 24").
- Differences: the web capture's date has snow and a bare-armed avatar, the Unreal test runs a fixed snow-free 13:00 with
  the default outfit (capture conditions, not the bow); the dark board with a figure in the web pictures is an overlay of
  the capture, not in the scene; the Unreal string is a thin cylinder where the web draws a 1 px line.
- `result.json` `play`: `lid` (E opens the box), `take` (scale 0.6, the target up), `full draw` (draw 1, the nock 25 cm
  from the grip, one arrow at 4200 cm/s from 35 cm ahead of the eye and 8 cm down, stuck in the target, scored, riding
  with it), `click` (a click without holding: draw 0.056, nothing flies), `sky` (an arrow from 40 m up follows stepArrow
  within 25 cm after 1 s and is gone after BOW.flight), `wall` (a half draw at Hus C's wall: 2800 cm/s, stuck 6 cm deep
  for 20 s), `back` (E puts it back in the box at its own size).
- Also green: `build_nerf.py`, `build_hand.py --check`, `export-nerf.mjs --check`, `tests/home-things-export.mjs` and
  `check-export.mjs` on the export, and `sync-import.ps1 -Zones l1007` of it.
