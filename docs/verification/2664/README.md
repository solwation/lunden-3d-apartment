# #2664 verification: fish and schools in Höje å in Unreal

Export from `cce5eba4` (`node tools/unreal-engine/export-world.mjs`), imported into the Windows checkout with
`sync-import.ps1` (`river-fish` zone, `build_site.py`: `LUNDEN_RIVER_FISH_OK 18 fish, 49346 loop keys, loop 3200 s,
2855 rings, 6 species meshes`). UE 5.8.4, 2026-12-08, sky fixed to 15 July 2026 with the hour set per scene.

## Checks

- `node tools/unreal-engine/river-fish-day-test.mjs`: the 18 web fish with their web species, the loop (3200 s, a divisor
  of a day) closes within 5 cm, every key in open water over the drawn bed and under the water line, the keys follow the
  web's `presentAt` within 4.7 cm (outside the eased seam), 4 schools, rises and takes leave rings.
- `tests/test_river_fish.py` (PIE in L_Lunden, `unreal-result.json`), green: every fish with its species mesh and
  `M_LundenRiverFish`; in each view the fish at the loop's place (0.0 cm off), 10–12 cm under the water line, 1–1.3 m over
  the river bed and not inside a bank; the same places one loop later; the picture with and without the fish (1939 and 236
  changed pixels); a ring of a rise showing (2 pool rings); PIE started again at the same hour (a late joiner): the fish at
  the same places (0.0 cm).
- `tests/test_river_ducks.py` still green after the shared `build_site.py` / `import_world.py` changes.
- The web halves come from `tests/river-fish-web.cjs`: the real app with its RiverFish clock set to the same loop moment,
  photographed from Unreal's eye (`web-pairs.json`: the same fish ids at the same places, the perch school with the web's
  own school offsets).

Two of the four exported views (the perch school and a lone pike seen from the park path 10–20 m away) are hidden in
Unreal by the near bank's crest (the trace hits the terrain); from the park paths the river surface is mostly out of
sight. The school is therefore shown from the bank top and the pike from the GC bridge's footway.

## Pictures

| Unreal | Web |
| --- | --- |
| ![Unreal: perch school from the bank](unreal-perch-school-from-bank.png) | ![Web: perch school from the bank](web-perch-school-from-bank.png) |
| ![Unreal: pike from the GC bridge](unreal-pike-from-gc-bridge.png) | ![Web: pike from the GC bridge](web-pike-from-gc-bridge.png) |

1. The perch school (fish 0, 3, 10) at loop second 395, from the north bank top 5.6 m away (horizontal field of view 30°).
   Unreal draws the three perch where they swim, 10–12 cm down, seen through the surface; the web paints its flattened,
   olive shape on the water.
2. The pike (fish 12) at loop second 2995, from the GC bridge 20 m upstream: a slim grey shape under the surface in both.

## Intended differences (#2952)

- The fish are under the water in Unreal: darker, tinted toward the water and in the trees' shade, faded by Fresnel at
  grazing angles; the web's are flattened olive shapes on the surface.
- Each species has its own skin colours in Unreal (the web tints one grey pattern per species).

## Differences covered by open issues

- The drifting dots and leaves on the web's water (white flecks): #2665.
- The water's triangles, banding and missing sparkle (Unreal water surface): #2942.
- Not ported yet (no picture difference here): the shark, feeding and scaring, caught fish leaving the river: #2965.
