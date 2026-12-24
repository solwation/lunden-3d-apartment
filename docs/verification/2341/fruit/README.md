# #2341: eating the fruit

`bites.png` (Windows UE 5.8 PIE, viewport crops): a whole apple in the hand, after two bites, its core; a peeled banana
and a bitten one.

`test_fruit` (`-WithRhi`) passed: right click and an unaimed left click bite; four bites leave the apple core with the
food-bin tags; a core gone home disappears; three bites eat the clementine; the first bite peels the banana; the bites
are kept over a PIE restart. Not tested: an installed build, the food bin itself with a core, the shared room.
