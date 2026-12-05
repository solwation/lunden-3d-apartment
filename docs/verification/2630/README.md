# Fotbollsplanens linjer och målnät på avstånd, #2630

Webben ritar målnäten som GL-linjer (`football-nets`, `LineSegments`), en skärmpixel breda på alla avstånd. Exporten gör
varje tråd till ett 6 mm fyrsidigt rör (`export-campus.js`). Från sidlinjen är röret en tiondels pixel brett, så det bortre
nätet nästan försvann i Unreal. Nanite av (`r.Nanite 0` eller nätet på rasterbanan) ändrade inget.

Rättning: nätets nyckel `std_c6ccc8_r82_m0` (bara campus) får via `instanceOverrides` den genererade mastern
`M_LundenScreenStrand`, en kopia av Interchanges `M_Default` vars World Position Offset flyttar varje hörn utåt längs normalen
tills rörets radie är 0,28 skärmpixlar. Den blir aldrig mindre än rörets egna 3 mm, så näten är oförändrade på nära håll.
Nätet kastar ingen skugga.

![Låst fotbollsvy: webb, Unreal före och efter, utsnitt](football-far.png)

![Hela vyn](football-full.jpg)

![Närmaste målet, Unreal före och efter](goal-near.png)

## Prov

Windows UE 5.8.4, D3D12 SM6, Hög (TSR, Nanite, VSM), den låsta kameran `campus-football` ur
`tools/unreal-engine/tests/campus-views.json` (webbens x −252, z −10, yaw 42°, pitch −3°) den 21 juni 2026 kl. 14,
1440 × 810, skalad till webbreferensens 960 × 540 från #2603 (`1d030819`). Mätskript: [netcov.py](fixture/netcov.py)
och [cover.py](fixture/cover.py).

| Låst vy, mot webben | Webb | Före | Efter | Efter / webb |
| --- | ---: | ---: | ---: | ---: |
| Bortre målnätet, kontrast i målöppningen | 15,19 | 11,65 | 15,51 | 1,02 |
| Mittcirkeln, linjernas ljusöverskott | 3,575 | 3,399 | 3,399 | 0,95 |
| Bortre linjer, ljusöverskott | 1,686 | 1,654 | 1,652 | 0,98 |
| Nära linjer, ljusöverskott | 0,409 | 0,251 | 0,251 | 0,61 (oförändrat) |

Breddprov i minnet med samma graf gav nätkontrasten 14,72 vid 0,28 px, 17,52 vid 0,4 px och 21,73 vid 0,55 px (webben 15,19).
Därför valdes 0,28. Det sparade materialet byggdes i den vanliga importkedjan (`import_world.py --zones campus`:
`LUNDEN_MATERIAL …/M_LundenScreenStrand: updated`, `LUNDEN_IMPORT_INSTANCE_OVERRIDES zone campus: 1 overridden instances`,
`LUNDEN_IMPORT_OK`), och spelbilden efter togs från det sparade läget.

**Linjerna.** De 7 cm breda planlinjerna ligger 2,5 cm över gräset. Ett prov där hela planmeshen lyftes 5 cm lämnade
mittcirkelns luckor oförändrade, så det är täckning och inte djup. Webben kantutjämnar linjerna till en svag sammanhängande
linje. Unreal visar dem streckade, men summerad ljushet ligger redan inom 0,85–1,15 av webben. Någon linjeändring
gjordes inte.

## Kvar

- **Bortre planlinjer:** de ser fortfarande streckade ut, fast summan stämmer. Nästa steg är att exportera remsans tvärriktning (till exempel i en UV-kanal) och vidga linjen till ungefär en pixel med samma WPO-teknik. Det ändrar exporten och ingår inte här.
- **Nära linjer:** ljusöverskottet är 0,61 av webben, både före och efter. Skillnaden ligger i ljus och färg på nära håll, inte i avstånd.
- **Närmaste nätet:** det har fler synliga trådar än före men är fortfarande delvis avbrutet på 7–8 m. En större bredd gör det bortre nätet för starkt (0,4 px gav 1,15).

Fixtur: [test_football_lines_trial.py](fixture/test_football_lines_trial.py) med [2630-trial.ps1](fixture/2630-trial.ps1) och kameralåset
[2630-lock.json](fixture/2630-lock.json). Kvitton: [native/capture-trial.json](native/capture-trial.json) och
[native/capture-after.json](native/capture-after.json). Originalbilder finns i [native/](native/). Lyftprovet och provet med Nanite av
gjordes med tidigare varianter av samma fixtur.
