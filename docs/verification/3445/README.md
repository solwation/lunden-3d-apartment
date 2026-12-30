# Fri sikt vid spelstart · #3445

På basketplanen stod den första spelaren vid (2,875, −11,933) m när Bo anslöt vid (2,88, −12) m.
[Kameran i Windows 0.2.32](https://github.com/solwation/lunden-3d-apartment/blob/5c7cb6f79298320a3e025c9c6b24d80053f6774a/docs/verification/2327/0.2.32/windows/overlapp.jpg)
hamnade inuti den andra figuren. Vi kunde återskapa det i både Windows och webben.

| Samma läge före och efter | Före | Efter |
|---|---|---|
| Unreal 5.8.4 i Windows, normal spelkarta med provpaket | ![Huvud framför kameran](windows/before/join.png) | ![Fri sikt mot huset](windows/after/join.png) |
| Två webbklienter, Bos kamera | ![Insidan av Alvas figur](web/before/join-observer.png) | ![Fri sikt över markplanet](web/after/join-observer.png) |

Båda klienterna mäter avståndet från den egna kameran till linjen mellan den andra figurens höfter och
huvudets mitt. Under 22 cm, spelarens vanliga radie, döljs figuren lokalt. Mätningen följer skelettet.
Samma figur finns kvar i rummet och går att sikta på under hela provet. Positionerna skickas som tidigare.

- Windows med samma paket [före](windows/before/overlap.json) och [efter](windows/after/overlap.json).
- Två webbvyer i Chromium [före](web/before/web.json) och [efter](web/after/web.json). [Alva syns på avstånd](web/after/apart-observer.png).
  Webbprovet kör spelets Ghosts, rigg, kamera och nätverk på ett rutnät för att isolera figurens geometri.
- Före rättningen ritades figuren vid alla fyra mätningar. Efteråt var bara de två överlappen dolda.
  Windows mäter i cm med Z uppåt och webben i m med Y uppåt. Webbrapportens `visible` anger om figuren
  får ritas även om den råkar ligga utanför bild.

## Samspel i ett isolerat rum

Vanlig [Windowsfigur i PIE](windows/live/overlap.json) via startprogrammets PlayerBridge och
[Bo i webbläsaren](web/live/web.json) anslöt till samma lokala Worker. Endast provstegen samordnades
via markörfiler. Båda fick den andras position och utseende via rummet. Spelaridentiteten, Windows
Pick-box för sikt och webbens lista över mål kontrollerades i samtliga steg.

| Händelse | Windows ser Bo | Bo ser Windowsfiguren |
|---|---|---|
| Anslutning | ![Obehindrad vy från Windows](windows/live/join.png) | ![Obehindrad vy från webben](web/live/join-observer.png) |
| 2,40 m isär | ![Bo på planen](windows/live/apart.png) | ![Anonym på rutnätet](web/live/apart-observer.png) |
| Tillbaka | ![Fri sikt igen](windows/live/return.png) | ![Fri sikt igen från webben](web/live/return-observer.png) |

Till sist höjdes Bo 1,15 m vid samma markkoordinater. [En del av benet syns](windows/live/above.png)
eftersom kameran då är nedanför överkroppen. Båda figurerna tillåts ritas.

## Gör om proven

1. Kör `node --test src/ghostfar.test.mjs` (5/5). Med Three och Playwright installerade, kör
   `BROWSERTEST_SLOTS=1 bash tools/browsertest.sh node tools/unreal-engine/tests/peer-overlap-web.cjs 28545 OUT`
   för två webbklienter. Ange vid behov PLAYWRIGHT_MODULE och CHROME_PATH.
2. Bygg `build_network_peers.py` med aktuell import, kontrollera med `check-peers.py` mot den exporterade
   measurements.json. Kopiera `tools/unreal-engine/tests/test_peer_overlap.py` även till
   `unreal/Lunden/Content/Python`. Skapa en tom privat provkatalog DIR utan mellanslag med en tom fil
   `peer-overlap-3445-fixture`. Kör från Windows med redigerarplats och separat sparprofil
   `tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_peer_overlap -ExtraArgs "-LundenPlayersBridge=DIR -ResX=1280 -ResY=720"`.
   Rapport och bilder hamnar i `Saved/PeerOverlap3445`.
3. För samspel, använd i stället denna tillfälliga .NET 10-konsol med implicit usings, assemblynamn
   `Lunden.Launcher.Tests` och projektreferens till `unreal/Launcher/Lunden.Launcher.csproj`.
   Ge den en ny privat katalog som argument i WSL. Använd utskriven sökväg som sista extra argument
   i steg 1, och Windowsversionen av samma sökväg som DIR i steg 2. Starta webbprovet strax före PIE.

```cs
using Lunden.Launcher;
await using var bridge = PlayerBridge.Open(args[0], new Uri("ws://127.0.0.1:28545/players"));
File.WriteAllText(Path.Combine(bridge.DirectoryPath, "peer-overlap-3445-fixture"), "live");
Console.WriteLine(bridge.DirectoryPath);
for (int i=0; i<3000 && !File.Exists(Path.Combine(bridge.DirectoryPath,"stop")); i++) await Task.Delay(100);
```

Skapa filen `stop` i DIR efter provet. Samspelsprovet gav LUNDEN_PEER_OVERLAP_OK och PEER_OVERLAP_WEB_OK.
Båda PIE-proven efter rättningen godkändes med varningar. Nätkontrollen mot generate_204 tog för lång tid
och vid samspel rapporterade BP_LundenSausages index i tomma BunBoard och BunPlate. Ingen kökskod ändrades.
