# #2969: ljusa bubblor och mörkt slam som driver under ytan

Unreal-bilderna är tagna av `tools/unreal-engine/tests/test_river_drift_under.py` (vanlig PIE med `-WithRhi -FixedFps 20` på
L_Lunden, juni kl. 14, klart väder). Simmaren går ut i ån vid referenssträckan och dyker med Vänster Ctrl vid musselklungan
(spot 155). Där tittar den nedströms, lite nedåt. Webbilden är tagen av `tools/unreal-engine/tests/fish-feed-web.cjs`
(`web-drift`) på samma plats, med samma klocka och väder.

| Webb | Unreal | Vad bilden visar |
|---|---|---|
| ![](web-drift.png) | ![](unreal-drift.png) | Under ytan: små ljusa bubblor och mörkare slamkorn i vattnet runt dykaren. |
| | ![](unreal-drift-off.png) | Samma pausade bild utan partiklarna, som jämförelse. |
| | ![](unreal-drift-later.png) | 2 s senare har partiklarna drivit vidare med strömmen. |

## Kontrollerat i PIE

- Vid ytan ritas inga partiklar.
- Under ytan ritas komponenten `Drift` med alla 220 instanser vid ögat. Materialet får kedjans ram där: ögats station längs
  flödet, flödets riktning nedströms, vattenlinjen över ögat och den våta halvbredden.
- Samma pausade bild med och utan partiklarna skiljer sig, och 2 s senare ligger partiklarna mest på andra ställen, alltså
  driver de.
- Uppe vid ytan igen är de dolda.

Fullständiga värden: [unreal-result.json](unreal-result.json).

## Skillnader som syns

- Under ytan är Unreal brunare och mörkare än webbens gröna tvätt. Dykvyn ligger i HDR före tonmappningen (#2706, avsiktligt
  enligt #2952).
- Kameran står inte exakt likadant, så vyerna skiljer sig något.
- Partiklarnas mjuka kant är ditrerad i Unreal och blandad på webben. I Unreal har de därför ett eget djup, så dykvyns dimma
  tonar bort dem efter sitt eget avstånd, som på webben.
- Partiklarnas fönster följer kedjans raka bit vid ögat, inte webbens utjämnade mittlinje. De styr inte runt brostöden och
  tonar inte ut vid åns ändar. Det är beskrivet i `docs/development/unreal.md`.
- Redigerarens förhandsvisning visar sina egna rutor runt spelbilden och en varning om två riktade ljus. Det är redigeraren,
  inte spelet.
