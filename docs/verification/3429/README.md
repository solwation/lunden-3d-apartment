# Kaffemuggen före Foundry (#3429)

Webbrevision `ff5e2b96860ae31887e1ddf248a63b4545525893`. Detta är ett
föreprov. Varken spelet, exportören eller någon låsfil har ändrats.

## Ursprung och gräns för delning

[Grundformen](../../../src/cups.js#L202) tillkom i `5355a6956`.
`671cf23ea` skiljde mönstrad utsida från insida och lade till en separat
botten. Geometrin skapas av Three.js-primitiver. Inga importerade modellfiler
behövs för formen. Historiken visar lokalt arbete men ger inget självständigt
belägg för att koden får licensieras om under MIT. Förvaret saknar en sådan
projektlicens. [Foundrys ursprungslista](https://github.com/solwation/realism-foundry-3d/blob/v0.2.0/PROVENANCE.md)
omfattar utvalda andra komponenter.

[Foundry #8](https://github.com/solwation/realism-foundry-3d/issues/8)
beskriver en ny, fristående implementation utifrån neutrala konstruktionsmått.
Ingen värdkod, bild, dekor, historik eller spelmekanik har överförts.
Kontrollera ursprung och licens för den utgivna modulen före import.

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

Kör [baseline.cjs](baseline.cjs) från förvarets rot med Playwright,
Chromium och Three.js 0.170.0. Ange `PLAYWRIGHT_MODULE` för en separat
installation. Skriptet svarar med lokala filer direkt i Chromium och
blockerar övriga nätanrop. Resultatet hamnar utanför förvaret.

```sh
tools/browsertest.sh node docs/verification/3429/baseline.cjs /tmp/mug-baseline
```

[Öppet skåp i köket](shelf.png) med tre fasta mönster och
[neutral glasyr i sidoljus](side.png). [Mätvärden](measurements.json)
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

## Inför övergången

1. [Stabil v0.2.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.2.0)
   (`ec99be162e3c2418ac91e42f9120cd5b305aa876`) har recept för klocka
   och glas. En mugg med öra saknas. Materialet `porcelain` har färg
   `#f3ebd6` och råhet 0,24. Ange därför glasyren uttryckligen.
   Vänta på en officiell stabil utgåva med dokumenterade muggmått, enheter,
   export, offlineprov och ett neutralt exempel i katalog och studio.
2. Följ [första installationen](https://github.com/solwation/realism-foundry-3d/blob/main/UPSTREAM.md)
   med Node 24 i en granskad Foundry-klon. Kontrollera tagg och ursprung,
   läs ändringar i synkverktyget och sätt `HOST` till en ren värdkopia,
   `tag` till den granskade stabila taggen och `module` till dess dokumenterade
   modulnamn. Kör först då följande kommandon.

   ```sh
   node tools/sync.js update "$HOST" "$tag" "$module"
   node tools/sync.js verify "$HOST"
   node tools/sync.js check "$HOST" "$tag"
   ```

   Kräv slutkod 0 och granska version, commit, modulurval, filhashar och
   licens i den importerade ögonblicksbilden med
   `src/realism-foundry-3d/foundry.lock.json`. Bevara filerna oförändrade.
   Följ [uppdateringsrutinen](https://github.com/solwation/realism-foundry-3d/blob/main/DOWNSTREAM.md)
   vid start och återupptagning. Ännu finns ingen låsfil att verifiera.
3. Prova webbläsarimport mot befintlig Three.js. Foundrys `objects.js` i
   v0.2.0 importerar TypeScript direkt. Använd en webbläsarkompatibel
   modul eller ett reproducerbart lokalt byggsteg utanför ögonblicksbilden.
   Kontrollera att endast en Three.js-instans laddas.
4. Behåll `mugModel` som lokal adapter med `g`, `body`, `inner`, `plain`,
   `coffee` och `ring`. Ge varje kopp egna material för `setDesign`.
   Behåll dekor, skuggor, grepp, träffytor, ånga, dryck, spill, disk,
   skåp och alla sparade och delade identiteter lokalt. Kontrollera
   vätskeytans radie 37,6 mm genom hela intervallet Y 6–76 mm mot den nya
   innerprofilen. Anpassa ytan vid behov så att den inte sticker ut.
   Kontrollera även smutsringen (radier 20–36 mm vid Y 4,5 mm).
5. Prova dagens storlek samt en mindre och en större med olika godstjocklek.
   Kräv avvisning av noll, negativa och icke ändliga mått, för tjock vägg
   och omöjliga fästen. Kontrollera båda fästena i snitt, fri öppning,
   botten, normaler och glasyr före och efter GLB. Jämför trianglar,
   material och bildtid på dator och telefon. Upprepa bildvinklarna ovan
   med nya acceptanskrav för fästen och insida. Föreprovet låser avsiktligt
   dagens brister. Prova alla tre platser, åtta reserver, påfyllning efter
   kross, möbler av/på, sparning och samspel. Återställ värdändringen
   inklusive låsfilen om jämförelsen visar en regression.

## Andra versioner

[Windows-exporten](../../../tools/unreal-engine/export-coffee.js#L105)
använder samma `buildCups`, läser `cup.plain.color` och sätter insidan
dubbelsidig. [Kaffebyggaren](../../../tools/unreal-engine/python/build_coffee.py#L712)
använder de exporterade kopparna. `node tools/unreal-engine/dishes-contract.mjs --check`
passerade med sju diskbara typer. Kontraktet inkluderar filhash för
`src/cups.js`. Vid modellbytet behöver vi uppdatera kontraktet och prova
export, ombygge och spel i Windows med motsvarande bilder eller länka
ett separat portningsärende. Här granskades källorna utan editorbygge.

[Kvarterets interiör](https://github.com/solwation/kvarteret-lunden/blob/7d943c858651161cd4a6343a12694a791239863f/src/interior.js#L854)
har en tom `cupCabinet`-referens. Vid den revisionen saknas motsvarande
kaffemugg och koppsystem. Ingen separat portning identifierades.
