# Delad möblering i den signerade Windowsversionen 0.2.16 (#2649)

Den signerade stabila utgåvan 0.2.16 (innehåll 18, startapp 0.2.4, källa `9f7c7c4a`) installerades i en isolerad mapp
på OLW-B-W11 och spelades med vanlig tangentbordsinmatning mot en lokal Worker. En separat webbklient läste samma
hem. Användarens egen installation, profil och produktionens Worker användes inte.

## Installation, startapp och källrevision

- `harness install` hämtade det signerade manifestet `app-v0.2.16/lunden-manifest.json`. Startappens egen
  `UpdateStore` installerade det i `L2649-run\install` (23 filer, 638 662 705 byte), verifierade installationen och
  bekräftade den. Manifestets SHA-256 är `99a2f164…2614`. [Kvitto](install.json)
- Startappen `Lunden.exe` 0.2.4 hämtades från samma manifest. SHA-256 är `7ec14850…e461`. Den är Authenticode-verifierad
  mot startappens inbyggda utgivare (`SignerIdentity.Compiled`).
- Provet kör startappens egen signerade kod. `Lunden.dll` är paketerad i den signerade `Lunden.exe` och lästes ut
  därifrån (`94d13e65…5055`, samma som i #2825). Varje spelstart verifierade installationen med `VerifyInstalled`
  och byggde kommandoraden med `GameProcess.StartInfo`. Bryggan öppnades med `PlayerBridge.Open` mot ett lokalt
  testrum (`ws://127.0.0.1:8650/players`). Layoutanropen går då till `http://127.0.0.1:8650/furniture`.
- Källa: installationens `Lunden-Windows.pak`, `Lunden-Windows.utoc` och `UnrealGame-Win64-Shipping.exe` är byteidentiska
  med releasearkivet från `9f7c7c4adf5efd810df8daa176a694b86c117f31`. `utoc` innehåller `BP_LundenFurnitureLayout`,
  `ST_LundenFurnitureLayout` och `FurnitureTextile`. Båda delarna ingår alltså: startappens isolerade transport och
  spelets E-flöde från 89eec1c9. #2648:s övriga fem mattor (17045f69) kom efter 0.2.16 och behövs inte här.

## Uppställning

- `cloudflare/dev.mjs` (port 8649, endast loopback, minnes-KV) och `proxy.mjs` (8650). Reläet skickar trafiken vidare
  oförändrad. På begäran svarar det Unrealklienten med den senast vidarebefordrade layouten, så att klienten inte ser
  en nyare revision.
- Unreal: `run.sh` startar det installerade Shippingspelet på ett eget Win32-skrivbord (`KeyShot.cs`). Spelet körs med
  `-LundenNoStartMenu -NoSound -windowed 1280×720 -dx12` och spelarnivå 2. Tangenter skickas som vanliga
  `WM_KEYDOWN`/`WM_KEYUP`-meddelanden och chattext som `WM_CHAR`, alltså Enter, chattkommandon och E. Sparfilens
  plats och blick sätts före varje start. Profilen `-UserDir` behålls mellan starterna. Klockan är verklig tid,
  så Unrealbilderna är kvällsbilder.
- Webb: `web.cjs` öppnar sajten med `&cloud=http://localhost:8649` i ny Chromium varje gång. Webbens egen
  `Rearrange`-synk läser layouten och inget tillstånd matas in. Bilderna tas från Unrealsessionernas ögonpunkt
  med 72° synfält (dag, 15 juni kl. 14).

## Resultat

| Steg | Unreal 0.2.16 | Worker / webb |
| --- | --- | --- |
| Start, delat läge revision 0 | [Original](unreal-rug-original.jpg) | [Webb: Original](web-rug-before.jpg) |
| `/möblera <kod>`, `/möblera tyg Sand` | [Förhandsvisning](unreal-rug-sand-preview.jpg) | – |
| E | [Sparad Sand](unreal-rug-sand-saved.jpg) | `PUT 200`, revision 1, `rug-sand` |
| Separat webbklient (ny start) | – | [Webb: Sand](web-rug-sand.jpg), `rugShown: rug-sand` |
| Unreal omstartad | [Sand kvar](unreal-rug-restart-sand.jpg) | – |
| Gammal basrevision: reläet låser läsningen på rev. 1 och den andra klienten sparar Blågrå (`PUT 200`, rev. 2) | [Ljusgrå förhandsvisas från rev. 1](unreal-rug-old-base-preview.jpg) | [andra klientens svar](other-client-put.json) |
| E med basrevision 1 | [Konflikt: ”Någon annan ändrade möbleringen”](unreal-rug-conflict.jpg) | `PUT 409`, svaret innehåller rev. 2 |
| Återläsning av accepterat läge | [Blågrå visas](unreal-rug-read-back.jpg) | Workern är kvar på rev. 2 Blågrå |
| Webben startad igen | – | [Webb: Blågrå](web-rug-read-back.jpg), `revision 2` |
| Lokal start utan brygga (startappens `--offline`-väg, ingen `PlayerBridge`) | [Spelet startar lokalt, ingen chatt, originalmatta](unreal-offline.jpg) | inga anrop |

Garderobsblomman fick **inte** flyttas med vanlig inmatning i 0.2.16. Upplåsningen lyckades ([bild](unreal-plant-unlocked.jpg)).
E med siktet mitt på krukan gav ”Sikta på växten för att välja den.” på båda avstånden: 274 cm vid −33°
([bild](unreal-plant-e-missed-far.jpg)) och 139 cm vid −45,6° ([bild](unreal-plant-e-missed-near.jpg)). Ingen
flyttbegäran nådde Workern ([reläets logg](relay-log.txt)). Samma val lyckades i editorns spelkarta i #2339
(`test_furniture_layout.py`). Valet gör en komplex synlighetsspårning mot möbeldelarna
(`furniture_preview.py` `Aim`). Mattans tygval använder den enkla rumskollisionen och fungerar. Misstanken är därför
att växtdelarnas komplexa kollision saknas eller inte träffas i den kokade Shippingversionen. Det är inte bevisat.

Webbens [utgångsbild av växten](web-plant-before.jpg) visar krukan på originalplatsen. Webbklientens mätvärden för alla
tre läsningar finns i [web-client.json](web-client.json) (växten stod kvar på `[37, 1140, 0]` cm). Varje Unrealsessions
tangentlogg finns i [sessions-log.txt](sessions-log.txt).

## Verktyg

`tools/unreal-engine/tests/packaged-furniture/`: `harness/` (`install`, `start`), `run.sh`, `KeyShot.cs`/`key.ps1`,
`proxy.mjs`, `stale.sh`, `web.cjs` och stegfilerna. Upplåsningskoden läses från miljövariabeln
`LUNDEN_LAYOUT_CODE` och finns inte i repot.
