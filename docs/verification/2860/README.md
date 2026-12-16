# #2860: klädselns tygval i Unreal (första delen)

Källrevision `cf7ccbdb` (export, Python-byggare och test), Windows-utcheckning `C:\LundenBuilds\opus55-2860`,
UE 5.8.4, 2026-12-16.

## Kontroller

- `node tools/unreal-engine/check-export.mjs --dir /mnt/c/LundenBuilds/opus55-2860-export`: aktuell (73 filer,
  12311 noder, exporterad från `cf7ccbdb`). Exporten listar 53 ytor i katalogen `klädsel` med 36 materialnycklar.
- `sync-import.ps1 -ExportFrom C:\LundenBuilds\opus55-2860-export`: `LUNDEN_SYNC_IMPORT_OK`. `build_interaction.py`
  band alla 53 ytorna (`LUNDEN_FURNITURE_UPHOLSTERY bound 53 surfaces, 36 materials; unbound []`).
- `build_materials.py --check`: exit 0.
- `test_furniture_upholstery` (`run-tests.ps1 -WithRhi`, offscreen): Success. Alla 53 ytorna med 73 materialplatser
  och 14 val var bundna. Testet spelade upp tre ytor: soffans klädsel Olivgrön rev 5, dubbelsängens påslakan
  Sandrutor rev 3 och fåtöljen Antracit rev 2. Rev 4 för soffan ignorerades. Testet förhandsvisade, avbröt och
  sparade *Blågrå ränder* på soffan med E (bas 5) och *Antracit* på påslakanet (bas 3). Ingen av 88 möbler flyttades.
  Resultat: [upholstery.json](upholstery.json).
- `test_furniture_fabric` (mattorna, #2648): Success efter ändringen av mottagaren.

## Bilder (webb till vänster i varje par, Unreal till höger, samma kamera)

| Vy | Webb | Unreal |
|---|---|---|
| Soffan, accepterad Olivgrön | ![](web-sofa-accepted.png) | ![](unreal-sofa-accepted.png) |
| Soffan, sparad Blågrå ränder | ![](web-sofa-saved.png) | ![](unreal-sofa-saved.png) |
| Dubbelsängens påslakan, sparat Antracit | ![](web-bed-saved.png) | ![](unreal-bed-saved.png) |

Webbilderna togs med `tools/fabric2860browser.cjs`, som läser Unreal-kamerorna och valen ur `upholstery.json`
([web-upholstery.json](web-upholstery.json)). Ränderna har samma riktning och bredd i båda versionerna
(mönsterkanalen uv1, 4 repetitioner per meter). Skillnader i ljus och ton är kända polerfrågor (#3095). De gröna kanterna på sänglådorna i Unreal är troligen markeringen av det man siktar på. De hör inte till
tyget och är inte utredda här.
