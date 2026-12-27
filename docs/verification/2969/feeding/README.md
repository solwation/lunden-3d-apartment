# #2969: fiskar som matas med en knäckt blåmussla och skräms av ett simtag

Unreal-bilderna är tagna av `tools/unreal-engine/tests/test_river_fish_feed.py` (vanlig PIE med `-WithRhi -FixedFps 20` på
L_Lunden, juni kl. 14, klart väder). Simmaren går ut i ån vid referenssträckan, dyker vid musselklungan (spot 155), tar en
mussla och knäcker den med tre slag, kommer upp och håller still. Bilderna tas under ytan (Vänster Ctrl), som på webben, där
dykaren ser hela fisken. Webbilderna är tagna av `tools/unreal-engine/tests/fish-feed-web.cjs` (den riktiga webbsidan, samma
klunga, klocka och väder, webbens egna `Mussels` och `RiverFish`).

Båda versionerna lockar samma fisk, nummer 12, från drygt 40 m bort. Den kommer till handen på drygt 10 s.

| Webb | Unreal | Vad bilden visar |
|---|---|---|
| ![](web-lured.png) | ![](unreal-lured.png) | Lockad: fisken simmar mot den knäckta musslan i handen. |
| ![](web-eating.png) | ![](unreal-eating.png) | Den tar musslan, som försvinner ur handen. Poängen ökar med 6 (`fishFeeds`) och hjärtan stiger. |
| ![](web-fled.png) | ![](unreal-fled.png) | Nästa lockade fisk skräms av ett simtag med W och pilar iväg, bort ur sikte. |

## Kontrollerat i PIE (alla gröna)

- Kontraktets tal finns på flodfiskets station (`fish-feed-contract.json`: radie 120 m och väntan 2 s). Simmaren rapporteras till
  samordnaren.
- Den knäckta musslan i handen är bete. Efter `wait` s utan simtag lockas den närmaste fria fisken, som lämnar sin delade plats.
- Fisken närmar sig hela vägen, från 44 m till under en halv meter, och tar musslan. Musslan är då borta ur handen och tillbaka i
  förrådet, `FeedFed` +1 och hjärtana spricker ut. Fisken äter vid handen, med nosen vid musslan, och glider sedan hem igen
  efter `eat` + `back` s.
- Med en andra knäckt mussla lockas en ny fisk. Att dyka är inget simtag, så den förblir lockad. W skrämmer den: den flyr,
  är inte lockad längre, pilar från 6,1 m till 10,9 m bort och är efter `calm` + `back` s den delade fisken igen
  (ingen förskjutning).
- Ett simtag inom `scare` m (2,4 m) skrämmer också en fri fisk.
- Matningen räknas i statistiken (`fishFeeds`, raden "Matade fiskar" som på webben, från 0 till 1).

Fullständiga värden: [unreal-result.json](unreal-result.json), [web-fish-feed.json](web-fish-feed.json).

## Skillnader som syns

- Under ytan är Unreal brunare och mörkare än webbens gröna tvätt. Dykvyn ligger i HDR före tonmappningen (#2706, avsiktligt
  enligt #2952). Fiskarna blir mörkare och bleknar med vattnet de ses genom (#2664, avsiktligt).
- I Unreal är hjärtana redan på väg upp ur bilden när den tas, eftersom kameran tittar på fisken vid botten.
- Partiklarna under ytan (ljusa bubblor och mörkt slam) syns på webben men inte i dessa Unreal-bilder: de kom i nästa del av
  #2969, se [drift](../drift/README.md).
- Redigerarens förhandsvisning visar sina egna rutor runt spelbilden och en varning om två riktade ljus. Det är redigeraren,
  inte spelet.
