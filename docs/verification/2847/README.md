# #2847: the chicken, the beers and the fish fingers in Unreal

`test_cold_food.py` in PIE on `894ef1e60` (Windows, RHI): with the fridge open the chicken and the first beer are taken,
put down on the worktop, taken again and put back with E at their home; with the freezer open E on the fish finger pack
takes a finger, E on the pack puts it back, a finger put down on the worktop makes the pack refuse another. `test_hob`
and `test_hand` passed on the same build.

- `fridge-open.jpg`: the open fridge as the export puts it.
- `chicken-held.jpg`, `beer-held.jpg`, `fish-finger-held.jpg`: each in the hand.
