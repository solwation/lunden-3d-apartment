# Fri sikt efter omstart i #3406

Installerad signerad Windows-testversion 0.2.31 (`004615237`), ny anonym profil och lokal Worker på 127.0.0.1. Spelaren står på samma plats på bollplanen i alla bilder. Bara den egna spelprocessen är ansluten. Varje stängning sker med WM_CLOSE till det privata spelfönstret och ger slutkod 0.

| Händelse | Tid till nästa spelbild | Eget rums-id | Andra figurer |
| --- | ---: | --- | --- |
| [Före ändringen](https://github.com/solwation/lunden-3d-apartment/blob/9b615d563e756a29f463aa9f00c1f4de1c3a815b/docs/verification/3406/before/omstart.png) | 27,1 s | a5d2cf18 → 31add846 | a5d2cf18 på samma plats med frånvaroflagga, Prata och Krama |
| [Efter aktiv stängning](omstart.png) | 18,6 s | 75b62f80 → 75b62f80 | Inga |
| Efter stängning i [pausmenyn](paus.png) och [ny start](efter-paus.png) | 19,6 s | 75b62f80 → 75b62f80 | Inga |

[Rumsdata](room.json) visar sammanställda Packet- och Visitors-rader från peers.csv, spelpositionen i meter och tidsstämplar i Unix-millisekunder. Jämför tider inom samma klocka. Windows mätte från begäran om fönsterstängning till nästa bildkommando. WSL loggade spelpaket och rumssvar. Klockorna kan avvika. Inga återkomstnycklar eller sparfiler ingår.

## Orsak och avgränsning

I [build_network.py](../../../tools/unreal-engine/python/build_network.py) skickar både ReceiveEndPlay och SetPresenceAway paketet `away`. Första försöket fick en bekräftad 4100 bara 38 ms efter att bryggan läst detta paket. Rummet behåller då figuren i två minuter. Den gamla bryggan skapade en ny slumpnyckel i nästa process. Därför fick klienten se sin egen tidigare figur trots att HUD visade en enda spelare.

[Program.cs](../../../unreal/Launcher/Program.cs) inväntar spelprocessen och fönsterbevakaren innan PlayerBridge stängs. Provet använde samma PlayerBridge och inväntade Process.WaitForExit i Windows innan provvärden stängde bryggan. Den uttryckliga frånvaron och svaret kom medan bryggan var igång. En längre tidsgräns för uteblivna spelpaket skulle inte hindra det här felet.

Efter en bekräftad 4100 med skickad spelposition kan en avslutad brygga lämna sin nyckel till nästa spelstart i samma sparmapp. Startprogrammet jämför server, visningsnamn och en lokal kontrollsumma av spelarregistret med aktuell profil. Två olika långa namn kan ha samma första 20 tecken i spelpaketet. Registret var stabilt genom omstarterna. Ändrat register, annan server, felaktig fil eller minst två minuter sedan frånvaron ger en ny nyckel. Den lokala engångsfilen tas vid nästa anslutningsförsök, även när den gått ut. Samtidiga starter kan inte båda ta den. Namn och position används aldrig för att dölja medspelare.

## Genomförande

- Två körningar med oförändrad logik följdes av tre med ändrad brygga. Samma installerade Unreal-spel startades från ett separat skrivbord med `-UserDir`, `-LundenNoStartMenu` och lokal `-LundenPlayersBridge`. Använd provvärden i [#2632](../2632/scripts/BridgeHarness.cs) med samma privata mapp som UserDir, byt dess Launcher-referens mellan revisionerna och starta en ny värd per process. Kör `LUNDEN_DEV_LOOPBACK=1 node cloudflare/dev.mjs 28146` och använd `ws://127.0.0.1:28146/players` i värden. Låt servern ligga kvar mellan starterna.
- Kontrollera peers.csv före stängning. Stäng via fönstret, avsluta värden när spelprocessen avslutats och starta igen inom 30 sekunder. Upprepa efter Esc. Ta inga bilder av vanliga användarfönster. Här användes en anpassning av den privata provstyrningen från #2327 med tidsstämplar för paket, rumsstängning och spelprocessens slut.
- Windows Application Control blockerade en lokalt byggd provvärd. Bryggan kördes därför med .NET 10 i WSL och spelprocessen i Windows. Startprogrammet kompilerades även med .NET SDK i Windows. Själva uppdateringsflödet, det signerade startprogrammets process och en installerad Linuxklient ingick inte i körningen. Varken signerade filer eller en verklig användarprofil ändrades.

## Automatiska prov

- `dotnet test unreal/Launcher.Tests -c Release --filter 'FullyQualifiedName~Restart|FullyQualifiedName~PlayerRoomBudgetTests|FullyQualifiedName~LauncherAndWebPeerExchangeMovement'` gav 12 godkända prov. Två samtidiga bryggor på samma plats med tomma eller likadana namn behöll olika identiteter. Den andra klienten såg frånvaron och återkomsten. Åtta konkurrerande läsningar fick bara en återkomstnyckel totalt. Kontroll av saknat och ändrat spelarregister ingår.
- `node --test cloudflare/away.test.mjs` gav fem godkända prov inklusive namnbyte, paus och utgången frånvaro.
- `node tools/changelogtest.cjs` gav 22 godkända kontroller.
