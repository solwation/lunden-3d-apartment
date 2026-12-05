# Hus L portikdörrens glas i ordinarie spelvy (#2454)

Hus L:s rörliga portikruta (`std_9fb4bf_r5_m30_a35` i zonen `hus-l`) flyttas nu via en `instanceOverrides`-post till `M_LundenPorticoGlass`. Mastern är en kopia av `gltf-surface-forward`. Den multiplicerar den importerade opaciteten 0,35 med lerp(1,52, 0,50, `MPC_LundenWeather.Daylight`). Det ger effektivt 0,175 i fullt dagsljus och 0,532 efter solnedgång. Värdena är en kalibrering (*guess*) från den tidigare kandidaten `c3283837`, som nu är ombyggd på main via den vanliga importkedjan. Samma nyckel i zonen `kvarteret` behåller den gemensamma forward-mastern. Den nyckeln används i Hus A, B och C och i parkdörrarna.

Proven kördes i ordinarie PIE-spelvy (UE 5.8.4, D3D12/SM6, `-RenderOffScreen`) på `L_Lunden` med grafikprofil Hög. Profil 3, `r.ShadowQuality=5`, VSM 1 och `r.Nanite=1` lästes tillbaka. Datumet var 16 november 2026, klart väder, kl. 14.00 (`Daylight` 1,0) och kl. 18.15 (`Daylight` 0, alla 21 skymningslampor tända). Kamerorna kommer från [#2431](../../2431/views.json) och gav originalbilder i 1440 × 810. Fixturen är [`test_glass2454.py`](test_glass2454.py). Den väntar tills spelets kamerahanterare står på den låsta kameran, eftersom de första bilderna annars togs från fel plats. Mätaren [`measure.py`](measure.py) ger medelluminans i linjär Rec.709 i [`hall-crops.json`](../../2431/hall-crops.json). Webbreferenserna kommer från [`windows-nanite-behind-glass`](../windows-nanite-behind-glass/) för portiken och [#2431](../../2431/) för A och C. Proven gjordes på mains belysning med `9048877a` (#2423) och `42e42f68` (#2462). Före-serien togs på `0975b25e`. Opacitetssvepet på den nya belysningen återger exakt före-värdena vid 0,35. Slutserien kördes efter en fullständig `sync-import.ps1` (`LUNDEN_SYNC_IMPORT_OK`).

| Utsnitt, luminans mot webben | Före | Efter |
| --- | ---: | ---: |
| **Hus L portik, dörrglas kl. 14.00** | 0,792 | **1,025** |
| **Hus L portik, dörrglas kl. 18.15** | 1,507 | **1,037** |
| Hus A, hallglas kl. 14.00 | 1,013 | 1,014 |
| Hus A, hallglas kl. 18.15 | 1,165 | 1,164 |
| Hus A, överljus kl. 18.15 | 0,982 | 0,982 |
| Hus C, sidoljus kl. 18.15 | 1,011 | 1,012 |
| Hus C, nischvägg kl. 18.15 | 0,993 | 0,993 |

Hus A och C är oförändrade inom 0,001. Hus A:s hallglas på kvällen låg redan på 1,16 före ändringen. Det är en separat befintlig avvikelse, se rapporten. Med rutan dold var hallen bakom den 0,447 i linjär luminans både före och efter. Ändringen gäller alltså bara rutan.

Svepet ([`sweep.json`](sweep.json)) satte rutans alfa i en minnesbunden instans av den oskalade forward-instansen. Kvoterna mot webben dag / kväll blev: 0,10 → 1,114 / 2,167, 0,20 → 0,991 / 1,909, 0,35 → 0,792 / 1,501, 0,50 → 0,593 / 1,116 och 0,70 → 0,326 / 0,594. Mot webben behöver Unreal alltså en lägre opacitet på dagen och en högre på kvällen. Det stämmer med 0,175 och 0,532.

![Portiken: webben, Unreal innan och efter, kl. 14.00 överst och 18.15 underst](comparison-portik-l.png)

| Innan | Efter |
| --- | --- |
| ![](before-portik-l-day.png) | ![](after-portik-l-day.png) |
| ![](before-portik-l-dusk.png) | ![](after-portik-l-dusk.png) |
| ![](before-facade-a-dusk.png) | ![](after-facade-a-dusk.png) |
| ![](before-entrance-c-dusk.png) | ![](after-entrance-c-dusk.png) |
