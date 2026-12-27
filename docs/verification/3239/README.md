# #3239: tomtens levande figur i Unreal

Tomtens andning, blickar, vinkning, klunkar och rodnad, sömnens lutning och nickar, samt pratbubblan över huvudet
(`src/santa.js`, `src/santalife.js`, `src/greet.js`), portade till Unreal (`santa_life.py`, `build_santa.py`,
`export-santa.js`). Kört på OLW-B-W11 2026-12-27 mot `/Game/Lunden/Maps/L_Lunden`, export från CI
(`unreal-export-ab8ca655e2de502a`, 3c69926d9) med zonen `santa` från den lokala exporten av den här ändringen.

Varje bild: webben till vänster, Unreal till höger, samma kamerapunkt som `tests/test_santa.py` (`SOFA`, `GREET`).

| Bild | Visar |
|---|---|
| `pair3239-sitting.jpg` | 15:30, mellan två klunkar: huvudet vänt mot tv:n, glaset i knät |
| `pair3239-sip.jpg` | mitt i en klunk: högerarmen för glaset till munnen |
| `pair3239-greeting.jpg` | 0,6 s in i en hälsning: vänsterarmen vinkar, huvudet mot besökaren, orden i en vit bubbla |
| `pair3239-sleeping.jpg` | 18:00: lutad bakåt i soffhörnet, huvudet hänger mot nästa nick, glaset undanlagt |

Webbens bilder: `santa-motion-web.cjs` (siffror i `web-santa-motion.json`). Unreal: `tests/test_santa_motion.py`
(`-WithRhi -FixedFps 20`, dolt), `unreal-result.json`: 11/11 kontroller gröna:

- andningen följer webbens `breathing(t)` vid samma T (största avvikelse 0), inom vila + amplitud;
- huvudet mot tv:n: yaw −0,079 / pitch 0,118 mot webbens formel −0,129 / 0,116 på samma punkt i torsons ram (inom driften 0,05);
- en klunk: armen till −2,34 rad, glaset 43 cm upp, klunken räknas en gång, kinderna ett steg rödare (`Blush` = webbens lerp);
- hälsningen: vänsterarmen −2,35 rad och vinkar, huvudet mot besökaren (yaw 0,019 mot 0), bubblan 42 cm över huvudet med "HO HO HO"/"God jul", borta efter hälsningen;
- sovande: torson −0,285 / −0,17 rad (webben −0,3 ± 0,015 / −0,17), huvudet sjunker 0,34 → 0,54 och rycker upp, glaset gömt;
- omstart sovande: kvällens klunkar finns kvar (`l1007.santa.sips`).

Dessutom gröna med den nya figuren: `test_santa.py` (`-FixedFps 20`, 36 kontroller, besökets alla tider, hälsning,
gåva, tv-lås, omstarter) och `test_santa_life.py` (`-WithSound`, 13 kontroller, soffan, skrattet, gåvorna över omstart).

Medvetna skillnader: webbens bubbla tonar ut sina sista 0,4 s, spelets försvinner när hälsningen är slut; bubblan är ett
kort i världen (som Olofs), inte en skärmbubbla. Ljusnivån i rummet skiljer sig som i tidigare jämförelser (#3095).

## Gåvan i handen, E via handen och sen anslutning

| Bild | Visar |
|---|---|
| `unreal3239-gift-in-hand.jpg` | gåvan i handen direkt efter hälsningen: en av handens bärsaker, i plats F1 av de fem |
| `unreal3239-late-join.jpg` | ett nytt spel startat enbart från den sent anslutnas klockpaket: tomten sover, tv:n låst |

- `test_santa.py` (`-FixedFps 20`): 38/38. Nya: `gift_in_hand_place` (gåvan är `BPC_LundenHand`s sak `santa-gift-0`,
  `Held` och aktiv plats av fem) och `e_through_hand` (E räknas i handens `ClaimUses` på tomtens markör, tomten läser
  inte E själv). Öppna (E), lägg ner (vänsterklick, handens `Release`), ta upp (E, handens `TryTake`) och upptagen hand går
  via handen.
- `test_santa_life.py` (`-WithSound`): 13/13, gåvorna tillbaka efter omstart genom handens egen sparning.
- `test_santa_motion.py`: 12/12 med `late_join`: `unreal/Launcher.Tests/SantaLateJoinTests.cs` (Linux `dotnet`,
  10.0.116) kopplar två riktiga `PlayerRoom` 1,5 s isär till ett rum vars välkomnande bär rummets klocka (julafton 18:00);
  båda läser samma civila tid (inom 250 ms), i tomtens sovtimmar, och den senares paket (`late-join.csv`) startar spelet:
  tillstånd 2, 18:03, tv:n låst, glaset undanlagt. Två riktiga spelklienter går inte att köra på utvecklingsdatorn (Smart
  App Control stoppar de lokalt byggda launcher-DLL:erna i Windows), så launcherdelen körs i Linux och spelet i PIE.
- Testernas tangenttryck släpps nu direkt (som `test_use_once.py`): en konsoltangent som hölls över flera bildrutor nådde
  handens användning flera gånger, så en gåva som lagts ner togs genast upp igen. Tomten handlar ändå bara en gång per
  tryck (`SETTLE`).
