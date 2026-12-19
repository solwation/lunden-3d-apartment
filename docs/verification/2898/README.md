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
