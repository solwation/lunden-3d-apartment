# #2660: paddock ponies on the shared clock, in rain and in winter (Unreal)

`tools/unreal-engine/tests/test_paddock_weather.py` (PIE on `L_Lunden`, UE 5.8.4, 2026-12-08) after a full
`sync-import.ps1` of this revision's export; `test_paddock_ponies.py` and `test_paddock_petting.py` stay green (they run
the patrol on its local cursor, `ClockDriven` off). Measurements: [unreal-result.json](unreal-result.json).

| Check | Result |
|---|---|
| Dry, shared clock | both ponies at the cursor hour × 3600 × 5 Hz (0.10 samples off, 0.0 cm from the sample), hay = the day's `HayAt` |
| Reconnect | the sky's hour jumps to 13:30 (the room time read back): ponies 0.0 / 2.3 cm from that hour's place, hay 0.946 = `HayAt` |
| Shower | rain 1 from a field moment (both ponies > 30 m from the shelter): Zoey seeks cover, Princess stays out (chance 0.8, at least one), Zoey walks 20 s to a place under a shade tree and stands (idle) 23 cm from it; every sampled step on clear route-grid cells |
| Dry again | after the web's 20 s dry spell plus the release delay both are back on their patrol (Zoey 69 samples behind, catching up at 1.25×) |
| Winter | snow lying (`ForceCover` 1): both in their own stalls (20 / 22 cm), facing out (0.0°), rugs shown on the ponies (0 cm, 0°), straw, garland and bulbs shown |

## Pictures (Unreal left, web right: same eye, heading, field of view and pony places)

| | Unreal | Web |
|---|---|---|
| Dry | ![](unreal-torrt.png) | ![](web-torrt.png) |
| Rain | ![](unreal-regn.png) | ![](web-regn.png) |
| Winter | ![](unreal-vinter.png) | ![](web-vinter.png) |

The web pictures come from [capture-web.cjs](capture-web.cjs) with the ponies put at Unreal's places
([web-result.json](web-result.json)). Differences: the paddock's ground stays green under lying snow in Unreal (#2963);
the web's long-grass tufts are #2951; the garland's bulbs glow less in Unreal (#2964). The Unreal rain picture shows no
falling drops: the test sets the sky's `Rain` directly (falling rain itself is verified in #2283/#2612).

## What two clients share

| | Web (#1644, #2659) | Unreal (#2660) |
|---|---|---|
| Ponies' places | the leader's snapshot every second (`pk` `s`); followers glide | the baked day on `BP_LundenSky.Hour`, the launcher's shared room time: the same place on every Windows client |
| Hay | in the leader's snapshot | the day's amount at that clock (`HayAt`) |
| Reconnect / late join | after 3.5 s without snapshots a follower simulates locally; the retry brings back the leader's ponies and hay | read back from the clock at once (checked above) |
| Rain cover | the leader decides | each client decides by the same rule, random numbers from the shower's date and hour |
| Winter stalls, rugs, decor | the leader's ponies; rugs and decor from the snow state | deterministic from `SnowLies` |
| Pats | sent to the leader (`pk` `pet`) | local to the client that pats |
| Web and Windows together | — | not shared: #2962 |

No two-editor run: the resource rules allow one editor at a time on this machine, and the ponies send nothing over the
room, so the shared state is the room's clock and weather; the reconnect check jumps the clock as a client does when it
reads the room time back.
