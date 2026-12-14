# Delad möblering i den signerade Windowsversionen (#2649)

Verifieringen utfördes i två signerade stabila Windows-utgåvor, båda installerade i isolerade temp-mappar utan att röra
användarens egen installation, profil eller produktionens Worker:

- **0.2.19** (innehåll 21, startapp 0.2.6, källa `82990422b4`, efter att #2884 stängts): garderobsblommans upplåsning,
  E-val, flytt/vridning, sparning (`PUT 200`), läsning i separat nystartad webbklient (`cfea92f4e`) samt omstart med
  oförändrad `-UserDir`.
- **0.2.16** (innehåll 18, startapp 0.2.4, källa `9f7c7c4a`): runda sovrumsmattans tygval (`Sand`), omstart, 409-konflikt
  mot gammal basrevision, återläsning av accepterat läge (`Blågrå`) samt lokal start utan anslutning (`--offline`).

---

## Garderobsblomman i den signerade 0.2.19 (kvarvarande acceptans efter #2884)

### Installation, startapp och källrevision (0.2.19)

- `harness install` hämtade det signerade manifestet `app-v0.2.19/lunden-manifest.json`. Startappens egen `UpdateStore`
  installerade det i `C:\Users\Olof\AppData\Local\Temp\L2649-run\install` (23 filer, 760 041 357 byte), verifierade
  installationen och bekräftade den. Manifestets SHA-256 är `f5d02c40…98b7a` (`published` `2026-12-14T12:00:51+00:00`).
  [Kvitto](install-0.2.19.json)
- Startappen `Lunden.exe` 0.2.6 hämtades från samma manifest. SHA-256 är `561ea2ee…67ca09`. Den är Authenticode-verifierad
  mot startappens inbyggda utgivare (`SignerIdentity.Compiled`).
- `Lunden.dll` (`bd3d9ba0…e3e4e`) lästes ut skrivskyddat ur den signerade `Lunden.exe` 0.2.6. Varje session verifierade
  installationen med `VerifyInstalled`, byggde kommandoraden med `GameProcess.StartInfo` och öppnade `PlayerBridge.Open`
  mot `ws://127.0.0.1:8650/players` (`proxy.mjs` → `cloudflare/dev.mjs` på `127.0.0.1:8649`).
- Källa: installationens `Lunden-Windows.pak` (`125b54f8…a4c475`), `Lunden-Windows.utoc` (`c8796d0e…c1bf18`) och
  `UnrealGame-Win64-Shipping.exe` (`e083ad2f…b3df62`) matchar det signerade `app-v0.2.19`-manifestet (källcommit
  `82990422b4ddf2c52153f3357316e6107936e93b`). `utoc` innehåller `BP_LundenFurnitureLayout.uasset`,
  `ST_LundenFurnitureLayout.uasset` och `FurnitureTextile`.

### Resultat (0.2.19)

| Steg | Unreal 0.2.19 | Worker / separat webbklient (`cfea92f4e`) |
| --- | --- | --- |
| Startläge (delad rev. 0) | Originalplats `[37, 1140, 0]` cm, yaw `180°` | [Webb före](web-plant-before.jpg), `revision: 0` |
| `/möblera <kod>`, E på garderobsblomman (139 cm, −45,6°) | [Vald med E](unreal-plant-0.2.19-selected.jpg) (”Sikta på en ny plats. E placerar garderobsblomman.”) | – |
| Backa (`S 500 ms`), `/möblera vrid` (+45°) | [Förhandsvisning vriden](unreal-plant-0.2.19-preview.jpg) | – |
| E (placera och spara) | [Placerad](unreal-plant-0.2.19-placed.jpg) | `PUT 200`, `revision: 1`, `pos: [0.8, 0, 11]` m, `quat: [0, -0.92388, 0, 0.382683]` ([relälogg](relay-log-0.2.19.txt), [Worker-svar](worker-after-plant.json)) |
| Separat nystartad webbklient (`web.cjs`, samma ögonpunkt `[223, 995, 0]`, −33°, 142,07°) | – | [Webb efter](web-plant-after.jpg), `revision: 1`, `plantWorldCm: [80, 1100, 0]`, `plantYawDeg: -135.00°` ([mätning](web-plant-after.json)) |
| Unreal 0.2.19 omstartad (samma `-UserDir` `unreal-a`, samma ögonpunkt `[223, 995, 95.85]`, −33°, 142,07°) | [Sparad pose kvar efter omstart](unreal-plant-0.2.19-restart.jpg) | Workern oförändrad på `revision: 1` |

### Posejämförelse Unreal 0.2.19 ↔ Webb (`cfea92f4e`)

- **Utgångsläge:** `f-zzplant-0-0.37-11.4-0-0` vid `[37, 1140, 0]` cm (`[0.37, 0, 11.4]` m), yaw `180°`.
- **Sparat av signerade 0.2.19 (`PUT 200`, rev. 1):** `pos: [0.8, 0, 11]` m = `[80, 1100, 0]` cm (+43 cm öst, −40 cm norr,
  förflyttning 58,7 cm), `quat: [0, -0.92388, 0, 0.382683]` (yaw `−135,00°`, dvs. vriden +45° från 180°).
- **Läst av separat nystartad webbklient:** `plantWorldCm: [80, 1100, 0]`, `plantYawDeg: -135.0001°` (exakt överensstämmelse:
  `0,00 cm` och `< 0,0001°`).
- **Omstartad signerad 0.2.19 (`-UserDir` `unreal-a`):** samma position och vridning framför vitrinskåpet vid identisk
  kamerapunkt (`[223, 995, 95.85]`, −33°, 142,07°). Sessionernas tangent- och brygglogg finns i
  [sessions-log-0.2.19.txt](sessions-log-0.2.19.txt).

### Visuell granskning (hela bilden, 0.2.19 vs. webb)

- **Klocka / ljus (avsiktlig provskillnad + #2952):** Unreal 0.2.19 använder verklig klocka (kväll i december med varm
  inomhusbelysning och mörk uteplats), medan `web.cjs` tar dagsbild (15 juni kl. 14). Unreal-bilden visar även fönsterlist
  och HUD/kompass som `web.cjs` döljer.
- **Ljusprickar vid golvsockel (finputs, #3095):** i `unreal-plant-0.2.19-restart.jpg` och `unreal-plant-0.2.19-placed.jpg`
  syns några enstaka ljusa enpixelprickar längs golvsockeln vid altandörrskarmen till vänster och nedre högra hörnet; ingen
  funktionsskada, rapporterad i samlingsärendet #3095. Föremålet i nedre högra hörnet skiljer sig mellan klienterna och är noterat i #3096.
- **Platskontrollens äldre begränsning i 0.2.19:** 0.2.19 byggdes från `82990422b4`, före rättningen i #3121 (`0ac28bade`/
  `70be85e10`); efter vridningen med `/möblera vrid` är förhandsvisningen giltig över fritt golv och `E` sparar utan fel.

---

## Matta, 409-konflikt och frånkopplad start i den signerade 0.2.16

Den signerade stabila utgåvan 0.2.16 (innehåll 18, startapp 0.2.4, källa `9f7c7c4a`) installerades i en isolerad mapp
på OLW-B-W11 och spelades med vanlig tangentbordsinmatning mot en lokal Worker. En separat webbklient läste samma
hem. Användarens egen installation, profil och produktionens Worker användes inte.

### Installation, startapp och källrevision (0.2.16)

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

### Uppställning

- `cloudflare/dev.mjs` (port 8649, endast loopback, minnes-KV) och `proxy.mjs` (8650). Reläet skickar trafiken vidare
  oförändrad. På begäran svarar det Unrealklienten med den senast vidarebefordrade layouten, så att klienten inte ser
  en nyare revision.
- Unreal: `run.sh` startar det installerade Shippingspelet på ett eget Win32-skrivbord (`KeyShot.cs`). Spelet körs med
  `-LundenNoStartMenu -NoSound -windowed 1280×720 -dx12` och spelarnivå 2. Tangenter skickas som vanliga
  `WM_KEYDOWN`/`WM_KEYUP`-meddelanden och chattext som `WM_CHAR`, alltså Enter, chattkommandon och E. Sparfilens
  plats och blick sätts före varje start. Profilen `-UserDir` behålls mellan starterna. Klockan är verklig tid,
  så Unrealbilderna är kvällsbilder.
- Webb: `web.cjs` öppnar sajten med `&cloud=http://localhost:8649` (eller `http://127.0.0.1:8649`) i ny Chromium varje
  gång. Webbens egen `Rearrange`-synk läser layouten och inget tillstånd matas in. Bilderna tas från Unrealsessionernas
  ögonpunkt med 72° synfält (dag, 15 juni kl. 14).

### Resultat (0.2.16)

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

Garderobsblomman gick **inte** att välja med E i 0.2.16 ([upplåst](unreal-plant-unlocked.jpg),
[274 cm](https://github.com/solwation/lunden-3d-apartment/blob/3718561c6e92f0c72fc9930e1c476c2f986f8add/docs/verification/2649/unreal-plant-e-missed-far.jpg), [139 cm](https://github.com/solwation/lunden-3d-apartment/blob/3718561c6e92f0c72fc9930e1c476c2f986f8add/docs/verification/2649/unreal-plant-e-missed-near.jpg), [relälogg](relay-log.txt),
[webbmätning](web-client.json), [sessionslogg](sessions-log.txt)); felet spårades i #2884 och är nu verifierat löst i
0.2.19 ovan.

## Verktyg

`tools/unreal-engine/tests/packaged-furniture/`: `harness/` (`install`, `start`), `run.sh`, `KeyShot.cs`/`key.ps1`,
`proxy.mjs`, `stale.sh`, `web.cjs` och stegfilerna. Upplåsningskoden läses från miljövariabeln
`LUNDEN_LAYOUT_CODE` och finns inte i repot.
