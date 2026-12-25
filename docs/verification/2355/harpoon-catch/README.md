# #2355: a harpoon catch counts as a rod catch in Unreal

The web's `Fishing.landSpeared` calls `main.js` `onCatch` like the rod's `land`: `recordFishCaught`, the species' Djurbok
card (`discoverCreature('fish:<art>', 'catch', { cm })`) and the fishing quest's `rod` and `catch`. Unreal's harpoon
(`BP_LundenHarpoon.Landed`) now calls the station's `CountCatch`, which the rod's `LandCatch` also uses.

- `web-bestiary-card.png`: the web after a harpooned 21 cm mört (`__app.fishing.landSpeared`): "Du harpunerade en mört,
  21 cm! Den ligger vid dina fötter.", the card with "Fångster 1", "Längsta fångst 21 cm", quest steps `rod`, `catch`,
  `fishCaught` 1. (A scratch Playwright script, offline `&cloud=`; not committed.)
- `unreal-fish-on-spear.png`: Unreal, the struck öring on the spear on its way back.
- `unreal-bestiary-card.png`: Unreal, Meny → Djurbok → Öring after that catch: "Fångster: 1", "Längsta fångst: 31 cm".

Checks (5.8.4, PIE with RHI, `-RenderOffScreen`): `tests/test_harpoon.py` passed with its new step (the card found with one
catch and 31 cm, `fishCaught` and `fishBySpecies.öring` +1, `fishQuest.rod` and `fishQuest.catch` reached, the page shows
"31 cm"); `tests/test_fish_quest.py` passed (the rod's `LandCatch` through the shared `CountCatch`: card, steps, +154,
restart). `build_harpoon.py --check` passed. Not checked: a packaged build, a harpoon catch in a shared room.

Visible differences: the web's card lists "Sedd 1" after a catch, Unreal's has no "Sedd" row (the same for a rod catch since
#2355's catch-counts slice); the card's layout and font differ (Unreal's own Djurbok widget).
