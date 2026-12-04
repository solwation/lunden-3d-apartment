# Gårdsgångarnas prickraster (#2497)

Det starka prickrastret i de äldre Linuxbilderna återkom endast svagt på aktuell Windows Hög. Ett osparat prov av materialets fogsampling dämpade prickarna tydligt vid entrén, men gjorde samtidigt den riktiga fogen betydligt ljusare. Gårdens återställda kontroll varierade för mycket för att avgöra om provet hjälpte där. Det här underlaget lämnar frågan öppen för den rapporterade Linuxprofilen.

## Matchade helbilder

Helbilderna nedan är oförändrade PNG-original från den ordinarie spelkameran i dold PIE, 1440 × 810. Spelmenyn sparade Hög i en syntetisk profil. D3D12/SM6 använde TSR, VSM, Nanite och Lumen vid 100 % skärmupplösning. Kamerorna hade 104,505° horisontellt synfält. Entrén låg på (650, 2700, 162) cm med riktning 155° och lutning 5°. Gården låg på (1250, 2600, 562) cm med riktning −170° och lutning −14°. Scenen hölls vid klar himmel kl. 14 den 21 juni 2026 med 62 lampor släckta. [Avläst spelprofil, väder och kameror](high/capture.json)

| Kamera | Hög, grundprov | A, standardmaterial | B, tillfällig fogsampling | A, återställt material |
| --- | --- | --- | --- | --- |
| Entré A | [Första](high/entrance-a-first.png) · [repetition](high/entrance-a-repeat.png) | [Original](footprint/entrance-a-stock.png) | [Original](footprint/entrance-a-footprint.png) | [Original](footprint/entrance-a-restored.png) |
| Gården | [Första](high/courtyard-first.png) · [repetition](high/courtyard-repeat.png) | [Original](footprint/courtyard-stock.png) | [Original](footprint/courtyard-footprint.png) | [Original](footprint/courtyard-restored.png) |

| Äldre referens | Entré A | Gården |
| --- | --- | --- |
| #2428 Webb | [Original](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/77bd732779c90ffa4fe20b5e7dd704f4fe1beeae/docs/verification/2428/web-entrance-a.jpg) | [Original](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/77bd732779c90ffa4fe20b5e7dd704f4fe1beeae/docs/verification/2428/web-courtyard.jpg) |
| #2428 Linux | [Original](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/77bd732779c90ffa4fe20b5e7dd704f4fe1beeae/docs/verification/2428/unreal-entrance-a.png) | [Original](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/77bd732779c90ffa4fe20b5e7dd704f4fe1beeae/docs/verification/2428/unreal-courtyard.png) |
| #2411 Windows, sparad karta | [Original](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/5cacdc2644621972eb494af9dbd865717b014e16/docs/verification/2411/windows-saved-map/unreal-entrance-a.png) | |

#2428 använde CPU/Vulkan/SM5 med FXAA, tre traditionella 1024-skuggkaskader och Lumen av. #2411:s 640 × 360-bild visar ett besläktat mönster med D3D12/SM6, tillfälligt avstängd Nanite och traditionella skuggor. En ordinarie Låg-körning utgick eftersom Låg fortfarande använder TSR och virtuella skuggkartor. Historiska helbilder har dessutom olika skuggor än dagens Hög. [Linuxprovet](https://github.com/solwation/lunden-3d-apartment/tree/77bd732779c90ffa4fe20b5e7dd704f4fe1beeae/docs/verification/2428) · [Windowsprovet](https://github.com/solwation/lunden-3d-apartment/tree/5cacdc2644621972eb494af9dbd865717b014e16/docs/verification/2411/windows-saved-map)

## Fogprovet

Båda mätfälten träffar gårdsmeshen `mesh_l0_xm2640_z3230_ym42` i `gard.glb`. I den ordinarie nivåns materialplats lästes `MI_LundenExposedPatioPaving` och huvudmaterialet `M_LundenTiled` tillbaka utan reservmaterial. Webbens sex plattor per texturled är 40 cm med nominellt 8 mm fog och halvförskjutna rader. Unreal-materialets punktvisa fogformel använder samma mått. Ett bildpixels UV-avtryck på ytan mättes till ungefär 27,8 × 10,5 mm vid entrén och 23,1 × 14,3 mm på gården.

En osparad materialkopia integrerade endast fogen över pixelavtrycket med UV-derivator. Plattmått, förband, färgvärden, ytråhet, texturer, belysning och geometri låg fast. Kopian användes bara på den bekräftade materialplatsen och originalet återställdes i samma session. En oberoende numerisk kontroll på 120 fotavtryck gav högst 0,00149 absolut integreringsfel. [Avläst material och renderläge](footprint/capture.json)

| Mått | Entré A | Gården |
| --- | ---: | ---: |
| Kompakta mörka residualpixlar, äldre Linux / äldre webb | 165 / 37 | 60 / 29 |
| Kompakta mörka residualpixlar, ordinarie Hög första / repetition | 47 / 47 | 18 / 18 |
| Kompakta mörka residualpixlar, A → B → A | 53 → 1 → 46 | 23 → 4 → 6 |
| Linjär luminans, plattans median minus fogens median, A → B → A | 0,1945 → 0,0833 → 0,2026 | 0,1182 → 0,1018 → 0,1516 |

Prickmåttet räknar 1–8 px stora sammanhängande mörka residualer mot lokal stödmedian i det låsta fältet, med 0,04 linjär Y som primär tröskel. Pixelrektanglarna [1035, 632, 1134, 693] och [607, 617, 639, 723] är fullbildskoordinater. Separata fog- och plattytemasker följer den faktiska meshens UV. På entrén minskade fogkontrasten 57–59 % mot standard respektive återställt material. På gården ändrades redan A-kontrollen från 23 till 6 residualpixlar, vilket lämnar bara två pixlar mellan B och återställt A. De förhandsvalda kontrollerna visade oförändrad median för plattfält och gräs i båda vyerna. Tegel ändrades som mest 0,000022 i median Y. [Historiska mätdata](metrics/2497-historical-metrics.json) · [Hög](metrics/2497-native-metrics.json) · [A/B/A](metrics/2497-footprint-metrics.json) · [Fog och kontroller](metrics/2497-footprint-controls.json)

## Underlag och kvarstående prov

Produktkällan var `aa397c704fbd5173e52f8f45ea959268de046419`, med officiell export från `2cde1d77` eftersom de mellanliggande ändringarna bara avsåg dokumentation. `gard.glb` hade SHA-256 `26a0ff53fba2266ace7e759e8e8b893636de2fb40a092c7e4f9f36d048aec46d`. Båda automationstesten slutade med exit 0. De 295 versionshanterade Unreal-paketen och 6 681 härledda filerna var byteidentiska före och efter. Båda tillfälliga materialpaketen saknades på disk efter provet. [Bild- och mätsummor](SHA256SUMS)

Nästa kausala jämförelse behöver de låsta kamerorna på den rapporterade Linux/Vulkan-profilen och upprepade standardbilder i båda vyerna. En eventuell materialändring behöver minska det synliga rastret där samtidigt som fogarnas kontrast och plattornas läsbarhet håller. Ärendet förblir öppet. Fönsterkanter i helbilderna kan granskas separat för #2498.
