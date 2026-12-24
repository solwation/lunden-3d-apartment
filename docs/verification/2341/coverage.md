# G13 i L1007

Kartläggningen för [#2341](https://github.com/solwation/lunden-3d-apartment/issues/2341) utgår från `a4f188ca69fd7f302b74545f2adec6c23f4d61fb`. Webbens matdokument och källfiler för matlagning, kaffe, kyl och disk, samt ugnens och hällens Unreal-filer, kontrollerades mot huvudgrenen `263b10cc10fa2d17da5b1105ffdc13012c4c33b3` och hade samma innehåll. Chromium exporterade 99 filer med 13 652 noder från 507 källor. Webbens receptkontroller passerade 5/5. [Matdokument](https://github.com/solwation/lunden-3d-apartment/blob/a4f188ca69fd7f302b74545f2adec6c23f4d61fb/docs/development/food.md)

Äggprovet från hällen visar hela vägen från förvaring till rester och omstart under stekning. Kaffekörningen visar en dryck fram till servering och omstart under bryggning. Tabellen länkar till de tidigare Windows-körningarna för varje familj.

## Recept och apparater

| Recept eller apparat | Provat i Unreal | Kvar |
| --- | --- | --- |
| Häll, stekpanna och ägg | Äggkartongen från kylen, ägg i pannan, omstart under stekning, servering på tallrik, halv portion kvar efter nästa omstart och diskning av pannan. 50/50 i [häll- och tallriksprovet](https://github.com/solwation/lunden-3d-apartment/blob/28117fe44/docs/verification/2874/result-plate.json). Fiskpinne steks och tas ur pannan, inklusive stekljud, 55/55 i [ugn- och hällprovet](https://github.com/solwation/lunden-3d-apartment/blob/ebeda41d4/docs/verification/2874/result-oven-pan.json). Korv kan stekas i [3ae9924be](https://github.com/solwation/lunden-3d-apartment/commit/3ae9924be), och fångad fisk i [#2697](https://github.com/solwation/lunden-3d-apartment/issues/2697). | F-återställning i [#3156](https://github.com/solwation/lunden-3d-apartment/issues/3156). [#3257](https://github.com/solwation/lunden-3d-apartment/issues/3257) rättade den smutsiga pannans plats när lådan var öppen vid omstart. |
| Mikrovågsugn och frysrätter | Lucka, tid, ström, paus och omstart, 26/26 i [#2640](https://github.com/solwation/lunden-3d-apartment/tree/abbae786b/docs/verification/2640). Billys packas upp, läggs på tallrik, värms, återläses varm och äts i [#2933](https://github.com/solwation/lunden-3d-apartment/commit/b192c223b). Provet placerar kartongen utanför frysen via testuppställningen. Gorbys använder samma kod med egen text och tre bett. Gorbys återstår att köra separat. Ljud, lampa och snurrtallrik i [#2934](https://github.com/solwation/lunden-3d-apartment/commit/e55a77094). | Kartongens öppning och synliga innehåll, prassel, tuggljud och livsnamn följs i [#3172](https://github.com/solwation/lunden-3d-apartment/issues/3172). Ätanimation och den explicita vägran att köra lös mat i mikron utan tallrik ligger kvar. Spill på golvet följs i [#2900](https://github.com/solwation/lunden-3d-apartment/issues/2900). |
| Ugn och plåt | Kyckling från kyl till plåt, strömpaus, tillagning, bevarad placering och stekgrad efter omstart. Fiskpinne från frysen via plåten till tre tuggor. 42/42 inklusive luckljud i [#2872](https://github.com/solwation/lunden-3d-apartment/tree/d55462bef/docs/verification/2872). Fryspåse, lös plåt, vanlig ugnsvärme, servering och omstart, 35/35 i [pommesprovet](tray-fries-result.json). | Plocka loss och äta kycklingbitar (nya bärbara föremål i handen). Korv på plåten se raden för korv i apparaterna. |
| Klotgrillarna och varmkorv | Båda grillarna, hel kyckling, fångad fisk, korv, korvbröd, sparning, rök och fräs i [#2873](https://github.com/solwation/lunden-3d-apartment/tree/7738befc7/docs/verification/2873). | Öppning och antal i korvpaket och brödpåse, lägga tillbaka rå korv, varmkorvspoäng, ätanimation och röken under fläkten och när kylen stängs. Paket- och tuggljud i [#3097](https://github.com/solwation/lunden-3d-apartment/issues/3097). |
| Kyl/frys, kalla drycker och smörgås | Mjölk från kylen till glas, dricka, diska och läsa tillbaka, 30/30 i [#2641](https://github.com/solwation/lunden-3d-apartment/tree/b24f272ad/docs/verification/2641). Öl, kyckling och fiskpinnar går att ta i [#2847](https://github.com/solwation/lunden-3d-apartment/tree/b53b2b5de/docs/verification/2847); mjölkrestock [#2912](https://github.com/solwation/lunden-3d-apartment/issues/2912), kranvatten [#2914](https://github.com/solwation/lunden-3d-apartment/issues/2914), drickrörelse [#2915](https://github.com/solwation/lunden-3d-apartment/issues/2915) och smörgås/tillbehör [#2916](https://github.com/solwation/lunden-3d-apartment/issues/2916). | [#2910](https://github.com/solwation/lunden-3d-apartment/issues/2910) äger återstående disk, inklusive vinglas. Öldrickandet återstår att verifiera. [#2847](https://github.com/solwation/lunden-3d-apartment/issues/2847) visar uttag, placering och återlämning. |
| Kaffe | Bryggprocess pausad på 4,37063 s, omstart med samma vätskemängder, fortsatt bryggning, serverad kopp och 75 % kvar i kannan efter ny omstart. 22/22 i [#2341:s kaffekörning](https://github.com/solwation/lunden-3d-apartment/tree/def856ac2/docs/verification/2341). Ljud [#2643](https://github.com/solwation/lunden-3d-apartment/issues/2643), ånga/damm [#2875](https://github.com/solwation/lunden-3d-apartment/issues/2875), mjölk 24/24 i [#2913](https://github.com/solwation/lunden-3d-apartment/issues/2913). Den inaktuella kaffeblueprinten efter [#3132](https://github.com/solwation/lunden-3d-apartment/issues/3132) byggdes om för [Windows 0.2.23](https://github.com/solwation/lunden-3d-apartment/commit/3635b58c33281a9c48b314f71c25ba06509145da) ([#3155](https://github.com/solwation/lunden-3d-apartment/issues/3155)). Senare ombyggnad och kaffekoppsdisk 35/35 i [#2910](https://github.com/solwation/lunden-3d-apartment/tree/4d26bb8d2/docs/verification/2910). | Koppsmuts har levererats. Övrig disk enligt [#2910](https://github.com/solwation/lunden-3d-apartment/issues/2910). |
| Luftfritös | E skjuter ut den befintliga korgen. En fiskpinne från frysen läggs i korgen, tillagas och tas ut med E. Panel, strömpaus och omstart under paus, med ugnens lucka och data bevarade separat. 20/20 i [fiskpinneprovet](air-fryer-result.json). Fryspåsen fyller korgen med pommes, som tillagas, tas upp i buntar och äts en i taget. 24/24 i [pommesprovet](fries-result.json). Fläkt vid uppvärmning och tre pip vid naturligt slut, 13/13 i [ljudets spelprov](fryer-audio-result.json). | Flera serverade pommesbuntar samtidigt. Fräsljud och rök från bränd korv i korgen i [#3097](https://github.com/solwation/lunden-3d-apartment/issues/3097). |
| Korv på ugnsplåten och i luftfritösen | Korv ur paketet till plåten i ugnen och till fritösens korg, ett slags mat per kärl, tillagning, omstart under tillagningen, uttag med tom hand och ätning. [Spelprov](sausages/README.md). | Fräsljud och rök i korgen. |
| Brödrost, frukt och glass | Frukten går att äta med tuggor, skal och skrutt (`test_fruit`, [bild](fruit/bites.png)). Bitar av den tillagade kycklingen går att bryta loss och äta (`test_chicken_pieces`, [bild](chicken/leg-in-hand.png)). Ölen i kylen går att dricka och slänga (`test_beer`, [bild](beer/sip.png)). | Brödrost och glass från frysen; delade tuggor (#2774). |

[#2341](https://github.com/solwation/lunden-3d-apartment/issues/2341) behöver länkar till genomförandeärenden för de avgränsade resterna innan det stängs. [#3094](https://github.com/solwation/lunden-3d-apartment/issues/3094) beskriver hur rester tas upp när arbetet startar.

## Rått ägg vid ugnen

Windows-provet kördes på `L_Lunden` i Unreal Editor 5.8.4 (58902052), med D3D12 på RTX 3080 och `-RenderOffscreen`. Testet använder spelarens ordinarie E-bindning och återställer de lokala sparfilerna efteråt. Från kylen tog spelaren kartongen, ställde den på en fri golvyta, öppnade den och tog ett rått ägg. E i den öppna ugnen med tom plåt gav ”Ägg steker man i stekpannan”. Tillagningen startade aldrig och ägget låg kvar i handen. Totalt passerade 65 kontroller, inklusive de tidigare fallen med kyckling, fiskpinne och omstart. [Spelbild](egg-refused-by-oven.png) · [Mätresultat](oven-egg-refusal-result.json)

Första körningen stannade när bänkvinkeln träffade lådans interaktionsyta. Omprovet flyttar bara kartongens avställningspunkt till golvet. Mätresultatet räknar upp fyra ytterligare bilder av redan dokumenterade ugnsfall. Källan till den nya spelbilden och mätresultatet är `a4f188ca69fd7f302b74545f2adec6c23f4d61fb`.

Provkopian synkade exportzonerna `l1007` och `l1007-hob`. Hällagret, kökets interaktionslager och handens genererade beroenden uppdaterades lokalt. Ugnslagret återanvändes efter att hela dess sparade recept jämförts med den nya exporten. Provkopian använde de publicerade kökstillgångarna och provet kördes i editorn. En paketerad Windows-version provades inte här.

På huvudgrenen efter provrevisionen ändrar `c24c7ddbd8a1e6f88ea389ee801fd6cdb99538f6` hällens `CleanUp` och taggen för att lägga undan en tom panna. Äggprovet använder kylkartongen, hällens råa ägg och ugnens E-hanterare. Det anropar ingen städfunktion. Ändringen lämnar webbens recept och ugnens klass oförändrade. Siffran 65/65 hör till den tidigare revisionen. [Hällens ändring i #2837](https://github.com/solwation/lunden-3d-apartment/commit/c24c7ddbd8a1e6f88ea389ee801fd6cdb99538f6)

## Fiskpinne i luftfritösen

Windows-provet kördes på `L_Lunden` i Unreal Editor 5.8.4 (58902052) med D3D12 och `-RenderOffscreen`. Chromium-exporten utgick från `cd7c61904bed64bd090d017d56a8d392ede0508d` med portens källändringar. Exportkontrollen hittade 99 filer, 13 653 noder och 508 källor. Båda delarna av fritösen exporterades från webbens modell. Den befintliga korgens åtta synliga delar följde med i dess 20 cm långa rörelse.

Spelaren tog den befintliga fiskpinnen ur fryspaketet och tillagade den med E. Panelen visade 200 °C och tid, spärrade start med korgen ute och visade `End` när fiskpinnen var gyllene. Spelprovet läste en äldre sparfil med ugnsdata, pausade en körning med 14,90456 sekunder kvar och läste tillbaka samma återstående tid, korgläge och fiskplacering efter omstart. Ugnsluckan och ugnens tidigare data var kvar. När strömmen kom tillbaka gick körningen klart, och samma fiskpinne kunde tas ur korgen.

Första spelprovet nådde den öppna frysdörrens interaktionsyta när spelaren skulle lägga fiskpinnen i korgen. Omprovet flyttade spelarens ståpunkt förbi dörren och passerade 20/20. [Panel under nedräkning](air-fryer-countdown.png) · [Gyllene fiskpinne i den öppna korgen](golden-fish-finger-in-air-fryer.png) · [Mätresultat](air-fryer-result.json)

Ugnens ordinarie spelprov kördes om med samma ombyggda ugnsklass och den riktade scenimporten. Alla 65 kontroller av bland annat kyckling, fiskpinne, äggvägran och sparning passerade. [Ugnens regressionsprov](air-fryer-oven-regression.json)

## Pommes i luftfritösen

Porten använder webbens fryspåse, grepp, placering och receptvärden. Påsen räcker till sex hällningar om 18 pommes, och korgen rymmer två hällningar. Efter 17 sekunders sammanlagd uppvärmning går det att ta fyra pommes åt gången. Varje vanlig E-tugga tar en pommes ur bunten. Spelaren kan lägga ifrån sig eller stoppa undan bunten och fortsätta äta den senare. Påsens, buntens och apparatens data använder spelets ordinarie sparning.

Porten använder en återanvändbar pommesbunt för båda apparaterna. Flera samtidigt upplagda buntar, synlig hällrörelse, ånga, svalning, ljud, statistik och delning i nätspel återstår.

Windows-provet på `L_Lunden` kördes i Unreal Editor 5.8.4 (58902052) med D3D12 och `-RenderOffscreen`. Chromium exporterade 99 filer, 13 652 noder och 508 källor från `c8820057630564d0c05eb6af2c42f3f06333fbb0` med portens källändringar. Exportkontrollen och webbens fem receptkontroller passerade. Provkopian synkade zonerna `l1007` och `l1007-hob` och byggde kökets interaktionslager, ugn och hand.

Det första spelprovet tog rätt påse och hällde 18 pommes med E. Påsens tjocklek uppdaterades först efter att beräkningen ändrats till flyttalsdivision. Omprovet passerade 24/24. Med en fiskpinneprofil som saknade pommesfält startade påsen full. Korgen tog emot 18 pommes och vägrade fiskpinnen. När korgen öppnades hade timern 16,641 sekunder kvar och pommesen 3,359 sekunders tillagning. Båda värdena återlästes efter omstart. Korgen fortsatte tillaga när den stängdes och pausade när strömmen försvann. Vid `End` var pommesen gyllene och E tog fyra till handen. De fyra och de 14 kvarvarande i korgen återlästes, sedan tömde fyra E-tryck bunten.

[Pommes i den öppna korgen](golden-fries-in-air-fryer.png) · [Serverad bunt och pommes kvar i korgen](served-fries-from-air-fryer.png) · [Mätresultat](fries-result.json)

Samma Windows-bygge passerade även 20/20 kontroller av fiskpinnen i luftfritösen och 65/65 av den ordinarie ugnen och hällen. [Fiskpinnens regressionsprov](fries-fish-regression.json) · [Ugnens regressionsprov](fries-oven-regression.json)

## Pommes på ugnsplåten

Samma fryspåse kan fylla en plåt som står på en yta eller ligger på gallret i den öppna ugnen. Pommesen följer med när spelaren bär plåten och skjuter tillbaka den med E. Den stängda ugnen tillagar dem med webbens hastighet 0,8. När ugnsluckan öppnas eller strömmen går pausar tillagningen. Apparaterna sparar mängd och tillagning var för sig. Påsen räknar lyckade hällningar och kan fylla det andra kärlet när den första lasten är borta.

Spelaren använder ugnsplåten bara för en sorts mat åt gången. Att sikta på den tomma ugnens öppning, försöka hälla i det andra kärlet eller fylla på efter att tillagningen börjat lämnar påsens innehåll oförändrat. Färdig pommes kan tas med E till samma serveringsbunt och ätas en i taget.

Windows-provet på `L_Lunden` kördes i Unreal Editor 5.8.4 (58902052) med D3D12 och `-RenderOffscreen`. Chromium exporterade 99 filer, 13 652 noder och 508 källor från `0b30fac66f118f1e0ee2f45d6a3d53eea29725d1` med portens källändringar. Exportkontrollen och webbens fem receptkontroller passerade, inklusive att pommesen ryms på plåten. Provkopian synkade zonerna `l1007` och `l1007-hob`, byggde om kökets interaktionslager med de publicerade dörrklasserna och byggde ugnslagret.

Första spelprovet hittade en pommesmodell framför plåtens E-yta. Modellerna gjordes kollisionsfria och omprovet passerade 35/35. En sparfil med fritösdata men utan ugnspommes startade med tom plåt. Spelaren hällde 18 pommes, flyttade plåten, pausade tillagningen efter 2,210 sekunder och fick tillbaka samma stekgrad efter omstart. Ugn och fritös behöll sina egna värden. E tog fyra gyllene pommes och lämnade 14 på plåten. Efter nästa omstart fanns de fyra i handen och spelaren åt dem med fyra E-tryck.

[Pommes på ugnsplåten](golden-fries-on-oven-tray.png) · [Serverad bunt](served-fries-from-oven-tray.png) · [Mätresultat](tray-fries-result.json)

Samma Windows-bygge passerade 24/24 för [pommes i luftfritösen](tray-fries-fryer-regression.json), 20/20 för [fiskpinne i luftfritösen](tray-fries-fish-regression.json) och 65/65 för [ordinarie ugn och häll](tray-fries-oven-regression.json).

## Luftfritösens ljud

Fläkten hörs när luftfritösen värmer. Korgöppning och strömbortfall pausar både timer och fläkt. När korgen stängs eller strömmen återkommer fortsätter båda. Efter omstart fortsätter pågående uppvärmning med fläkt. När timern når noll visas `End`, fläkten tonar ut och klarsignalen spelar tre pip. Efter omstart från `End` och vid manuellt stopp är klarsignalen tyst.

Windows-provet på `L_Lunden` kördes i Unreal Editor 5.8.4 (58902052) med D3D12, `-RenderOffscreen` och aktiv ljudmixer. Koden utgick från `e4858904a60080b2513b90b40182219a4938486c`. Exportkontrollen verifierade de 99 filerna med 13 652 noder och 508 källor mot samma revision. Provkopian återanvände exporten från pommesporten och byggde om ugnslagret. De 13 kontrollerna kördes över tre spelsessioner. Mixern spelades in direkt i Unreal. Mätningen fann exakt tre toppar vid 2 350 Hz med 0,32 sekunders mellanrum, alla vid naturligt avslut. Fläktens frekvensband var 21–24 gånger starkare under uppvärmning än under paus eller vila.

[Panelen vid naturligt slut](fryer-finished.png) · [Ljudutdrag från Unreal](fryer-audio.wav) · [Mätkurva för klarsignalen](fryer-audio-spectrum.svg) · [Ljudmätning](fryer-audio-measurement.json) · [Spelprov](fryer-audio-result.json)

Samma bygge provades separat med [fiskpinnen i luftfritösen](fryer-audio-fish-regression.json) och [ordinarie ugn och häll](fryer-audio-oven-regression.json). Första ugnsprovet passerade 65/65 i spelet, men Unreal fick slut på minne vid export av automationsrapporten efter återkommande varningar från en fågel utomhus. Omprovet bad om loggnivån `Error` för `LogScript` och `LogAutomationController` och avslutades med exitkod 0.

## Luftfritösens bakre ventil

Ventilen på höljet glöder orange medan fritösen värmer. Ljuset tonar ut när korgen öppnas, strömmen bryts eller tiden tar slut. Bränd fiskpinne och brända pommes ger rök under fortsatt uppvärmning. Korgen kan dras ut utan att ventilens läge ändras.

Windows-spelprovet på `L_Lunden` kördes med D3D12 och fast 20 Hz på kökskoden från `836807166` med ventiländringen. Den lokala provkopian återanvände lägenhetens tidigare export. Källorna för fritös, pommes, fiskpinne och exporten av kökets apparater var identiska med kontrollpunktens bas. Ventilprovet passerade 22/22 och pommesprovet 24/24 via ordinarie E. Efter öppning låg frysdörrens träffyta på (467, 460, 94) cm och påsen på (437, 517, 172) cm. Den bakre ventilens rök syns svagt ovanför locket. Spelprovet mätte också när röken slogs på och av för båda recepten.

[Vilande ventil](fryer-vent-idle.png) · [Ventil under uppvärmning](fryer-vent-heating.png) · [Bränd fiskpinne](fryer-vent-smoke.png) · [Ventilens spelprov](fryer-vent-result.json) · [Pommes från fryspåse till sista tuggan](fryer-vent-fries-regression.json)

## Fångad fisk på ugnsplåten och i luftfritösen

En fångad fisk som inte är påbörjad läggs med E på ugnsplåten eller i den utdragna korgen, tillagas där i webbens takt
(ugnen 0,8, luftfritösen 1), klarar en omstart mitt i tillagningen och tas ut med tom hand. 26/26 i
[fiskprovet](fish/README.md), ugnsregression 65/65. Delar även [#2355](https://github.com/solwation/lunden-3d-apartment/issues/2355)
(#1881 på webben).
