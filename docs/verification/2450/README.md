# Pergolornas ljusslingor i Unreal

Båda pergolorna använder webbens skymningsregel. Lamporna får källfärgen `#ffd08a` när nattfaktorn är strikt över 0,35 och strömmen är på. Dagtid och vid strömavbrott används källans `#2a2620`. Unreal hämtar när- och fjärrgeometrin från webbens två pergolor och tonar mellan dem på 18–24 m avstånd från respektive pergolas låda. Unreal kompenserar kamerans exponering med EyeAdaptationInverse. Native Neutral-tonkurva påverkar därefter skärmfärgen.

## Bildprov 16 november 2026

Windows Unreal 5.8.4, D3D12, klart väder och spelets exponering. Närvyn är 2,15 m från pergolans låda. Fjärrvyn är 30,67 m från den andra pergolans låda. Fjärrprovets optiska horisontella bildvinkel är 32° för att få mätbara pixlar i lamporna.

![Närvy i dagsljus, vid skymning och vid strömavbrott](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2450/nara.png)

![Fjärrvy i dagsljus, vid skymning och vid strömavbrott](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2450/langt.png)

I samma låsta fjärrvy döljer bildkameran en sparad komponent i taget. De 216 mätta lamppixlarna är identiska när närmeshen döljs och alla mörknar när fjärrmeshen döljs.

![Fjärrvy i skymning med båda varianter, dold närmesh och dold fjärrmesh](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2450/meshkontroll.png)

| Vy | Samma lamppixlar | Dag 14.00 | Skymning 18.15 | Ström av 18.15 |
| --- | ---: | --- | --- | --- |
| Nära | 473 | 25 / 18 / 4 | 240 / 194 / 124 | 25 / 18 / 4 |
| Långt | 216 | 26 / 19 / 5 | 239 / 194 / 124 | 25 / 18 / 4 |

Tabellen visar medianvärden för skärmens sRGB-kanaler. Mätpunkterna hämtades från de projicerade lampornas centrum i källgeometrin. Samma kamera och pixelkoordinater användes i de tre lägena för respektive vy. Parametern `Night` var 0,000206 på dagen och 1 i skymningen. `PowerAvailable` var 0 vid strömavbrottsprovet. [Mätdata och kameraposer](measurements.json)

I den ursprungliga breda Hus B-vyn syns slingan längst till höger vid 18.15. Det förstorade utsnittet jämför #2430:s tidigare Unreal-bild med denna körning. [Hela Hus B-bilden](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2450/hus-b-skymning.png) · [Tidigare referensbild från #2430](https://github.com/solwation/lunden-3d-apartment/blob/468a427f0d3f2b011ad567b96bc2bac01898dd4c/docs/verification/2430/unreal-facade-b-dusk.png)

![Pergolans högra slinga i Hus B-vyn före och efter porten](hus-b-utsnitt.png)

## Byggkontroller

- Matchade fulla Chromium-exporter passerade `check-export.mjs`. Av tio GLB-filer bytte endast `gard.glb` bytes. De två tidigare statiska lampnoderna flyttades bort från gard och övriga noddata i zonen matchade. När- och fjärrmesharna lagras i fasadbelysningens mätdata.
- `facade-lighting.test.mjs` täcker båda pergolornas när- och fjärrmeshar samt den strikta 0,35-gränsen, dag, skymning och ström av. Den genererade färg- och maskshadern kompilerades till SPIR-V.
- Gard-importen, importens sparade fingerprint, fasadbyggaren inklusive `--check` och `test_facade_lighting.py` passerade i Unreal. Alla ändrade paket låg i ignorerade `Generated/gard` och `Generated/FacadeLighting`. Båda bildkörningarna lämnade samtliga 5 441 Content-filer byteidentiska.
