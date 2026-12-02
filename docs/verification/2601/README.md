# #2601: the flats one can visit, in Unreal

Play In Editor on `L_Lunden`, Unreal Editor 5.8.4 on Windows (OLW-B-W11), after a full `sync-import.ps1` of this source's
export. `test_visits` uses the player's capsule and injected W and E (`visits-result.json`): all 25 doors of L1004 and
L1201 (16 swing, 3 sliding, 6 wardrobe panels). Every swing and sliding door holds the player while shut and lets the player
through when open, with the floor on both sides within 9 cm of the export (the terrace outside L1201's door is the largest),
the three entrance-floor outer doors open with E, the wardrobe panels reach their open centre and shut their
partner, and both stairs are climbed (L1004 to 327 cm, floor 325; L1201 to 302 cm, floor 300).
`test_interaction` (156 doors outside L1007, 638 change events) and `test_exterior_route` (22 checkpoints) pass.

Pictures: `unreal-*` are scene captures (Lumen on) of the player's view, `web-*` the web from the same eye; the web's field
of view is narrower. Known differences: white floor #2605, flat bright light #2606. Not ported: lamps, switches, taps,
cupboards, windows #2602. The routes walk START to L1004 and from the stairwell landing on våning 3 along the loftgång to L1201, opening both front doors
with E from outside. Not tested: START to that landing in the same walk (the stairwell up to it), a packaged build.
