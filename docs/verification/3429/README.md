# Kaffemuggen före och efter Foundry (#3429)

Föreprovet kördes på webbrevision `ff5e2b96860ae31887e1ddf248a63b4545525893`.
Efterprovet använder [Foundry v0.3.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.3.0)
och samma kameravinklar.

## Ursprung och gräns för delning

[Grundformen](https://github.com/solwation/lunden-3d-apartment/blob/ff5e2b96860ae31887e1ddf248a63b4545525893/src/cups.js#L202) tillkom i `5355a6956`.
`671cf23ea` skiljde mönstrad utsida från insida och lade till en separat
botten. Geometrin skapas av Three.js-primitiver. Inga importerade modellfiler
behövs för formen. Historiken visar lokalt arbete men ger inget självständigt
belägg för att koden får licensieras om under MIT. Förvaret saknar en sådan
projektlicens. [Foundrys ursprungslista](https://github.com/solwation/realism-foundry-3d/blob/v0.2.0/PROVENANCE.md)
omfattar utvalda andra komponenter.

[Foundry #8](https://github.com/solwation/realism-foundry-3d/issues/8)
beskriver en ny, fristående implementation utifrån neutrala konstruktionsmått.
Ingen värdkod, bild, dekor, historik eller spelmekanik har överförts.
[Ursprungslistan för v0.3.0](https://github.com/solwation/realism-foundry-3d/blob/v0.3.0/PROVENANCE.md)
bekräftar att muggen och de två glasyrerna är nyskrivna där.
[MIT-licensen](../../../src/realism-foundry-3d/LICENSE) följer med importen.

## Lokalt recept

Måtten kommer från [CUPS](../../../src/config.js#L4086) och `mugModel`.
De är modellmått, inte uppmätta från ett fysiskt föremål. Tabellen använder
millimeter. Dividera med 1 000 för Three.js. Origo är mitt under koppen,
+Y upp och örat åt +X.

| Del | Mått och konstruktion i dagens modell |
| --- | --- |
| Utsida | Öppen stympad kon, höjd 90, centrum Y 45, radie 36,8 nedtill och 40 upptill, 28 segment. |
| Insida | Öppen stympad kon, höjd 89,55, centrum Y 45, radie 36,2 nedtill och 39,4 upptill, 20 segment med baksidan synlig. |
| Botten | Dubbelsidig skiva med radie 36,8, Y 4, 20 segment. |
| Öra | Halv torus i XY, centrum (42, 49,5, 0), böjradie 26, rörradie 7, 8 segment runt röret och 16 längs bågen. Vrid −90° runt Z. |
| Glasyr | Standardmaterial, metallhalt 0, råhet 0,30. Vit utsida multipliceras med omslutande sRGB-mönster 512 × 192. Insida, botten och öra får mönstrets grundfärg. Provkulör utan dekor är `#f3f1ec`. |

Den nominella radieskillnaden 0,6 mm är en visuell approximation.
Väggarna har olika segmentantal och ingen gemensam överkant. Golvskivan
är placerad 4 mm över underlaget utan massiv fot. Örats båda ändar börjar
vid X 42 mm. Kroppen når högst X 40 mm. Det ger **minst 2 mm luft**
vid båda ändar. Behåll silhuetten men kräv sammanhängande kant, botten
och två verkliga infästningar i den nya modellen.

## Föreprov

Kör [föreprovet i 1b96ae16e](https://github.com/solwation/lunden-3d-apartment/blob/1b96ae16e09c8324edd6dca250a5222ff5be4a48/docs/verification/3429/baseline.cjs)
från den revisionens rot med Playwright,
Chromium och Three.js 0.170.0. Ange `PLAYWRIGHT_MODULE` för en separat
installation. Skriptet svarar med lokala filer direkt i Chromium och
blockerar övriga nätanrop. Resultatet hamnar utanför förvaret.

```sh
tools/browsertest.sh node docs/verification/3429/baseline.cjs /tmp/mug-baseline
```

[Öppet skåp i köket](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/1b96ae16e09c8324edd6dca250a5222ff5be4a48/docs/verification/3429/shelf.png) med tre fasta mönster och
[neutral glasyr i sidoljus](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/1b96ae16e09c8324edd6dca250a5222ff5be4a48/docs/verification/3429/side.png). [Mätvärden](measurements.json)
gäller enbart de fyra keramikdelarna, utan handlogik, dryck, ring och ånga.

Chromium med SwiftShader klarade provet utan sidfel. I skåpet syns tre olika
mönster med 110 mm mellan platserna i Z. Mittkoppen fick fokus, togs upp
via spelets användarkommando och återfördes med `goHome()` till plats 1
(räknat från noll). Greppunkten är (70, 40,5, 0) mm. I sidoljus syns
glasyren, den tunna överkanten och luftspalten vid båda fästena tydligt.
Skillnaden mellan örats minsta och utsidans största X blev 2,00 mm.

| Prov av keramik | Delar | Trianglar | Insidans materialsida |
| --- | ---: | ---: | --- |
| Ursprung | 4 | 372 | BackSide |
| GLB ut och in | 4 | 372 | FrontSide, insidan försvinner sedd ovanifrån |
| GLB med exportörens korrigering | 4 | 372 | DoubleSide |

Samtliga prov hade ändliga positioner, normaler och UV-värden, råhet 0,30
och samma utsträckning i mm (X −40 till 75, Y 0 till 90, Z −40 till 40).
Provet kontrollerar materialens sidflagga efter återinläsning. Bilden av
sidoljus visar originalet. Den nya geometrin bör ha inåtriktad framsida
på innerväggen så att en vanlig GLB fungerar utan korrigering.

## Nytt recept och import

[Foundrys recept](https://github.com/solwation/realism-foundry-3d/blob/v0.3.0/RECIPES.md#coffee-mug)
anger meter. Spelets mått är radie 0,040, höjd 0,090, avsmalning 0,0032,
vägg och botten 0,004, örats böjradie 0,026, rörradie 0,007 och
centrumhöjd 0,0495. `creamware` ger råhet 0,30, `celadon` ger 0,20.
[Speladaptern](../../../src/cups.js#L203) behåller grundfärg och mönster
per kopp. Utsidan vrids −90° runt Y för att få den gamla UV-sömmen vid +Z.
Örat ligger kvar åt +X. De elva kopparna delar keramikens fyra geometrier.

Foundrys granskade tagg `v0.3.0` pekar på `2ff78676fdfa09a243cc5191b5d408a29d7db64e`.
Kommandona kördes med Node 24 från den utgåvans Foundry-klon. `HOST`
pekar på spelkopian med `mannequin` från #3428. Den modulen behölls i
[den gemensamma låsfilen](../../../src/realism-foundry-3d/foundry.lock.json).

```sh
node tools/sync.js verify "$HOST"
node tools/sync.js update "$HOST" v0.3.0 mug
node tools/sync.js verify "$HOST"
node tools/sync.js check "$HOST" v0.3.0
node --test test/mug.test.js
```

Alla åtta tester passerade. Vid [uppdatering](https://github.com/solwation/realism-foundry-3d/blob/main/DOWNSTREAM.md)
behöver den incheckade ESM-filen byggas om från låsfilens källor med
`tools/build-mug.sh`. Verktyget använder esbuild 0.28.2 från PATH eller
hämtar samma version med npx. Det hanterar `finishes.ts` utanför den låsta
katalogen. Spelets importkarta tillhandahåller Three.js. Pages och
Windows-exporten kan läsa den färdiga filen direkt.

## Efterprov

Kör från spelroten med esbuild 0.28.2 på PATH för helt lokala prov,
Node 24, Three.js r170 och samma Playwright-inställningar som ovan.

```sh
tools/build-mug.sh --check
node tools/mugtest.mjs
node tools/unreal-engine/dishes-contract.mjs --check
tools/browsertest.sh node docs/verification/3429/verify.cjs /tmp/mug-after
```

[Geometriprovet](../../../tools/mugtest.mjs) jämför de låsta och byggda
modulernas positioner, normaler, UV, index, kulörer och råhet vid 32 segment.
Koppar på 60, 90 och 150 mm höjd gav vardera 25 infällda hörn per fäste.
Inget hörn på örat nådde in i hålrummet. Nio ogiltiga val av mått, placering
och glasyr avvisades. Varje mugg har 5 856 trianglar jämfört med 372 förut.
Fyra keramikdelar per kopp räcker fortfarande. En mindre vätskeyta
(radie 35,8 mm) håller kaffet innanför ytterväggen och den torkade ringen
(radie 20–25 mm) ligger på den plana delen av bottnen.

[Hyllan efter bytet](after/shelf.png) visar samma tre mönster som
[före bytet](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/1b96ae16e09c8324edd6dca250a5222ff5be4a48/docs/verification/3429/shelf.png). I [sidoljus](after/side.png) syns den rundade kanten
och båda fästena utan [det tidigare glappet](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/1b96ae16e09c8324edd6dca250a5222ff5be4a48/docs/verification/3429/side.png). Vi kontrollerade
också en [smal kameravy på 390 × 844](after/phone.png) i samma Chromium
med SwiftShader. Det var en storlekskontroll på dator. Prestanda på en
fysisk telefon är ännu inte mätt.

[Webbprovet](verify.cjs) och [mätvärdena](after/measurements.json)
bekräftar samma skåpplatser och grepp som tidigare. Mittkoppen fick fokus,
togs och återställdes. Efter kross fanns tre koppar på hyllan igen. Provet
kontrollerade låg och full nivå, ånga, smutsring och disk. Varje scen
har en egen geometriuppsättning eftersom spelet frigör normaler och UV
på CPU efter uppladdning. En ny export efter att spelet ritats har därför
alla data kvar. Vid återinläsning av GLB bevarades yttermått, materialens
framsidor och 5 856 trianglar. Insidans normaler är nu riktade inåt.

## Andra versioner

[Windows-exporten](../../../tools/unreal-engine/export-coffee.js#L105)
använder samma `buildCups`. [Kaffebyggaren](../../../tools/unreal-engine/python/build_coffee.py#L712)
använder de exporterade kopparna. Diskkontraktets källhash uppdaterades
och kontrollen passerade med sju diskbara typer. Det isolerade provet
körde `exportCoffee` med en ny bryggare och lokala funktioner för
geometrikopiering och materialnamn. Samtliga 18 koppdelar i kaffezonens
GLB kunde läsas tillbaka. Varje kopp hade fyra keramikdelar, vätska och ring.
Hela nivåpaketet, Windows-importen och PIE ingick inte i det här provet.

[Kvarterets interiör](https://github.com/solwation/kvarteret-lunden/blob/7d943c858651161cd4a6343a12694a791239863f/src/interior.js#L854)
har en tom `cupCabinet`-referens. Vid den revisionen saknas motsvarande
kaffemugg och koppsystem. Ingen separat portning identifierades.
