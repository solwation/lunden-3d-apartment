# Trapphusväggarnas målarstruktur och slitageband i Unreal (#2521)

Webbens fragmentsteg i `src/stairdaylight.js` följer nu med i Unreal. Det består av målarkorn, ett slitageband på
handhöjd över varje våning och polerade fläckar på golv och trappsteg. Exporten skriver webbens egen seedade
64²-textur (`detailTexture()`, kontrollerad byte för byte mot exportens PNG) och siffrorna i `STAIR_DAYLIGHT`. Den
skriver också varje trapphus egna våningshöjder: L −3/0/3,25/6,4, och för A, B och C sina tre egna listor.
`M_LundenStairwellDaylight` provar texturen i webbens meter med samma väggmask och samma konstanter.

Kamerorna är #2436:s skyltvyer i Hus A, B, C och L, 15 november 2026 kl. 14 (dag) och kl. 22 med lamporna tända
(kväll). Upplösningen är 1 440 × 810. Webben är tagen med `capture-web-views.cjs` (Ultra, SwiftShader). Unreal är
tagen i PIE med `capture_flat_signs.py` på Windows UE 5.8.4 (D3D12, `-RenderOffScreen`), före och efter en full
`sync-import.ps1` (importer v12) med den nya exporten.

![Webb, Unreal före och efter, dag och kväll](par.jpg)

Utsnitten är #2436:s `wall` (ovanför bandet) och `wall-low` (i bandet). Luminansen är linjär och anges som kvot mot
webben. Kornet är standardavvikelsen för sRGB-luma inom utsnittet.

| Utsnitt | Unreal före ÷ webb | Unreal efter ÷ webb | Korn webb / före / efter |
| --- | ---: | ---: | --- |
| A vägg dag | 0,972 | 0,975 | 0,67 / 0,00 / 0,75 |
| A band dag | 1,005 | 0,973 | 1,94 / 0,00 / 2,10 |
| B vägg dag | 0,973 | 0,975 | 0,68 / 0,02 / 0,74 |
| B band dag | 1,004 | 0,974 | 1,81 / 0,02 / 1,95 |
| C vägg dag | 0,950 | 0,953 | 0,59 / 0,02 / 0,74 |
| C band dag | 0,974 | 0,945 | 1,48 / 0,02 / 2,01 |
| L vägg dag | 0,962 | 0,960 | 0,52 / 0,62 / 0,90 |
| L band dag | 0,970 | 0,958 | 1,04 / 0,05 / 1,41 |
| A–C vägg kväll | 0,983–0,984 | 0,976–0,977 | 0,73–0,74 / 0–0,14 / 1,00–1,01 |
| A–C band kväll | 1,019–1,021 | 0,969–0,970 | 2,01–2,16 / 0,01–0,07 / 2,46–2,60 |
| L vägg / band kväll | 0,984 / 0,999 | 0,976 / 0,974 | 0,75 / 2,01 → 1,02 / 2,43 |

Alla efter-värden ligger inom 0,90–1,10. Bandet gör väggen 3 % mörkare än ytan ovanför i både webben och Unreal
(Hus A dag: 0,967 respektive 0,965). Webbens bilder är JPEG, och komprimeringen jämnar ut en del av det fina kornet.

![Hus A, bandet 1:1 och med förstärkt kontrast](korn-hus-a.png)

Avvikelse (beslut, går att ändra): webben stänger av detaljen på sin lägsta kvalitetsnivå och på telefoner.
Unreal ritar den på alla `graphics.quality`-nivåer, eftersom kostnaden är två texturläsningar per trapphuspixel.
Bara standardnivån är fotograferad.

[Mätning](crop-stats.json) · [Mätskript](measure.py) · [Kameror](views.json) · [Unreal-fångst](unreal-capture.json)
