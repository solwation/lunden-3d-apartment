# Kvällsljus på gården och i grannfönstren (#3095)

[Provet](shots.json) använder kamerorna från #2421, #2455 och #2456 samt en närmare vy av Hus B.
Den 16 november 2026 kl. 18.15 är det klart väder och skymningslamporna är tända.
Stödmuren följer junivyn från #2456. Kamerornas vertikala synfält är 72°.
START mäts i 640 × 360 och övriga vyer i 1440 × 810.
Koordinaterna i [mätvärdena](result.json) inkluderar vänster och övre kant.
RGB är medelvärdet av bildens sRGB-kanaler. Luminansen är medelvärdet efter linjärisering per pixel
med vikterna 0,2126, 0,7152 och 0,0722.

## Gårdspollarna (#2563)

Markmaterialet räknar nu om den radiella ljusfärgen till sRGB innan det multiplicerar med
opaciteten och lägger till skenet över marken. Därefter räknar det baklänges genom spelets
tonkurva för att få den ljusmängd som Windows ska lägga till före tonmappningen.
Den exporterade ytan har samma 3 060 trianglar, tio steg i avtoningen och toppvärde 0,45.
Entréer och loftgångar behåller sitt markmaterial. När enbart `courtyardBollardPools`
döljs är banden på pollarna och övrig belysning kvar.

| Markutsnitt | Webb | Windows före | Windows efter | Webb släckt | Windows släckt |
| --- | --- | --- | --- | --- | --- |
| [640,642,742,679] | 89,1/74,6/58,8 | 84,8/63,0/26,4 | 91,2/75,9/55,3 | 1,0/3,3/9,9 | 4,5/6,4/4,4 |
| [177,628,214,670] | 79,5/67,1/51,8 | 75,6/56,4/23,6 | 80,1/66,2/47,6 | 0,3/2,9/7,8 | 5,2/6,8/3,2 |

Skenets bidrag i blått vid första pollaren blir 50,9 mot webbens 48,9.
Marken i sig är lite blåare på webben. Längs marken åt vänster från pollaren
vid [0,2685,5] cm sjunker skenets röda bidrag från 107 till 97, 79 och 51.
Webben ger 107, 96, 77 och 54. Detta mäts med respektive utan ytan i 8 × 4 pixlar
kring x = 620, 580, 520, 460 vid y = 651. Därefter överlappar nästa ljusfläck.
I den sparade kartan var `WallLevel` 0 kl. 14 och 1 kl. 18.15. Styrprovet kontrollerade
även strömavbrott samt toningen över 1,5 sekunder vid trösklarna 0,35 och 0,30.

## START (#2559)

Ytan längst till vänster är webbens instans 6, `Facade_external_window_683` i Windows,
vid [2817, 795, 170] cm. Nyckeln `28.17,1.70,7.95` ger den tidiga kvällsrutinen
16,31390–22,69392 med 0,2 timmars toning. Lampans linjära RGB är 0,962/0,827/0,685.
Den har ingen TV och egen elförsörjning. Yttre grannfönster har en ogenomskinlig bakgrund
och delar nu ljusmaterial med de små glasrutorna i #2455.

Detaljfröet bestämmer om en gardin eller persienn skymmer lampan.
Positionen ger samma skalärprodukt 798,78479 före sinus. Ett separat WebGL2-prov på
SwiftShader gav sinus 0,731328845 och frö 0,88671875. Exportens JavaScript gav sinus
0,731320473 och frö 0,521484375. Multiplikationen med 43758,5453 gör att avrundningen
avgör om persiennen syns. Det går därför inte att anta att alla grafikkort visar samma gardin.
I ett separat bildprov fick endast instans 6 i webbens vertexshader exportens `vGlowSeed`
efter ordinarie beräkning. Samtliga ordinarie bilder och sparade data har kvar sina ursprungliga frön.

| START [0,205,12,220] | Före | Efter | Webb |
| --- | --- | --- | --- |
| Ordinarie fönster | 0,34316 | 0,38203 | 0,61436 |
| Enbart ljusytan dold | 0,00133 | 0,00133 | 0,00060 |
| Samma persienn | 0,34316 | 0,38203 | 0,39769 |

Det ordinarie provets kvot stiger från 0,559 till 0,622. Det når fortfarande inte 0,8–1,25.
När båda bilderna visar samma persienn stiger kvoten från 0,863 till 0,961.
Att skala ljusmängden efter den första kvoten skulle göra bilden med samma persienn för ljus.
Utanför intervallet är ljusytan släckt. Vid decimaltimmarna 16, 16,3125, 18,25, 22,6875 och 23
mäts 0,021, 0,195, 0,382, 0,214 och 0,001 i Windows. Motsvarande ordinarie webbvärden
är 0,009, 0,307, 0,614, 0,339 och 0,001.

## Hus B från två håll (#2566)

De tre delarna av `Hus B:e:2:40.32` har instansnummer 383–385 på webben och
`Facade_B_window_1060` till `Facade_B_window_1062` i Windows. Alla delar följer
18,09902–23,88998 och har samma linjära lampfärg 0,983/0,747/0,488 utan TV.
I varje kontroll släcks en del i taget eller alla tre, medan klocka, ström och
övriga ljuskällor ligger kvar. Hus A:s kamera mäter [1248,440,1275,461].
Den närmare kameran mäter [670,365,762,431].

I den sneda vinkeln kan webbens glas skymma ljuset trots att ljusplanet ligger 18 mm framför.
Två separata webbprov visar effekten av glasets djupförskjutning i `src/neighborglass.js`.
När ljuset får samma `polygonOffset` (−1, −2) som glaset stiger utsnittets RGB till
211,3/193,9/166,2. När bara glasets djupförskjutning stängs av blir det 211,3/194,0/166,3.
Båda proven använder den ordinarie färgen och klockan.

Förnyad körning med enbart `src/surroundings.js` från [3b6ade180](https://github.com/solwation/lunden-3d-apartment/commit/3b6ade18009ebd403ad750109bae2bd6268fdc14)
bekräftar #3454. Från A syns nu samma lampa som i Windows. Närbilden från B förändras inte.
I den gamla webbversionen ändrade bara del 383 utsnittet från A. Om den släcktes sjönk
rött från 12,6 till 9,8. I närbild påverkade alla tre delarna den uppmätta ytan i båda
versionerna. När hela öppningen släcktes mättes från B 10,0/16,4/21,3 på webben och
9,8/15,9/18,5 i Windows. Vid 18,09375 respektive 23,890625 decimaltimmar
låg luminansen i närbild på 0,295 och 0,313 på webben mot 0,212 och 0,229 i Windows.
Före tändningen och efter släckningen låg båda vid 0,005.

| Utsnitt | Webb före #3454 | Webb med #3454 | Windows |
| --- | --- | --- | --- |
| A | 12,6/17,4/20,6 | 211,3/193,9/166,2 | 192,9/169,9/137,3 |
| B | 212,8/196,7/170,0 | 212,8/196,7/170,0 | 192,1/171,6/140,3 |
| Stödmur [1380,30,1392,42] | 9,6/13,2/12,1 | 195,0/178,7/143,6 | 229,2/204,2/160,2 |
| Stödmur [1280,210,1292,222] | 5,2/6,2/6,8 | 202,4/182,8/146,4 | 216,9/193,2/149,3 |

Samma förklaring gäller alltså de båda extra rutorna i junivyn.
Ljusstyrkan och nyansen varierar fortfarande mellan enskilda rutor i #3095.
Helbilderna visar även kända skillnader i fasadtegel (#2565, #2728), markskuggor (#2572),
träd (#2726), junihimmel (#2570) och mörka rutor mitt emot START (#2852).
Placering av rörliga figurer, moln och stjärnor är inte låst mellan motorerna.

## Upprepning

Utgångspunkt `eac021eaa` och den sparade Windowskartans fasadexport från `645eb0abc`.
Hela fältet `site.facadeLighting` var identiskt med det kontrollerade exportunderlaget.
Serien kördes i Chromium med SwiftShader på Ultra och i Unreal 5.8.4 med spelets
exponering, Nanite och virtuella skuggkartor. De fyra kamerorna stabiliserades före mätning.
På Windows togs först fyra bilder med föregående material. Därefter kördes
`build_facade.py`, samma kommando med `--check` samt `tests/test_facade_lighting.py`
via `run-python.ps1`. Omladdning av kartan bekräftade material och data på 1 497 ytor
och tre markljus. De sju stegen med simulerad tid och fyra direkta skymningslägen blev godkända.

För webbprovet sattes `LUNDEN_CAPTURE_SHOTS=docs/verification/3095/evening/shots.json`
vid körning av `tools/unreal-engine/tests/capture-web-lighting.cjs` via `tools/browsertest.sh`.
Lokala källor och Three.js 0.170.0 levererades via Playwright. Samma variabel användes
för `node tools/unreal-engine/pilot-scene.mjs measurements.json scene.json`.
Kör sedan `tools/unreal-engine/capture-streamed.ps1` med sökvägar till scenen och en tom utdatakatalog.
Serien omfattar 27 bildpar. Klockslag i filnamn är decimaltimmar. `pane0`, `pane1` och
`pane2` döljer varsin ljusdel, `off` döljer hela öppningens ljus och `pools-off` döljer
enbart pollarnas markljus. När `-off` saknas visar bilden alla schemalagda ljus.

`before-` och `after-` avser Windows, `web-` den ursprungliga webben och `fixed-` omprovet
med #3454. Särskilda mätkopior använder `equal` för samma persienn, `offset` för
ljusets djupförskjutning och `normalGlass` för glas utan förskjutning. Dessa tre lokala
ingrepp ingår inte i ordinarie prov. Ett urval av helbilderna sparas här.
Protokollet innehåller även övriga avläsningar i samma format. Från projektroten
kan de sparade bilderna mätas på nytt med följande kommando.

```sh
PYTHONPATH=tools/unreal-engine/tests python3 docs/verification/3095/evening/measure.py docs/verification/3095/evening/*.png
```
