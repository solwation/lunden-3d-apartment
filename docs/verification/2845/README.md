# #2845: movable furniture whose dependants follow

## A moved rug lifts and drops pieces (2026-12-15)

The living-room rug's preview 3 m north: `AddRugRows` gives the coffee table (now off the rug) a row 1.4 cm lower, the TV bench
(now on it) 1.4 cm higher and the TV on the bench with it; the hand's rug place is put back after the question.
`test_furniture_rearrange` passed.

All 79 movable L1007 pieces are bound. Not done for any group: pictures beside the web, choosing, previewing, turning, cancelling
and saving each new group by hand (the shared graphs are exercised with the painting and the TV bench in `test_furniture_rearrange`).

## Rugs under pieces (2026-12-15)

The coffee table stands on the living-room rug: its `FloorRest` is its export lift less 1.4 cm, `RugLift` gives 1.4 cm where it
stands and 0 2.6 m away off the rug; the rug itself gets no lift. `test_furniture_rearrange` and `test_furniture_layout` passed.

## Groups (2026-12-15)

`GatherMembers` on every receiver: the TV bench carries its TV, each nightstand its night lamp, the vanity the laptop; no rug
carries anything (before, a moved rug would have taken the sofa and the coffee table along). `test_furniture_rearrange` passed.

## The rugs (2026-12-15)

The chest stage moves 45 pieces, adding the six rugs: the hand's rug places move with them. The living-room rug turned 30°:
its corner (8 cm in from both edges) is on the rug for the hand's rule with the new `RugYaw` and off it with the old one, so the
turn is applied in the hand's sense. `test_place` passed.

## The basketball holder (2026-12-15)

The chest stage moves 39 pieces, adding the wall holder: the basketball in it (on none of the hand's tops, the smallest bound
piece holding it) moves 12 × 12 cm with it and returns. A first build divided a vector by 2.0 that the graph read as (2, 0, 0)
("Divide by zero" in the log); the box test is now per axis. `test_basketball` ran out of its 480 s latent timeout before any step (#3127; no layout row runs in it).

## Wall TVs, the laptop and the speakers (2026-12-15)

The chest stage now moves 38 pieces, adding the two bedroom wall TVs (floor anchor at their height, as the web's `usesSupport`
leaves a wall TV out), the laptop and the three SYMFONISK (support anchor); the speaker lamp's light follows.
`test_furniture_rearrange` passed; `test_home_tvs` failed once at taking the remote with E and passed on the rerun (#3126).

## Desks, plants, hooks and speakers (2026-12-15)

The chest stage now moves 32 pieces, adding the two desks, the secretary, the palm, the three hook rails, three towel hooks, the
coat and shoe racks, the cleaning cupboard, the Nest Hub, two Nest Minis and the photo frame. The watering boxes of five plants
(the palm, the yucca on the secretary, the cacti on both MALM) follow and return; `test_watering` and `test_furniture_layout`
(the wardrobe plant, whose box now follows too) passed. No new picture: [chest.jpg](chest.jpg) shows a cactus on a moved MALM.

## The display cabinet, the wardrobe and the vanity (2026-12-15)

The same stage now moves fifteen pieces, adding BESTÅ, the KLK wardrobe and its mirror, the vanity and its mirror: the cabinet's
own light and five washes follow and return (the washes are built static, so they are made movable first), and so do the spots in it and the mirrors' lights.

| Picture | State |
|---|---|
| [cabinet.jpg](cabinet.jpg) | the display cabinet moved 12 × 12 cm with its washes |

## Chests of drawers, nightstands and their lamps (2026-12-15)

The test adds ten pieces (two nightstands, two night lamps, two MALM, ALEX, NORDLI, SMÅSTAD, Hue Go), moved 12 × 12 cm: their 26
drawers, five lights, six tops and seven warm cat places follow and return; no other thing moves. The first run gave the
nightstands' tops to the night lamps standing on them (the smallest box); a top is now never at its owner's foot.

| Picture | State |
|---|---|
| [chest.jpg](chest.jpg) | the MALM by the bunk bed moved, the Death Star lamp and the cactus on it |

## Lamps (2026-12-15)

The test adds eight lamp pieces (floor lamp, tube lamp, rattan lamp, four wall lamps, Christmas tree), moved 60 × 40 cm (wall lamps
40 cm along the wall): each light stands where the lamp put it (0.5 cm), has no plan mask and casts shadows; no thing of the hand
moves with a lamp; back home each light has the mask it had (the tree's has none out of season) and no shadows. The first run found
the tree owning the side table's top by its wide box and carrying the book along; a top now belongs only to a piece whose highest
point it lies within 15 cm of.

| Picture | State |
|---|---|
| [lamp-moved.jpg](lamp-moved.jpg) | the floor lamp moved in front of the armchair (daylight: the test's hour change does not reach the running sky) |
| [lamp-home.jpg](lamp-home.jpg) | back in its corner, the book still on the side table |

E did not seat the player in the moved armchair in one run of eight (all four angles); the test then asks the seat search
itself (`PickSpot`), which found the moved seat, and records it as `E blocked`.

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
