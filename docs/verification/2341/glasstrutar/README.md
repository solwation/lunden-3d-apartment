# #2341: ice cream cones in the shared room, and the cooking of a part

Revision: the local commit that adds this file (base `2d295bbee`).

- `unreal-rummets-chokladstrut.png` — PIE `test_life_share` (step 10, RHI): the room's rows fed to the production
  `BP_LundenFrozenMeals.ApplySharedFrozen`. On the worktop the room's unwrapped, bitten chocolate cone (piece 9, the game's
  third cone: flavours in turn) stands where the wrapped pirog lies; the warm pizza is on the worktop beside them. The
  report the game sends back names the cone as kind 4 (`4,7,1,0,1,0,…`) and the ice cream box's count 5.

Checks:
- Launcher (Linux dotnet on a copy): `Frozen` 3/3 (rows/reports incl. a strawberry cone bitten and a chocolate cone taken
  from the box; constants against `src/config.js` and `export-frozen-meals.js` CONE_TYPES; a round trip through
  `cloudflare/dev.mjs` with the web's own `Items`/`LifeShare`: Windows' chocolate cone reaches the web unwrapped and bitten
  with the box at 5, the web's wrapped vanilla cone reaches Windows), `Bun|Slice|Sausage` 9/9 (+1 skipped): a hot dog's
  sausage part and a fried egg on a slice carry `machine {cook, cooked}` to the web and back.
- PIE `test_life_share` 31/31 and `test_frozen_meals` passed (Automation: passed 2, failed 0).
- `node --test tools/unreal-engine/tests/graph-literals.test.mjs` 2/2.
