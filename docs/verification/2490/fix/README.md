# SKOGSGRÄNSEN-spegelns toning i Unreal (#2490)

Toningsnyckeln `std_ffffff_r15_m0_tex_t1655215ac2` (bara i zonen `l1007`) flyttas via en `instanceOverrides`-post till
den genererade mastern `M_LundenMirrorTint` (`gltf-mirror-tint`, kopia av Interchanges `M_Default`). Den behåller
toningens textur och geometri men ritas utan spekularitet: BaseColor = alfa × toning × lerp(tintNight, tintDay,
Daylight), Emissive = (1 − alfa) × reflektorfärgen × lerp(reflectNight, reflectDay, Daylight) × visningsförstärkningen.
Det motsvarar webbens bild: en svag, obelyst reflektorbild under en genomskinlig, belyst toning. Unreal ritar ingen
levande spegelbild här. Det är en avsiktlig avvikelse, eftersom webbens bild är mörk och nästan helt täckt av toningen.
Värdena är kalibrerade (*guess*) i [`material-map.json`](../../../../tools/unreal-engine/material-map.json).

## Prov

Ordinarie PIE-spelvy på `L_Lunden` i Windows (UE 5.8.4, D3D12, `-RenderOffScreen`), grafikprofil Hög (profil 3,
`r.ShadowQuality=5`, VSM 1, Nanite 1, TSR 4). Datum 21 juni 2026, klart väder, kl. 14.00 (`Daylight` 1, inga lampor)
och kl. 22.00 (`Daylight` 0,12, alla 21 skymningslampor tända). Kameran är den låsta trappkameran från
[../README.md](../README.md) (Unreal 215, 738, 162 cm, yaw −7°, pitch 8°, horisontell FOV 104,5°), 1440 × 810.
Fixturen [`test_mirror2490.py`](test_mirror2490.py) väntar tills spelets kamerahanterare står på den låsta kameran före
varje bild. Mätaren [`measure.py`](measure.py) projicerar pixlarna på toningens plan och ger linjär Rec.709-luminans i
samma övre och nedre fält som tidigare. Webboriginalen är de matchade [`web-day.jpg`](../web-day.jpg) och
[`web-evening.jpg`](../web-evening.jpg) från `f3e7e6b7`; webbens spegel har inte ändrats sedan dess.

Före-serien togs på `ec03b400` (main). Efter-serien togs efter `sync-import.ps1 -Zones l1007` med ändringen
(`LUNDEN_IMPORT_INSTANCE_OVERRIDES zone l1007: 1 imported instances changed`, `LUNDEN_CHECK_OK`).

## Resultat

| Fält, linjär luminans (median) | Webb | Unreal före (kvot) | Unreal efter (kvot) | P90 före → efter |
| --- | ---: | ---: | ---: | ---: |
| 14.00, övre fältet | 0,193 | 0,537 (2,78) | **0,211 (1,09)** | 0,589 → 0,215 |
| 14.00, nedre fältet | 0,203 | 0,378 (1,86) | **0,194 (0,95)** | 0,441 → 0,204 |
| 14.00, vägg (kontext) | 0,771 | 0,728 (0,94) | 0,728 (0,94) | |
| 22.00, övre fältet | 0,075 | 0,076 (1,01) | **0,075 (0,99)** | 0,087 → 0,076 |
| 22.00, nedre fältet | 0,072 | 0,054 (0,75) | **0,068 (0,94)** | 0,061 → 0,071 |
| 22.00, vägg (kontext) | 0,185 | 0,113 (0,61) | 0,113 (0,61) | |

Alla fyra spegelfält ligger nu inom 0,85–1,15 av webben (0,94–1,09). Den vita kupolglansen från Linux- och det
tidigare Windowsprovet syntes inte i före-serien på `ec03b400`: belysningen har ändrats sedan dess, och kvällens övre
P90 var 0,087 mot webbens 0,078. Däremot var spegeln 2,8 gånger för ljus upptill på dagen och 0,75 av webben nedtill på
kvällen. Efter ändringen saknar toningen spekularitet, så en lampglans kan inte heller komma tillbaka med senare
belysning. Medelfärgen i kvällens fält är nu sRGB (114, 65, 30) / (111, 61, 18) mot webbens (116, 65, 27) /
(117, 61, 17). På dagen är övre fältet fortfarande något gråare: (159, 118, 93) mot (166, 108, 69).

Kalibreringen gjordes med en minnesbunden kopia av samma master i fixturen (`LUNDEN_2490_SWEEP`), därefter byggdes
produktmastern om via `sync-import.ps1 -Zones l1007` och efter-serien togs med den sparade importen
(`LUNDEN_2490_PRODUCT=M_LundenMirrorTint`). Väggen runt spegeln är 0,94 av webben på dagen men 0,61 på kvällen. Det är
en separat skillnad i hela kvällsrummet, och den högre nattnivån i toningen kompenserar för den här spegeln.

Andra speglar: glasnyckeln `std_ffffff_r5_m10_e4a4a4a…` (LINDBYN, entréns och övre hallens NISSEDAL, badrummets
spegelskåp och ananasspegeln) är orörd; importen ändrade exakt en instans. Toningsnyckeln finns bara i `l1007`.
Besökslägenheterna i Hus A/B/C har ingen av nycklarna. Linux använder samma importkedja och material, men det är inte
verifierat direkt i Linux.

![Webb, Unreal före och efter, kl. 14.00 överst och 22.00 underst](comparison.png)

| | Före | Efter |
| --- | --- | --- |
| 14.00 | ![](before-day.png) | ![](after-day.png) |
| 22.00 | ![](before-evening.png) | ![](after-evening.png) |

[Mätvärden](measurements.json) · [Fångstkvitto före](capture-before.json) · [efter](capture-after.json)
