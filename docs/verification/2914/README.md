# #2914: tap water in the drinking glass, poured out at the tap (Unreal)

- `unreal-water-glass.png` / `web-water-glass.png`: a drinking glass full of tap water on the kitchen worktop, the same
  eye (32 cm west, 12 cm north of the glass, 14 cm up, looking 5 cm above its base; 960 x 600, 55° horizontal FOV).
  Unreal: filled with E at the running kitchen tap in `test_drinks_water.py`; web: a life glass with `machine.drink`
  water at `ITEMS.glass.capacity` placed at that spot (`drinks-water-web.cjs`).
- `unreal-water-at-tap.png`: the glass in the hand right after the fill at the kitchen tap (scene capture; the pawn is
  hidden, so the glass seems to float).
- `unreal-result.json`: `test_drinks_water.py` (PIE on L_Lunden, `-RenderOffScreen`, normal E, clicks and pours), every
  check passed: the shut tap turned on, the fill rising to the brim in `LIFE.drink.fill` s, a full glass poured out, a sip
  making the glass used (not dirty), a top-up, the carton refused ("Häll ut vattnet först"), the water and the used glass
  kept over a restart, a full used glass poured out before the wash and then washed, milk refused by `FillWater`
  ("Häll ut mjölken först") and poured out with E.

Unreal: `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_drinks_water` (also `test_drinks`, unchanged, passed).
Web: `tools/browsertest.sh node tools/unreal-engine/tests/drinks-water-web.cjs http://localhost:PORT OUT unreal-result.json`.

Visible difference: the web's water reads a little bluer-grey; Unreal's is lighter and whiter, and its glass rim
brighter (lit translucency over the glass's own material). Visual polish only, for #3096.
