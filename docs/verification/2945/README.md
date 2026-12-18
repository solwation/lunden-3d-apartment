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
