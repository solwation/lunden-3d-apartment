# Möbler och prylar i Unreal för [#3409](https://github.com/solwation/lunden-3d-apartment/issues/3409)

Under **Paus → Inställningar → Spel** visar **Möbler och prylar** det aktuella läget.
Valet sparas lokalt som `furniture`. F används redan för att lägga tillbaka picknicksaker och
för att ta i vid utegymmet. Båda funktionerna är kvar.

![Pausmenyn med möbler och prylar av](menu.png)

## Webb

Kör `tools/browsertest.sh node tools/unreal-engine/tests/furniture-visibility.cjs docs/verification/3409`
med Playwright och lokala three 0.170.0. Webbläsaren läser enbart lokala filer.
Kameran står vid 4,10 × 8,50 m, 1,62 m över golvet, och tittar mot soffan på 0,65 m höjd.
Webbens vertikala synfält är 72°. Vid 16∶9 motsvarar det Unreals horisontella synfält på 104,5°.
Bilderna behåller respektive spelfönsters proportioner.

| Mätning i [web.json](web.json) | [På](web-on.png) | [Av](web-off.png) | [Åter](web-restored.png) |
| --- | ---: | ---: | ---: |
| Plattformar | 25 | 12 | 25 |
| Mål på gården | 17 | 17 | 17 |
| Möbelytor nere / uppe | 63 / 24 | 14 / 0 | 63 / 24 |
| Gånghinder nere / uppe | 1296 / 252 | 1100 / 156 | 1296 / 252 |

## Windows PIE

| Läge | Webb | Windows PIE | Gång framåt med W | Höjd under fötterna vid soffan |
| --- | --- | --- | ---: | ---: |
| På | ![Webb med möbler](web-on.png) | ![Unreal med möbler](unreal-on.png) | 153,87 cm | 47,15 cm |
| Av | ![Webb utan möbler](web-off.png) | ![Unreal utan möbler](unreal-off.png) | 304,73 cm | 2,15 cm |
| På igen | ![Webb efter återställning](web-restored.png) | ![Unreal efter återställning](unreal-restored.png) | 153,87 cm | 47,15 cm |

[Huvudprovet](../../../tools/unreal-engine/tests/test_furniture_visibility.py) använder knappens klickhändelse,
nedpil och Enter samt riktning ned och den nedre handkontrollknappen via Unreal. Det kontrollerar texten,
den sparade inställningen och återgången till spelet. Ingen fysisk handkontroll användes.

[Mätningen](result.json) omfattar 2745 aktörer, inklusive underordnade delar. Efter en promenad
går ingen av dem att se eller träffa med möbler av. En del köksmodeller styrs varje bildruta, så provet läser
även deras rotkomponenter. Sittplats 4 går från valbar till inget mål och tillbaka. Detsamma gäller målet
för en upptagen plats. Ett försök att sitta med möbler av lämnar spelaren stående. När möblerna visas igen
kan spelaren sätta sig och resa sig.

Den andra spelstarten läser av-läget. Provet anropar menyns återställning vid nivåbyte, kontrollerar att
samma val läses igen och simulerar godkänt svar på begäran om möbleringsläge. Då visas möblerna och
det nya läget sparas. Julgranens gånghinder är avstängt i juni och påslaget i december.

![Återställd vy vid aktivering av möbleringsläget](unreal-restart-edit.png)

### Dagsljus med stillastående kamera

Tidigare syntes [ränder på golvet](before-cut-still.png) där mattan låg. När spelaren
[vände sig bort och tillbaka](before-cut-turn.png) försvann de. Nu markerar menyn ett kameraklipp
när spelaren återupptar spelet efter en godkänd växling. Då försvinner ränderna redan
[med orörd kamera](unreal-off-still.png). [Efter vändning](unreal-off.png) ser golvet likadant ut.

I bilderna på 1280 × 720 pixlar jämförde jag området x = 870–940, y = 430–477, räknat från noll
uppe till vänster. För varje pixel tog jag medelvärdet av rött, grönt och blått och jämförde före och
efter vändningen. Kvadratiskt medelvärde av skillnaden sjönk från 6,51 till 1,14 på skalan 0–255.
Den största absoluta skillnaden sjönk från 56 till 6,67.

### Upprepa provet

Kopiera ett av skripten `tools/unreal-engine/tests/test_furniture_*.py` i taget till projektets
`Content/Python`. Kör `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_visibility`
och byt det sista ledet till `test_furniture_interrupt`, `test_furniture_items`, `test_furniture_kitchen`
och `test_furniture_media`. Lägg till `-WithSound` för medieprovet. Ta bort testkopian efter varje körning.
Sparfilerna isoleras och återställs efter provet. Linux har kontrollerats med lokala skriptprov, utan
spelstart i Linux.

Gång, media och föremål kördes om efter justeringen av bildhistoriken. Bilderna från köks-
och avbrottsproven togs med samma aktiverade meny före den justeringen. Lokalt gick 49 Pythonprov
och 55 Nodeprov igenom, inklusive kontrollerna av importordningen i PowerShell.

## Motsvarigheter

Utgångspunkterna är [setFurniture](../../../src/world.js#L1291-L1321),
[toggleFurniture](../../../src/main.js#L2829-L2875), [målen](../../../src/main.js#L2546-L2554) och
[checklistan](https://github.com/solwation/lunden-3d-apartment/issues/3409#issuecomment-8180999973).

- **Värld.** [Exporten](../../../tools/unreal-engine/furniture-visibility.json) listar 268 rötter, däribland
  18 fristående grupper med skåpinnehåll, och fem enskilda delar på fasta dörrar och ugn. Menyn döljer även
  underordnade aktörer och stänger av kollisioner. Den sparar vilka aktörer som ändrades separat för varje
  egenskap. Det behövs för redan dolda interaktionsytor och synliga delar utan kollision. Säsongsmärkningen
  tas tillfälligt bort och den aktiva klockan läses om när möblerna kommer tillbaka.
- **Gång.** [70 lådor](../../../tools/unreal-engine/python/furniture_boxes.py) följer 51 möbelrötter,
  även vid flytt. Spelaren kan gå på plattformarna. Siktlinjer och placering behåller sina egna kanaler.
  Harpunlådan har redan egen kollision. PickSpot och PickTaken har geometriska sittmål som spärras lokalt.
  Fasta köksskåp, toalettlock, gårdsbänkar och gårdsbord ingår inte i urvalet.
- **Avbrott.** [PrepareFurnitureOff](../../../tools/unreal-engine/python/furniture_interrupt.py) frågar
  cykelns eller sparkcykelns ägare om avstigning och anropar StandUp för sittplatser. Först när spelaren
  står på marken och har kollision avbryts sysslorna. Det gäller båda växlingsriktningarna. Tvätt,
  disk och pågående måltider avbryts före nästa förbrukning. Redan färdigt arbete består.
- **Hand och delad värld.** [Föremålen](../../../tools/unreal-engine/python/furniture_items.py) återlämnas
  via respektive ägare. Spelaren kan byta ficka utan att visa dolda saker. Delade positioner och upptagna
  platser har företräde. Fångad fisk, hajfena och panna med ägg, smuts eller fångst får ligga kvar.
  En tidigare upphängd teckning sätts tillbaka. Inmatningen till ritbord och planscher pausas medan
  rumsmottagningen fortsätter. Nya teckningar från rummet döljs också. För måltavla och basket spärras
  bara interaktionsstrålen. Harpun, spö, gevär, ljussabel, sprej och biljardkö lämnas tillbaka.
- **Utrustning och picknick.** Jetpack och spindeldräkt återgår till sina hållare. Ballongöl hanteras av
  ballongen. [Picknicken](../../../tools/unreal-engine/python/build_picnic.py) skickar en begäran om
  återlämning endast för spelarens egen hållna sak och bara om rummet är redo utan en pågående begäran.
  Saker som en annan spelare äger eller mängden dryck skrivs aldrig över av växlingen.
- **Tvättrum och trasiga saker.** Löst papper tas bort. Mängden på rullen, hängande papper och förrådet
  med reservrullar bevaras. Handtvätt avbryts utan att räkna en slutförd tvätt. Handduksmålen byggs upp
  på nytt efter påslag. Glassplitter försvinner och trasiga saker repareras.
- **Kök.** [Köksgrafen](../../../tools/unreal-engine/python/furniture_kitchen.py) stänger lådorna före
  kyl- och frysdörrarna, stoppar apparater och tystar larm. Kaffebryggarens vatten och sump töms.
  Bryggt kaffe och sparad mat behålls. Delade portioner, koppar och fiskpinnar styrs av rummet.
- **Skärmar, ljud och djur.** [Menyn](../../../tools/unreal-engine/python/furniture_media.py) anropar
  [mottagaren](../../../tools/unreal-engine/python/furniture_media_listener.py) för tv, datorer, nyår,
  högtalare, ljusläge och bilradio. Menyn döljer ljuset från möbellampor, skåp och hallspegel utan att
  ändra strömbrytarnas lägen. Nyårsbygget placerar mottagaren efter bilradion, jetpack och ballong. Innekatten försvinner
  utom när den just satts ned eller redan är på väg ut. Dörrar lockar inte fram nya katter när möbler är av.

## Cykel, sittplats och avbrutna sysslor

[Avbrottsprovet](../../../tools/unreal-engine/tests/test_furniture_interrupt.py) använder gårdscykeln i Windows PIE. Provet sätter cykelns luftflagga och två maskintider direkt. Det jämför tillståndet i samma bildruta före och efter menyvalet. Underlaget för avslaget är jämförelsen i [resultatet](interrupt/result.json). Bilderna visar utsikten före och efter försöket.

| [Före](interrupt/bike-before.png) | [Efter avslag](interrupt/bike-denied.png) | [Efter godkänd avstigning](interrupt/bike-after.png) |
| --- | --- | --- |
| ![Spelaren håller i styret](interrupt/bike-before.png) | ![Spelaren sitter kvar](interrupt/bike-denied.png) | ![Spelaren står bredvid cykeln](interrupt/bike-after.png) |

- **I luften** avvisar menyn ändringen. Spelaren sitter kvar på samma position med samma styrning och kollision. Tvättmaskinens 15 sekunder och diskmaskinens 14 sekunder är oförändrade.
- **På marken** stiger spelaren av 90 cm åt sidan. Båda programmen stannar. Torktumlaren står kvar i fas 3, färdig. Provet startar även nya sysslor med möbler av och kontrollerar att de avbryts vid påslag.
- **Sittplats 4** lämnas innan soffan försvinner. Spelaren står på golvet med kollision och platsen är ledig (`-1`).
- **Vid hällen** avbryts knäckningen. Handen blir tom och samma råa ägg är fortfarande uttaget. Antalet tagna ägg är ett före och efter växlingen. Provet bekräftar också att spelaren kan gå igen.

| Före | Efter |
| --- | --- |
| ![Sittande i soffan](interrupt/seat-before.png) | ![På golvet efter uppresning](interrupt/seat-after.png) |
| ![Rått ägg vid hällen](interrupt/egg-before.png) | ![Avbruten knäckning](interrupt/egg-after.png) |

## Hand, placering och delat rum

Kör även [föremålsprovet](../../../tools/unreal-engine/tests/test_furniture_items.py) med filtret `Editor.Python.Lunden.test_furniture_items` och `-WithRhi`. Provet isolerar både sparfilen och ritbordets PNG. Det använder spelets plockning och fickbyte, flyttar tillfälligt plockytan till siktlinjen och växlar i pausmenyn. [Mätvärdena](items/result.json) kommer från spelvärlden och sparfilen.

**I enspelarläget** återgår den flyttade fjärrkontrollen och basketbollen i handen till sina platser. Fjärrkontrollens sparade placering rensas. En ny plockning via den gamla siktlinjen misslyckas medan möblerna är av. Skruvmejseln i första fickan går att välja och lägga undan igen. Den ligger kvar i fickan även efter påslag.

**I ett delat rum** gäller rummets senaste läge framför den lokala återställningen. Provet matar in rader i `BPC_LundenSharedThings.Step` utan nätanslutning. Det simulerar en medspelare och kontrollerar också vilka ändringar den lokala klienten skulle ha skickat.

| Före | Av, efter rummets uppdatering | På igen |
| --- | --- | --- |
| ![Fjärrkontrollen ligger på golvet](items/room-before.png) | ![Ingen av de två sakerna syns](items/room-hidden.png) | ![Bollen ligger där fjärrkontrollen låg](items/room-after.png) |

1. Fjärrkontrollen ligger vid (420, 990, 0,1) cm och en annan spelare håller bollen. De sparade placeringarna ändras inte när möblerna döljs.
2. Med möbler av tar medspelaren fjärrkontrollen och lägger bollen vid (420, 990, 11,5) cm. Båda sakerna saknar plockmål. En äldre rad för bollen med revision 3 efter revision 4 ignoreras.
3. Vid påslag går bara bollen att plocka. Rummets nya placering finns kvar på disk. Varken av eller på skickar en ny placering för något av föremålen.

**Picknicken** använder samma återlämning som F. Provet läser det utgående kommandot i en privat temporär katalog. Det innehåller en enda `shared pk put` för plats 2 vid dess hemposition. Provet inväntar inget verkligt serversvar.

### Föremål med egna regler

| Föremål | Kontroll vid växling |
| --- | --- |
| [Äpple med en tugga](items/apple-bitten.png) | Helt igen på sin ursprungsplats med noll bett, rätt modell och utan sparad förflyttning. |
| [Fisk i hand](items/catch-held-next.png), [på golvet](items/catch-landed.png) och hajfena | Båda hamnar vid spelaren. Fiskens identitet, längd, tillagning och antal bett består. Fenan flyttar inte fisken. Fiskespöet återgår till viloläge. |
| [Ritpapper](items/sheet-held-next.png) och uppsatta bilder | Ett ritat ark återgår till skrivbordets PNG. En bild som sätts upp under tiden förblir dold tills möblerna visas. Upprepade kontroller ökar inte antalet sparade dolda aktörer. En tom bildplats förblir dold. |
| Handdukar och toalettpapper | Torkningen avbryts och händerna är torra. 24 handduksdelar döljs. Siktprovet för både badrum och ugn slutar svara tills möblerna visas. Lösa papper försvinner, medan 119 återstående ark, ett hängande ark och reservlagret består. |
| Biljardkö och paket | Kön lämnar handen och köindex blir −1. Paketet återgår till platsen där spelaren lade det. Efter en kvarts sekund har det varken synliga delar eller plockmål. Vid påslag kommer tre delar och plockmålet tillbaka. |
| Måltavla och straffkastlinje | Åtta träffytor slutar blockera siktstrålen men behåller sin respons för spelarkroppen. Kastpilar, tappat magasin och mynningsflamma försvinner. Glaset lagas och 14 skärvor försvinner utan att poängen ändras. |
| Harpun, jetpack och spindeldräkt | Alla tre återgår till sin utgångspunkt med 0 cm avvikelse. Harpunen kan inte plockas genom det stängda locket. Dräkten följer åter lådan. |
| Ballongöl | Ölet återgår till den rörliga korgen med samma 165 ml kvar. |

## Köket vid avbrott och omstart

[Köksprovet](../../../tools/unreal-engine/tests/test_furniture_kitchen.py) använder en isolerad sparprofil och två spelstarter i Windows PIE. Alla 73 kontroller godkändes. Ett anrop för att kontrollera nätanslutningen nådde tidsgränsen.

![Kaffebryggare, kaffeburk och handduk före avbrottet](kitchen/kitchen-before.png)

Provet öppnar två dörrar och fem lådor i kyl och frys. Det flyttar den smutsiga stekpannan till hällen och kycklingen till bänken. Kaffebryggaren fyller 37,5 procent av kannan. Provet sätter apparaternas och larmens tillstånd för att avbryta dem samtidigt via pausmenyn.

![Köksbänken med möbler och lösa saker dolda](kitchen/kitchen-off.png)

Lådorna stängs före dörrarna. Kycklingen återgår till kylen med samma tillagningstid. Den smutsiga pannan stannar där spelaren lade den. En panna med ägg, korv eller en fångad fisk skyddas också i [mottagarens kod](../../../tools/unreal-engine/python/furniture_media_listener.py). Provet kontrollerar ljudens uppspelningslägen och larmens tillstånd. Den gulgröna disksvampen ingår i [webbens fasta kök](../../../src/interior.js#L654-L660).

![Samma kök vid nästa spelstart, med möblerna fortsatt dolda](kitchen/kitchen-restart.png)

Även efter omstart har mjölk och kylöl samma mängder, 127 respektive 83 ml. Kannan innehåller fortfarande 37,5 procent kaffe och två ägg är tagna. I enspelarläget är fiskpinnepaketet åter fullt. Pommesportioner försvinner och fritösen stannar med korgen inskjuten. Kopparna är tömda.

![Återställd köksbänk med avstängd bryggare och kaffe kvar i kannan](kitchen/kitchen-on.png)

Under avbrottet och efter omstart är bryggarens knapp, kaffet i kannan, äggen och kycklingfatet dolda. Vid påslag syns knappen, kaffet, fatet och de fyra kvarvarande äggen. Fem interaktionsmål för kaffe och fritös återgår från avstängda till aktiva. Uteplatsens ölglas förblir dolda när klockan går från 11 till 14 med möbler av och syns vid påslag en sommareftermiddag. Slutligen simulerar provet en medspelare genom att läsa in rummets tillstånd. Förpackningen saknar en fiskpinne hela tiden som medspelaren håller den, även vid växling av och på. Först när medspelaren lämnar tillbaka den är förpackningen full igen.

## Skärmar, ljud, ljus och katt

`test_furniture_media.py` körs med en isolerad sparprofil. Provet startar tre tv-apparater, den bärbara datorns bildflöde, bilradion, Sonos och ett ljusläge i Nest. När möblerna döljs stängs skärmarna av, högtalarpanelen stängs och ljusläget släpper. Sonos behåller kanal och volym. Tio mål för högtalare, datorer och tangentbord går från aktiva till noll och tillbaka till tio. Ett separat försök avslutar en pågående datorsession och kontrollerar att spelaren kan röra sig. Ljudprovet läser uppspelningstillstånd i spelet. Det mäter ingen ljudsignal. Windows ljudenhet saknar stöd för råläge här, använder 96 kHz och omvandlar från spelets 48 kHz.

I juni är granen dold. Från 1 december till och med 6 januari tar granen över golvlampans plats. Provet kontrollerar båda datumen. Alla 18 lösa lampor döljs när möblerna är avstängda, inklusive hallspegelns nattljus. Fem andra lampor behåller sin synlighet. Den tända långlampan behåller sitt strömläge. Ett extra radioförsök läser tillbaka den sparade kanalen före första uppdateringen och kontrollerar att musiken förblir avstängd.

En bestämd lottning får en katt att dyka upp vid dörröppning. Den försvinner med möblerna. När samma dörr öppnas igen i det tomma rummet kommer ingen katt. En katt som spelaren bär sätts däremot ned, slutar spinna och får gå iväg.

## Nyår i vardagsrummet

![Nedräkning och fyra glas på soffbordet](media/countdown.png)

Provet ställer klockan strax före tolvslaget. Alla tre tv-apparaterna visar nedräkningen. Provet sätter ett glas som hållet och ett som utplacerat via nyårsstyrningens tillstånd.

![Två sekunder efter att möblerna dolts](media/hidden-still.png)

Ränderna från mattan försvinner nu även när kameran står stilla. Provet jämför golvet till höger i bilden med samma plats efter att spelaren vänt sig 180° och tillbaka. I utsnittet x 625–744, y 478–537 var den största skillnaden i gråskala 12 [före ändringen](media/before-still.png) och 2 efter (0–255, PIL L). Ljuskäglorna från skärmarna och golvlampan är borta i båda fallen.

![Samma rum efter att spelaren vänt sig och tittat tillbaka](media/hidden.png)

Både glasen och deras fyra interaktionsmål försvinner. Klockan passerar midnatt. Räknaren för fyrverkerier ökar med ett medan skärmarna förblir släckta.

![Alla fyra glasen tillbaka på bordet efter midnatt](media/restored.png)

Efter påslag visar [mätvärdena](media/result.json) fyra synliga glas och fyra aktiva mål. Alla 30 kontrollerade modelldelar saknar kollision. Bara glasens mål fångar siktstrålen och inget av dem stoppar spelaren. Tv-apparaterna förblir avstängda när möblerna återkommer. I ett delat rum kan en ny version av rummets tv-läge därefter ta över. Möbelvalet skickar inget avstängningskommando till andra spelare. Provet kördes utan andra anslutna spelare.

Precis som i `src/santa.js` följer tomten med soffan. Provet flyttar klockan till julafton 15.30. Av 114 undersökta delar blockerar ingen spelaren. Tomtens kropp fångar siktstrålen under besöket. När möblerna döljs försvinner tomten och tv:n släcks. Tomten återkommer när soffan visas igen under samma besök och lämnar rummet på kvällen. En avbruten hälsning kräver en ny hälsning för att få ett paket.

## Avgränsningar

- Det befintliga Unreal-underlaget saknar kollisionsytorna för cafébordet ABORG och dess två stolar.
  [#3412](https://github.com/solwation/lunden-3d-apartment/issues/3412) följer upp den exporten.
- Glaset som serveras vid loungesoffan på webben (#117) saknas i Unreal
  ([#3413](https://github.com/solwation/lunden-3d-apartment/issues/3413)). Kylöl, ballongöl och uteplatsens
  dekorationer har skilda ägare.
- I Unreal får spelaren hälsa på tomten igen efter påslag för att få ett paket. På webben skapas paketet
  redan vid den första hälsningen.
- I föremålsprovet saknade Slate tecknet 💥 (U+1F4A5) och försökte använda ett reservteckensnitt.
  Se [#3097](https://github.com/solwation/lunden-3d-apartment/issues/3097#issuecomment-8184393322).
  Den första bilden både av fångsten i handen och av pappret visade editorn. Bilderna här visar
  respektive efterföljande bildruta.
- Unreal rapporterade tidsgräns för nätkontrollen `generate_204` i några prov.
  Proven kördes i en befintlig Windowsvärld med uppdaterade, genererade nivåer. Denna
  kontroll omfattar varken en ny paketering eller en installation.
- Två lokala körningar av `export-world.mjs --furniture-only` gav identiska filer. Exportören
  varnade för att koreanska affischer saknade typsnitt. Den här exporten sparar objektens
  identiteter och kollisionsmått och skriver inga affischbilder.
