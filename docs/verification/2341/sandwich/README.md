# Flera brödskivor, tallriken, kaffets CupWhisky och korvarnas tallriksfält (#2341)

Play In Editor på `L_Lunden` i Unreal Editor 5.8 på Windows, renderat utanför skärmen (`-WithRhi -FixedFps 20`).
Källrevision: origin/main `5acb43f65` med ändringarna i den här leveransen. Webbens bilder togs med
`sandwich-web.cjs` från `result.json` (tallriken på samma plats och samma öga som i Unreal; brädans bild från webbens
egen bräda, som tidigare).

| | Unreal | Webben |
|---|---|---|
| Två skivor på brädan: den släta på plats 0, mackan på nästa | ![](unreal-two-slices-on-board.png) | ![](web-two-slices-on-board.png) |
| Mackan överskjuten på tallrikens mitt | ![](unreal-sandwich-on-plate.png) | ![](web-sandwich-on-plate.png) |

- `test_sandwich`: 53 kontroller godkända ([resultat](result.json)). Påsen mot skivan lägger en andra skiva på nästa
  lediga plats och den första ligger kvar; smör, ost, gurka och stekt ägg hamnar på den nya; brädan i handen bär båda
  skivorna och lager som inte finns förblir dolda; brädan mot tallriken skjuter över mackan till tallrikens mitt
  (plats 0 på brädan stannar) och tallriken blir använd; mackan tas från tallriken och fyra tuggor gör tallriken smutsig;
  den släta skivan tas från brädan (byts in) och läggs på tallrikens lediga mitt; efter omstart ligger den kvar där.
- `test_toaster` godkänt (skivan i brödrosten är fortfarande den som arbetas med).
- `test_coffee_kask`: 24 kontroller godkända ([resultat](coffee-kask-result.json)), med en ny kontroll: en tom
  `CupWhisky` (som i en kaffenivå byggd före whiskyn) får rätt längd igen. Loggen från körningen har 0 rader om
  `CupWhisky`; #2348-arbetarens körning med den gamla nivån hade 4 014.

- `test_sausages`: 42 kontroller godkända ([resultat](sausages-result.json)), med en ny kontroll: tomma `SPlate`,
  `SFrom` och `SHeat` (som i en korvnivå byggd före tallrikarna) fylls igen med -1/-1/0. `test_microwave_food` 20
  kontroller godkända ([resultat](microwave-food-result.json)). Loggen från den körningen har 0 rader om ogiltiga index i
  korvarnas fält; #2348-arbetarens körning med den gamla nivån hade 8 016.

Skillnader i bilderna: Unreal-mackan har det stekta ägget (testet lägger det), webbens har bara gurka; tallriken står
delvis över diskhoen i båda (testets placering). Unreal-brädan står där testet lade den, webbens vid sitt ställ.
Inte provat: handkontroll, delat rum, installerat bygge, E i stället för klick för att lägga ner (Unreal använder klicket).
