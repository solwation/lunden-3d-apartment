# Kroppsform och fotplacering före Foundry (#3428)

Referensen gäller `ff5e2b96860ae31887e1ddf248a63b4545525893`, den 29 december 2026.
[Foundry #7](https://github.com/solwation/realism-foundry-3d/issues/7) beskriver ett
fristående recept med syntetiska data. Senaste granskade stabila utgåvan
[v0.2.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.2.0)
(`ec99be162e3c2418ac91e42f9120cd5b305aa876`) har ännu ingen sådan modul.
Ingen import, låsfil eller efterbild finns för den här ändringen.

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

## Upprepa före och efter lokalt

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

## När en stabil modul har släppts

1. Följ [DOWNSTREAM.md](https://github.com/solwation/realism-foundry-3d/blob/main/DOWNSTREAM.md).
   Kontrollera senaste officiella stabila release, erbjudna moduler, MIT-ursprung,
   `tools/sync.js`, webbläsarstöd och övergångsregler. Välj bara nödvändiga
   moduler. I en ren separat värdkopia utan tidigare låsfil, använd
   [första installationen](https://github.com/solwation/realism-foundry-3d/blob/main/UPSTREAM.md).
   Kör från Foundry med absolut värdsökväg och den granskade taggen och modulnamnet.
   `node tools/sync.js update "$HOST" "$tag" "$module"`, sedan
   `node tools/sync.js verify "$HOST"` och `node tools/sync.js check "$HOST" "$tag"`.
   Granska hela `src/realism-foundry-3d/`, inklusive LICENSE och foundry.lock.json.
2. Behåll publika funktioner i värdens två JS-moduler som adaptrar.
   Översätt sparat steg 0–8 till `avatarBuildWidth(look) - 1` med mittpunkt 4,
   ändpunkter −0,14 och +0,16 och äldre steg 2/4/6. Mappa vikter och ben lokalt.
   Behåll materialets uniforms, cachehantering, uppdateringsordning och ledavstånd.
   Fotadaptern ska behålla per-figur-filter, aktuella markfrågor och begränsning av räckvidd.
3. Kör om ovanstående prov och jämför samma kameror, numeriska värden och poser.
   Kontrollera även spegel och gång på dator och telefon. Windows läser
   `avatarbuild.js` i `tools/unreal-engine/avatar-parts.mjs` och
   `AVATAR_FOOT_IK` i `avatar-contract.mjs`. Jämför exporter, morfvikter och
   fotkontakter i Windows om utfallet ändras. Den publika promenaden saknar
   motsvarande figur och ska inte ta emot modulen, figurbilder eller persondata.
4. Redovisa godkänd tagg, SHA, låsfil och resultat före integration. Vid avvikelse
   behåll nuvarande implementation. Efter integration återställs hela värdändringen
   som en enhet vid behov.
