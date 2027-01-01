# Kroppsform och fotplacering med Foundry (#3428)

Referensen gäller `ff5e2b96860ae31887e1ddf248a63b4545525893`, den 29 december 2026.
[Foundry #7](https://github.com/solwation/realism-foundry-3d/issues/7) beskriver ett
fristående recept med syntetiska data. Den då aktuella utgåvan
[v0.2.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.2.0)
(`ec99be162e3c2418ac91e42f9120cd5b305aa876`) saknade en sådan modul.
Nedan följer först den ursprungliga referensen, sedan jämförelsen med v0.3.0.

## Källor och gränser

| Del | Ursprung och beslut |
|---|---|
| Kroppsform | `avatarBuildWidth` i `src/config.js` kom med `3515bf998`. `AVATAR_BODY_SHAPE` och `src/avatarbuild.js` kom med `26acb4b43`. Behåll figurens mått, benindex, könsprofiler, äldre koder och namn lokalt. |
| Markkontakt | `src/avatarfootik.js` kom med `73f1e8901`. `f691c2db3` lade till direkt stöd för en fot som sätts på ett högre steg. Scenens markfråga, gångfas, tvåbenslösare och rörelselägen stannar här. |
| Huvud | `tools/build-avatar-heads.mjs` kom med `6f7db74cf`, hudtillägget med `9c62144d9`. [Attribution](../../../models/ATTRIBUTION.md) anger ursprung för metod och data. [MakeHumans licens avsnitt C](https://github.com/makehumancommunity/makehuman/blob/a8bc2d54ff0ac92e78ff71431b1023eda42bf482/LICENSE.md) anger CC0 för medföljande modelldata och målformer. Ingen leverans av modeller, hud, texturer eller huvudkod. |

Historiken visar var delarna infördes. Jag fann inget uttryckligt MIT-medgivande för dessa filer i värdprojektet.
[Foundrys dokumenterade medgivande](https://github.com/solwation/realism-foundry-3d/blob/v0.2.0/PROVENANCE.md)
omfattar utvalda bidrag, däribland dess egen `human.ts` från `c768d6011`.
Därför har endast en funktionsbeskrivning med krav på självständig implementation gått till Foundry.
Ingen kod, profil, bild eller mätserie har lämnats dit.

### Huvudbyggaren jämförd med human.ts

Båda läser OBJ och målformer, kombinerar vertexförskjutningar och centrerar på ögonens mitt.
Foundry har `parseObj`, `parseTarget`, `macroWeights`, `mix`, `eyeOf`, `cutHead`,
`thinned` och `morphOffsets`. Dess snitt använder meter, planar ut halsens slut och
tar bort kollapsade ytor. Värdbyggaren läser även UV per hörn och skapar tolv former i mm.
Den skär bara på referensformen (y över −140 mm, |x| under 100 mm) och behåller
samma index för alla former. Mobilvarianten använder Meshopt med låst kant och
5 200 måltrianglar. LHD1 innehåller bland annat lokala landmärken och 0,05 mm-kvantisering.
Ett direkt byte av läsare eller snitt skulle riskera UV-sömmar, hals och indexordning.
Låt därför huvudbygget vara separat. Ingen ny huvudfil har skapats eller verifierats här.

## Neutralt recept för Foundrys katalog och studio

Använd en enkel syntetisk provdocka på ett plant golv med y uppåt och z framåt.
Enheter är meter, sekunder och radianer. Kameran ser hela figuren framifrån och
fötterna snett från sidan. Använd samma matta material och ljus i varje prov.
Värdena nedan är provförslag, inte ett fastställt API.

1. Välj exempelvis en 1,8 m hög docka med midjebredd 0,30 m. Prova relativ
   breddändring −0,1, 0 och +0,1 vid midjan. Med full bålvikt väntas 0,27,
   0,30 och 0,33 m där. Använd separata bredd- och djupkurvor, lemaxlar och
   normaliserade vikter. Behåll storleken på huvud, händer och fötter.
2. Ange varsin planerad fotled, kontaktflagga, rotens höjd och riktning, positiv
   skala och en funktion för markhöjd. Börja med skala 1 och 60 Hz. Höj marken
   0,18 m för x > 0 med fötterna på var sin sida. Flytta roten upp på steget.
   Kontrollerade kontaktpunkter ska ligga kvar på respektive plan. Håll sulan
   vågrät över kanten. Prova sedan y = 0,2 z med väntad vinkel atan(0,2).
3. Applicera höjd, vinkel och höftjustering på den aktuella posen en gång.
   Prova bortfall av stöd och avstängning. Anpassningen ska tona ut.
   För över bara filtertillståndet till nästa bildruta.

## Ursprunglig referens

Node 24, lokal Three.js 0.170.0, Playwright med Chromium. Servern ska bara lyssna på
loopback och peka på den aktuella arbetskopian. Stoppa den efter provet.
Välj separata utdatakataloger utanför Git. För att återskapa referensen,
använd provskriptet från denna dokumentationsändring med källorna från referensen ovan.

```sh
PRINT=1 node --test tools/avatarbuildtest.mjs tools/avatarfootiktest.mjs tools/avatarbodytest.mjs
python3 -m http.server 8428 --bind 127.0.0.1 &
server=$!
trap 'kill "$server"' EXIT
tools/browsertest.sh node tools/avatar3428browser.cjs http://127.0.0.1:8428 /tmp/avatar-3428-before
```

- 31 av 31 Node-prov gick igenom. På 18 cm höga och 28 cm djupa trappsteg vid
  0,9 m/s var största absoluta avvikelsen under stödets mittfas 9,01 mm uppåt
  och 9,11 mm nedåt (avrundat uppåt). 249 respektive 245 mätningar per kroppsform.
  Det största intrånget inklusive svingfas var 13,69 mm avrundat uppåt.
- `width.json` jämför `bodyOffset` med resultatet från verklig `buildGLSL`
  före skinning via WebGL2 transform feedback i Chromium med SwiftShader.
  Två profiler, steg 0/4/8, sex syntetiska punktpar vardera gav 36 bredder.
  Maximal absolut skillnad var 2,76 × 10⁻⁸ m, under gränsen 10⁻⁶ m.
  Detta avser punktparen, inte silhuetten efter animation eller alla drivrutiner.
  Vid ny implementation bör fallande övergångar uttryckas som 1 minus
  en stigande smoothstep. Befintliga `headBelow` har omvända kantvärden i GLSL.
- `build.png`, `step.png` och `ramp.png` visar den lokala riggade modellen med
  isolerat ljus och syntetiskt underlag i 840 × 560. Visuell kontroll visar
  tre olika bredder, en sko på vardera steget och båda sulorna längs lutningen.
  Efter 120 stillastående bildrutor mätte `gaps.json` häl och tå på båda skorna
  via fotbenen. Avvikelsen var under 0,001 mm på steget och −0,99 mm i backen.
  Det är fyra kontrollpunkter per vy, inte en mätning av hela skons yta.

## Införd 30 december 2026

[Foundry v0.3.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.3.0)
(`2ff78676fdfa09a243cc5191b5d408a29d7db64e`) innehåller den självständiga implementationen
enligt [PROVENANCE](https://github.com/solwation/realism-foundry-3d/blob/v0.3.0/PROVENANCE.md).
Modulen `mannequin` togs in med [MIT-licens](../../../src/realism-foundry-3d/LICENSE)
och [låsfil](../../../src/realism-foundry-3d/foundry.lock.json). I en separat, granskad
Foundry-kopia på den taggen användes följande med värdens absoluta sökväg i HOST.

```sh
node tools/sync.js update "$HOST" v0.3.0 mannequin
node tools/sync.js verify "$HOST"
node tools/sync.js check "$HOST" v0.3.0
```

Båda kontrollerna bekräftade tagg och SHA. Vid senare uppdateringar ska hela urvalet
i låsfilen bevaras, även muggen när #3429 införts. Följ
[DOWNSTREAM](https://github.com/solwation/realism-foundry-3d/blob/main/DOWNSTREAM.md)
och [AGENTS.md](../../../AGENTS.md). Vid återgång återställ adaptrarna tillsammans
och återskapa hela det önskade modulurvalet med synkverktyget.

- `src/avatarbuild.js` ger `shapeVertex` enhetsradier, full bålvikt och
  `avatarBuildWidth(look) - 1` (−0,14 till +0,16, noll vid steg 4). För varje
  av fyra höjder läggs tillväxten till profilens grundmått. Den lokala riggen
  behåller linjär interpolering, lemmar, benvikter och främre former. Shaderns
  avtagande huvudvikt använder nu ett minus en stigande smoothstep.
- `src/avatarfootik.js` låter `solveFeet` mäta fem punkter per sula med
  `ankle: 0` eftersom gångcykeln redan innehåller fotledens höjd. Om tån
  når över en kant styr fotledens trappsteg, sedan #3519 med Foundrys val `edge: 'ankle'`. När markstödet under bara en fot
  försvinner tonar nu höjd och vinkel ut för den foten. Figuren behåller sitt
  eget filter, tålyft, våningsval och höft- och benstyrning.

## Jämförelse mot 1ff3a1538

Kör kommandona för referensen med dagens `tools/avatar3428browser.cjs` mot
respektive källa och olika utdatakataloger. I detta prov serverades samma
arbetskopia med de båda avatarfilerna från `1ff3a1538` i första körningen.
Samma frö för blinkningar och handrörelser gav fem byteidentiska PNG-par.
Endast efterbilderna sparas här.

| Vy | Utfall |
|---|---|
| [Tre kroppsformer](build.png) | Tydligt skilda midjor vid steg 0, 4 och 8. [36 CPU/GPU-bredder](width.json) avvek högst 2,76 × 10⁻⁸ m. |
| [Trappsteg](step.png) | En sko på varje nivå. Häl och tå inom 0,001 mm. |
| [Lutning](ramp.png) | Båda sulorna följde planet. [Mätpunkterna](gaps.json) låg 0,99 mm under planet, som före bytet. |
| [Spegel](mirror.png) och [mobil](mirror-phone.png) | Hela figuren syns. Vid byte från steg 0 till 8 gick midjans breddfaktor minus ett från −0,214 till +0,116. |

I båda Chromium-lägena gick figuren 180 bildrutor uppför y = 0,2 z i 0,9 m/s.
Efter inledningen mättes 62 respektive 50 stödvärden per fot med största
vinkelfel 6,51 × 10⁻⁸ rad mot atan(0,2). Provet använder spegelns `AvatarPreview`
och figurens gång lokalt med avskuren extern trafik. Mobil är emulerad pekskärm
390 × 844 i Chromium. Hela spelvärlden och fysisk telefon ingår inte.

34 av 34 Node-prov gick igenom med samma gränser i trappan som ovan. Nya fall
täcker båda profilerna över alla nio steg, förlorat markstöd, överhäng och en
vriden figur i skala 0,8 på ramp med en smal upphöjning under sulan.

`node tools/unreal-engine/avatar-contract.mjs --check` och
`node tools/unreal-engine/avatar-parts.mjs --check` bekräftade oförändrade
Windows-underlag (710 strålar, 103 delar, 809 utseenden). Windows kördes inte.
Fotlogiken i Windows behöver jämföras vid kant och förlorat stöd i #3097.
Den publika promenaden saknar motsvarande figur och får inga spelmoduler,
figurbilder eller personuppgifter härifrån.
