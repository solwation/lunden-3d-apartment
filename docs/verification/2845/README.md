# #2845: movable furniture whose dependants follow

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
