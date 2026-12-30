# Foundrys gran i vardagsrummet · #3444

Granen är nu Realism Foundry 3D:s gemensamma vintergran, v0.17.0
(`965623f28fcc49f55b838e305b4c35cefb3539f9`, tidigare `v0.13.0`, `b40d7c268`).
De redan installerade modulerna är oförändrade byte för byte. Jämförelsen utgår
från `b9b1bba95`, med samma rum, kamera, datum (10 december) och klockslag.
Chromium körde med Three r170 och SwiftShader. Telefonformatet är 390 × 844 med
`&lowmem`, inte en fysisk telefon.

| Vy | Före | Efter |
| --- | --- | --- |
| Rummet, kväll | [dator](https://github.com/solwation/lunden-3d-apartment/blob/a467dc2ac171ac52df9282f1658556d696b1f399/docs/verification/3444/before/desktop-room.png) | [dator](after/desktop-room.png) |
| Foten, kväll | [dator](https://github.com/solwation/lunden-3d-apartment/blob/a467dc2ac171ac52df9282f1658556d696b1f399/docs/verification/3444/before/desktop-foot.png) | [dator](after/desktop-foot.png) |
| Rummet, dag | [dator](https://github.com/solwation/lunden-3d-apartment/blob/a467dc2ac171ac52df9282f1658556d696b1f399/docs/verification/3444/before/desktop-room-day.png) | [dator](after/desktop-room-day.png) |
| Rummet, kväll | [telefon](https://github.com/solwation/lunden-3d-apartment/blob/a467dc2ac171ac52df9282f1658556d696b1f399/docs/verification/3444/before/phone-room.png) | [telefon](after/phone-room.png) |

### Mått och rum

| | Före | Efter |
| --- | ---: | ---: |
| Höjd till stjärnans topp | 2,72 m | 2,66 m |
| Bredd × djup | 1,32 × 1,30 m | 1,55 × 1,51 m |
| Yttersta kvisten in i västra väggen | 4,2 cm | 4,3 cm |
| Yttersta kvisten in i norra väggen | 0 | 2,7 cm |
| Lampor | 160 | 109 |
| Kulor | 54 | 52 |
| Paket | 4 | 3 |

Platsen, vridningen, kollisionsytan och sparade lägen är samma. Samma fyra
möbler göms i december. Ingen del av granen går in i spegeln eller någon annan
möbel som syns. Foundrys gran är 2,22 m hög, så Lunden bygger den i skala 1,2.
Frö 160 valdes bland 180 varianter för att kvistarna når kortast mot väggarna.
Modellen står 12 cm längre ut från hörnet än möbelns mittpunkt.

### Ljus och rörelse

Foundry har lampornas, stjärnans och vågens ljus. Glorian runt varje lampa och
det snabbare skimret ligger kvar i `src/xmastree.js` med samma tider som förut.
Med `prefers-reduced-motion` lyser allt stilla. Tidigare skimrade granen ändå.
Rumsljusets punkt flyttades från 0,55 till 0,85 m framför granen. På den gamla
platsen hamnade den bland kvistarna och gav en skarp grön fläck.

### Kostnad

| | Före | Efter |
| --- | ---: | ---: |
| Granens trianglar | 24 468 | 56 947 |
| Telefonvyn, trianglar | 695 568 | 728 047 |
| Telefonvyn, ritanrop | 153 | 159 |
| Datorvyn, trianglar | 882 631 | 915 110 |
| Datorvyn, ritanrop | 427 | 433 |
| Skriptfiler, byte | 13 936 | 40 271 |
| Skriptfiler, gzip | 5 265 | 13 206 |

Foundrys låga detaljnivå (20 908 trianglar) provades för telefon. På nära håll
syns granens nakna kärna, så båda formaten använder den höga nivån.

### Unreal

Zonen `l1007` exporterades lokalt. Granen har 14 undernoder i stället för en nod per
lampa och barrkvist, eftersom barren slås ihop till ett nät
(`tools/unreal-engine/export-instances.js`). Säsongen följer med och id:t
`furn_xmastree_l0_x82_z846` är oförändrat. `furniture-visibility.json` blev
byteidentisk. Import och bildprov i Windows är inte gjorda.

### Prov

- `node --test tools/xmastreetest.mjs`: väggar, höjd, omslutning, lampor,
  skimmer, släckt, stilla ljus och Unreals barrnät.
- `tools/christmastest.html`: säsong, kollision, E, Möblera om, flytt och omladdning.
- `tools/build-winter.sh --check`, `tools/build-mug.sh --check` och Foundrys `sync.js verify`.
- 68 kontraktskontroller som läser konfiguration eller export, och 11 Node-prov för möbler och export.
