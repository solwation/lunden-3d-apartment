# Rum bakom parkfönstren i garagelådan (#2456)

Exportändringen i [c9c68ab](https://github.com/solwation/lunden-3d-apartment/commit/c9c68ab46b5f57244fabdd3b35d5a54dc1043620) ger garagerutornas rumsplan huskoden `G`. Den sparade och kokade Windows-versionen 0.2.8/innehåll 10 använder [e3570246](https://github.com/solwation/lunden-3d-apartment/commit/e3570246e766afb610b0f5cedffa60d0699effd9) och [export 46587898936](https://github.com/solwation/lunden-3d-apartment/actions/runs/46587898936).

[Den sparade kartan](saved-rooms.json) innehåller 14 synliga `M_Facade_room`-plan på exportens positioner. Fyra fönster på södra muren och tre vid norra muren har två sådana rutor vardera. Alla plan har `DuskLit=0`, utan kollision eller skuggkastning. Garaget har inga plan från bostadsfönstrens tändschema. Den åttonde öppningen mellan x −43,05 och −42,08 m ligger under webbens minsta rutstorlek för rumsprojektion.

## Bildprov

Båda apparna använder de två fastställda kamerorna i [#2448](https://github.com/solwation/lunden-3d-apartment/blob/131ad995/docs/verification/2448/README.md), 1440 × 810 och klart väder den 21 juni 2026 kl. 14:00 respektive 23:00. Windowsbilderna läser den sparade kartan `L_Lunden` i stock UE 5.8.4 med D3D12/SM6 och virtuell skuggkarta. [Native avläsningar](native-capture.json) · [Webbavläsningar](web-capture.json)

| Vy | Webb | Windows med Nanite | Windows med Nanite av |
| --- | --- | --- | --- |
| Södra muren kl. 14 | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/web-retaining-wall-day.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-retaining-wall-day.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-fallback-retaining-wall-day.png) |
| Södra muren kl. 23 | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/web-retaining-wall-dusk.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-retaining-wall-dusk.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-fallback-retaining-wall-dusk.png) |
| Norra muren kl. 14 | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/web-box-wall-b-day.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-box-wall-b-day.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-fallback-box-wall-b-day.png) |
| Norra muren kl. 23 | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/web-box-wall-b-dusk.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-box-wall-b-dusk.png) | [Helbild](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2456/windows-fallback-box-wall-b-dusk.png) |

### Kontroller

- Dölj enbart garageplanen i Windows och sätt enbart garageglasets rumsdjup till noll på webben. Låt kamera, ljus och glas vara kvar och återställ rummen efter varje par. [Bilder med blanka rutor](https://github.com/solwation/lunden-3d-apartment/tree/72ef20d3b2fe848af069743f7a9e5fffcc44c0c2/docs/verification/2456/before) · [Rutornas pixelmätning](measurements.json)
- Den tidigare testförväntan på `M_Facade_window` föll på en sparad ruta från #2455 med `M_FacadeDisplayWindow`. Det uppdaterade testet verifierar materialet per exportrad. Fasadbyggets hashkontroll, det nya omprovet och exportkontrollen passerade. [Kontrollutskrifter](checks.txt)
- Före och efter Windows-proven matchade SHA-256 för alla 5 553 sparade paket- och exportfiler. Provkartan lästes från ett isolerat Windows-källträd.

I båda apparna gav de synliga rummen minst åtta sRGB-stegs skillnad i ungefär 20 000–22 000 pixlar per bild i de projicerade rutytorna. Alla Windows-pixlar inom de tolv granskningsytorna per ljusläge återkom exakt när rumsplanen återställdes. Webben hade högst 97 ändrade pixlar i de delvis skymda planvyerna efter återställning.

När enbart `r.Nanite` sattes till 0 i den dolda Windows-fångsten återkom de vita karmarna och gräset täckte åter markremsan framför södra muren. De centrala garageinteriörerna var synliga i båda lägen. Deras uppmätta dagluminans var fortfarande lägre än webbens. De presenterade bilderna kommer från dolda bildprov i editorn. Windows-byggets signerade utrullning testades separat i #2567.

Kvarvarande bildskillnader följs i #2569 (garageinteriörernas dagluminans), #2570 (junihimlen), #2547 (fasadgeometri med Nanite), #2557 (markgeometri med Nanite), #2516 och #2437 (parkvegetation) samt #2566, #2564 och #2565 (kvällens fönster, markljus och tegel).
