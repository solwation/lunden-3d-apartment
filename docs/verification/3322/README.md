# #3322: dust bunnies on the visible floor

The browser check ran the full app with the frozen clock and `&mess=0`. Each spot was laid with `mess.add('dust', x, LEVELS[level].floor, z, { level, amt: 1 })`, and the canvas was read right after `renderer.render` while the camera looked straight down from 1.2 m.

| View | Spot | Before: drawn above floor | After |
|---|---|---|---|
| `hall.png` | entry level, 4.70 / 0.90 (the hall view of #2900's comparison) | 1.5 mm, hidden | 8.5 mm, visible |
| `entry.png` | entry level, Vardagsrum, first seeded `dust()` spot | 1.5 mm, hidden | 8.5 mm, visible |
| `upper.png` | upper level, Klk, first seeded `dust()` spot | 1.5 mm, hidden | 8.5 mm, visible |

- In every view the stored `y` stays at the level's floor height, so saves, room sharing and `take` are unchanged.
- `add` takes 0.1–0.2 ms in every view, and the page had no errors.
- `before/` holds the old drawing height. It was produced with `floorTop` replaced by the stored `y`, and it is removed in the resolving commit.

Node test: `node --test tools/messfloor3322test.mjs` (3/3).
