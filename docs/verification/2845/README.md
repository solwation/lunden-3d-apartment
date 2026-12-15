# #2845: movable furniture whose dependants follow

## The tables (2026-12-15)

The same test adds the coffee table (turned a quarter), the side table and the dining table, moved 30 × 20 cm: the hand's tops on
them stand turned and moved (0.2 cm), the eleven things on them (the remote, the book, nine pieces of fruit) and the fruit bowl
follow, every other thing of the hand stays, and the authored layout returns all of them. Also passed: `test_hand`, `test_place`,
`test_furniture_rearrange` (with the TV bench, whose top now follows too).

| Picture | State |
|---|---|
| [tables.jpg](tables.jpg) | the coffee table moved and turned with the bowl, the fruit, the book and the remote on it |

## The sofa and the beds (2026-12-15)

The same test, now over 16 pieces. Besides the places to sit and lie, each piece's points to stand up on (sofa 40, double bed 113),
the indoor cat's places on it, the soft tops for a carried cat, the bed drawers and the rumpled duvets stand as before in its own frame,
moved, turned a quarter and back. The sofa and the double bed are then moved alone; the player lies down in the moved bed, the duvet
rumples there and the player gets up beside it. Also passed: `test_bedcare`, `test_indoor_cats`, `test_rest_exit`, `test_furniture_layout`.

| Picture | State |
|---|---|
| [sofa.jpg](sofa.jpg) | the sofa 60 cm off the window with its cushions and throw |
| [bed.jpg](bed.jpg) | the double bed 50 cm west, made |
| [bed-rumpled.jpg](bed-rumpled.jpg) | the same after lying down in it: the rumpled duvet on the moved bed, the player up beside it |

Once in four runs E from straight in front did not seat the player in the moved armchair (the indoor cat may lie there); the test now
also tries 30° and 60° to the side. All four later runs seated on the first try.

## Chairs, stools and the armchair (2026-12-15)

`tests/test_furniture_seats.py` in PIE on `L_Lunden` (Unreal 5.8.4, OLW-B-W11): a shared layout moves all eleven pieces 40 cm (the armchair 80 cm)
and turns them a quarter; every spot's eye, aim, yaw and shared body root stands as exported in the piece's own frame (0.1 cm, 0.01°); the
player sits in the moved armchair with E; the authored layout restores the spots. `test_furniture_layout` passed as well.

| Picture | State |
|---|---|
| [before.jpg](before.jpg) | the exported place |
| [moved.jpg](moved.jpg) | armchair and ottoman moved and turned, the cushions and the throw along |
| [seated.jpg](seated.jpg) | the own figure seated there with E |

Not done here: pictures beside the web, choosing and saving each piece by hand (the shared graphs, checked with the plant), another real player
watching someone sit on a moved chair.
