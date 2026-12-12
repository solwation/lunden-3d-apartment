# #2732: Lampornas siktmask i hela L1007

Webbrevision: `fc193cf8c` (`origin/main`). Unreal: UE 5.8.4-58902052, `capture-streamed.ps1` (dold editor som tickar,
Nanite som i spelet), `L_Lunden`, 21 juni 2026 kl. 22 i klart väder, kamerorna i `unreal/Lunden/Tests/views.json` och
skotten i `tools/unreal-engine/tests/lighting-shots.json`. Webbilderna är tagna med `capture-web-lighting.cjs` på samma
revision. Varje bild visar webben till vänster, Unreal före i mitten och Unreal efter till höger (640 × 360).

## Vad som ändrades

- Exporten ger varje lampa i webbens lampwash sin siktpolygon (192 strålar), inte bara lamporna nära trappan
  (`export-stair-light.js`). Alla 36 lampor inne i L1007 har nu en profil. Tidigare saknade åtta en: Bestå-spotsen,
  Hue Go, de fyra läslamporna, sminkspegeln i sovrum 4 och spegelns nattlampa. L1004:s 14 och L1201:s 10 lampor har haft
  sin profil sedan #2634 och är oförändrade. Uteplatsens två ljusslingor står utomhus, ingår inte i webbens lampwash och
  har ingen mask.
- Ljusfunktionen gäller nu i hela lägenheten, inte bara i trapphusets lådor (`stair_lamp.py`).
- `CANDELA_PER_WEB` går från 2,8 till 2,9 (`build_lighting.py`).
- Lamporna kastar fortfarande inga skuggor. Webbens planregel avgör vad en lampa lyser på, och 36 skuggande punktljus
  ryms inte i budgeten.

## Kalibrering (hela bildens luminans, Unreal / webben)

| Kvällsvy kl. 22 | Före (2,8, mask bara i trappan) | Mask överallt, 2,8 | Mask överallt, 3,3 | Efter (2,9) |
| --- | ---: | ---: | ---: | ---: |
| Vardagsrummet | 0,990 | 0,990 | 1,031 | 0,998 |
| Vardagsrummet i skymning | 1,132 | 1,142 | 1,169 | 1,148 |
| Trappan | 0,863 | 0,846 | 0,902 | 0,857 |
| Övre plan (Tillys rum) | 0,956 | 0,879 | 0,935 | 0,890 |
| START på natten | 0,933 | 0,930 | 0,932 | 0,930 |

Med masken överallt ligger alla fem vyerna inom 0,85–1,15 för 2,84–2,95 (rak linje mellan 2,8 och 3,3). 2,9 ligger
mitt i det spannet. Skymningsvyn sätter taket och trappan golvet. Webbens `living-room-without-pendant` tas inte med,
eftersom Unreal-fångsten inte kan släcka en enskild taklampa.

## Tillys skrivbord (#2486:s mätfält, Unreal / webben per linjär R / G / B)

| Fält | Före | Efter |
| --- | --- | --- |
| Ändpanel | 3,54 / 3,47 / 4,54 | 1,60 / 1,64 / 1,95 |
| Bordsskiva | 1,33 / 1,43 / 1,94 | 0,91 / 1,02 / 1,37 |
| Träklaff | 0,99 / 1,07 / 1,35 | 0,95 / 1,03 / 1,29 |
| Kontrollvägg | 0,78 / 0,86 / 0,97 | 0,78 / 0,86 / 0,97 |

Hallens och WC/duschens taklampor lyser inte längre genom väggen på gaveln. Det som återstår på ändpanelen (1,6 ×, blått
högst) är fönstrets oriktade fyllnadsljus, #2733.

## Bilder

| Vy | Webb · före · efter |
| --- | --- |
| Övre plan, Tillys skrivbord (mätfälten i cyan) | ![](upper-floor-evening.jpg) |
| Trappan | ![](stairs-evening.jpg) |
| Vardagsrummet | ![](living-room-evening.jpg) |
| Vardagsrummet i skymning | ![](living-room-dusk.jpg) |
| START på natten | ![](start-night.jpg) |

Siffrorna finns i `ratios-before.json`, `ratios-after.json` och provens `ratios-trial-28.json` / `ratios-trial-33.json`.

## Kontroller

- `node tools/unreal-engine/check-export.mjs --dir <ny export>`: aktuell (73 filer, 12 131 noder).
- `build_lighting.py --check` med den nya exporten: `LUNDEN_LIGHTING_OK check passed (60 lamp light functions)`
  (36 i L1007, 24 i besökslägenheterna).
- Trapphusets fall i `tests/stair-lamp-shaders.py` (köket, vardagsrummet, rottinglampan, långlampan, hallen, badrummet)
  ger samma värden i Python mot den nya exporten. GPU-delen (DXC och VkRunner) är inte körd här.

## Hus som kontrollerats

- **L1007:** ändrat. Alla 36 lampor inne i lägenheten har nu en mask överallt.
- **L1004 och L1201:** redan maskerade sedan #2634 (`washVisibility`, 0 utanför lägenhetens låda). Exporten och
  ljusfunktionerna är oförändrade.
- **Hus A, B, C och L:** har inga egna lampor utöver besökslägenheterna. Ej tillämpligt.

## Kvarstående skillnader i bilderna

- Ändpanelens 1,6 × och det blåare träet: #2733 (fönstrets fyllnadsljus) och #2486 (träfärgen).
- Webbens taklampa i Tillys rum lyser vit och glödande. Unreals plafond har en mörk kant och svagare glöd.
- Skymningsvyn är 1,13–1,15 × webben både före och efter.
