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
