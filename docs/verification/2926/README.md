# #2926 — the butterflies the outdoor cats chase, in Unreal

The same scene as #2654's chase (Tiger by the paddock, summer, 11:07, `tests/outdoor-cats-scenes.json` `tiger-chase`):
the web on the left, Unreal on the right, then Unreal's close look at the butterfly (`test_outdoor_cats.py`, a picture
taken 0.7 m / 0.5 m off the butterfly while it is shown).

| Web | Unreal |
|---|---|
| ![](tiger-chase-web.jpg) | ![](tiger-chase-unreal.jpg) |

![Unreal, close up](tiger-chase-butterfly-unreal.jpg)

Checks (2026-12-18, export of `ebd736be` + this change, full `sync-import.ps1`):

- `export-outdoor-cats.js` checks its flight sums (`flightAt`) against the web brain's own butterfly at every 0.5 s
  sample of every cat's two baked days (431 chases, all in the summer day; none in April, as on the web).
- `test_outdoor_cats.py` (PIE, RHI): every cat has its butterfly actor with the exported mesh; in the five scenes the
  butterfly is shown exactly when a baked chase has it about (Tiger's chase: shown, 0.0 cm from the baked place; the
  others hidden); rain hides them with the cats. Passed.
- `import_world.py --check` and the release gate of the sync passed.

The web's own picture is #2654's (the web is unchanged). The butterfly's height is measured above the ground at its
ellipse's centre (the web: under the butterfly itself), a few centimetres apart on uneven ground.
