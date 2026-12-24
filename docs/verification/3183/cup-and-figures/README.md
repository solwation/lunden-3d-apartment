# #3183: a kitten and a cup, and the figures' Djurbok cards

- `kitten-cup-unreal.png` / `kitten-cup-web.png`: the same eye (huskatt grå kitten behind `door_l1_x263_z780`, a July
  afternoon), after the kitten has batted the half-full cup on the floor over. Unreal shows the cup lying on its side; its
  coffee mark is there but much fainter than the web's (not tuned). The web capture script shows the mark but not the cup
  mesh (the capture's limitation, not checked further).
- `book-figures-unreal.png`: the book after greeting Santa and Olof: #063 Tomten and #064 Olof.

Checks (2026-12-24, D3D12 PIE, `-FixedFps 20`): `test_indoor_cats` passed (kitten walks to the cup, tips it, empties it,
leaves a lying cup alone, tips it again when stood up; a grown cat ignores it). `test_bestiary_found` passed (the figure
cards, one `greet` each, kept after a PIE restart). A first run of `test_indoor_cats` without the fixed time step failed
on the earlier "Miele in the doorway counts as seen" check; the rerun passed. The new assertions in `test_santa.py` and
`test_olof.py` (sight and the real E press) were not run. `check-export.mjs` was current before the builds (export of
these sources).
