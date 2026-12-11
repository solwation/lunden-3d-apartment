# #2685: basketball at Tilly's hoop in Unreal

The web is the source: `src/basket.js` (`Hoop`, `Basketball`) and `src/config.js` `BASKET`. `tools/unreal-engine/basket-contract.mjs`
runs the web's own `Hoop` and `Basketball` classes in Node and writes `basket-contract.json`. It contains:

- the hoop's parts, and its collision pieces in the hoop's own frame;
- the shot constants, the court's return and the badge texts;
- fixtures:
  - five `Hoop.collide` cases;
  - three `onUse` shots: a two, a miss and a three. Each is followed frame by frame through `idle`, on a flat ground at
    y = 0 (the car park at the hoop);
  - the out-of-bounds return.

The Unreal side has three parts:

- `build_basketball.py` puts the hoop on the car park, next to the exported court lines.
- `BP_LundenBasketball` (`basket_flight.py`) ports the shot, the flight, the bounces, `Hoop.collide`, the score with
  its badge and the net's jump, the resting ball and the return.
- `basket_hand.py` lets a click with the ball in the hand shoot it. It hooks in through the hand's existing
  click/RT path (`TryFlashlightClick`).

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/basket-contract.mjs --check`, `node --test tools/unreal-engine/tests/basket-contract.test.mjs` | pass (3/3) |
| `build_basketball.py --check`, `build_hand.py --check` | pass |
| `test_basketball.py` PIE with `-WithRhi` (UE 5.8.4) | `LUNDEN_BASKETBALL_PIE_OK`, see `unreal-result.json` |
| `test_inventory.py` (regression of E and the five pockets) | pass |
| `test_flashlight.py` (the click path the shot joins) | fails at "the initial left mouse down turns off the beam", **also with main's own hand** (rebuilt from origin/main): pre-existing, reported separately |

### Fixtures against the web (Unreal calls the Blueprint directly)

| Fixture | Unreal vs web |
|---|---|
| `Hoop.collide`: rim front, rim side, board, pole, clear | ≤ 0.0007 cm |
| Shot at the rim from 2.6 m: start and velocity | 0.0005 cm, 0.0004 cm/s |
| Its flight, 120 frames to the ground | ≤ 0.0008 cm; basket at frame 51, 2 points, as on the web |
| Three-pointer from 7.2 m | ≤ 0.0009 cm; basket at frame 81, 3 points |
| Missed shot, aimed at the ground (the car park's real surface, not the fixture's plane) | 1.2 cm/s at the start, ≤ 1.2 cm over 87 frames, no basket |
| Out-of-bounds return, 420 frames | exact; ends on the return spot (670, −990, 11.5) |

### Real input (ordinary PIE)

1. **E on the ball in its holder:** it goes into pocket 1.
2. **Shot at the rim:** standing on the court 2.6 m from the rim, looking at it, one left click.
   - The ball goes in with **2 points** and the badge text is "Tvåpoängare · 2 poäng". This was the first attempt,
     with the web's own ±1.5 % jitter.
   - The ball comes to rest behind the hoop.
3. **E on the ball where it lies:** back in pocket 1.
4. **A miss:** a click while looking at the ground beside the hoop gives no basket. The ball rolls off the court and is
   rolled back to the return spot, as in the web picture.
5. **A throw out over the court's east edge:** the ball comes back to the return spot.
6. **E without a click:** E takes the ball, E puts it down on the ground, and E takes it again.

## Pictures (web 13:00 in June; Unreal 13:00, December weather)

| Moment | Web | Unreal |
|---|---|---|
| The basket | ![](web-made.png) | ![](unreal-made-basket.png) |
| After the miss | ![](web-missed.png) | ![](unreal-missed.png) |
| Back at the return spot | ![](web-returned.png) | ![](unreal-returned.png) |
| The ball in the hand on the court | | ![](unreal-held.png) |

## Known differences and what is not ported here

- **The badge is not in the pictures:** the web picture hides the HUD, and Unreal's viewport capture leaves out UMG. The
  test reads the badge's text (`BadgeText`) and its 2.6 s timer.
- **Dribbling, catching and the free throw are not ported:** the dribble on right click / 🏀, catching the ball in the
  hand when it passes close, and the free-throw line's E target (`shootFreeThrow`).
- **No stats or sounds:** the statistics `onBasket` bumps (baskets, twos, threes, points) and the bounce and swish
  sounds are missing.
- **The walkable check is the court's bounds and the −15 m floor only.** The web's tests for building interiors, roofs
  and site blocks are left out.
- **The ball's flight is not shared:** the room's `o0` thing follows the hand's take and put only.
- **A web bug ported for parity:** `Hoop.collide` uses three.js `transformDirection`, which normalises. Every touch of
  the rim, board, base or pole leaves the ball at exactly 1 m/s, and `hit` is measured on the unit direction. Unreal
  copies this so the fixtures match; it is reported as a web bug.
- **Weather and season differ** (December snow versus June); light and material differences are as in the earlier
  outdoor ports.
