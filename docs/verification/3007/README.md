# #3007: dribble, catch, free throws, statistics, sounds and the shared ball in Unreal

The web is the source: `src/basket.js` (`Basketball.useAlt`, `idle`'s catch, `shootFreeThrow`, `isWalkable`, `score`),
`src/main.js` (`onBasket`, `onDribble`, `thingShare.register('o0')`) and `src/audio.js` (sfx.bounce, sfx.swish).
`tools/unreal-engine/basket-contract.mjs` runs the web's own classes in Node. It now also writes the dribble and catch
constants, the free throw line's box, the quarter blocks, the sfx bodies' hashes, and two fixtures: a free throw (one point,
frame 70) and a dribble from a standing player (caught on its way up at frame 26).

Pictures: `web-*.png` come from `tools/unreal-engine/tests/capture-basket-web.cjs` (the game's own canvas; the HTML badge is
not in it), `unreal-*.png` from `tools/unreal-engine/tests/test_basketball.py` with `-WithRhi`.

| | Web | Unreal |
|---|---|---|
| A free throw from the line goes in | ![](web-freethrow.png) | ![](unreal-freethrow-basket.png) |
| A dribble on the court | ![](web-dribble.png) | ![](unreal-dribble.png) |

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/basket-contract.mjs --check`, `node --test tools/unreal-engine/tests/basket-contract.test.mjs tools/unreal-engine/tests/graph-literals.test.mjs` | pass (7/7) |
| `test_basketball.py` PIE with `-WithRhi` (UE 5.8.4) | `LUNDEN_BASKETBALL_PIE_OK`, see `unreal-result.json` |

### Fixtures against the web (Unreal calls the Blueprint directly)

| Fixture | Unreal vs web |
|---|---|
| The #2685 fixtures (collisions, two, miss, three, return) | as before: ≤ 0.001 cm on the rim shots, 1.2 cm on the miss (the real car park) |
| Free throw from the line: start and velocity | 0.0005 cm, 0.0006 cm/s |
| Its flight, 150 frames | basket at frame 70, 1 point, as on the web; ≤ 1.21 cm (it comes down onto the car park's real surface) |
| The quarter blocks (HepCat, its white middle, the villa) | inside all three, not at the court |

### Ordinary play (real input)

| Step | Result |
|---|---|
| Right click on the court | the ball leaves the hand, bounces once and is back in the hand 0.7 s later; 1 dribble, 2 sounds (the bounce, the take) |
| E on the free throw line with the ball lying on the ground | the ball is taken and shot: a basket, 1 point, "Straffkast · 1 poäng" |
| Statistics (the player's slot) | baskets 2, twoPointers 1, freeThrows 1, basketPoints 3, dribbles 2, matching the ball's own counts |
| Sounds (counted: the test runs `-nosound`) | 70 bounces and knocks, 2 swishes for 2 baskets |
| The room's mode for `o0` | `held` in the air in every throw, `world` where it came to rest |
| A put from the room mid-flight | the ball stops there (not flying, within 2 cm of the place) |

The ball that rolls back after a throw out of bounds lies on the free throw line, inside the line's E box. As on the web,
E there shoots a free throw instead of taking it; the test lays the ball 2.5 m beside the line before taking it there.
