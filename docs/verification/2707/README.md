# #2707: andra spelare simmar och dyker i Höje å

Bilderna visar samma väg från båda spelarnas håll: från stranden ut i ån, simtag uppströms, dyk, upp igen och i land på
andra sidan.

- **Unreal ser webbspelaren:** `tools/unreal-engine/tests/test_peer_swim.py`, vanlig PIE med `-WithRhi` på L_Lunden, juni
  kl. 14, klart väder. Webbspelaren kommer in genom den riktiga mottagaren (`BPC_LundenNetworkPeers.ApplyPeers`, launcherns
  rader, fem i sekunden) med fötterna på botten och `c` när den dyker, som webben skickar en simmare. Vår egen spelare
  står på norra stranden, simmar sedan ut och dyker med Vänster Ctrl bredvid dykaren och klättrar upp igen.
- **Webben ser Unreal-spelaren:** `tools/unreal-engine/tests/peer-swim-web.cjs`, den riktiga webbsidan. Unreal-spelarens
  rader går in i webbens egen `Ghosts.message` (fötterna 2 cm över botten som `river_swim.py` håller dem, `c` vid dyk) och
  ritas av webbens egen spökkod.

| Webben ser Unreal-spelaren | Unreal ser webbspelaren | Vad bilden visar |
|---|---|---|
| ![](web-sees-unreal-swimming.jpg) | ![](unreal-sees-web-swimming.jpg) | Simtag uppströms från norra stranden: huvudet och en arm över ytan, namnet över huvudet. |
| ![](web-sees-unreal-diving.jpg) | ![](unreal-sees-web-diving.jpg) | Båda dyker: den andra spelaren ligger plant under ytan, vattnet grumligt och luftmätaren syns. |
| ![](web-sees-unreal-ashore.jpg) | ![](unreal-sees-web-ashore.jpg) | Uppe på södra stranden: den andra spelaren står upp igen. |

## Kontroller

- **Live i launchern** (`SharedSwimTests`, `cloudflare/dev.mjs`, webbklienten `swim-web-client.mjs` med webbens egna
  simregler): webbspelaren syns i spelets rad på stranden (−548 cm), i vattnet (−857), dykande (crouch 1) och i land igen.
  Webben ser spelets spelare torr, simmande, dykande, simmande och torr igen med webbens egen kontroll. Efter en
  återanslutning medan den dyker syns den (med nytt id) dykande direkt och sedan torr. Högst 3 respektive 2 lägen i
  sekunden från en spelare (gränsen är 6). Se [launcher-live.log](launcher-live.log).
- **PIE** (`test_peer_swim.py`, alla 7 kontroller gröna; [unreal-result.json](unreal-result.json)):

| Steg | Wet | SwimAmt | StrokeAmt | DiveAmt | Sänkning (webbens regel) | Huvudet mot ytan |
|---|---|---|---|---|---|---|
| På stranden | nej | 0 | 0 | 0 | 0 cm | +303 cm |
| Simtag uppströms (85 cm/s genom vattnet) | ja | 1 | 1 | 0 | 1,55 cm (väntat 1,55) | −1,3 cm |
| Driver med strömmen (0 cm/s genom vattnet) | ja | 1 | 0 | 0 | −23,96 (väntat −23,96) | −2,6 cm |
| Dyker | ja | 1 | 0 | 1 | −62,73 (väntat −62,73) | −89 cm |
| Återanslutning under dyket | ja | 1 | 0 | 1 | −62,73 | −87 cm |
| Uppe igen | ja | 1 | 0 | 0 | −24,29 (väntat −24,29) | −2,4 cm |
| I land | nej | 0 | 0 | 0 | 0 cm | +296 cm |

  "Huvudet" är huvudbenets fäste i halsen. Webbens vattenlinje går vid hakan (`swimLine`), så halsen ligger precis vid
  ytan. Webbsidan räknar samma sänkning för Unreal-spelaren: −0,63 m vid dyket, samma som Unreal ([web-peer-swim.json](web-peer-swim.json)).
- `node tools/unreal-engine/swim-pose.mjs --check` och `swim-pose.test.mjs` (3/3), `build_avatar_rig.py --check`.
- Regression: `dotnet test` för Greeting, PublicAvatarPoses och BothDirections (5/5 med simtestet).

## Skillnader som syns

- Webbens dykare har en dykmask; Unreal visar ingen än (`SWIM.dive.mask`, ej överförd).
- Simtagens takt följer inte farten genom vattnet i Unreal (klippen spelas i webbens takt vid normal simfart), och
  webbens extra simtag med hopp-knappen (`swimStroke`) syns inte.
- Webben ritar namnet "Anonym" eftersom provraderna saknar namn; i ett riktigt rum kommer namnet med välkomsten.
- Posen är webbens egen, bakad och omriktad till Mannequin-skelettet som liggande-posen, så armar och ben skiljer sig
  några centimeter.
- Den gula texten "Multiple directional lights…" och den röda om videominne är redigerarens egna meddelanden i PIE.
