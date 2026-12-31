# Månfärg vid START i Windows Unreal

Samma kamera i Windows Unreal 5.8.4, D3D12 SM6, 640 × 360. Låst tid 16 november 2026 kl. 18.15 med klart väder, automatiska lampor och spelets exponering −2,55 EV. Renderproven använde samma källbas `3fc9908e2610f84a95a275416ce82956a004adc3` och byteidentiska kamerakvitton. Efterbilden använder ombyggda Lighting-paket.

| Mätning i [frysta utsnitt](crops.json) | Före | Efter | Webb |
| --- | ---: | ---: | ---: |
| Bollplan, blå kanal på 8-bitarsskalan | 2,515 | 7,906 | 21,278 |
| Bollplan, linjär luminans | 0,00069112 | 0,00069015 | 0,00161393 |
| Himmel, linjär luminans | 0,02329908 | 0,02329694 | 0,02371359 |

Månens sparade Blueprint-mall och den laddade världens ljus gick från RGB 196/210/255 till webbexportens 159/180/255. Den uppmätta intensiteten 0,850335896 lux, belyst andel 42,5710 % och riktning var identiska. Himmelns luminans är 98,24 % av webbens. Bollplanen behöver fortfarande mer ljus och färg, och avvikelserna vid övre fasaden och entréerna kvarstår i #2421.

| Före | Efter |
| --- | --- |
| ![START före ändringen](start-night-before.png) | ![START efter ändringen](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-moon-colour/start-night-after.png) |

Windows-byggaren, dess `--check` med 28 trappmasker, det ordinarie PIE-ljustestet och den efterföljande jämförelsen av 24 riktningar med webbkoden passerade. Projektets konfiguration och sparfiler hade samma hash före och efter PIE.

[Avläsning av nivå och Blueprint](moon-readback.json), [mätresultat](crop-stats.json) och [pakethashar](package-sha256.json). Git innehåller de sex ändrade versionshanterade paketen. Den genererade ljusnivån och dess stämpel byggs lokalt.
