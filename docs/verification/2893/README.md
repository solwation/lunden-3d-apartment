# #2893: the window boards' pots in Unreal, and watering them

Windows 11, Unreal Engine 5.8, hidden `-RenderOffScreen`, `L_Lunden` in PIE with an isolated profile. The export is
from 6e94dc48 plus this change (`--out opus55-2893-export`, all zones), imported with `sync-import.ps1 -ExportFrom`
(LUNDEN_SYNC_IMPORT_OK, 44 min). `BPC_LundenWatering` was rebuilt with `build_watering.py` (spec `9e02be5a42612672`).
No packaged build was made.

## What changed

- The export gives each window-board pot (`src/sillplants.js`, merged into a few meshes on the web) a node of its own,
  `furn_sillpot_<sill>_<k>`. The node holds the pot, its soil and its leaves and flowers twice: dry and wet, as
  `src/watering.js` `tintPot` shapes them. Dry leaves sit lower (`WATERING.dryLift`) and are a little darker (`dryLeaf`).
  The merged meshes are no longer exported.
- `interaction.watering.plants` has the 11 pots with the web's ids `sill:<sill>:<k>`, with `soil` and `leaves` rows.
- `BPC_LundenWatering` darkens a watered pot's soil as for the other plants. It shows the leaf variant that matches the
  pot and hides the other one.

## Equivalent places

All of L1007's window boards have pots on the web: 6 boards on both floors, 11 pots (the skipped slots hold the
speaker, the smart display and the lamp). All 11 are exported and are watering targets. Houses A, B and C have no
window-board pots (only `world.js` builds them, for L1007's two floors), so they are not applicable.

## Checks

- `check-export.mjs --dir`: the export is current (12,389 nodes, 484 sources), with `leaves` in the schema.
- `build_watering.py --check`: passed.
- `test_watering.py` in PIE: 37/37 (`unreal-result.json`), including #2893's six checks:
  - Every pot starts dry, with its dry leaves shown.
  - Normal E waters `sill:0:0`, the kitchen window's pot, with one dose.
  - Its soil gets wet, its wet leaves show and its dry leaves are hidden.
  - The other pots stay dry.
  - The pot's watering is saved in the profile.
  - The pot is told to the room by the web's id.
  - After the restart, every pot shows dry leaves again, following the room's word.
- The first run failed once at "normal E waters the palm with the next dose": the pour had not committed in its 0.6 s
  margin while two other editors were running. The next run passed unchanged.

## Pictures (same camera)

- `web-sill-dry.png` and `web-sill-wet.png`: the web's kitchen-window pot, dry and then watered (`web-shots.cjs`).
- `unreal-sill-dry.png` and `unreal-sill-wet.png`: the same pot in Unreal, before and after normal E.
  Watered, the leaves stand taller and a little lighter on both sides. The soil is hidden by the leaves from this view
  on both sides; its darkening is checked by its material values in the test.

## Visible differences

- The smart display beside the pot: the web shows the clock, Unreal a black screen (not part of this issue).
- The web's walls and board are warmer peach; Unreal's are greyer white (#3096's materials and colours).
- The QR card is a web-only overlay.
- Lifting and carrying the window pots (#185) is not ported.
