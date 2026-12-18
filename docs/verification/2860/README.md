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

## Gardinerna (katalogen `gardin`)

Källrevision `51387724` (export, byggare och test), Windows-utcheckning `C:\LundenBuilds\opus-20261206-2635`,
UE 5.8.4, 2026-12-16.

- `check-export.mjs --dir /mnt/c/LundenBuilds/opus55-2860-export`: aktuell (74 filer, 12329 noder). Exporten listar
  sex gardiner och 15 val (Original och 14 dukar).
- `sync-import.ps1 -ExportFrom C:\LundenBuilds\opus55-2860-export`: `LUNDEN_SYNC_IMPORT_OK`. `build_curtains.py` band
  alla sex gardinerna med 24 paneler och lika många siktlådor (`LUNDEN_FURNITURE_CURTAINS bound 6 curtains, 14 choices`).
- `build_materials.py --check`: `LUNDEN_MATERIALS_CHECK_OK`, exit 0.
- `test_furniture_upholstery` (`run-tests.ps1 -WithRhi`, offscreen): Success. Utöver klädseln kontrollerar testet att
  alla gardiner har hela katalogen på varje panel. Vardagsrummets gardin valdes genom sin siktlåda. *Blågrå ränder*
  förhandsvisades på alla paneler, avbröts och *Salviagrön* sparades med E (bas 0).
- `test_furniture_fabric` (mattorna): Success efter ändringen i `FabricAt`.

| Vy | Webb | Unreal |
|---|---|---|
| Vardagsrummets gardin, förhandsvisad Blågrå ränder | ![](web-curtain-preview.png) | ![](unreal-curtain-preview.png) |
| Vardagsrummets gardin, sparad Salviagrön | ![](web-curtain-saved.png) | ![](unreal-curtain-saved.png) |

Webbilderna togs med `tools/fabric2860browser.cjs … curtain`. Unreal-gardinen är ljusare än webbens eftersom
gardinens dagsljusglöd (`build_curtains.py` `DAY_GAIN`, en gissning) multipliceras med den ljusare duken; samma
glöd gör redan originaltrycket ljusare (#3096).

## Uteplatsen

Källrevision `f34470ce` med arbetsändringarna (export, mottagare och test), Windows-utcheckning `L2675-1209`, UE 5.8.4,
2026-12-17.

- `check-export.mjs --dir /mnt/c/LundenBuilds/x2860b`: aktuell (74 filer, 12417 noder). Uteplatsens fem ytor har
  `zone: "l1007-uteplats"`.
- `sync-import.ps1 -ExportFrom C:/LundenBuilds/x2860b`: `LUNDEN_SYNC_IMPORT_OK`. `build_interaction.py` lade till
  ytorna för upplösning när spelet körs (`LUNDEN_FURNITURE_UPHOLSTERY late: 5 patio surfaces; unbound []`).
- `build_player.py --check`: `LUNDEN_PLAYER_OK`.
- `test_furniture_upholstery` (RHI): Success. Steg 1 spelar upp Veronasoffans klädsel som Sand rev 2. Steg 6 väljer
  den genom att sikta och förhandsvisar *Blågrå ränder*. Avbryt återställer Sand.

| Vy | Webb | Unreal |
|---|---|---|
| Veronasoffan, förhandsvisad Blågrå ränder | ![](web-patio-preview.png) | ![](unreal-patio-preview.png) |
| Veronasoffan efter avbryt, Sand | ![](web-patio-accepted.png) | ![](unreal-patio-accepted.png) |

Webbilderna togs med `tools/fabric2860browser.cjs … patio`, i juni. Granen i Unreal kommer av årstiden
(december).

## Långluggen (mattornas Lugg och Blågrå långlugg)

Källrevision `45fa712e` med arbetsändringarna (export, byggare och test), Windows-utcheckning `C:\LundenBuilds\opus55-2860`,
UE 5.8.4, 2026-12-18.

- `check-export.mjs --dir /mnt/c/LundenBuilds/opus55-2860-export`: aktuell (77 filer, 12466 noder). Den nya zonen
  `l1007-rug-pile` har sex lurviga mattor (`rug-pile-<n>-shag`) och vardagsrumsmattans plysch (`rug-pile-0-tall`).
  `unported` är tom för alla sex mattorna.
- `sync-import.ps1 -ExportFrom C:\LundenBuilds\opus55-2860-export`: `LUNDEN_SYNC_IMPORT_OK`. `build_interaction.py` band
  alla sex mattornas Lugg (`LUNDEN_FURNITURE_PILE … lift 4.5 cm`). Klädselns 53 ytor och de sex gardinerna finns kvar.
- `test_furniture_fabric` (`run-tests.ps1 -WithRhi`, offscreen): Success, med det nya steg 6
  ([pile-fabric.json](pile-fabric.json)):
  - *Lång lugg* på vardagsrumsmattan visas som lurvig matta i det accepterade tyget Blågrå ränder. Mattans yta för
    handen höjs 4,5 cm, och soffbordet höjs 4,5 cm.
  - Avbryt tar tillbaka den platta mattan, och allt sänks igen.
  - *Blågrå långlugg* sparas med E (bas 8). Plyschen ersätter den platta mattan och lyfter soffbordet.
  - En delad revision lägger lång lugg på sicksackmattan. Nattduksborden och lamporna på dem höjs 4,5 cm.
  - Nyare revisioner tar tillbaka båda. Ingen möbel står då på ett annat ställe än från början.
- Webbens [web-pile.json](web-pile.json), från `tools/fabric2860pile.cjs`, lyfter samma saker, och dessutom
  dubbelsängen. Unreal lyfter inte sängen. Det är ett eget ärende, #3182.

| Vy | Webb | Unreal |
|---|---|---|
| Vardagsrummet, Blågrå ränder, kort lugg | ![](web-pile-living-saved.png) | ![](unreal-pile-living-saved.png) |
| Förhandsvisad Lång lugg | ![](web-pile-living-longpile-preview.png) | ![](unreal-pile-living-longpile-preview.png) |
| Sparad Blågrå långlugg | ![](web-pile-living-tall-saved.png) | ![](unreal-pile-living-tall-saved.png) |
| Sicksackmattan, delad Lång lugg i Ljusgrå | ![](web-pile-zigzag-longpile-shared.png) | ![](unreal-pile-zigzag-longpile-shared.png) |

Webbens lurviga matta har kraftigare mörka fläckar mellan tovorna än Unreals. Det står som en rad i #3096.
Editorn kompilerar varje lurvig tygvariant första gången den används, och fram till dess visas Unreals grå rutmönster.
Testet visar därför varianten en gång, utom synhåll, innan det börjar. En paketerad version har färdiga shaders.
