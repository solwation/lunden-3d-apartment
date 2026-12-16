# #2912 verification: the empty milk carton into Förpackningar and a new carton in the fridge (Unreal)

- `unreal-fridge-without-carton.png` / `web-fridge-without-carton.png`: the open fridge's milk shelf right after the empty
  carton was thrown into Förpackningar (the web's `Milk.discard`): no carton (eye 0.75 m in front of its place, 0.25 m up).
- `unreal-fridge-new-carton.png` / `web-fridge-new-carton.png`: the same view after a restart and the fridge shut and
  opened again with E: a full carton on its shelf (the web's `Milk.idle`).
- `unreal-bin-with-carton.png`: the open sink cabinet's Förpackningar bin right after the throw (no heap shows inside the
  solid bin body, as #2898).
- `unreal-result.json`: `test_milk_waste.py` (PIE on L_Lunden, `-RenderOffScreen`, normal E and pours), every check passed.

Unreal: `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_milk_waste`. Web: `tools/browsertest.sh node
tools/unreal-engine/tests/milk-waste-web.cjs http://localhost:PORT OUT`.

Visible differences: none beyond the shared kitchen look (the Unreal label print is slightly softer). The pour into the
glass uses a 30 ml shortcut for what several glasses would leave, as `test_drinks.py`.
