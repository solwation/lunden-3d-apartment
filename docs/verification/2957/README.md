# #2957: another player's arms round their carried cat in Unreal

`tests/test_cat_carry.py` with `-LundenPlayersBridge=<dir>` (PIE with RHI, OLW-B-W11, clone L2671-1209, automation
passed; `unreal-cat-carry-result.json`), section 5: the test writes the launcher's peers.csv with another player ("Åsa")
carrying a red tabby house cat (`k` row):

- **The cradle (`peer-cradle`):** `BPC_LundenLook.CarryCat` 1, both arm IK weights 1, each hand 16 cm from the cat's
  origin and 32 cm apart (src/ghostcat.js `GhostCat.hands`: ±`GHOST_CAT.gripWidth` 0.16 m × the cat's size 1), and the
  cat plays its Held clip (`innekatt-huskatt-rodrandigIk_Held`, #2956) (`peer-cradle-unreal.jpg`; compare the web's
  [web-sees-windows-carrying.png](../2656/web-sees-windows-carrying.png)).
- **Put down (`peer-arms-down`):** the `k` row with -1: the cat goes, `CarryCat` 0 and both IK weights back to 0.
- The reconnect and unknown-breed checks of #2656 and all #2956 checks passed in the same run.
- `build_network.py --check`, `build_network_peers.py --check` and `build_avatar_looks.py --check` are current.

Not ported: a kitten's own model in another player's arms (#2937's part: the grown model of its breed and coat shows).
