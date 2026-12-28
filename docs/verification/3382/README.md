# #3382: the toilets' leftovers in Unreal: kept state, spare rolls and the flush's water

`tests/test_toilet.py` in PIE on L_Lunden (`-WithRhi -FixedFps 20`, hidden, 2026-12-28, solwation-w11), real E presses
through `BPC_LundenHand.TryUse`. All 28 checks passed (`toilet-report.json`): #3346's 17 and #3382's new ones:

- **Water while it flushes:** at 0.75 s the swirl's disc glows on the water (glow 0.45, angle −4.9 rad, 0.07 cm over the
  water's actor) and the sheet runs down the bowl (opacity 0.85, offset 1.85); both are hidden once the tank is full.
- **Spare rolls:** one `BP_LundenToiletSpares`, its five rolls within 1.2 m of the HAVBÄCK's hinge; with the door open E
  takes the top front roll into the hand, E on the cabinet puts it back, E takes it again; on a roll with a sheet left it
  is refused, on the spent roll it is fitted (120 sheets, `SpareGone` 16, the place stays empty, saved).
- **Kept over a restart:** both lids open, the fitted roll full, the upstairs roll at 119 sheets with one sheet hanging and
  the fitted spare's place empty are the same after ending and starting Play In Editor again (no sound, nothing counted).

| Unreal | Web (same camera: `?at=1.1518,6.3277,90,-66.68`) |
|---|---|
| ![](unreal-flushing-bowl.png) 1.4 s into the flush | ![](web-flushing-bowl.png) 1.35 s into the flush |
| ![](unreal-flushing-close.png) ~1.8 s, closer (`?at=0.8018,6.3277,90,-80.05`) | ![](web-flushing-close.png) 1.83 s |
| ![](unreal-still-bowl.png) the tank full again | ![](web-still-bowl.png) still water |

Unreal only: `unreal-havback-spares.png` (the open HAVBÄCK with its spare rolls), `unreal-spare-in-hand.png`,
`unreal-roll-spent.png` (the empty core on the holder, the spare in the hand), `unreal-roll-fitted.png`,
`unreal-restored-lid-open.png` (after the restart). The web pictures were taken with `webflush`-style Playwright (lid
opened in the page, `Flush.toggle()`, shot at the given flush second, `&time=14&freeze&lights`).

Not usable yet: the visited flats' toilets (#574); the export bakes them into Hus L's structure meshes, so they need an
export change first (documented in `docs/development/unreal.md`, "The toilets").

Completion comment with the pinned pictures: https://github.com/solwation/lunden-3d-apartment/issues/3382#issuecomment-8152012836
