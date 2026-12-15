# Delad sprejfärg i Unreal (#2992)

Webbens sprejfärg (#1707, #1724) delas nu med Windows-spelet. Launchern (`unreal/Launcher/SharedGraffiti.cs`) talar
webbens skvallerprotokoll med spelarrummet (`gf`-ögonblicksbild, vidarebefordrade fläckar, `ask`), skickar bara det
rummet saknar i block om högst 120 fläckar och högst var 1,2 s, och sparar unionen i `graffiti.json` i webbens
localStorage-format (`{ v: 1, s }`, 72 h, högst 1200 fläckar). Spelet (`build_graffiti.py`, `BP_LundenGraffiti`) ritar
fläckarna från `graffiti.csv` som en enda instansierad komponent och har `AddSpot` som ingång för sprejburkarna (#3078).

## Prov

- `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Graffiti` (WSL, .NET 10): 3 av 3 godkända. Formatet,
  gränserna och axlarna; inget skickas före rummets ögonblicksbild och bara det rummet saknar; och en körning mot en
  lokal Worker (`cloudflare/dev.mjs`) med webbspelare på webbens egen `GraffitiSync`
  (`tools/unreal-engine/tests/graffiti-web-client.mjs`): webbens fläckar når spelet i Unreal-cm, spelets fläck når
  webben, en återanslutning skickar och vidarebefordrar inget två gånger (0 dubbletter, 1 vidarebefordrad fläck), en
  ny launcher behåller färgen och en senare webbspelare får alla fyra.
- `build_graffiti.py` och `build_graffiti.py --check` i en varm Windows-utcheckning (UE 5.8.4): godkända, inga
  Blueprint-fel.
- `tests/test_graffiti.py` (PIE på `L_Lunden`, D3D12, 1280×720, `-LundenPlayersBridge=` med `graffiti-2992-fixture`):
  godkänt utan fel. [Resultat](pie-result.json).

Den varma utcheckningens import kopierades från en samtidig synk av `88fe50007` som stannade vid `build_coffee`
(en annan arbetares pågående ändring); stegen därefter (spis, drycker, turbo med flera) var äldre. Graffitin hänger
inte på dem.

## Bilder

1. Webbens 23 fläckar (röd båge, blå linje, gul prick) på asfalten framför spelaren, som launchern lämnar dem.
   ![Webbens fläckar i Unreal](unreal-web-spots.png)
2. Spelet målar en grön fläck med `AddSpot`: den syns direkt och paketet `shared gf …` går till launchern.
   ![Spelets egen fläck](unreal-own-spot.png)
3. Efter 72 h har launcherns lager släppt fläckarna och spelet ritar inga.
   ![Utgångna fläckar](unreal-expired.png)

Slutkommentar: https://github.com/solwation/lunden-3d-apartment/issues/2992#issuecomment-7743580159
