# Gårdsgångarnas fogar i Unreal (#2497)

**Orsak.** `M_LundenTiled` punktsamplade plattornas 8 mm fog (`TILED_GRID`, en smoothstep i UV) utan något filter.
Ett bildpixels fotavtryck på gångarna är 1–3 cm, så fogen träffades bara av en del av pixlarna. Utan temporal
kantutjämning (FXAA, #2428:s Linuxprofil) blev det ett regelbundet raster av mörka prickar och streck. Med TSR blev
fogarna i stället sammanhängande men för mörka och lätt hackiga. Webben ritar fogen som 1 px i en 160 px/m-duk
(`src/patio.js` pavingTexture: max(1, round(0,008 × 160))) och mipmappar den. Skuggsampling, normalkarta och TSR är
inte orsaken: rastret försvinner med oförändrad skugga, belysning och bildprofil när bara fogen filtreras.

**Ändring.** En ny parameter `FilterJoint` i `M_LundenTiled` kör tegelns befintliga fotavtrycksfilter (`BRICK_FILTER`,
#2393/#2428) även för plattor, utan tegelns AO. `MI_LundenExposedPatioPaving` får `FilterJoint` 1 och `Joint` =
`TexelBlur` = 1/160 m, alltså webbdukens ritade fog. Plattmåttet 40 cm, förbandet, färgerna och geometrin är
oförändrade. Instansen används av gårdens gångar och av L1007:s och Hus L:s uteplatser och terrass.

## Prov

Ordinarie dolt PIE-spel i Windows (UE 5.8.4, D3D12, `-RenderOffScreen`), grafikprofil Hög (VSM, Nanite, TSR).
Datum 21 juni 2026 kl. 14, klart väder, lampor av. Kamerorna är #2428:s entré A och gården samt en tredje vy över
L1007:s uteplats (webb x 2,3, z 16,4, ögonhöjd 1,62 m, riktning 0°, lutning −30°). Varje vy fångades i tre bilder
med olika TSR-jitter. En andra serie körde samma vyer med `r.AntiAliasingMethod 1` (FXAA), som i Linuxprofilen.
Fixturen är [`test_paving2497.py`](test_paving2497.py) och mätaren [`measure.py`](measure.py). Webbreferenserna togs
färskt på `42e9b6ab` med samma kameror (desktop Ultra, fryst klocka).

Mätvärden per rektangel, med medelvärde över tre bilder:

- **dots:** kompakta mörka residualer, 1–8 px och minst 0,04 under en lokal 9 × 9-median.
- **ink/face:** fogarnas integrerade mörkhet relativt plattans median, jämförd med webben.

Webben har egen betongspräckling, så webbens dots-värde är bara en referens för spräcklingen.

## Resultat

Medelvärden över tre bilder per vy. Före = `42e9b6ab`, efter = sparad `M_LundenTiled` och
`MI_LundenExposedPatioPaving` (`build_materials.py`, `--check` gav `LUNDEN_MATERIALS_CHECK_OK 69 materials`). FXAA före togs
i samma körning som provsvepet, med standardinstansen på den ombyggda mastern (`FilterJoint` 0, samma kodväg som före).

| Rektangel | Mått | TSR före | TSR efter | FXAA före | FXAA efter |
| --- | --- | ---: | ---: | ---: | ---: |
| Entré A, mitt | dots | 133 | 201 | 451 | 61 |
| Entré A, mitt | ink/face mot webb | 1,77 | **1,00** | 1,48 | **1,03** |
| Entré A, nära | dots | 5 | 5 | 76 | 5 |
| Entré A, nära | ink/face mot webb | 1,77 | **1,14** | 1,65 | **1,15** |
| Gården | dots | 8 | 52 | 200 | 1 |
| Gården | ink/face mot webb | 1,92 | **1,14** | 1,47 | **1,19** |
| Uteplatsen, nära | ink/face mot webb | 1,23 | **0,92** | 1,25 | **0,92** |
| Uteplatsen, längre bort | ink/face mot webb | 0,93 | **0,56** | 1,07 | **0,58** |

Med FXAA (Linuxprofilens kantutjämning) återskapas rastret från #2428 på Windows: 451, 76 och 200 kompakta prickpixlar.
Efter ändringen är det 61, 5 och 1, och fogarna är sammanhängande linjer. Med TSR var rastret redan svagt. Där ökar
dots-måttet något efter ändringen, eftersom de ljusare fogarna ligger närmare tröskeln 0,04. Bilderna visar inga prickar.
Fogarnas integrerade kontrast ligger inom 0,85–1,15 av webben i fyra av fem TSR-fält och med FXAA på 1,03–1,19.
Undantaget är uteplatsens bortre fält, där filtret ger för svaga fogar (0,56 mot webbens 1-px-linjer med anisotropisk
filtrering). Plattornas median ändrades inte (entré 0,434 → 0,428, gården 0,424 → 0,424, uteplatsen 0,832 → 0,832).

Linux använder samma material via samma tillgångar, men det är inte kört direkt i Linux.

Andra synliga skillnader i bilderna, inte del av detta ärende: gårdens och entréns gångar är grå (Y 0,43) där webben
visar ljusa, varmt solbelysta plattor (Y 0,78). Uteplatsens plattor har nästan samma ljusnivå som webben. Gården har
dessutom en stor trädskugga över gången som saknas i webbens bild.

![Webb, Unreal före och efter: entré A och gården med TSR och FXAA, sedan uteplatsen](comparison.png)

Originalbilder: [webb entré](web-entrance-a.jpg) · [före](before-entrance-a.png) · [efter](after-entrance-a.png) ·
[FXAA före](before-fxaa-entrance-a.png) · [FXAA efter](after-fxaa-entrance-a.png) · [webb gård](web-courtyard.jpg) ·
[före](before-courtyard.png) · [efter](after-courtyard.png) · [FXAA före](before-fxaa-courtyard.png) ·
[FXAA efter](after-fxaa-courtyard.png) · [webb uteplats](web-patio-paving.jpg) · [före](before-patio-paving.png) ·
[efter](after-patio-paving.png). Fångstkvitton: [före](capture-before.json), [efter](capture-after.json),
[FXAA-svep](capture-fxaa.json), [FXAA efter](capture-after-fxaa.json).
