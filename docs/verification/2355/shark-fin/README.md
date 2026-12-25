# #2355: the shark fin carried, saved and harpooned in Unreal

The web's `SharkFin` (`src/shark.js`, a Holdable in `POCKET`) comes from `Fishing.landShark` (the rod: into the hand) and
`Fishing.landSpearedShark` (the harpoon: laid at the feet); `keep.js` saves the fins. Unreal now has `SHARK.keepFins` fin
actors in `BP_LundenRiverFishing` (`river_fishing_fin.py`) that `BPC_LundenHand` carries as ordinary carry items
(`fishing_hand.py`, the carry row in `shark-contract.json` from the web's own `SharkFin`), and the harpoon's spear strikes
the weekly shark's fin (`build_harpoon.py`, `river_fishing_shark.py` `spear`).

Same view on both sides: the bank by the road bridge (web `?at=31.03,117.09,-90,-25`, Unreal the test's stand point), east,
25 degrees down, 13:00 in December.

- `web-fin-in-hand.png` / `unreal-fin-in-hand.png`: right after `landShark` / `LandShark`: the fin in the hand, with the
  web's "En haj! Bara fenan går att bära – resten blir kvar på stranden.".
- `web-fin-on-bank.png` / `unreal-fin-on-bank.png`: the fin put down on the bank, lying on its side.
- `unreal-harpoon-fin-at-feet.png`: after the spear struck the shark (solo): the fin at the feet, the gun still in the hand,
  "Du harpunerade hajen! Fenan ligger vid dina fötter.". (The web's `landSpearedShark` lays it outside the same view: no
  web picture.)

The web pictures came from a scratch Playwright script (offline `&cloud=`; not committed).

Checks (5.8.4, PIE with RHI, one editor session): `tests/test_shark_fin.py` 16/16 (three fins ready; `LandShark` puts one
into the hand with the web's words, `sharkFin` +1; the landing press does not lay it down; stowed and taken out; put down on
its side; a second fin into a place; after a restart the first lies where it lay and the second is in its place with the
same serials; E takes the first again; a third laid on its side; a fourth reuses the oldest lying about),
`tests/test_harpoon.py` (its new step 4b: the spear's step through the shark's controller picks the shark at k 0.5 and
misses it 20 cm out of reach; struck, the spear comes back empty, the fin lies 61 cm from the feet on its side, `sharkFin`
+1, the shark's Djurbok card found with one catch) and `tests/test_fish_quest.py` all passed. Not checked: a packaged
build, the harpoon's shark in a shared room (the room's `ok` / `no` reading is the rod's, checked by `test_river_shark.py`).

Visible differences: the carried fin's cut base keeps the swimming fin's darkened colour (the web paints the model's own
colours there); the snow and light differ as in every river view (#3095).
