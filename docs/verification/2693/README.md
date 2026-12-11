# #2693: the clubhouse's other computers and readable game screens in Unreal

All four clubhouse computers (`COMPUTER_MEDIA` stations Lime, Turkos, Rosa, Guld) are now Klossar stations in the
Windows game, each with its own screen, E, power and app choice (the last two through the room, #2691). The first
picture is larger and brighter; "Nästa" shows the whole next piece (#3025). Unreal 5.8.4, OLW-B-W11, `-WithRhi`,
ordinary game camera (default field of view) from the station's approach point, 13:00 in June.

## Pictures

| Picture | What it shows |
|---|---|
| `standing-pc-lime.png`, `-pc-cyan`, `-pc-rose`, `-pc-amber` | Each station's first picture from where one stands: the station's colour, KLOSSAR and "Tryck E · DATOR …". |
| `before-lime-ready-2353.png` | The first Lime picture before (#2353's capture, its own lighting), for comparison. |
| `playing-pc-cyan.png` | Klossar running on Turkos, the "Nästa" preview with the whole piece. |
| `startsida-pc-rose.png` | Rosa in control through the room after 1: the start page and the keys. |

## Checks

- `test_club_stations` (PIE, `-WithRhi`): [result.json](result.json), 21 checks. Per station: the screen plane is the
  web's monitor (65 × 38 cm, centre 100 cm up); its own canvas and name; E opens that station alone (the other three
  stay closed); Space plays; the "Nästa" preview's four cells read back lit from the canvas (#3025); through the room's
  rows: off → E asks to switch on that station, free → E claims it, in control → Klossar asked for and started, 1 asks
  for the start page, E leaves and lets go; every request names that station only.
- Sizes: [sizes.json](sizes.json): the web's `COMPUTER_MEDIA.desk` against the exported Unreal desks, monitor frames and
  screens of all four stations (identical: desk 145 × 60 cm at 65 cm, screen 65 × 38 cm centred at 100 cm, frame
  67.4 × 40.4 cm).
- Readability: [readability.json](readability.json): contrast of the monitor's words against its background in the
  ordinary capture, 3.74 before → 4.88–4.96 on the four stations (the new `M_LundenClubScreen` gain 1.7, lighter text,
  larger first-picture words).
- `node --test tools/unreal-engine/tests/clubhouse-blocks-export.test.mjs`: 3 passed (every station exported, its
  approach inside the computer's room and clear of walls and desks, its screen just in front of the export's off-glass).
- Export: full `export-world.mjs` and `check-export.mjs`: current, 70 files, 12052 nodes.
- Regression: `test_computers_shared` (#2691) passes. `test_gamepad_features`: the Lime pad section (X open/leave, A, stick)
  passes; its TV section reads a stale generated `BP_LundenLoungeTV` in this checkout. `test_clubhouse_blocks` is
  frame-time sensitive in the rebuilt, furnished clubhouse (#2675): two runs failed on different timing assertions (the
  quick E pair took 0.359 s against 0.35 s; one 0.075 s D press not sampled), see the report.
