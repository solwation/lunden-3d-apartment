# Poäng och liv på medspelarens namnskylt i Unreal · #2720

Webbens namnskylt ovanför en annan spelare (`src/ghostbadge.js`, `src/ghosts.js` `refreshBadge`) visar alltid den
publika poängen under namnet. Rummets livsvärde visas bara som en rad ovanför namnet när **både** du och den andra
spelaren håller ett vapen (#1025). Ett saknat eller ogiltigt livsvärde ger ingen livsrad, och livet gissas aldrig från
ett standardmaximum.

Windowsporten gör nu samma sak. Startappen (`PeerBadge` i `unreal/Launcher/PlayerRoom.cs`) läser `score`, `l` och `h`
ur rummets tillstånd på samma sätt som webben och skriver en namnskyltsrad per figur i `peers.csv`. `BP_LundenPeer`
visar poängen i guld under namnet och en eventuell livsrad i rosa ovanför. Windowsspelaren håller inget vapen före den
senare gruppen G18, så den ser aldrig någon annans livsrad, precis som en obeväpnad webbspelare. Den befintliga
borta-markeringen ”(borta)” i Windows ligger kvar; webben visar i stället telefonposen (sedan #2292).

Äldre spel utan #2720 läser bara figurrader med tolv fält och hoppar över namnskyltsraderna. En äldre startapp utan
raderna ger samma namnskylt som tidigare. Den egna spelarens poäng, liv och skada skickas inte och ändras inte (#2293).

## Webben med samma två syntetiska roller

`tools/unreal-engine/tests/peer-badges-web.cjs`: lokal Worker (`cloudflare/dev.mjs`), två inbyggda WebSocket-roller
och två vanliga `Ghosts`-klienter som observatörer, en obeväpnad och en beväpnad. Åsa håller ett vapen och har 12 poäng.
Bo är en äldre klient utan poängfält. Bo får sedan 3 poäng och går bort (stängning 4100). Båda observatörerna kopplar ned
och ansluter igen medan Åsa får 20 poäng. [Mätvärden](badges-web.json)

![Obeväpnad webbspelare: Åsa 12 p och Bo 0 p, ingen livsrad](01-welcome-web.png)

![Obeväpnad webbspelare: Åsa 1 234 p, Bo 3 p och borta (telefonpose)](02-score-and-away-web.png)

![Obeväpnad webbspelare efter återanslutning: Åsa 20 p och Bo 3 p](03-reconnected-web.png)

![Beväpnad webbspelare: bara då syns Åsas rad ❤ 10; Bo är obeväpnad och får ingen livsrad](02-score-and-away-web-armed.png)

## Windows: Unreal 5.8.4, dolt D3D12 i ordinarie L_Lunden

`tools/unreal-engine/tests/test_peer_badges.py` körde dolt och tyst (`-RenderOffscreen -D3D12`) i Play In Editor på
`L_Lunden` med en privat bryggkatalog. Testet skriver startappens `peers.csv` med samma rader som
`unreal/Launcher.Tests/PeerBadgeTests.cs` visar att startappen skriver för rummets meddelanden: välkomst, ändrad poäng
med Bo borta, en tom ögonblicksbild när socketen stängts och en ny välkomst efter återanslutningen. En äldre startapp
utan namnskyltsrader gav namnet utan poängrad. [Mätkvitto](peer-badges-unreal.json) · [Kontrollsummor](captures.sha256)

- UE `5.8.4-58902052+++UE5+Release-5.8`, D3D12, 1280 × 720 med redigerarens PIE-ram. Syntetiskt dagsljus för läsbarheten.
  Figurerna saknar utseendekod och visar därför portens vanliga standardutseende.
- `build_network_peers.py` byggde om `BP_LundenPeer` och `BPC_LundenNetworkPeers`; `build_network_peers.py --check`,
  `build_network.py --check` och `compose_world.py --check` (kartan oförändrad) passerade. Den genererade världen
  kom från en tidigare fullständig synk på `de35bd74`; inga världsfiler ändras här.
- `Editor.Python.Lunden.test_network_peers` (tomma rader, tomma fält, okänt id, ingen figur från en namnskyltsrad) och
  `Editor.Python.Lunden.test_peer_badges` passerade.
- 21/21 startapptester för spelarrummet i WSL, bland dem fyra nya: formatering (`0 p`, `1 234 p`, `❤ 10`), rummets
  egna fixturtillstånd, äldre svar utan `l` och en verklig lokal WebSocket med två roller och återanslutning.
  Startappens egna tillstånd skickar varken `score`, `l` eller `h`.

![Unreal: Åsa 12 p och Bo 0 p efter välkomsten](01-welcome-unreal.png)

![Unreal: Åsa 1 234 p, Bo (borta) 3 p](02-score-and-away-unreal.png)

![Unreal efter återanslutning: Åsa 20 p och Bo 3 p](03-reconnected-unreal.png)

## Skillnader mellan bilderna

- Livsraden syns bara för en beväpnad webbspelare. Windows har inga vapen före G18 och visar som en obeväpnad
  webbspelare ingen livsrad (avsedd avvikelse tills G18 porteras; raden finns redan i formatet och i `BP_LundenPeer`).
- Borta: Windows visar ”(borta)” efter namnet, webben telefonposen (befintlig avsedd skillnad sedan #2292).
- Webbens mörka platta bakom namnskylten saknas i Unreal: #2826.
- Utseende och miljö skiljer sig eftersom webbprovet är en tom provscen och Unreal-figurerna saknar utseendekod.
