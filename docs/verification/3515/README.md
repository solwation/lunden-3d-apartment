# Fyra poser med webbens två spelarfigurer (#3515)

[Provläget i #3440](../3440/figur.md) använder Foundry v0.23.0. Här ser vi samma medspelare
med samma kläder och kroppsmått, 178 cm, först med den vanliga figuren och sedan med
Foundrys modell för medspelare. I kramen står två spelare mittemot varandra.

![Överst den vanliga figuren, underst Foundry. Från vänster bil, cykel, säng och kram](poses.jpg)

## Vad bilderna visar

- Bilens passagerare sitter i båda fallen tillbakalutad. Med Foundry försvinner delar av händerna i låren.
- Cyklisten lutar sig framåt mot styret. Båda använder samma cykel och vevfas. Vid den visade pedalen
  pekar skon nedåt i båda bilderna.
- I sängposen är knäna mer böjda med Foundry. Provet har inget täcke, så det går inte att avgöra om knäna går igenom det.
- I kramen syns hud genom tröjan vid axeln på den blå figuren. Foundry har ändrat krage och axel
  sedan v0.23.0 i [#180](https://github.com/solwation/realism-foundry-3d/issues/180) och
  [#200](https://github.com/solwation/realism-foundry-3d/issues/200). Prova igen efter nästa uppdatering.

## Mätning 1 januari 2027

Varje kolumn med ett par visar lokal figur följd av Foundry. Sista kolumnen är den största
absoluta höjdskillnaden mellan knälederna på samma sida under provets tolv steg.

| Pose | Trianglar | Ritanrop | Median i ms | Knäskillnad |
| --- | ---: | ---: | ---: | ---: |
| Bil | 19 706 / 7 197 | 5 / 2 | 1168 / 359 | 5,4 cm |
| Cykel | 22 222 / 9 713 | 6 / 3 | 940 / 586 | 11,3 cm |
| Säng | 19 706 / 7 197 | 5 / 2 | 1166 / 467 | 8,1 cm |
| Kram | 39 412 / 14 394 | 10 / 4 | 2779 / 693 | 5,4 cm |

Handlederna följer spelets handben inom en millimeter. Fotlederna gör detsamma efter korrigering
för sulans tjocklek. Provet jämför världspositioner och tillåter högst 5 cm avvikelse.
Det säger inget om händernas yta går in i låren. Olika långa ben kan böja sig olika mycket för
att nå samma mål. Kontrollera sätet, täcket och klädernas ytor inför bytet av standardfigur.

Sedan [#3519](../3519/README.md) räknar Foundry ut lederna. Tomma händer får då flytta sig ur kläderna, och provets
gränser skiljer på tomma och upptagna händer. Siffrorna ovan gäller koden före det.

## Metod

[Provet](../../../tools/avatarposes3515.cjs) kör `applyRestPose` med bilens `closedSeatFitLook` och
med liggande läge, `Ghost.poseBike` vid 3,5 m/s och `Ghost.poseHug` med full omfamning.
Det visar skelettets spelposer utan rum, bilkaross, stolsdyna, säng eller nätverk. Cykeln ingår.
Det kontrollerar att den gemensamma modellen faktiskt laddades. En lokal reservfigur underkänner körningen.

Varje vy får 30 steg på 1/30 sekund och två uppvärmningsbilder. Därefter tar provet
tolv tider för uppdatering, ritning på 400 × 400 bildpunkter och avläsning av en pixel,
så att ritningen hinner bli klar. Tabellen visar medianen. Den lokala figuren körs först.
Chromium med SwiftShader på en belastad Surface ger stor variation. Tiderna gäller
bara den här provscenen och kan inte översättas till bildtakt i spelet på grafikkort
eller telefon. [Alla mätvärden och webbläsarversionen](poses.json) ingår.

## Omprov

Servern ska visa den aktuella arbetskopian med Three.js 0.170.0 under `node_modules/three`.
Ange `PLAYWRIGHT_MODULE` om Playwright finns utanför projektet. Kör från projektroten.

```sh
python3 -m http.server 8515 --bind 127.0.0.1
# I en annan terminal
bash tools/browsertest.sh node tools/avatarposes3515.cjs http://127.0.0.1:8515 /tmp/poses3515
node --test tools/avatarhuman3440.test.mjs
```
