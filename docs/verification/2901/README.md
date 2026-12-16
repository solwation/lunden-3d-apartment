# #2901 verification: wiping the worktop with the dishcloth in Unreal

- `unreal-crumbs-before.png` / `web-crumbs-before.png`: crumbs (amount 0.5) on the kitchen worktop beside the sink, the
  dishcloth at home on the sink's rim (eye 60 cm west, 50 cm south and 60 cm above the crumbs).
- `unreal-crumbs-after.png` / `web-crumbs-after.png`: the same view after the wipe. Unreal: the real click with the rinsed
  cloth in the hand; the cloth is in the player's hand, so it is gone from the rim. Web: the web's own `Cloth.wipe` at the
  same point, the cloth left at home (the web draws a held thing in the player's view only).
- `unreal-cloth-in-hand.png`: the aim before the wipe, the cloth held.
- `unreal-result.json`: `test_cloth.py` (PIE on L_Lunden, `-RenderOffScreen`; rerun after the rebase on #2919, the first
  rerun once missed the E take, the second passed), every check passed: the dishcloth is a carry
  thing, a saved dirty cloth restores dirty, normal E takes it, a click with the dirty cloth wipes nothing, a click at the
  closed kitchen tap turns it on and a click at the running tap rinses the cloth (saved), a click on the crumbs wipes them
  off, `resetKitchen.wipe` is registered, everything is saved at once and survives a restart, the coffee value survives.

Unreal: `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_cloth`. Web: `tools/browsertest.sh node
tools/unreal-engine/tests/cloth-web.cjs http://localhost:PORT OUT docs/verification/2901/unreal-result.json`.

Visible differences: the crumbs are finer and paler in Unreal (engine noise speckles, not the web's drawn texture; the
same difference as #2900's pictures). The held cloth after the wipe is in the hand in Unreal and at home on the web (see
above). Intended deviations (documented in `docs/development/unreal.md`): the wipe and the rinse are on the click, E on a
top puts the cloth down; no grimy colour, sounds or badges.
