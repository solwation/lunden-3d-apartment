# Gevärets mynningsflamma i dagsljus (#3253 i #3095)

![Från vänster visas webben, tidigare ljusstyrka och ny ljusstyrka i Unreal](comparison.png)

Klockan 13, sex meter från tavlan. [Webbreferensen från #3069](../../3069/pair3069-flash.jpg) är vänsterhalvan av ett äldre bildpar. I Unreal 5.8.4 på Windows har [tidigare styrka 4](flash-before.png), [ny styrka 256](flash.png) och [släckt flamma](held.png) samma kamera. Förebilden använder den tidigare multiplikatorn i det nya materialet i samma spelomgång. Materialets tre korsande plan sitter kvar vid mynningen. Det tillkommer ingen kameravänd ljusring.

Stjärnan har nu en vitgul kärna och synliga spetsar. Den smala kanten är fortfarande varmare än på webben. Den ljusa ytan är något större i Unreal. Det ger en läsbar kort blixt även i dagsljus. Spelet visar den i 45 ms. Bara bildprovet håller den tänd. Webbens skott har rekyl och slumpad rotation, medan Unreal visar stjärnan före rekylen. Den givna kameran ser mer åt sidorna i Unreal. Utsnitten i jämförelsen täcker ungefär samma synvinkel (194 respektive 158 bildpunkter i bredd). Skillnader i bakgrundens skuggor och vegetation hör till #3095 och #3096.

## Mätning

Räkna bildpunkter med R ≥ 247, G ≥ 225 och B ≥ 190 i de oskalade bilderna. På webben används x 520–568 och y 326–374 i vänstra halvan av [skottet](../../3069/pair3069-flash.jpg) och [viloläget](../../3069/pair3069-held.jpg). I Unreal används x 534–574 och y 330–370. Gränserna ingår. RGB är medelvärdet bland de ljusa punkterna.

| Bild | Ljusa punkter | Därav med alla kanaler ≥ 220 | RGB |
| --- | ---: | ---: | --- |
| Webb, släckt | 8 | 2 | 248, 232, 212 |
| Webb, skott | 476 | 411 | 253, 252, 240 |
| Unreal, släckt | 0 | 0 | – |
| Unreal, tidigare styrka | 19 | 0 | 250, 231, 197 |
| Unreal, ny styrka | 399 | 345 | 253, 243, 235 |

För jämförelse mellan kamerorna motsvarar 399 bildpunkter ungefär 597 i webbvyn. Ytskalan är (480 × tan(52,25°) / 507)², från bildbredd 960 respektive 1014 och horisontellt synfält 90° respektive 104,5°. Med mellanstyrkan 32 i ett tidigare prov nådde bara 152 bildpunkter tröskeln.

## Upprepa

Bygg med `build_nerf.py` och `build_rifle.py` efter scenimporten. Kör båda med `--check`. Kopiera `tools/unreal-engine/tests/test_rifle.py` till projektets `Content/Python`. Kör från rotkatalogen med PowerShell.

```powershell
./tools/unreal-engine/run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_rifle
```

[Spelresultat och kameradata](result.json). Båda byggkontrollerna godkändes utan varningar. Spelprovet godkändes med 40 poäng på ett skott, 30 skott och 30 hål i serien, 10 skott/s, en omladdning och återlämning i lådan. Testkopian hade äldre köksnivåer med varningar för Drinks och FrozenMeals samt en varning om reservteckensnitt för 🎯. Ingen varning gällde flammans material.
