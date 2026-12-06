# En annan spelares fotsteg i den paketerade Windowsversionen (#2632)

Del av #2335. Två självständiga klienter med syntetiska profiler möttes i en lokal testinstans av spelarrummet
`/players` (`cloudflare/dev.mjs`, aldrig produktionsrummet). Lyssnaren var den paketerade och signerade
Shippingklienten **Lunden 0.2.15** (`app-v0.2.15`, källrevision `a417cd3d004fd31ea9f9075a52f68a2a6228699d`). Alla 18 filer
stämde mot manifestets SHA-256 (manifest `5d5c67ba…84fc7`). Den andra klienten, "Prov B", var en vanlig
WebSocket-klient med webbens trådformat. Den gick fram och tillbaka och öppnade och stängde dörren med `dr`.
Ingen ljudrelevant fil har ändrats mellan `a417cd3d` och `main` (`peer_audio.py`, `build_audio.py`,
`audio-params.json`, ljudtillgångarna, `PlayerBridge.cs`, `PlayerRoom.cs`, `build_network*.py`).

## Uppställning

- **Spelet.** `UnrealGame-Win64-Shipping.exe` på ett eget, aldrig visat Win32-skrivbord (`scripts/AudioTap.cs`, efter
  #2591:s `GameShot.cs`), med egen tom `-UserDir` och D3D12 på grafiknivå 2. Ordinarie profiler och sparfiler
  rördes inte. Sparfilen är #2591:s syntetiska provprofil (id `9dd9cf25…`) med platsen ändrad till lyssnarpunkterna
  från #2335. Spelet hamnade på samma punkter enligt sina egna lägespaket i rummet:
  dörren `[1,31; 0,02; 4,10]` m, nära `[2,88; 0,03; −12,0]` och långt bort `[2,88; 0,03; −5,2]`.
- **Nätverksflödet.** Launcherns riktiga `PlayerBridge.Open(userData, ws://127.0.0.1:<port>/players)` byggdes från
  `unreal/Launcher` med .NET 10 i WSL (`scripts/BridgeHarness.cs`, samma väg som #2292). Spelet fick
  `-LundenPlayersBridge`, precis som när `Lunden.exe` startar det. Positionerna gick sedan genom rummet och
  `peers.csv` till spelets vanliga mottagare, fjärrfigur och `PlayPeerStep`. Dörrbytet gick samma väg genom
  `SharedRoom`. Spelets HUD visade "Spelare online: 2". Prov B såg spelarens eget lägespaket, alltså fungerade
  flödet åt båda hållen.
- **Prov B** (`scripts/peer.mjs`, kördes med Windows `node.exe` för att ha samma klocka som inspelningen) skickade
  läge med 5 Hz och gick 1 m/s fram och tillbaka ±0,31 m längs x genom källpunkten från #2335. Bakom dörren
  var punkten `(1,30665; 0; 1,9997)` m och ute `(2,875; 0; −13,85)` m. Faserna var: stå 8 s, sedan gång 20 s.
  Dörrfallet gick stängd, öppen, stängd och öppen, med `dr` för `w2` (`door_l0_x85_z305`) däremellan.
- **Ljudmätning i stället för lyssning.** WASAPI process loopback (`VAD\Process_Loopback`, `scripts/AudioTap.cs`)
  spelade in spelprocessens egen utsignal som 48 kHz stereo float. Spelets Windows-ljudsession sänktes till 10⁻⁴
  (−80 dB) innan den började låta. Windows kom ihåg nivån mellan starterna ("volume before −1"), så inget hördes i
  högtalarna. Användarens högtalare och huvudvolym ändrades inte. Ett prov med en ton visade att inspelningen
  följer sessionsvolymen exakt linjärt (−74,8 → −154,8 dB), så nivåerna skalas tillbaka med +80 dB.
  Motorn tystar som standard ett spel utan fokus (`UnfocusedVolumeMultiplier=0.0` i `BaseEngine.ini`). Fönstret
  på det privata skrivbordet får aldrig fokus, så provmappens `Engine.ini` satte `[Audio] UnfocusedVolumeMultiplier=1.0`.
  Den första körningen utan den inställningen blev helt tyst.
- **Webben** renderades med den riktiga Web Audio-grafen (`tools/unreal-engine/tests/peer-audio-browser.cjs`,
  `main` `98206fb1`, Chromium `OfflineAudioContext`). Samma lyssnare och källor användes, inklusive ±0,31 m-ändarna
  (`web-render-params.json`, `web-renders.json`). Webbens ljudfiler är oförändrade sedan #2335:s mätning.

## Analys

Bakgrunden (vind och utomhusbädd) var exakt lika i båda kanalerna (L − R = 0 i varje ståfas). Ute ligger källan
rakt åt vänster, så **L − R innehåller bara stegen**. I dörrfallet ligger källan rakt fram, så där används L + R
minus ståfasens bakgrund. Varje steg mäts som 280 ms efter sin start (`scripts/analyze.py`, `scripts/summary.py`).
Varje fas ger stegens median.

![Stegens nivå över tiden i de tre körningarna](step-levels.png)

| Mätning | Webb (Web Audio) | Windows PIE (#2335) | **Windows paketerad, två klienter** |
| --- | ---: | ---: | ---: |
| Långt (8,65 m) jämfört med nära (1,85 m) | −16,9 dB | −16,9 dB | **−17,0 dB** |
| Stängd jämfört med öppen dörr | −4,8 dB | −6,1 dB | **−6,9 dB** |

| Körning (stegens median, per fas) | Steg | Median | Kvartiler |
| --- | ---: | ---: | --- |
| Nära, gång 1 / gång 2 | 21 / 21 | −54,2 / −53,8 dB | ±0,4 dB |
| Långt, gång 1 / gång 2 | 21 / 19 | −71,0 / −71,1 dB | ±0,5 dB |
| Dörren stängd, 1 / 2 | 20 / 23 | −57,4 / −57,2 dB | ±1,0 dB |
| Dörren öppen, 1 / 2 | 21 / 14 | −50,4 / −50,3 dB | ±0,4 dB |

- **Steg över nätverket:** cirka 1 steg/s under varje gångfas och inget steg när Prov B stod still (L − R ligger
  vid golvet i ståfaserna). Upprepade faser skiljer högst 0,4 dB.
- **Avstånd:** −17,0 dB mot webbens −16,9 dB.
- **Riktning:** ute hamnade stegen i vänster kanal. I närafallet steg höger kanal inte över bakgrunden vid stegen.
  Långt bort ligger varje steg under bakgrunden i en enskild kanal. Där syns stegen bara i L − R, och på
  den förväntade nivån. I dörrfallet låg källan rakt fram och fördelningen var nästan jämn (45 % höger i fasens effekt).
- **Dörr:** dörrbytet från Prov B nådde spelet (bilderna). Stängd dörr gav −6,9 dB mot webbens −4,8 dB. Skillnaden på
  2,1 dB är samma kända rest som i #2335. Webben dämpar även en öppen dörr lätt (1,2 dB, 9 kHz), medan Unreal ger
  en fri väg. Det följs i #2633. Resten mot PIE (0,8 dB) ligger inom vad gångens ±0,31 m och stegmätningen ger.

![Prov B i den öppna dörren, sett från den paketerade klienten](packaged-peer-open-door.jpg)

![Samma vy med dörren stängd av Prov B](packaged-peer-closed-door.jpg)

## Filer

`summary.json` (alla värden), `peer-*.json` (Prov B:s skickade lägen, faser, mottagna `dr` och spelarens lägen),
`capture-*.log` (inspelningens tidsankare och sessionen), `scripts/` (allt som kördes). Inspelningarna
(WAV, 50–65 MB styck) är inte incheckade och ligger kvar i `C:\Users\olw\AppData\Local\Temp\L2632-1205\caps`. `run.sh`
tar sessionens enda Unreal-plats och kräver minst 8 GB ledigt minne. `summary.py` läser #2335:s PIE-värden från en
liten `pie-2335.json` bredvid `caps`.
