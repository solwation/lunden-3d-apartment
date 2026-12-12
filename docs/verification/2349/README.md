# Delad världstid i Windows #2349

Startappen läser samma v2-ankare från det befintliga spelarrummet som webben och förmedlar dem till den genererade klockaktören i Unreal. Spelets befintliga himmel fortsätter att rita datum och ljus. Vid en tillfällig frånkoppling behåller klienten det senaste ankaret och räknar vidare enligt dess paus- eller tidsläge. Ett nytt välkomstmeddelande från rummet synkroniserar på nytt, även vid samma revision.

## Verifiering

- Med den riktiga lokala Workern gick en webbklient på WebSocket och Windows-startappens faktiska brygga igenom paus vid 23:59:59,850, frånkoppling, återanslutning på samma pausade revision och en ny återanslutning efter midnatt. Samma besökar-ID och samma aktuella v2-format i `w.tm` och `tm` bekräftades. Brygg- och budgettestsviten passerade 11/11. Tillägget för samma revision passerade även vid separat omkörning.
- I den ordinarie spelkartan med dold D3D12 på Unreal 5.8.4 passerade spelprovet 1/1. Den verkliga himlen visade 23:59:59,999 i 12 av 12 rutor. Vid dagbytet var avvikelsen −8 ms från projektionen. Himlen tog sedan emot en ny revision som satte tiden till 14:00 på föregående civila datum. När bryggfilen försvann gick himlen vidare 500 ms med ordinarie `TimeScale=1`. I den tidigare mätningen med spelvärldens tickklocka var avvikelsen efter renderingsstoppet −1 128 ms.
- Kompilerad klocka och ny öppning av den alltid laddade interaktionsnivån gav exakt en klocka och en Kanel. Unreal bekräftade de hårda paketberoendena från nivån till klockans Blueprint och vidare till dess StringTable. Alla 286 handredigerade pakethashar stämde före och efter. Standardkontrollen för importstämplar passerade 7/7.
- Underlaget var originalets `f9e065c8c765f1a22d5399373fe244416cdf0fd4` och full officiell webbexport från `9281af5f`. Exportgrinden bekräftade 22 filer, 10 042 nod-ID och 358 källor mot `f9e065c8`. Webbens och Workerns befintliga klockprov passerade 10/10.

WebSocket-provet använde ett lokalt rum och kördes separat från spelprovet, som läste en kontrollerad bryggfil. En full signerad Windows-kandidat ihop med en riktig mobilklient och övriga delade aktiviteters dagbyten återstår under #2349.

[Spelprovets mätvärden](world-clock.json) · [SHA-256 för originalbilder och mätvärden](sha256.txt)

![Ordinarie Windows-spelkamera med världstiden pausad vid 23:59:59,999](paused-before-midnight.png)

![Samma Windows-spelkamera efter ett nytt delat dagsljusankare](paused-in-daylight.png)

## Gruppens samlade acceptans på `ae059742` (2026-12-12)

Hela gruppen kontrollerades på `main` `ae059742`, efter att #2673 och #2674 levererats. Webb, Worker, startapp och Unreal-innehåll kom från den revisionen, och rummet var en lokal `cloudflare/dev.mjs`.

1. **Signerad Windows, webb och mobil i samma rum** (`tests/packaged-world-clock/run.sh`): godkänt (`WORLD_CLOCK_2673_OK`).
   - Windows var den installerade signerade 0.2.17 (`app-v0.2.17`, innehåll 19), den senaste som är installerad på datorn. Webben och den emulerade mobilen kom från `ae059742`.
   - **Gemensam paus vid 2026-04-15 23:59:57:** 0 ms avvikelse i alla tre klienterna.
   - **Frånkoppling och återanslutning på samma revision:** samma id för Windows (`5ebd4d8f`) och mobilen. Det gav 4 bortastängningar (4100) och 0 lämna-händelser. Windows behöll ankaret under frånkopplingen.
   - **Fortsättning förbi midnatt från mobilens klockpanel:** webben −57 ms, mobilen −106 ms och Windows −4 ms.
   - **13:30 inskrivet och pausat från webbpanelen:** 0 ms i alla tre.
   - **Händelser en gång:** exakt 4 tidsändringar skickades från klienterna, för 4 ändringar, och ingen skickades vid välkomstmeddelandet. En injicerad dubblett ignorerades av mobilen och Windows. Den sändande webbklienten tillämpade den igen utan notis. Det är samma konstgjorda fall som i #2673, eftersom Workern aldrig upprepar.
   - Inga sidfel uppstod.
   - Bilder i ordningen Windows, webb, mobil: [efter midnatt](group-after-midnight-trio.jpg) och [13:30 pausat](group-daylight-trio.jpg).
2. **Klockan i PIE på dagens innehåll** (`tests/test_world_clock.py`, D3D12): godkänt.
   - Pausad himmel −1 ms före midnatt i 12 av 12 bildrutor.
   - En ny revision satte 14:00: [bild](group-pie-paused-in-daylight.jpg).
   - När bryggan försvann fortsatte himlen 623 ms i normal takt.
   - Efter midnatt var avvikelsen −455 ms med bildrutor på 335 ms, eftersom grafikkortet delades med andra editorer.
   - Testet tillåter nu två bildrutor av eftersläpning utöver 100 ms och har längre tidsgränser för en belastad dator. Vid #2349:s första del var avvikelsen −8 ms på en ledig dator.
3. **Återanslutning och dagbyte i de delade aktiviteterna:** alla startappens `Shared*`-prov mot en lokal Worker gav 72 av 72 godkända. De täcker sängar, biljard, boule, uppdrag, bio, datorer, DJ, fiske, fotboll, hemma-tv, picknick, rum, skärmar, bad, saker och vattning, plus `PlayerBridgeTests`, `PlayerRoom` och `RoomNotices`.
   - Livsprovet med tre klienter för hållna saker (#2773) passerade på `4f0e22a1` med återanslutning för båda spelarna.
   - Uppdragens livsprov är från #2674.

[Mätprotokoll](group-result.json)

**Kvar och länkat:**
- Picknicken (#2700), fisket (#2698), DJ:n (#2690) och gesterna och samtalen (#2672) är portade sedan inventeringen i #2674. Deras återanslutning ingår i startappens prov ovan.
- Domänernas dagbyten för det som ännu inte är portat eller är halvfärdigt följer de öppna ärendena: ekorrarna #2946, ponnyerna #2962, biljard och boule #2350, fotbollen #2351, smulorna #2900, spelstriden #2356 och graffitin #2992.
- Delade saker efter ett spelarbyte: #2781.
- Chattrutan över "Spelare online": #2983.
- Mobilen var emulerad, inte en fysisk telefon.
