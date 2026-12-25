# Kanel på innergården i Unreal

Kanel är katalogens rödrandiga Maine Coon. Unreal bygger skelettet från webbens befintliga geometri, färger, gångcykel och sittande. Utekattens ordinarie animationskod samplas till ett gångklipp på 2,786 sekunder och ett viloklipp på 2,732 sekunder. Den nativa patrullen använder alla tio källpunkter, deras väntetider och samma gånghastighet. Vid regn över 0,12 göms katten och visas åter vid torrt väder.

## Spelprov

Play-in-Editor kördes i ordinarie `L_Lunden` på Unreal Engine 5.8.4 med D3D12, `-RenderOffscreen` och `-nosound`. Unreal-fönstrets handtag var 0 vid kontroll. Både kattbyggaren och `compose_world.py --check` avslutade med kod 0. Automation gav ett godkänt prov. Dess enda varning var en tidsgräns i en bakgrundskontroll av internetanslutningen.

- Gången höll 42,000 cm/s. Benen rörde sig 10,67 cm mellan två gångprover. Riktningen från kropp till nos låg i färdriktningen med skalärprodukten 1,000.
- Vid första stoppet nådde katten exakt `[-2900, 2000, 0]` cm. Den stod kvar när gång gick över i sittande och tog sedan vid på nästa sträcka. Provet använde 8 cm av den ordinarie ansatsen och kortade ned väntan efter att källans 70 sekunder verifierats.
- Regn 0,8 dolde katten. Regn 0,0 gjorde katten synlig igen. Importen innehöll 47 skelettben. Spelprovet läste 21 av dem samt nos och kropp som kontrollpunkter.

## Bilder från samma möte

Webb och Unreal använder samma ögon- och kattposition efter axelbytet samt samma kamerariktning. Båda körningarna använder den 15 juni kl. 14. Webbfotona använder originalappens Kanel i gång respektive sittande, med klockan fryst så att placeringen kan matchas. Samtliga bilder är ursprungliga PNG-filer på 1280 × 720.

| | Webb | Unreal |
|---|---|---|
| Gång | ![Kanel går i webbversionen](kanel-walking-web.png) | ![Kanel går i Unreal](kanel-walking-unreal.png) |
| Vila | ![Kanel vilar i webbversionen vid gungan](kanel-resting-web.png) | ![Kanel vilar i Unreal vid gungan](kanel-resting-unreal.png) |

![Kanel sitter vid gungan i Unreal, fotograferad från den fria sidan](kanel-resting-clear-unreal.png)

Gungans stolpe skymmer katten delvis i det första viloparet. Extravyn visar den från andra sidan vid samma punkt. Den direkta Unreal-rapporten för extravyn blev godkänd med kod 0. Den omgivande WSL-processen tog emot SIGTERM efter att bilden sparats och returnerade kod 143. PNG-filens alla block och dekomprimerade bildrader verifierades.

I gångbilderna täcker de orange delarna 209 pixlar på bredden i webben och 162 i Unreal. Det råa paret visar skillnaden i bildutsnitt. En provyta på ryggen gav median-RGB `(247,153,99)` på webben och `(233,125,32)` i Unreal. Värdena återspeglar även ljuset, tonmappningen och gångfasen i respektive bild. Webben har tydligare skuggor och grönare gräs i de här vyerna. Kanel använder källans palett i båda versionerna. Webbens riktade stråstruktur och pälsglans från `catfur.js` återstår i Unreal.

## Underlag

Gårdsexporten från `b3420cced1beae3104eb145d0146478c51ebdf3d` passerade `check-export.mjs` med 73 unika noder. Kanel-filen har SHA-256 `0586153fa8173829297772699c7206cd0c4bb9416921232a57e5bf58553a7e82`. De 85 befintliga binära geometriaccessorerna i gårdsfilen var identiska med releaseunderlaget. Den enda skillnaden gällde bouletavlans canvas. Skelettexporten skrevs in som ensam ny GLB i testkopian, tillsammans med mätposten `interaction.courtyardCat`.

Testkopian kom från Windows-bygget för 0.2.13 vid `b81083ad`, vars importmanifest pekar på `def856ac2`. Samtliga 285 versionerade Unreal-paket jämfördes byte för byte med projektbasen `89eec1c935ec60a32089c0fdbdcc8951d59d987a`. De var oförändrade efter nativbygget, inklusive `L_Lunden.umap`. Testet genererade kattpaketen och uppdaterade den befintliga genererade gårdsinteraktionsnivån.

Webbens befintliga test för patrull och jakt passerade 17 kontroller. Koordinatomräkningen passerade 38 kontroller. Bilderna gäller en lokal körning av originalprojektet. Uppföljningen i [#2344](https://github.com/solwation/lunden-3d-apartment/issues/2344) omfattar fler ute- och innekatter, timme och årstid, vardagsaktiviteter och jakt, klappning, bärande, släpp, andra spelares vy och bestiariets foton.

## Importkontroll inför Windowsrelease

Ordinarie `import_world.py --zones gard` och dess separata `--check` blev godkända på samma export. Importen stämplade 46 gårdspaket och 17 paket i `Generated/gard-kanel`. Båda zonernas importer kontrollerades byte för byte. Den separata skelettimportören ingår i synkens byggarfingeravtryck. Den härledda gårdsnivån länkar till de stämplade skelettpaketen. Ett nytt dolt D3D12-spelprov med dessa paket avslutade 0 och bekräftade gång, vila, fortsatt patrull och regngränsen igen.

Releaseverktygets ordinarie zonkontroll accepterade båda zonerna före och efter spelprovet. I en separat kopia gav samma releaseverktyg kod 1 för saknad stämpel, felaktig exporthash, oläsbar stämpel och ett ändrat Unreal-paket. Den avgränsade positiva kontrollen nådde projektets krav på en full synk före release. Alla sju befintliga test för importgrinden blev godkända.

## Kanel as an outdoor cat, and the acceptance run (2026-12-25, `final/`)

Kanel no longer has a patrol of its own: it is one of the twelve outdoor cats, so it chases butterflies and greets Sotis
nose to nose as on the web. The older `kanel-*` pictures above show the patrol that is replaced.

Rendered PIE on Windows (UE 5.8.4), after a full `sync-import.ps1`:

- `test_outdoor_cats`: passed. Asserts the Sotis and Kanel nuzzle, the `kanel-chase` scene (Chase clip, butterfly at its
  baked place), taking, petting, carrying and putting down an outdoor cat, and everyday activities (wash, walk, hunt).
- `test_indoor_cats` and `test_cat_carry`: passed. The same encounter indoors, and another player's carried cat from a
  `peers.csv` written by the test (not two running games).
- Web pair `final/kanel-chase-web.png` (`outdoor-cats-web.cjs`, the same second of the same baked day).
- `test_bestiary`: Djurboken discovers Kanel as an outdoor cat and stays undiscovered in rain (the test now holds her
  visitor layer off). It still fails on the photo itself, which is black: #3303.
- Not tested: a packaged build, two running games, physical mouse or gamepad.

Intended difference: far from the visitor the web keeps a cat on its loop, while Unreal plays the baked outing (#2654),
so the grey cat in the background sits in Unreal and walks on the web.
