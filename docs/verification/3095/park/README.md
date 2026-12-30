# Parkbusken vid muren (#3095, #2516)

Prov från `df0dd8a2d` med [samma kameror](../../2516/web-views.json) som i
[#2516](../../2516/README.md). Den 21 juni 2026 kl. 14 är det klart väder och
lamporna är släckta. Bilderna är 1440 × 810 med vertikalt synfält 72°.

## Bedömning

Behåll skuggan över perenn nr 6 i Windows enligt #2952. Busken står mellan
två träd vars kronor också skuggar marken. I #2516 steg buskens L* från 55,3
till 67,6 när kronornas skuggor togs bort i spelvyn. Att bara ta bort buskens
egen skugga gav ingen skillnad. Den nya kontrollen visar effekten från andra
hållet genom att låta samma buske ta emot skugga på webben.

| Vy | Buske L* | Gräs L* | Buske minus gräs |
| --- | ---: | ---: | ---: |
| [Webb](web-box-wall-b.png) | 71,50 | 45,62 | 25,88 |
| [Webb med mottagen skugga](web-bush-shade.png) | 47,32 | 45,63 | 1,70 |
| [Windows](windows-box-wall-b.png) | 59,95 | 47,84 | 12,11 |

Busken är 16,1 % mörkare i Windows än i webbens vanliga vy. Med skuggmottagning
på webben blir busken i stället mörkare där än i Windows. Det förklarar varför
den ljusa busken på webben är ett olämpligt mål för att justera bladens färg.
Skuggans exakta styrka skiljer sig fortfarande mellan motorerna. Inget material,
ljus eller spelbeteende ändrades.

I gårdskontrollen klarar bägge måtten toleransen på 15 % från #2449.

| Vy | Kronans gröna pixlar, L* | Andel synligt tegel |
| --- | ---: | ---: |
| [Webb](web-courtyard.png) | 56,60 | 57,08 % |
| [Windows](windows-courtyard.png) | 57,16 | 55,18 % |
| Relativ skillnad | +1,0 % | −3,3 % |

## Upprepning

* Webben använde Chromium med SwiftShader på Ultra och stillastående tid.
  Kör `tools/unreal-engine/capture-web-views.cjs` med
  `LUNDEN_CAPTURE_VIEWS=docs/verification/2516/web-views.json`. Vid provet
  sparades PNG med `toDataURL('image/png')` för att undvika JPEG-kvantiseringsfel.
  För skuggprovet upprepades `box-wall-b` med
  `scene.getObjectByName('courtyard-shrubs').receiveShadow = true`
  enbart under sista `renderer.render(scene, camera)`. Busken kastar skuggor
  även i den ordinarie vyn.
* I Windows användes kamerorna i [unreal-scene.json](../../2516/unreal-scene.json)
  och `capture-streamed.ps1` med `--shadows=virtual` på spelkartan.
  För båda kamerorna sattes `date` till `[2026,6,21]`, `hour` till 14,
  `weather` till `clear` och `lamps` till `none`.
  Unreal 5.8.4 tog 240 uppvärmningsrutor per kamera med Nanite. Sista mätningen
  gav 0,242 vid muren och 0,164 på gården, båda under stabilitetsgränsen 0,3.
  Alla fem filer i `Content/Lunden/Vegetation` i byggkopian hade samma SHA-256
  som i arbetsrevisionen, inklusive `M_LundenFoliage` och `MI_LundenPerennial`.
* [Mätningen](result.json) använder utsnitten och färggränserna från
  [#2449](../../2449/README.md). L* är medelvärdet av CIE-ljusheten beräknad
  per pixel från sRGB. För kronan ingår bara gröna pixlar. I samma ruta mäts
  andelen röda tegelpixlar som syns mellan löven. Kör från projektroten.

```sh
PYTHONPATH=tools/unreal-engine/tests python3 docs/verification/3095/park/measure.py docs/verification/3095/park/*.png
```
