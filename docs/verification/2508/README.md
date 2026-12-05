# Materialton i fruktskålsvyn (#2508)

Windows Unreal 5.8.4, D3D12/SM6, 640 × 360, spelets låsta exponering, efter full `sync-import.ps1` med importör 12
(mips på alla texturer, #2498) från main `36bf302f`. Webben i 1 440 × 810 (SwiftShader, Ultra), nedskalad. Fruktskålsvyn
och vardagsrumsvyn den 21 juni kl. 14, lampor av; vardagsrummet också kl. 22 med alla lampor. Fångsten är
`capture_lighting.py` med dess kaskadskuggor; en extra fruktskålsbild med spelets virtuella skuggkartor gav samma
toner (skillnad bara i skuggkanter). Kvoten är Unreals medelvärde av linjär RGB per kanal i utsnittet, delat med webbens.
Godkänt: 0,90–1,10 per kanal.

Efter omimporten är mattans linjer jämna och golvets plankstruktur tillbaka (mips). Gardinerna är gröngrå som på webben,
inte gula som i [#2447:s bild](https://github.com/solwation/lunden-3d-apartment/blob/fdcac7ff431b6f891cc3b67dd143d2d48ac7569f/docs/verification/2447/unreal-fruit-bowl.png).
Kvar var tre faktorer som kalibrerats i Linux diagnostiska profil (#2322): trä (1,34/1,27/1,15) och soffstomme
(1,30/1,22/1,04) gav bordet och soffan cirka 1,2 gånger webben på Windows, och gardinernas dagsljusförstärkning gjorde
dem för mörka och gula. Ändringen: trä (1,19/1,11/1,07), soffstomme (1,05/1,03/1,02), `DAY_GAIN` (22,6/20,85/19,0).
Fortfarande gissningar, nu mätta på Windows.

| Utsnitt (fruktskålsvyn) | Före | Efter |
| --- | --- | --- |
| Bordsskiva | 1,21 / 1,22 / 1,15 | **1,06 / 1,04 / 1,03** |
| Soffans schäslong | 1,21 / 1,16 / 1,01 | **0,96 / 0,96 / 0,97** |
| Soffsits | 1,26 / 1,21 / 1,04 | **0,99 / 0,99 / 1,00** |
| Gardin vänster | 0,87 / 0,84 / 0,77 | 0,92 / 0,90 / 0,86 |
| Gardin mitten | 0,79 / 0,79 / 0,77 | 0,85 / 0,86 / 0,86 |
| Gardin höger | 0,90 / 0,88 / 0,84 | 0,92 / 0,91 / 0,89 |

Andra användningar av samma nycklar (vardagsrumsvyn):

| Utsnitt | Dag före | Dag efter | Kväll före | Kväll efter |
| --- | --- | --- | --- | --- |
| Bordsskiva (trä) | 1,07 / 1,08 / 0,96 | **0,94 / 0,94 / 0,92** | 0,69 / 0,68 / 0,72 | 0,61 / 0,59 / 0,70 |
| Schäslong (soffstomme) | 1,19 / 1,14 / 0,98 | **0,94 / 0,94 / 0,95** | 1,28 / 1,37 / 1,46 | 0,94 / 1,07 / 1,37 |
| Gardin vänster | 0,81 / 0,78 / 0,66 | 0,88 / 0,86 / 0,78 | 0,80 / 0,79 / 0,59 | 0,82 / 0,81 / 0,66 |
| Gardin mitten | 0,84 / 0,82 / 0,74 | 0,95 / 0,94 / 0,90 | 0,97 / 0,93 / 0,68 | 1,01 / 0,99 / 0,79 |

Kvällens bordsskiva låg redan långt under webben (lampans ljusfläck) och sjunker med träfaktorn från 0,69 till 0,61.
Det är den enda försämringen; kvällens soffa och gardiner blev bättre. Vitrinskåpet, golvet och övriga föremål är
oförändrade (byggarna rör bara sina egna materialbarn).

Kvar utanför bandet, oförändrat av denna ändring: kuddarna 0,80–0,93, boken 0,87–0,93, krukorna 0,68–0,84, bladen
0,84–0,88, mattan 0,90–0,95 och fruktskålen (polerad koppartråd) 0,35–0,72 med mörkare tråd. De flesta okalibrerade
texturerade ytorna ligger 5–15 % under webben, vilket pekar på en gemensam ljusnivå inomhus snarare än enskilda material.
Gardinerna ligger kvar i det mönstret. Detaljåtergivningen (medelgradient) är 0,7–1,1 av webbens; webben renderas i
större upplösning och skalas ned, så måttet är bara vägledande.

![Fruktskålsvyn](fruit-bowl.jpg)

![Vardagsrummet kl. 14](living-room-day.jpg)

![Vardagsrummet kl. 22](living-room-evening.jpg)

[Fruktskålens mätvärden](fruit-bowl-scores.json) · [Vardagsrummets mätvärden](living-room-scores.json) ·
[Mätskript](score.py) · [Vardagsrumsmätning](lr.py) · [Bildmontage](mont3.py) · [Kameror](scene.json) ·
[Unreal-avläsning](capture-after.json)
