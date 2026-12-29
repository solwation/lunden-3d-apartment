# #3417 · Samma figur vid nästa rumsanslutning

Spegeln i Unreal visar Anna med breddsteg 4 och längden 175 cm. Hennes startkod
`345073010c6w14n24r5y2q70` saknar båda måtten. Tidigare fick webben då välja dem
utifrån det tillfälliga spelar-id:t. Det ändrade även ansiktet och hudens detaljer.

| Anna i Chromium | 97942386 | 52c9a50a |
| --- | --- | --- |
| [Före](before.json) | steg 4, 166 cm | steg 6, 171 cm |
| [Efter](web.json) | steg 4, 175 cm | steg 4, 175 cm |

Till vänster visas den första anslutningen från välkomstmeddelandet. Till höger
visas den andra, där en uppdatering kommer efter välkomstmeddelandet. Kameran
följer huvudet så att det går att jämföra ansiktet. Längden mäts separat.

![Anna före ändringen](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/5ab9ba545fd8969e683bb6efefa3bd08b3ee08a1/docs/verification/3417/before/anna.png)
![Anna efter ändringen](portrait-0.png)

## Samma fyra profiler i Windows och på webben

| Fall | Breddsteg | Längd | Unreal | Chromium |
| --- | ---: | ---: | --- | --- |
| Anna, ny profil | 4 | 175 cm | [Spegel](mirror-0.png) · [Medspelare](peer-0.png) | [Båda anslutningarna](portrait-0.png) |
| Klara, äldre sjusiffrig kod | 4 | 175 cm | [Spegel](mirror-1.png) · [Medspelare](peer-1.png) | [Båda anslutningarna](portrait-1.png) |
| Vera, valda mått | 8 | 189 cm | [Spegel](mirror-2.png) · [Medspelare](peer-2.png) | [Båda anslutningarna](portrait-2.png) |
| Arne, 60 tecken i tillägget | 4 | 175 cm | [Spegel](mirror-3.png) · [Medspelare](peer-3.png) | [Båda anslutningarna](portrait-3.png) |

[Windowsmätningar](result.json) och [webbmätningar](web.json) använder
[samma fyra provfall](../../../tools/unreal-engine/wire/avatar-room.json).
Varje prov granskar sin del av överföringen. Inget prov kräver ett publikt rum
eller en installerad uppdatering.

- `Editor.Python.Lunden.test_avatar_room` med `-WithRhi` startar fyra spelomgångar
  med isolerad sparning. Det läser ut namn och kod i `LocalFrame` och jämför
  spegelns mått, kod och hudmaterial med medspelaren som `ApplyPeers` skapar
  för vardera id:t. Det kontrollerar även att den sparade koden är oförändrad.
- `dotnet test unreal/Launcher.Tests -c Release` kontrollerar uppdelningen i
  `av` och `ax`, gränserna, markören `s9` och båda riktningarna via en lokal
  Worker. Testet av stående, hukande och sittande spelare använder också
  normalbredden `d1` i motsvarande webbmeddelande.
- Kör webbplatsen lokalt på port 8417 och kör sedan
  `tools/browsertest.sh node tools/unreal-engine/tests/avatar-room.cjs http://127.0.0.1:8417 /tmp/after3417`.
  Byt utdatakatalog och lägg till `--before` för tidigare meddelanden.
  Provet använder `cleanState`, `Ghosts.message` och webbens porträttrendering.

## Resultat den 29 december 2026

Alla fyra profiler fick samma kod, mått och huddetaljer i spegeln och vid båda
anslutningarna i bägge klienterna. Windowsbilderna är tagna på olika platser
och i olika ögonblick av figurens rörelse. Ljuset skiljer sig och Klara blinkar
i spegeln. Bilderna visar även att Arnes accessoarer är kvar efter packningen.

Unreal godkände provet och rapporterade två tidsgränser för motorns uppkopplingskontroll
(`generate_204`). Launchersviten på Linux gav 322 godkända prov och noll fel.
Åtta Windows- och publiceringsprov hoppades över. Alla tio prov av isolerade
sparningar godkändes.

## Kompatibilitet

Launchern lägger till saknade mått vid sändning. Anna får `d1s2`. Veras
`k8` och 189 cm behålls och hon får `d2` för äldre mottagare. Långa
koder kan packas enligt webbformatet. Gränserna är 60 tecken och 28 taggar i
tillägget och 256 byte för hela meddelandet. Om de nya måtten inte ryms ens
efter tillgänglig packning av ett fullt tillägg, eller om meddelandet skulle
bli för stort, skickas det tidigare tillägget oförändrat så att rörelsen når
fram. Då kan samma variation uppstå som med äldre avsändare.

Äldre installationer behöver få den uppdaterade launchern. Rummet anger inte
vilken klient som skickat en gammal kod, så webben fortsätter att tolka äldre
meddelanden som förut. Ingen sparning migreras. Ändringen gäller originalets
spel och rumsanslutning.
