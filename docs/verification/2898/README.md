# #2898 verification: the bins under the sink, the tied bag and the drop-off in Unreal

- `unreal-bin-filled.png` / `web-bin-filled.png`: both sink doors open, two packages thrown into Förpackningar (eye 0.7 m
  in front of the blue bin, 0.75 m above its base). Neither shows a heap yet: the heap rises inside the solid bin body.
- `unreal-dropoff.png` / `web-dropoff.png`: the portik's three containers (eye 2.6 m in front of the middle one, 1.5 m up);
  the Unreal picture is taken with the package bag in the hand, before it goes in.
- `unreal-lid-up.png`: the package container's lid lifted on its back hinge just after the bag went in (about a third of
  its 0.9 s swing, 36 cm up at its centre; eye 1.6 m in front and 1.9 m to the side, 1.5 m up). The web lifts and drops
  the same lid (`buildDropoff` update); no web picture of the moment was taken.
- `unreal-result.json`: `test_waste.py` (PIE on L_Lunden, `-RenderOffScreen`), every check passed (32 since the lid,
  the named refusal, the pocket and the quiet goal were added).

Unreal: `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_waste`. Web: `tools/browsertest.sh node
tools/unreal-engine/tests/waste-web.cjs http://localhost:PORT OUT`.

Visible differences: the web's bins carry printed labels ("Förpackningar", "Matavfall") and the drop-off containers have
labels, ribs, a rim and a foot pedal; Unreal draws plain engine shapes (no labels) and an opaque bag rim where the web's
clear bag is translucent.

## Multiple tied bags of the same sort in Unreal

The implementation and generated assets in `3d93dfc650512e9aba5b8b6de2306fd2f1829bee` were tested in Unreal Engine
5.8.4 with RHI enabled and off-screen rendering.

- `unreal-two-package-bags.png` shows two packaging bags tied from the same bin. The test puts them down separately, one
  on the kitchen table and one on the floor, then takes an overhead picture with the player avatar hidden from the camera.
- `unreal-multiple-bags-result.json` records 49 passing `test_waste` PIE checks. These cover separate contents and
  positions across a reload, pocketing, the Swedish message and preserved bin contents when all four slots of a sort
  are in use, and tying another bag after dropping one off.
- `test_cleanup` passed 20 PIE checks, including clearing the additional waste bag. The Unreal import check passed
  against a fresh web export.

Unreal reserves four named carry actors per sort so the existing hand and save system can identify every bag across
sessions. The web creates a bag dynamically at each tying.
