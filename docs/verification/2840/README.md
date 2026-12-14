# #2840: doors, windows, fronts and lamps over a restart

`tests/test_home_keep.py` in PIE on `L_Lunden` (Unreal 5.8.4, OLW-B-W11, 2026-12-14), 22:00, from an empty save with two synthetic players.

| Picture | State |
|---|---|
| [start.jpg](start.jpg) | a new player: everything shut, the kitchen's light off |
| [left.jpg](left.jpg) | window, cupboard and fridge opened, the light switched on |
| [restart.jpg](restart.jpg) | the next session, from the file alone |

The test also checks an inner door, a fridge drawer, the fuse box's cabinet (its dial is usable after the restart), the living room's floor
lamp put out by hand, that the restore raises no change event and writes nothing, the second player's own state, the first player's
state afterwards, and the start state after Återställ hemmet.
