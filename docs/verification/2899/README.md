# #2899: the hall's jacket and shoes in Unreal

Source: `wip/lunden-solwation-w11-opus-5.5-20261216-2899` (export from 7d793536; tasks assets 3a178a20).

| Picture | What it shows |
|---|---|
| `web-hall-floor.jpg` / `unreal-hall-floor.jpg` | After the task list is read (tidyHall known): the shell jacket and the sneakers on the hall floor. Web `?at=1.4,0.5,152,-25,0`, Unreal eye (140, 50) cm, yaw 118, pitch -25. |
| `web-hall-tidy.jpg` / `unreal-hall-tidy.jpg` | Put away: the jacket hangs upright on the hat shelf's hook, the sneakers stand on the shoe rack. Web via `hallCare.tidyAll()`, Unreal with real E presses. |

Checks (2026-12-16, Windows checkout C:\LundenBuilds\opus55-2885, UE 5.8, `-RenderOffScreen`):

- `node tools/unreal-engine/check-export.mjs --dir /mnt/c/LundenBuilds/opus55-2899-export`: current (74 files, 12408 nodes).
- `sync-import.ps1 -ExportFrom` through `compose_world.py --check` (exit 0); `build_tasks.py` and `build_hand.py`, then both
  `--check` (exit 0).
- `test_hallcare` (`run-tests.ps1 -WithRhi`, `unreal-result.json`): hidden and untraceable before the task is known; `Read`
  lays them out; E takes the jacket and E hangs it on the hook (upright, `tidyHall.hallJacket`); E takes the shoes and E
  puts them on the rack (`tidyHall.hallShoes`, the task done, `HallTidy` true); after a PIE restart both are where they
  were put, the jacket still hangs and the task is still done. `LUNDEN_HALLCARE_PIE_OK`.

Not tested: the hall wardrobe's rod in Unreal (the test uses the hat shelf's hook), the next day's selection skipping an
already tidy hall (`HallTidy` is checked as written), a packaged build and a physical keyboard/pad.
The Unreal view is 1014×550 off screen against the web's 1280×720, so the crop differs; the scene content matches.
