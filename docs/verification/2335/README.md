# Rumsliga steg från andra spelare i Unreal

Ljudrevision `df34ef000deea44145d6c1ba946f8dfaa83cb3c6` och scenexport från
`1441c8b43a11a5cb1ef8d56ac6d91dc42f64e43d`. Windows 11 och Epic Unreal Engine 5.8.4 (CL 58902052).
Det sammansatta `L_Lunden` kördes i PIE med
`au.LinearGainScalarForFinalOutut=0`. Ljudet spelades in från mixern före enhetsutgången. Webbens riktiga
`sfx.playAt` kördes i Chromium `OfflineAudioContext` med samma fotstegsprofil, lyssnarposition och källa.
Windowsvärdena är medianen av tre inspelningar per fall. Riktningsprovet jämför energin i vänster
och höger grupp av kanaler i den åttakanaliga Windowsmixen. Källan placerades exakt vid sidan av
lyssnaren i de två fall som visas här.

![Jämförelse av fotstegens nivå, riktning och rumsklang](peer-audio.png)

[Mätdata och koordinater](comparison.json)

Det riktiga dörrbladet i L1007 (`door_l0_x85_z305`) blockerade bara ljudvägen när dörren var stängd.
Webben använder 2 200 Hz vid stängd dörr och 9 000 Hz vid öppen dörr. Windows använder 2 200 Hz för
blockerad sikt och en fri ljudväg genom den öppna dörren. Efterklangen i båda fallen mäts 300–650 ms
efter stegets början. Den befintliga Windowsprofilen för rummet gav en starkare efterklang än webbens
impulssvar.

PIE skickade lokala provpaket till spelets ordinarie mottagare och kontrollerade hur en fjärrfigur ger
gångsteg över flera paket även med korta pauser. Testet täckte åtta samtidiga röster, stopptid, den egna
återsända raden, hukning, vila, frånvaro, teleportliknande rörelse och borttagna fjärrfigurer. Provet med
två självständiga klienter gjordes senare i #2632. Webbens lätta filter för öppna dörrar och profilerna för
väggar, bjälklag och fasader kom senare med #2633. Se acceptanskontrollen nedan.

## Acceptanskontroll (2026-12-06, `main` `d82f66fb`)

Kontrollen jämför de levererade bevisen med acceptansen i #2335. Webbens ljudkällor har inte ändrats sedan
`ca06dc01` (#2633): `roomreverb.js`, `soundocclusion.js`, `spatialsound.js`, `audio.js`, `footsteps.js`,
`ambientbed.js`, `stepsurface.js` och ljudtalen i `config.js`. `export-audio.mjs --check` på `d82f66fb` gav
`audio-params.json is current`.

| Acceptans | Webb | Windows | Bevis |
|---|---|---|---|
| Samma steg nära och långt bort | −17,3 dB (Chromium) | −16,9 dB (PIE); −17,0 dB mot webbens −16,9 dB i paketerad 0.2.15 | `ad5fc43c`, [`comparison.json`](comparison.json); [#2632](../2632/README.md) |
| Öppen och stängd dörr (`door_l0_x85_z305`) | −4,8 dB | −4,6 dB (PIE, med webbens profiler `door`/`openDoor`); −6,9 dB i 0.2.15, byggd före #2633 | [#2633](../2633/README.md), [#2632](../2632/README.md) |
| Från en annan klient | samma trådformat | två självständiga klienter via launcherns `PlayerBridge` till signerad 0.2.15 (`a417cd3d`) | [#2632](../2632/README.md) |
| Riktning | 100 % rätt sida | 100 % rätt sida (PIE), vänster kanal (paketerad) | `ad5fc43c`, #2632 |
| Dämpning genom vägg, bjälklag och fasad | −69,9 / −78,1 / −74,7 dB | −70,2 / −80,3 / −76,4 dB (PIE) | [#2633](../2633/README.md) |
| Rumsklang per zon (energi 0,30–0,65 s) | soft 0 %, bright 0,0123 %, concrete 1,852 %, courtyard 0,0172 % | 0 %, 0,0107 %, 1,834 %, 0,0166 % (PIE) | [#2633](../2633/README.md#room-tail) |
| Egna steg och utomhusbädd med rumszon och inomhusdämpning | webbens zoner | `BPC_LundenAudio`: samma zonval, `RE_Lunden*`, vinden 17 dB tystare inne | [#2287](../2287/README.md) |

Rumsklangen (`src/roomreverb.js`) finns alltså i Unreal. `reverbZone` blir `ZoneFor` i `BPC_LundenAudio`, och varje
zon får en `RE_Lunden*`-effekt som aktiveras med `ROOM_REVERB.fade`. Fjärrsteg skickas till lyssnarens rum med
nivån 1,0 (`ATT_LundenPeerStep`) och egna steg med 2D-sändning 1. Rumssvansens nivå är kalibrerad mot webben
(`REVERB_TAIL_MATCH`). Kvar står en känd formskillnad: Unreals plattreverb klingar av långsammare än webbens
korta faltningsrum, så `bright` och `courtyard` har mindre tidig och mer sen klang runt det matchade fönstret.
Den står i `docs/development/unreal.md`.

Rester med eget ärende:

- #2839: övriga positionerade ljud (förråd, hiss, elcentral och gardinskenor) saknar webbens dämpning. De har
  också motorns förvalda sändning till rummet, 0,3–0,95, i stället för webbens 1,0.
- #2790: hissens rumsklang. `liftHum` är torr på webben men skickas till rummet i Unreal.
- #2352: lekrummets zon `soft` och inomhusmodellen kommer med lekrummets portering.
