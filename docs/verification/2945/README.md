# #2945 verification: small birds and corvids in Unreal

Each picture puts the web on the left and Unreal on the right. The web half comes from `tests/small-birds-web.cjs`: the real
app's flock is placed at the poses Unreal played at that moment, with the rotator turned back into yaw, pitch and bank (worst
error 0.03°), and photographed from Unreal's eye.

| Picture | What it shows |
|---|---|
| `1-flying-in.jpg` | The courtyard's nine sparrows fly in between the crowns towards their next stay (loop clock 434.6 s) |
| `2-gliding-down.jpg` | They glide down onto their ground spots, two already sitting (435.8 s) |
| `3-sitting.jpg` | All nine sit on their spots on the lawn, wings folded (440.8 s) |
| `4-flushed.jpg` | Unreal only: one second after the player walked up, the flock is in the air on its way to its next group |
| `5-jackdaw-on-the-ground.jpg` | The courtyard's three jackdaws on the gravel by the playhouse (240 s) |

## Checks

| Check | Result |
|---|---|
| `node --test tools/unreal-engine/small-birds-day-test.mjs` | 2/2: the rotator follows the web's pose (flare: bill up, bank: the web's right side up); every flock's loop closes on its first pose |
| Export (`export-world.mjs`) and `check-export.mjs` | `small-birds.glb` with 4 meshes and 714 triangles; 8 flocks, 30 birds, 613–683 s loops, 34 949 keys; bake 0.6 s; the export checks out |
| `import_world.py --zones small-birds`, `build_site.py` | `LUNDEN_SMALL_BIRDS_OK 8 flocks, 30 birds, 34949 loop keys` |
| `tests/test_small_birds.py` (PIE, RHI) | passed: every bird of every flock at its baked pose (0.0 cm off) at the hour a player joining sees; walking up flushes the flock (`Flushes` 1, the clock 23.2 s on, median bird 8.0 m from its spot, up 5.5 m); no bird shows at 02:00 |

Visible differences: Unreal's birds cast shadows (the web's draw none); this is intended (#2952). The sandbox's wood grain and
the playhouse's red are material differences of the courtyard (#3044, #3096). In the web halves the app's own magpies also
appear: the web's corvids are stepped live per page, while Unreal plays the baked loop.

## Gulls (second part)

Web on the left, Unreal on the right, the same moment (the sky's seconds of the day as the web's bird clock) and the same eye.
The web half comes from `tests/gulls-web.cjs`: the real app's own `Birds` set to that moment, with no poses taken from Unreal.

| Picture | What it shows |
|---|---|
| `6-gull-standing-roof.jpg` | Gull 0 standing on a roof ridge with its wings folded (10:02:59). The web puts it at the same point, (-1303.0, 476.1, 1282.0) cm |
| `7-gull-standing-bank.jpg` | Gull 0 on a river bank spot (10:05:48). The spot lies under a bush in both, so the bird is hidden by the leaves in both |
| `8-gull-circling.jpg` | The lowest circling gull over the park and the river (13:00:07), seen from behind and above |

| Check | Result |
|---|---|
| `node tools/unreal-engine/gull-day-test.mjs` | 1/1 on a synthetic site: ten gulls, the seven low ones land on roof and bank spots all day |
| Export to `C:\LundenBuilds\x2945g`, `sync-import -ImportOnly -Zones small-birds`, `build_site.py` | `small-birds.glb` with 5 meshes (the gull added); `LUNDEN_GULLS_OK 10 gulls, 2902 landing cycles, 24 spots` |
| `tests/test_gulls.py` (PIE, RHI) | passed. All 38 web poses are matched: worst 7.9 cm and 0.04° (gliding, standing on roof and bank, rising, circling). The residual is the export's check moments rounded to 0.01 s while the gull flies 10-20 m/s; a stand is 0.0 cm off. A gull standing on the bank flushes when the player walks up: up 10.7 m halfway through the take-off and 67 m away after 30 s. No gull shows at 02:00 |

Visible differences: in the circling pair the web shows only the trees' shadows. The web's lazy test page had not drawn the park's
trees yet; this comes from how the web picture was taken and is not a difference in the game. Unreal's gull casts a shadow (#2952).
