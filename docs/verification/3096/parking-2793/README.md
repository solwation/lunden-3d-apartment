# Gatuparkeringen i #2793

I [frostprovet från #2610](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/d4f8ad21fad73e5f01973042f118d5ebc6dacf5e/docs/verification/2610/web-unreal-cars.jpg)
står den röda bilen i samma ruta på webben och i Unreal. En tom plats skiljer den
från den mörka SUV:en. Buskarna bakom den tomma rutan är något mörkare i Unreal.

## Bilens plats

[buildStreetLife](../../../../src/streetlife.js) skapar parkeringsraden med
`rng(17)`. Slumpgeneratorn bestämmer vilka rutor som fylls, bilens förskjutning
i längsled, vinkel och lack. `carTypeFor(i, 2201)` väljer kaross. Varken klocka,
datum eller frost ingår. [Exporten](../../../../tools/unreal-engine/export-parked-vehicles.js)
hämtar samma instanser. I [Windowsprovet för #2374](../../2374/README.md)
låg de kontrollerade punkterna på fordonen högst 0,0009 cm från webbens punkter.

För att läsa av raden, sätt en brytpunkt i `buildStreetLife` vid anropet till
`parkedCarBatches`. Läs `cars[i].elements[12]` och `[14]` för x och z i meter,
`carTypes[i]` och `carColors[i].toString(16)` för kaross och lack.
Kört med gatans generator vid `8ce867745`. Parkeringens inställningar och
placeringskod är oförändrade sedan `d4f8ad21`.

| i | Kaross | x | z | Lack |
|---|---|---:|---:|---|
| 12 | compact | −36,75 | −13,776 | #7b1e22 |
| 13 | suv | −31,75 | −13,781 | #23272c |
| 14 | small | −29,25 | −13,856 | #2d4e7a |
| 15 | compact | −26,75 | −13,937 | #1f6f78 |
| 16 | estate | −24,25 | −13,925 | #7b1e22 |

## Avläsning i bilden

Varje delbild är 720 × 405 pixlar med origo uppe till vänster. På rad 211 i de
första 168 kolumnerna ligger den röda lackens högra kant vid x = 130 på webben
och 131, 130, 130 i Unreal för frost 0, 0,5 och 1. Rött kräver R > 75,
R − G > 42 och R − B > 39. På rad 222 slutar den vita parkeringslinjen till
höger om bilen vid x = 171 i samtliga bilder (alla kanaler över 184, x 141–202).
Glappet från lacken till linjens ytterkant varierar alltså högst en bildpunkt.

## Buskarna bakom raden

[Omgivningen](../../../../src/surroundings.js) lägger `SITE.shrubs` i
`tree-crowns`. Därför får raden trädens lövmaterial. [Webben](../../../../src/foliage.js)
behåller samma utåtriktade normal på båda sidor av löven. [Unreal](../../../../tools/unreal-engine/python/build_vegetation.py)
använder `MI_LundenLeaf` med säsongsfärg, lövmask och ljusgenomsläpp genom
skuggade löv (Two Sided Foliage, #2437).

Medianvärden för grönskan mellan bilarna, x 162–236 och y 164–181. Ta med
pixlar där G överstiger både R och B med mer än 12. Varje mätning omfattar
1 295–1 315 pixlar. Tabellen visar kanalerna i den sparade JPEG-bilden.

| Frost | Webb RGB | Unreal RGB |
|---|---|---|
| 0 | 62, 100, 43 | 53, 93, 36 |
| 0,5 | 65, 102, 48 | 54, 93, 39 |
| 1 | 65, 101, 49 | 55, 94, 40 |

Skillnaden i grönt är 7–9 steg av 255 redan från samma kameravinkel.
Bildparet räcker för att jämföra utseende och plats. Det isolerar inte
hur mycket som kommer från lövskuggning, tonmappning eller scenens ljus.
Ingen ny Windowskörning eller ändring av den gemensamma lövskuggningen ingår.
