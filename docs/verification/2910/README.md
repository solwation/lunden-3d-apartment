# #2910 verification: the rest of the hand dishes in Unreal

Scope: the web's dirt (`lifemodels.js`) instead of the old tint, the scrub and its sound (`dishes.js` `wash` animate,
`sfx.handwash`), the refusals "Diska den först" (cleanOnly cabinets and drawer) and "Häll ut mjölken först" (a glass
with milk at the tap). Built into `BPC_LundenDishes` only; `BPC_LundenHand` is unchanged (its `AimSlot`/`FrontOpen`
are called from the dishes component).

## Checks

- `node tools/unreal-engine/dishes-contract.mjs --check`.
- `build_dishes.py` and `build_dishes.py --check` (`LUNDEN_DISHES_OK items=9`).
- `test_dishes` (PIE on `L_Lunden`, RHI and sound, real E presses), `LUNDEN_DISHES_TEST_OK`: see `result.json`. New since
  #2651: the cabinet refuses the dirty plate, the scrub sound is played and logged, the plate moves during the scrub
  and is put back, the scrub ends; after the restart a second glass is soiled (film shown), refused at the tap while the
  save gives it milk, then washed clean with its film gone.
  The test ran against a locally rebuilt `BPC_LundenHand` (the checkout's hand predated the export's #2899 stores, so
  `HomeReady` stayed false); that hand was not committed.

## Images

| file | shows |
|---|---|
| `plate-dirty-above.png` | Unreal: the top plate soiled, seen from above: the web's greasy smear on the well |
| `plates-dirty.png` | Unreal: the open plates' cabinet with the soiled top plate; the plates are white now (the old tint made them orange-beige, #3096's dishwasher line) |
| `glass-film-close.png` | Unreal: the second glass soiled, with its milky film |
| `web-plates-dirty.png`, `web-glasses-dirty.png` | the web's counterparts from #2651 (`tests/dishes-web.cjs`, `src/dishes.js`/`lifemodels.js` unchanged since) |

## Visible differences (web vs Unreal)

- The smears are opaque, the web's translucent colour blended once over white porcelain or steel; the film is a lit
  translucent cylinder with a faint top at the rim (the web's is an unlit lathe without one). Intended deviations.
- The hand does not follow the scrub; only the held thing moves.
- From the cabinet camera angles the dirt hardly shows on either side.
