# Tillys skrivbord i L1007

Den fasta jämförelsen reproducerar en för ljus ändpanel när alla installerade punktljus lyser i Unreal. Båda ytorna har skrivbordets webbtextur och ursprungliga UV/PBR. I exakt samma vy behåller webben två punktljus. När Unreal får samma två återstår en lokal differens. Material och produktpaket är oförändrade och [#2486](https://github.com/solwation/lunden-3d-apartment/issues/2486) är öppet.

## Kamera och original

Ordinarie webbkamera `[1.75, 4.87, 7.95]` m med yaw 170°, pitch −3° och vertikal FoV 72°. Windows `[175, 795, 487]` cm, yaw 100°, pitch −3° och horisontell FoV 104.504864°. Den 21 juni 2026 kl. 22.00, klart, ingen nederbörd eller molnförskjutning. Offscreen D3D12 på RTX 3080 med ordinarie spelmenyns Hög. Uppmätta spelvärden var VSM 1, skuggkvalitet 5, Nanite 1, AA 4 (TSR) och renderingsskala 100. Bilderna är orörda 1440 × 810. [Kamera](scene.json) · [Webbavläsning](web-readback.json) · [Unrealavläsning](native-readback.json) · [SHA-256](SHA256SUMS)

| Originalbild | Ändpanel | Bordsskiva | Träklaff | Kontrollvägg |
| --- | ---: | ---: | ---: | ---: |
| [Webb](web.jpg) | 0.01006 | 0.03627 | 0.02874 | 0.21634 |
| [Unreal, alla 62 punktljus](all.png) | 0.03481 | 0.04921 | 0.02818 | 0.17329 |
| [Bara Hall släckt](all-hall-off.png) | 0.02898 | 0.04671 | 0.02814 | 0.17332 |
| [Bara WC/dusch släckt](all-wc-off.png) | 0.03329 | 0.04873 | 0.02766 | 0.17157 |
| [Samma två punktljus som webben](web-pool.png) | 0.01610 | 0.03370 | 0.02677 | 0.17064 |
| [Samma två med diffust fönsterfill tillfälligt av](web-pool-no-diffuse-fill.png) | 0.00097 | 0.01496 | 0.01029 | 0.06141 |
| [Samma två med fill återställt](web-pool-restored.png) | 0.01609 | 0.03370 | 0.02674 | 0.17065 |
| [Alla punktljus återställda](all-restored.png) | 0.03477 | 0.04909 | 0.02809 | 0.17329 |

Tabellen visar medelvärdet av linjär luminans (`Y = 0.2126 R + 0.7152 G + 0.0722 B`) för förutbestämda bildfält, efter sRGB-avkodning. Ändpanelen och bordsskivan verifierades med strålar mot olika sidor av samma mesh. Träklaffen är en separat mesh med samma material. Provet på 640 × 360 användes bara för att låsa fälten, sedan skalades samma koordinater till originalbildernas 1440 × 810. [Mätfält, färgkvoter och percentiler](measurements.json) · [Strålar mot skrivbordet](measurement-rays.json)

## Material och ljusväg

Noderna `furn_tillydesk_l1_x239_z943__7` (ändpanel/skiva) och `furn_tillydesk_l1_x239_z943__1` (kontrollklaff) läste samma Unrealinstans `std_cfb48d_r60_m0_tex_t4d21ff1a04`, Interchange-master `/InterchangeAssets/gltf/M_Default`, och sRGB-textur `T_canvas_t4d21ff1a04`. Basfaktorn var `[.62396038,.45641103,.26635560]`, roughness `.60`, metal `0` och UV-repeat `[1,3]`. Motsvarande 256 × 64 RGB-textur från `src/woodgrain.js` matchade alla 16 384 texlar efter exportens Y-vändning. Ytan har ingen egen AO-, normal- eller bumptextur. Kontakt-AO i `src/furniture.js` läggs på golvet. [Källtexturens kontroll](source-texture.json)

`Lights.update` i webben väljer punktljus vid spelaren. Kandidater på samma våning rangordnas med eget rum, sikt genom vägg- och dörrsegment, riktning och avstånd. Ett dolt ljus i ett annat rum tas bort från urvalet. Wash och lampglöd är separata bidrag. Båda aktiva ljus i den fasta vyn har andel 1 och koordinaterna identifierar `room_sovrum-4_l1_x143_z1001` och `furn_mirror_l1_x258_z1145`. De hamnar bakom den låsta ändpanelens normal (cos −.562 respektive −.998). `build_lighting.py` placerar individuella oskuggade punktljus; dess trappmask läggs på uttryckligen märkta lampor. När alla 62 slås på får Hall och WC/dusch en framsida mot skrivbordet (cos +.821 respektive +.807). [Webbens urval](https://github.com/solwation/lunden-3d-apartment/blob/506a74d0305d71f285be063d3eeee6cb4045d86a/src/lights.js#L729-L788) · [Unrealbyggarens komponent](https://github.com/solwation/lunden-3d-apartment/blob/506a74d0305d71f285be063d3eeee6cb4045d86a/tools/unreal-engine/python/build_lighting.py#L942-L950) · [Placering och trappmask](https://github.com/solwation/lunden-3d-apartment/blob/506a74d0305d71f285be063d3eeee6cb4045d86a/tools/unreal-engine/python/build_lighting.py#L1498-L1510)

Bara Hall släckt reducerade ändpanelens Y med 0.00584 (16,8 %), bara WC/dusch med 0.00153 (4,4 %). I vartdera provet behöll övriga 61 ljus exakt samma intensitet. Webbens urval förklarar 75,6 % av den ursprungliga skillnaden på ändpanelen. Det återstår ×1,60 mot webb, med blå/grön-kvoten .141 mot .127. [Spelavläsning för alla varianter](native-readback.json)

## Kontroll av diffust fill

Nativeprojektionen `WindowAmbientFill` är separat från fönstrets riktade irradiance. Den södra öppningens ray träffar den låsta ändpanelens baksida relativt normalen (cos −.999). Fixturen satte bara ambientparametern från `.15501858` till `0` inne i PIE. Explicit `WindowSkyStrength=.24129020`, `WindowSunStrength=.14864217`, `Daylight=.12452149` och `PowerAvailable=1` hölls lika. Kameran, scenen, solvärden, grafikkvaliteten och de två punktljusen kontrollerades mellan varje bild. [Unrealbyggarens separata termer](https://github.com/solwation/lunden-3d-apartment/blob/506a74d0305d71f285be063d3eeee6cb4045d86a/tools/unreal-engine/python/build_window_light.py#L90-L125) · [Strålen till fönstret](window-ray.json)

Fill-nollningen gav ett kausalprov men översköt kraftigt på ändpanelen. Skivan blev 59 % mörkare än webb, klaffen 64 % och kontrollväggen 72 %. Alla tre var redan mörkare än webb med de två punktljusen. Att behålla urvalet och sedan justera den lokala indirekta belysningen kan prövas vidare. Helbildernas golvraster och fasta ytors AO hör till egna frågor, och den ljusa väggen ovanför vitrinskåpet har en annan kameravinkel och mätpunkt. [#2487](https://github.com/solwation/lunden-3d-apartment/issues/2487) · [#2489](https://github.com/solwation/lunden-3d-apartment/issues/2489) · [#2484](https://github.com/solwation/lunden-3d-apartment/issues/2484)

## Ursprung och gräns

Stockkälla `506a74d0305d71f285be063d3eeee6cb4045d86a`. `check-export` godkände den officiella `8ec4576a`-artefakten mot denna källa med 24 filer, 10 053 unika noder och 379 källor. `l1007.glb` har SHA-256 `93dcdc89276bc3502fcc459651b83b06935ca126cd3069ad6a16bfd00b45d478`. Samtliga 295 authored paket och L1007-stämpelns 2 604 genererade zonfiler matchade de verifierade bytesen. Interaktionskartan och halos kom från #2481. Full releaseimport kräver ny global emissiv stämpel sedan #2362. Tillys två ytor är icke-emissiva och detta prov använde den verifierade befintliga zonen utan ny import. Det visar verklig PIE på Unreal 5.8.4 och omfattar ingen paketerad ombyggnad. [Automation 1/1](automation.json)

Syntetisk probe `7125402caf2ebf510bf48dd279302194968c3575ee1b5425f9cbb666d23793a6`, dold launcher `a0198c395beec075ed1a07ece4e37f931eb205ad15607cd0977fce1529741910`, browser-runner `76c870d3eb24a801e94498e7c70ef93c7ef32eba59f0afe1f87bf7a5afa4bfcd`. Webbens ordinarie Chromium-körning hade max 2 481 MiB, exit 0. Kausalprovet kördes 18:43:17–18:44:23 UTC den 4 december 2026, dolda och tysta testfönster, exit 0. Samtliga sju Unreal-PNG-filer passerade full chunk-CRC-kontroll. Bilder och avläsningar kan verifieras med `sha256sum -c SHA256SUMS` från rapportens katalog.
