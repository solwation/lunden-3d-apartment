# #2706: dykning och luftmätare i Höje å

Unreal-bilderna är tagna av `tools/unreal-engine/tests/test_river_dive.py` (vanlig PIE med `-WithRhi` på L_Lunden, revision
`260b1b7` + ändringarna i denna gren, juni kl. 14, klart väder). Vägen går med vanliga Windows-kontroller: W från norra
stranden ut i ån till mitten, Vänster Ctrl hålls ned till bottengränsen, W uppströms och nedströms under ytan, Ctrl släpps,
och W upp på stranden igen. Webbilderna är tagna av `tools/unreal-engine/tests/dive-web.cjs` (den riktiga webbsidan,
spelaren i vattnet vid x 40,5, z 120,8, `player.crouch` för dyket, samma klocka och väder), med HUD:en synlig.

| Webb | Unreal | Vad bilden visar |
|---|---|---|
| ![](web-surface.jpg) | ![](unreal-surface.jpg) | Vid ytan uppströms: ögat 12 cm över vattnet, ingen mätare. |
| ![](web-under.jpg) | ![](unreal-under.jpg) | Nere vid botten: grumligt vatten, mörkare kant och luftmätaren högst upp i mitten. |
| ![](web-air-warning.jpg) | ![](unreal-air-warning.jpg) | Varningen (luft 5–6 s kvar): röd mätare och mörka kanter som drar ihop sig. |
| ![](web-surfaced.jpg) | ![](unreal-surfaced.jpg) | Tillbaka vid ytan: luften fylls på och mätaren syns tills den är full. |

Webbens mätare för sig: ![](web-under-meter.jpg) ![](web-air-warning-meter.jpg) ![](web-surfaced-meter.jpg)

## Uppmätt (PIE) mot webbens kod (`dive-contract.json`)

| Storhet | Webb | Unreal |
|---|---|---|
| Dykfart ned / upp | 130 cm/s (`SWIM.dive.rate`) | 130,0 / 130,0 cm/s |
| Djupgräns | ögat 0,4 m över botten (`diveMax`); vid mitten 1,52 m (bottnen 1,80 m under ytan, kontraktets mittlinje) | 1,42 m (bottnen 1,70 m under ytan, spårad i platsens kollision); webbsidans egen mätning nära samma ställe: 1,23–1,25 m (bottnen 1,51–1,53 m) |
| Ögat vid ytan | 12 cm ± 1,5 cm guppning | 11,8 cm |
| Luft, still under ytan | 1 s/s | 1,000 s/s |
| Luft, simtag nedströms | 1,6 s/s | 1,600 s/s |
| Luft, simtag rakt uppströms | 2,4 s/s | 2,400 s/s |
| Varning (`airWarning`) | 1 − luft / (takt × 10) | 0,475 vid 5,25 s luft och takt 1 (formeln ger 0,475) |
| Återhämtning vid ytan | 15 s/s | 15,0 s/s |
| Mätaren | syns under ytan och tills luften är full | likadant (kontrolleras i testet) |

Fullständiga värden: [unreal-result.json](unreal-result.json), [web-dive.json](web-dive.json).

## Skillnader som syns

- Undervattensvyn i Unreal är ett efterbehandlingsmaterial i HDR-scenen före tonmappningen (#2952), i dimmans egen färg ×
  webbens ton, så bottnen nära ögat är tydligare och mer brun i solljuset än i webbens grönare platta tvätt. Avsiktligt.
- Mätaren visar "Luft" i stället för webbens 🫧-tecken (Unreals typsnitt saknar det) och är mindre i redigerarens
  förhandsvisning (skalad efter fönstret).
- Bottendjupet skiljer sig några decimeter mellan webbens ritade botten och Unreals kollision på samma ställe; gränsen
  räknas i båda fallen från bottnen under simmaren.
- Ej överfört (öppet): varningens skakning, hjärtslag, bubblor, dämpat ljud och flämtning, simtaget med Mellanslag,
  partiklarna under ytan och andra spelares simpositioner (#2707). Att få slut på luft hjälper i Unreal upp simmaren på
  närmaste strand med full luft, eftersom Unreal ännu saknar webbens död genom fall.
- Den gula texten "Multiple directional lights…" och den röda om videominne är redigerarens egna meddelanden i PIE,
  inte en del av spelet.
