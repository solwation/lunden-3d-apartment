# #2915: the pour and sip movements, their sounds and the hint line (Unreal)

- `unreal-mid-pour.png` / `web-mid-pour.png`: E with the milk carton on a drinking glass on the kitchen worktop, about
  0.3 s into the `LIFE.drink.pour` s pour: the carton tipped (84° of `DRINKS.tilt`'s 86°), 48 ml run into the glass so
  far. Same eye and view (`unreal-result.json` `midPour`); the web is posed as `Milk.tick` / `pourIn` draw that moment
  (`drinks-motion-web.cjs`).
- `unreal-mid-sip.png` / `web-mid-sip.png`: a click with the full glass in the hand at k = 0.67 of `LIFE.drink.seconds`:
  the glass at the mouth and tipped (`drink` animate), 210 ml left.
- `unreal-result.json`: `test_drinks.py` (PIE on L_Lunden, `-RenderOffScreen`, normal E and clicks), 38 checks passed,
  including the #2915 ones: the hint "Tryck E för att hälla mjölk i dricksglaset" with the carton aimed at a glass;
  mid-pour the carton tipped > 30°, the level part-way, the milk still in the carton, one pour sound started and the
  hint "Hälla mjölk i dricksglaset … 24 %"; the carton upright again afterwards; the refusal "Dricksglaset är fullt" on
  the hint line; "Klicka för att dricka" with the glass in the hand; mid-sip the glass raised 21 cm and tipped 55°, the
  gulp played and "Dricka … 67 %"; the glass back in its held pose afterwards; "Dricksglaset är tomt" on the hint line.

Unreal: `run-python.ps1 tools/unreal-engine/python/build_drinks.py` (and `--check`), then
`run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_drinks`.
Web: `tools/browsertest.sh node tools/unreal-engine/tests/drinks-motion-web.cjs http://localhost:PORT OUT unreal-result.json`.

Not shown in the pictures: the hint line itself (the viewport capture leaves out UMG widgets; the test reads its words
from `BP_LundenDrinks.HintWords`) and the sounds (checked by their counters). Visible differences: Unreal's view is
wider (its FOV 104.5° horizontal against the web's 72° vertical), so the carton and the glass sit lower and smaller in
the frame; the hand does not follow the lifted glass in either version. Framing only, no polish line needed.
