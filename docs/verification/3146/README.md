# #3146: kristallglasen i vardagsrummets vitrinskåp i Unreal

Källrevision: wip-grenen `wip/lunden-solwation-w11-opus-5.5-20261216-3146` (export från `7efa8b60`, materialtalen från
`e1e277b5`). Windows-utcheckning `C:\LundenBuilds\opus55-2876`, UE 5.8.4, 2026-12-16.

**Orsak:** glasen exporterades och importerades (tolv glas i Beståskåpet), men låg på den gemensamma genomskinliga
mastern. Där fick deras ljusa färg samma ljus som skåpets vita bakvägg (#2811), så glaset vid opacitet 0,24 försvann
nästan helt. Webben visar dem som grå konturer, eftersom de dubbelsidiga lagren läggs ovanpå varandra där väggarna ses från kanten.

**Åtgärd:** nycklarna `phys_f5fafb_*_ds` (Beståglasen, livsglasen, köksskåpens glas och uteplatsens ölglas) får en
kopia på `M_LundenGltfCrystal`. Mastern har samma framåtskuggning och diffusa ljus, plus en glaskant: opaciteten och en mörkare ton ökar med
(1 − |N·V|)^2,5. Talen är en gissning, avvägd mot webbens bild.

## Kontroller

- `check-export.mjs --dir /mnt/c/LundenBuilds/opus55-3146-export`: aktuell (74 filer, 12394 noder).
- `sync-import.ps1 -ExportFrom … -Zones l1007,l1007-uteplats`: `LUNDEN_IMPORT_OK`, `LUNDEN_CHECK_OK`. Instansöverstyrningarna
  är kontrollerade i båda zonerna.
- `test_materials.py`: `MATERIAL_COVERAGE_OK`.
- `test_crystal_glasses` med `-nullrhi`: godkänt. Alla 26 glasplatser ligger på `M_LundenGltfCrystal` och är genomskinliga och synliga. Tolv av dem finns i
  Beståskåpet ([glasses.json](glasses.json)).
- `test_crystal_glasses` med `-RenderOffScreen`: spelets vy från kameran i #2860 (vardagsrummet, kl. 14).

## Bilder

| Webb | Unreal före | Unreal efter |
|---|---|---|
| ![](web-cabinet.png) | ![](unreal-cabinet-before.png) | ![](unreal-cabinet.png) |

Webbilden och före-bilden kommer från #2860 (`14951d9bb`), med samma kamera. Webben är oförändrad. Glasen står nu på samma ställen som
på webben, både på glashyllan till vänster och nere till höger. I Unreal är glasen ljusare och har mjukare kanter än
webbens grå konturer. Det är en polerfråga för #3096. Uteplatsens ölglas och köksglasen använder samma material, men de
har inte fotograferats här.
