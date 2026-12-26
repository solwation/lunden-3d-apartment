# #3233: spindeldräktens armar

Bildpar webb/Unreal från samma öga (`result.json` `poses`), armarna i samma läge.

| Vy | Webben | Unreal (PIE) |
|---|---|---|
| Nätskjutarhanden direkt efter ett skott i Sovrum 2 | `web-suit-web-hand.jpg` | `unreal-suit-web-hand.jpg` |
| Båda händerna på fasaden under klättring uppåt | `web-suit-climb-hands.jpg` | `unreal-suit-climb-hands.jpg` |
| Svingning: höger hand mot fästpunkten, vänster öppen bredvid | `web-swing.jpg` | `unreal-swing.jpg` |

- Webbens bilder: `web-shots.cjs` (dräkten på, `hand.suit` matad direkt som `feedHand`).
- Unreals bilder: `test_spider_suit` (`-WithRhi -FixedFps 20`), beskurna till spelvyn.
- Klätterfasen skiljer sig mellan bilderna (webben matas med en fast fart, Unreal klättrar på riktigt), så händerna
  står på olika ställen i rörelsen.

Kontroller:
- `tests/hand-contract.test.mjs`: Blueprintens algoritm mot webbens levande `Hand` (skott, rekyl, stilla klättring,
  uppåt, åt sidan, svingning). 11 av 11 gröna.
- `test_spider_suit`: färgerna (röda handskar utan veck och glöd, blå ärmar, ingen ring), nätposen och att den tar
  slut, båda händerna på väggen i rörelse och närmare ögat, svinghänderna, och den egna looken efter att dräkten lagts ner.
- `test_hand_motions`: de andra handrörelserna oförändrade.

Avsiktlig skillnad: webben ritar armarna utan djuptest på väggen; Unreal ritar dem skalade mot ögat (`near` 0,5) med
närklippplanet skalat lika mycket.
