# Granmattan och julklappsbanden (#3448)

[Foundry v0.18.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.18.0)
(`74cafddbb935813bd6d6d7141b7dfb9ce58eb2a4`) följer på v0.17.0
(`965623f28fcc49f55b838e305b4c35cefb3539f9`) från #3444.
Kontrollen gällde samma fem installerade moduler. MIT-licensen och texten för
AGENTS.md var oförändrade. [Proveniens](https://github.com/solwation/realism-foundry-3d/blob/v0.18.0/PROVENANCE.md)
anger syntetiska fibrer utan nya externa texturer och ursprunget för flaskornas nya
hyllvariant och förslutningar. Ingen ny modell eller något nytt bildmaterial hämtades separat.

Med Node 24 i den officiella taggens källkopia gav `node tools/sync.js verify "$HOST"`
godkänt och `node tools/sync.js check "$HOST" v0.18.0` kod 3. Efter
`node tools/sync.js update "$HOST" v0.18.0` gav båda kontrollerna kod 0.
Synkverktygets ändring gällde enbart modulen people som inte ingår i urvalet.
Vid återgång återställs hela uppdateringen, både låsfil, källor, buntar och exportadapter.

## Vad berörs?

- Granens frö 160, skala 1,2, placering och ljus är kvar. Mattan har fått eget
  filtmaterial och banden har lugg. Granen har fortfarande 56 947 trianglar.
  Antalet meshobjekt ökar från 12 till 13 när mattan skiljs från paketen och stammen.
  Geometriprovet kontrollerar golv, väggar, krona, varje ljus, släckt och stilla läge.
- Två linjära RGBA8-kartor vardera för filt och sammet, 48 × 48 texlar, ger
  36 864 byte bilddata före mipnivåer. Grovlek och metallvärde delar karta.
  Normalkartan använder tangentramen som ligger i geometrin. Julväxlingen ändrar synlighet
  på samma möbel och skapar inga nya texturer för varje datumbyte.
- Alla 14 flaskornas geometri, transform och materialinställningar stämmer med
  [referensrecepten](../3438/recipes.sha256). Spelet behåller `low`, märkning,
  förslutningar, innehåll och placeringar. Den nya nivån `shelf` används inte.
- Muggbunten skiljer bara i två lokala importalias. Lampans nya textil för en
  bordslampa används inte av granen. `human` och `mannequin` är oförändrade.
  Den publika motsvarigheten använder `timber`, som också är oförändrad.

| Webbfiler i byte | v0.17.0 | v0.18.0 | gzip −9 före | gzip −9 efter |
| --- | ---: | ---: | ---: | ---: |
| bottle.js | 17 895 | 33 266 | 6 312 | 11 057 |
| foundry-winter.js | 34 096 | 38 375 | 10 435 | 11 668 |
| foundry-mug.js | 18 505 | 18 557 | 6 290 | 6 299 |

De tre modulerna kostar sammanlagt 5 987 byte mer med gzip, räknat per modul.

## Webbläsare

I spelets vardagsrum den 10 december kl. 18 syns stjärnan, ljusslingan, krukan,
mattan och tre paket i båda formaten. Den närmaste bilden visar banden vid golvet.
[Provet](verify.cjs) kör Chromium med SwiftShader och lokala filer.
Telefonvyn använder `lowmem` i samma webbläsare. Bilderna visar spelvärlden
utan knappar och menyer. Det här är inget prov på en fysisk telefon.

| December | Rummet | Under granen |
| --- | --- | --- |
| 1280 × 720 | [Helbild](desktop-room.png) | [Närbild](desktop-foot.png) |
| 390 × 844 | [Helbild](phone-room.png) | [Närbild](phone-foot.png) |

Bilder med samma kameror och tidpunkt jämfördes genom att endast byta
`foundry-winter.js`. Förändringen är liten, tydligast i mattans röda kant.
Tabellen visar hela bilden enligt `renderer.info`. Texturerna räknas efter
respektive vy i ordningen rum, sedan närbild. Inget WebGL-fel uppstod.

| Vy | Trianglar före och efter | Ritanrop före → efter | Texturer före → efter |
| --- | ---: | ---: | ---: |
| Dator, rum | 590 104 | 211 → 211 | 94 → 98 |
| Dator, närbild | 665 417 | 176 → 177 | 95 → 99 |
| Telefon, rum | 478 493 | 81 → 81 | 54 → 58 |
| Telefon, närbild | 609 534 | 113 → 114 | 55 → 59 |

### Säsong och sparade placeringar

Alla 42 kontroller i [christmastest.html](../../../tools/christmastest.html)
gick igenom i Chromium. För att frigöra minnet mellan omgångarna kördes provet
med `?test=lazy` i tre flikar efter varandra, med samma testvillkor och den
sparade positionen från första omgången. Minnestoppen var 3 132 MiB av 3 500 MiB.

1. De första 35 kontrollerna täckte bland annat ljus, kollision, dold inredning,
   avbruten och bekräftad flytt samt omladdning i december och oktober.
   `Box3.setFromObject` gav en omslutande låda upp till 2,75 m, under taket
   på 3 m. [Geometrin](../3444/README.md) når 2,66 m.
2. Fyra nya starter gav rätt synlighet den 30 november, 1 december, 6 januari
   och 7 januari.
3. Tre kontroller gällde äldre möblering och datumbyte. Egen placering följde med,
   gammal standardplacering gav dagens standard och en pågående flytt avbröts
   när spelet gick över till 7 januari.

### Vitrinskåp och kök

Alla 22 kontroller i `tools/bottletest.html` gick igenom, inklusive att ställa
en flaska på soffbordet, hämta den och återställa flaskor och glas.
De fyra skåp- och flaskbilderna avvek med som mest ett färgsteg av 255,
i totalt 12 pixlar jämfört med [#3438](../3438/README.md).
[Vitrinskåpet på dator](desktop-cabinet.png) visar märkningen och
[vinhyllan i telefonformat](phone-rack.png) visar alla åtta flaskorna.
Mätfilen var byteidentisk med [referensen](../3438/after/measurements.json),
inklusive 14 bärbara id:n, GLB på 1 260 608 byte och serveringsnivåerna
0,20 för whisky, 0,45 för vin och 0,85 för champagne.

[Muggarna på hyllan](shelf.png) gick att ta, återställa, fylla och diska.
Mätfilen med bland annat hyllplatser, grepp och sex export-id:n per mugg
var byteidentisk med [den tidigare](../3438/mug/measurements.json).
Närbilden på muggen var identisk. Hyllbilderna på dator och telefon varierade
i bakgrunden. I områdena kring muggarna (x 540–741 och y 315–397 på dator,
x 90–290 och y 383–452 på telefon) var samtliga bildpunkter identiska.

## Windows

Granens två tyger använder nu faktorn 1 multiplicerad med grovleken i kartans gröna kanal.
Windows läser ett enda tal för dessa tyger. Därför markerar `src/xmastree.js` just
filten och banden med `exportMeanRoughness`. `export-scene.js` beräknar medelvärdet i
linjär färgrymd. Filten får 0,8997 och banden 0,6198. Utan den beräkningen skulle båda
ha exporterats med grovlek 1. Kvar för Windows i #3096 är relief och växlande grovlek
per texel samt bildkontroll efter import. Ingen editor kördes för den här uppdateringen.

Kontrollerna av verklig export av L1007 gick igenom med 52 filer, 5 275 noder,
593 källfiler och 14 föremål i provet för hemmet. [Jämförelsen](compare.mjs)
mot v0.17.0 visar följande.

- `furn_xmastree_l0_x82_z846` har 16 noder inklusive roten, tidigare 15. De
  106 721 positionerna är byte för byte samma efter sortering. Rotens
  koordinater (82, 845, 0) cm, rotation, golvyta 84 × 84 cm och säsong
  1 december–6 januari är oförändrade.
- Alla 303 poster i `furnishing.items` stämmer. Alla interaktionsdata stämmer
  utom den uppmätta körtiden `basketWalk.ms`. Av 51 GLB-filer är 49 identiska.
  Utöver själva lägenheten skiljer sig en PNG i kranvattnets GLB. Den
  bilden använder slumptal i `src/water.js`.
- Exporten nådde minnestaket på 3 500 MiB under filöverföring. Med 5 GiB var
  uppmätt topp 3 954 MiB. Exportören varnade om saknat koreanskt typsnitt.
  Inga slutsatser om affischerna baseras på den här exporten.

## Omprov

Kör från projektroten med Three r170, Chromium, Playwright och Node 24.
Ange `PLAYWRIGHT_MODULE` och `CHROME_PATH` om de ligger utanför projektet.
De 21 föremålsproven, de 23 exportproven och de 22 kontrollerna av ändringsloggen
gick igenom. Båda buntarna stämde med ombygget.

```sh
node tools/changelogtest.cjs
bash tools/build-winter.sh --check
bash tools/build-mug.sh --check
node --test tools/{xmastree,bottlegeometry,mug}test.mjs
node docs/verification/3438/recipes.mjs | cmp - docs/verification/3438/recipes.sha256
THREE_DIR="$PWD/node_modules/three" node --test tools/unreal-engine/tests/{contract-sources.test,test_source_ambient,basic-export,standard-tiles.test}.mjs
git show 6d466901a:src/foundry-winter.js > /tmp/old-winter.js
WINTER_BASE=/tmp/old-winter.js bash tools/browsertest.sh node docs/verification/3448/verify.cjs /tmp/old
WINTER_BASE=/tmp/old-winter.js bash tools/browsertest.sh node docs/verification/3448/verify.cjs /tmp/old phone
bash tools/browsertest.sh node docs/verification/3448/verify.cjs /tmp/winter
bash tools/browsertest.sh node docs/verification/3448/verify.cjs /tmp/winter phone
bash tools/browsertest.sh node docs/verification/3438/verify.cjs /tmp/bottles
bash tools/browsertest.sh node docs/verification/3429/verify.cjs /tmp/mugs
BROWSERTEST_MEM=5G bash tools/browsertest.sh node tools/unreal-engine/export-world.mjs --zones l1007 --out /tmp/zone
node tools/unreal-engine/check-export.mjs --dir /tmp/zone
node tools/unreal-engine/tests/home-things-export.mjs /tmp/zone
# /tmp/bas är en likadan L1007-export från 6d466901a med v0.17.0.
node docs/verification/3448/compare.mjs /tmp/bas /tmp/zone
```

## Slutversion v0.18.1

[Foundry v0.18.1](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.18.1)
(`4a6b3f71d05f5e2477d9ebb44cdb9da5bcc8512f`) tillför `cloth.js` till
`winter` och ändrar `winter.js`. Urvalet av fem moduler, MIT-licensen och
DOWNSTREAM är oförändrade. [Proveniens för #71](https://github.com/solwation/realism-foundry-3d/blob/v0.18.1/PROVENANCE.md)
anger tidigare arbete med rörelse i Lunden och UntappdBolaget samt en ny
fjädermodell. Inga nya texturer, kroppsdata eller inspelningar tillkom.
Verktyget i v0.18.1 gav kod 3 på `check` före uppdateringen. Efteråt
gav `verify` och `check` kod 0. Ombyggd vinterfil är 40 002 byte,
12 221 byte med gzip −9, alltså 553 byte mer komprimerat än v0.18.0.

[Modellprovet](patch.mjs) kontrollerar att kransen har två fria bandändar
med rörelsevikter. Den lokala granen använder samma parametrar som
`src/xmastree.js` och har varken tygfästen eller vikter, inte heller på
paketen. Hela granens `toJSON()` i Three r170, inklusive material, texturer,
instanser och geometri, gav samma SHA-256 som v0.18.0 när slumpade UUID:n
ersattes i den ordning de förekom. Därför gäller bilderna och
L1007-jämförelsen ovan även slutversionen. Inga nya bilder eller ny
L1007-export gjordes för den här deländringen.

Kör `node docs/verification/3448/patch.mjs` från projektroten. Efter
uppdateringen gick även ombyggnadskontrollen för vinterfilen, samtliga
21 föremålsprov och de 23 exportproven igenom.
Samtliga 42 kontroller i säsongsprovet gick igenom på nytt i samma tre
omgångar. Minnestoppen blev 3 174 MiB av 3 500 MiB.
