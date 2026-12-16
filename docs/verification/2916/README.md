# #2916 verification: a sandwich made and eaten in Unreal

- `unreal-sandwich-in-hand.png` (run 2916-test3): the butter, cheese and two-cucumber sandwich taken with the empty hand (a
  click), riding in front of the camera before the first bite; the cutting board lies flat on the worktop by the hob.
- `unreal-sandwich-on-board.png` (run 2916-test6, after the board-face fix `5b87a4bc`): the finished sandwich lying on the
  worktop by the hob seen from the view whose ray last hit it, the kitchen knife in the hand. The camera stands close to the
  wall cabinets (the view search, not a chosen picture view), so the board is hard to see.
- `web-sandwich-on-board.png`: the web's own `ost- och gurkmackan` (butter, a cheese slice, two cucumber slices) on its
  cutting board laid flat on the worktop by the hob (`tests/sandwich-web.cjs`).
- `unreal-result.json`: `test_sandwich.py` run 2916-test3 (PIE on L_Lunden, `-RenderOffScreen`), all 26 checks passed:
  the board laid flat, the bread bag's slice on the board (a second refused), the butter knife refused without butter,
  the dab (knife dirty), the spread (`makeSandwich.prep`), the cheese slice (slicer dirty), two cucumber slices (knife
  dirty), the sandwich taken with the empty hand, four bites with crumbs and `makeSandwich.eat`, and after a restart the
  portions left, the dirty tools, both goals and the coffee value kept.

That run used the first placement (the sandwich on top of the board's pick-box bounds, which turned out to be about
1.2 m too high). `5b87a4bc` puts it on the board's own face; runs 2916-test5 and -test6 passed every check through the
cucumber, including "the sandwich lies on the board's face" (bread 0.6 cm from the board's height). After that, the
harness failed to aim with the empty hand: in -test6 the knife had been put down over the sandwich. In -test7 and -test8,
E did not put the held tool down at the harness's chosen worktop offsets. These are harness failures, not sandwich ones.
They still need a rerun after the offsets are fixed.

Unreal: `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_sandwich`. Web: `tools/browsertest.sh node
tools/unreal-engine/tests/sandwich-web.cjs http://localhost:PORT OUT RESULT.json`.

Visible differences: the Unreal sandwich is drawn with engine shapes (a box of bread, flat butter and cheese boxes, round
cucumber slices) and is bigger than the web's rounded slice; the web's board starts upright in its rack. Documented
deviations in `docs/development/unreal.md` ("The sandwich (#2916)").
