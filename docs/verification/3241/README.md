# #3241 verification: Nerf darts fly in the river park (nerfFloor and the ground)

Web: `nerfFloor` (`src/nerf.js`) takes the ground under the muzzle (`Darts.groundAt` = `groundY`), the lower of it and
Entréplan's floor below Övre plan's split. Unreal: `BP_LundenNerf.NerfFloor` (a Visibility trace straight down) for
`Fire`, `FireRemote` and `PredictTarget`.

- `pair3241-park-hit.jpg`: the park, eye (13.62, −1.39, 72.02) m looking north (left web, right Unreal), the target moved
  to (14, 76). Web: two real `Darts.fire` shots from 4 m and 7 m in front at ground + 1.5 m scored 24 and 32 (the board
  says "Poäng: 56"; the dart's floor −3.000 m, `web-state.json`). Unreal: `test_nerf.py` clicked the blaster 4 m in front
  and the dart scored 12 (its floor −300.7 cm, `result.json` `move.thereHit` / `thereFloor`). The scores differ because the
  shots differ. The road sign on the left differs (#3244).
- Unchanged elsewhere: the web's floor on the landing and in the flat stays 0 (`web-state.json` `floors`); Unreal's
  `NerfFloor` on the landing is −1.0 cm (the paving), `landingFloor`. `tools/targetplacementtest.cjs native` (17 PASS,
  the home target's dart, score and splash) and `node --test cloudflare/nerfhead.test.mjs` (4 pass) are green.
