# #2655: the indoor cat behind L1007's doors in Unreal

Source: `main` at 17947bdf plus this change (export `export-indoor-cats.js`, `build_indoor_cats.py`,
`tests/test_indoor_cats.py`). Windows Unreal 5.8.4, the composed `L_Lunden` in PIE with the ordinary player character,
`-RenderOffScreen` (D3D12). Web: the real app (`indoor-cats-web.cjs`, headless Chromium, 1280 × 720).

## Checks

1. **Export:** `export-world.mjs` (all zones) writes 18 indoor cat zones and `interaction.indoorCats`: 17 doors (the front
   door excluded), 1,398 spots. Every earlier file is byte-identical to the export of 17947bdf (only `measurements.json`
   changed). `node tools/unreal-engine/check-export.mjs`: current, 55 files, 11,636 nodes.
2. **Import and build:** `import_world.py --zones l1007` imported the 18 skeletal zones (l1007 itself skipped, unchanged);
   `build_indoor_cats.py`: `LUNDEN_INDOOR_CATS_OK 18 models, 17 doors, 1398 spots`.
3. **PIE `test_indoor_cats`: Success** (`unreal-result.json`). The player stands on one side of a real door and the door's
   own interactable opens it, as E does:
   - four pinned encounters, each at the web's spot with 0.0 cm miss and the right clip (Sleep on rest spots, Wash
     sitting); the bed sleeper woke when the player came within 1.5 m (Look) and sat washing after the stretch time;
     on the chair, left alone, it turned away and was gone; on the floor it walked 135.7 cm away and was gone;
   - the rest plan unpinned (rest chance 1): July 21:30 → the bed, overcast January noon → a radiator, July 16:30 → that
     hour's sun patch, no rest → the floor;
   - reopening its door after closing it: a roll of 0.9 moves the same cat, 0.1 makes it vanish; on an empty door a roll
     above 0.3 gives no cat.

## Pairs (web left, Unreal right; the eye in the doorway, 30 cm on the player's side)

| Scene | Web | Unreal |
|---|---|---|
| Asleep on the bed behind the upstairs sliding door, July 21:30 | ![](bed-sleep-web.png) | ![](bed-sleep-unreal.png) |
| Asleep in the July 16:30 sun patch in Tilly's room | ![](sun-sleep-web.png) | ![](sun-sleep-unreal.png) |
| Up on a dining chair behind the living-room door, washing | ![](chair-sit-web.png) | ![](chair-sit-unreal.png) |
| On the floor of the storage room (then walks off) | ![](floor-walk-web.png) | ![](floor-walk-unreal.png) |

## Visible differences

- The cat's pose: Unreal plays the outdoor cats' clips (Sleep, Wash, Look, Walk); the web's sleeping indoor cat curls its
  head lower, and its ears and tail move (`catlife.js`). Fur strands and sheen: #2921. Other missing parts: #2937
  (Miele, kittens), #2938 (fish fingers, sounds, stretch, tail up, fade, ears and tail), #2656 (petting, carrying).
- The storage room's purple stick vacuum stands in the web only (#2900).
- The hall's full-length mirror shows the room in the web and is black in Unreal (mirror parity).
- Tilly's room: the sun patch on the floor is fainter in Unreal and the walls are warmer.
- The bedroom at 21:30 is a little darker and warmer in Unreal.
- The web shows its HUD; the Unreal frame is 1014 × 550 against the web's 1280 × 720 (the same eye, yaw and pitch).
