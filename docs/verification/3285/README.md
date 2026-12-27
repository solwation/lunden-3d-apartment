# #3285: the secretary's flap, drawers and trinkets in Unreal

Unreal Engine 5.8.4-58902052, Windows, synced with a local export of the change's sources (47 of 47 sync checks).

- `tests/test_secretary.py` (`-WithRhi`, the ordinary map, E aimed with the view): passed. A trinket in a shut drawer is
  out of reach through the secretary's top. E opens the big drawer by 19.5 cm with the drawer sound, the toy car and the
  papers ride out, are taken and put back. E folds the flap down (103°, the cupboard sound). The six drawers behind it
  each open (14.0 cm or 10.0 cm) and their trinkets are taken and put back. Everything shuts again with every trinket
  within 0.01 cm of its home.
- `unreal-big-drawer-open.png`: the big drawer under the flap open, the toy car and the papers in it.
- `unreal-drawers-open.png`: the flap down, the three drawers of the right column and the three tiny ones under the
  shelf open, with their trinkets.
- `node --test tools/unreal-engine/tests/graph-literals.test.mjs`, `stats-contract.mjs --check`, `score-contract.mjs --check`: passed.
