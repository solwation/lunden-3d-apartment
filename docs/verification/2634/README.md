# Kvällsljus i besökslägenheterna L1004 och L1201 (#2634)

Unreal 5.8.4 på Windows, den riktiga spelarkameran i `L_Lunden` (PIE, `HighResShot` 960 × 540, dold körning med
`-RenderOffScreen`), samma fyra vyer, ögonpunkter och strömbrytare som #2606 (`../2606/native-after.json`). Klart väder
den 15 oktober 2026: kl. 20 med bara rummets egna lampor tända (`*-evening`), kl. 20 med alla besökslampor släckta
(`*-evening-off`) och kl. 14 släckt (`*-day`). Testet är `tools/unreal-engine/tests/test_visit_lamps_2634.py`; dess
`report.json` har kamera, tända lampor och varje besökslampas candela och ljusfunktion.

Webbens bilder och värden är #2606:s (`../2606/web/`, samma källor för besökslamporna). Mätområdena är #2606:s
(`../2606/crops.json`), luminansen räknas med `measure.py` (sRGB avkodat, Rec. 709-vikter). `before/` är huvudgrenen
`6ca9b3bb` efter full synk, `unreal/` är ändringen. Alla värden finns i `luminance.json`.

## Orsak

Webbens besökslampor är bara skuggfri Lambert-tvätt (`src/lampwash.js`): exakt punktljusets energi, innanför
lägenhetens box, på lampans eget plan och inom lampans siktpolygon. Unreal räknade dem med L1007:s kalibrering
`CANDELA_PER_WEB` 2,8, som gäller L1007:s poolljus plus tvätt. Den källinjära omräkningen efter den låsta
grundexponeringen är 1 / 2^−2,55 = 5,86 per webbenhet, alltså 2,09 gånger mer. Lamporna lyste dessutom genom väggar.

## Ändring

- Exporten ger varje besökslampa `washVisibility`: lägenhetens box, 192 siktstrålar, origo och nivågräns från webbens tvätt.
- `stair_lamp.py` bygger samma ljusfunktion som för L1007:s trappa, med värdet 0 utanför boxen
  (`Generated/Lighting/VisitLightFunctions`).
- `build_lighting.py` ger besökslamporna källinjär candela (`visit_candela`) i stället för 2,8 × webbintensitet.

## Resultat kl. 20 (Y, kvot mot webben)

| Yta | Webb | Unreal före | Unreal efter |
| --- | ---: | ---: | ---: |
| L1004 vardagsrum, mellan öppningarna | 0,0395 | 0,0210 (0,53) | 0,0449 (1,14) |
| L1004 vardagsrum, sidovägg | 0,0204 | 0,0128 (0,63) | 0,0246 (1,21) |
| L1004 vardagsrum, parkett | 0,0148 | 0,0111 (0,75) | 0,0184 (1,24) |
| L1004 hall, dörrblad | 0,1260 | 0,0570 (0,45) | 0,1354 (1,07) |
| L1004 hall, skuggad vägg | 0,0009 | 0,0028 | 0,0028 |
| L1201 vardagsrum, mellan öppningarna | 0,0835 | 0,0385 (0,46) | 0,0901 (1,08) |
| L1201 vardagsrum, vänster vägg | 0,0386 | 0,0207 (0,54) | 0,0439 (1,14) |
| L1201 hall, mellanvägg | 0,0342 | 0,0191 (0,56) | 0,0401 (1,17) |
| L1201 hall, belyst vägg | 0,4504 | 0,2087 (0,46) | 0,4519 (1,00) |

Fem av åtta belysta ytor ligger inom 0,85–1,15, de övriga tre på 1,17–1,24. Parketten får Unreals spegelglans,
som webbens tvätt saknar; en spegelskala 0 per lampinstans överlevde inte nivåns omladdning och togs bort.
Den skuggade hallväggen i L1004 får inget lampljus i någon version: släckt och tänt mäter båda 0,0028.
Det är Unreals svartnivå kl. 20 (alla släckta ytor ligger på 0,0028–0,0045), inte lampan.

Släckt kväll och dagsljus kl. 14 är oförändrade i alla 18 mätområden: högst 0,0002 Y skillnad (dagsljusets brus).
