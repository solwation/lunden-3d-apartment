# #2858: det hållna teckningsarket (Unreal)

- `web-held.png`: webben som den är, med ett svart ark i handen (webbuggen, se kommentaren i #2858).
- `web-held-picture.png`: webben med arkets textur uppladdad på nytt (`HELD_FRESH_UPLOAD=1`), alltså den bild
  `HeldDrawing` målar (`paintPoster(img, 1)`).
- `unreal-held.png`: Unreal efter ändringen, sett från samma plats och vy (Sovrum 3, mot norr, kl. 13).
  `unreal-held.json` innehåller arkets läge, axlar, skala och tejpfrö.
- `pair.png`: webb och Unreal sida vid sida.

Körning: `tools/unreal-engine/tests/capture-held-drawing-web.cjs` och `test_held_drawing.py` med
`run-tests.ps1 -WithRhi -FixedFps 20` och `LUNDEN_HELD_DRAWING_CAPTURE=<png>` (UE 5.8.4, Windows).
