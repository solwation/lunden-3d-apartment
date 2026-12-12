# #2710: Julafton i Unreal – tomten, julklapparna och Kalle Anka

Webbrevision: `8ffc30017` (`origin/main`; `src/santa*.js` och `src/santatv*.js` är oförändrade sedan kontraktet skrevs,
`santa-contract.mjs --check` är grön). Unreal: UE 5.8.4-58902052, editorns PIE (`-WithRhi`, D3D11, den tysta mixern) på
OLW-B-W11, vanliga `/Game/Lunden/Maps/L_Lunden`, via Sky-klockan med #2349:s världstidsankare (`-LundenPlayersBridge=`
med en egen katalog). Unreal-bilderna är beskurna till spelvyn ur editorns fönster.

## Bilder (webb till vänster, Unreal till höger; samma lokala tid)

| | Webb | Unreal |
|---|---|---|
| 14:59:50, innan han kommer: soffan tom | ![](web-before.jpg) | ![](unreal-before.jpg) |
| 15:30, tomten sitter i soffan | ![](web-sitting.jpg) | ![](unreal-sitting.jpg) |
| 15:30, tv:n är hans: Kalle Anka | ![](web-programme.jpg) | ![](unreal-programme.jpg) |
| E på honom: "HO HO HO" / "God jul" | ![](web-greeting.jpg) | ![](unreal-greeting.jpg) |
| Julklappen i handen | ![](web-gift.jpg) | ![](unreal-gift.jpg) |
| Öppnad: leksaken ("Du fick …!") | ![](web-opened.jpg) | ![](unreal-opened.jpg) |
| 18:00, han sover, "Zzzzz" | ![](web-sleeping.jpg) | ![](unreal-sleeping.jpg) |
| 21:00:05, han har gått, tv:n tillbaka | ![](web-after.jpg) | ![](unreal-after.jpg) |

Webbilderna kommer från `tools/unreal-engine/tests/santa-web.cjs` (sidans egen DayCycle), med `web-santa.json` för
tillstånd, gåva och prompt i varje bild. Unreal-bilderna och kontrollerna kommer från `tools/unreal-engine/tests/test_santa.py`
(`unreal-result.json`).

## Kontroller

- `node tools/unreal-engine/santa-contract.mjs --check` och `node --test tools/unreal-engine/tests/santa-contract.test.mjs`: 4/4.
- `build_santa.py --check`: `LUNDEN_SANTA_OK check`.
- `test_santa.py` (PIE `-WithRhi`, tysta mixern), `unreal-result.json`: 27/27 kontroller gröna:
  - **Klockan:** tillståndet är detsamma som webbens `santaState` kl. 14:59:50 (borta), 15:00:05 och 15:30 (sitter),
    18:00 (sover), 21:00:05 (borta), 25 december 15:30 och 23 december 15:30 (borta). Hoppen fram och tillbaka går via
    världstidsankaret.
  - **Tv:n:** när han kommer slås vardagsrums-tv:n på och låses (att slå av den ångras: `Refusals` 1); utan launchern
    står "Kalle Anka kunde inte laddas. Kontrollera anslutningen." under skärmen. När han går släcks den och texten
    försvinner. Med den kontrollerade CinemaBridge-bilden visas klippets bild och titel ("Kalle Anka – Toy Tinkers (testbild)").
  - **Hälsningen:** "Hälsa på tomten · E" under siktet, E ger "HO HO HO" eller "God jul" över hans huvud, skrattet en gång
    vid 0,8 s kvar, sedan en inslagen julklapp i handen (43 cm framför ögat). E sätter dig inte i soffan bakom honom
    (kameran flyttas 0 cm; hans soffplats är upptagen).
  - **Julklappen:** E öppnar den ("Du fick kristallen!"), klick lägger ner den (på soffbordet, 48 cm upp), E tar upp den
    igen; en ny hälsning med full hand ger "Lägg ifrån dig det du håller först" och ingen ny gåva. Efter besöket ligger
    den kvar där den lades, och hans soffplats är ledig igen.
  - **Omstart:** spelet startat om kl. 18:00 visar honom sovande med tv:n låst direkt (sen anslutning); startat den
    25 december är han borta och tv:n av.
  - **Dekor:** granens 167 dekorpaket (`season:christmas`) är skilda från de 102 gåvodelarna, som saknar säsongstaggar.
  - Automationens slutdom i denna klon är "Fail" enbart på 19 kompileringsfel i `BPC_LundenHand` vid laddning (den
    genererade flodfiske-BP:n i klonen är äldre än handen, "UseCatch" saknas); inget fel kommer från testet eller
    `BP_LundenSanta`.

## Skillnader webb/Unreal

- Tv:n: webben i headless Chrome kan inte autostarta videon och visar "Tryck på TV:n för att starta Kalle Anka.";
  Unreal visar klippets stillbild (testbilden från det kontrollerade CinemaBridge-svaret) med titeln under.
  Klippets rörliga bild och ljud är inte portade.
- Tomten vinkar och höjer muggen på webben när han hälsar; i Unreal står posen still (huvudvridning, andning, klunk och
  rodnad är inte portade).
- Hälsningsorden står som en enkel text över hans huvud i Unreal; webben ritar en pratbubbla.
- Unreal-bilden för hälsningen togs först när klappen redan kommit (bildtagningen vid 8 FPS tar längre än hälsningens
  2,5 s), så orden syns inte där; orden kontrolleras i `greeting_words`.
- Leksaken lottas: webben gav kritorna, Unreal kristallen. Webben håller kvar leksaken i handen till slutet; Unreal-testet
  lade ner den på soffbordet (den syns som en liten lila kristall bredvid fruktskålen efter besöket).
- Webben visar spelarens hand; Unreal har ingen förstapersonshand.
- Medan han sover reserverar webben hela soffan; Unreal reserverar bara platserna under honom.
- Unreal-bilderna har editorns 8 FPS-räknare och kompass i hörnet; webben har HUD:en.
