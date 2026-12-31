# Måne och moln över Hus A och B (#2451)

Båda motorerna visar svagt ljusa moln och den belysta delen av månskivan i de ursprungliga två kamerorna. Det är de klara kvällsvyerna från 16 november 2026 kl. 18.15 i 1440 × 810, med fast tid, molnförskjutning (0, 0) och spelets exponering. Vyn över Hus A visar en del av månen bakom trädtoppen. I vyn över Hus B syns den i springan ovanför taket. Molnen täcker andra små områden i Unreal än på webben.

![Båda husens kvällshimmel i webb- och Unrealbilder, följt av två kontroller i Unreal](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2451/windows-evening-sky/comparison.png)

| Vy | Webb | Windows Unreal |
| --- | --- | --- |
| Hus A | [Fullbild](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2451/windows-evening-sky/web-facade-a.png) | [Fullbild](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2451/windows-evening-sky/unreal-facade-a.png) |
| Hus B | [Fullbild](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2451/windows-evening-sky/web-facade-b.png) | [Fullbild](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2451/windows-evening-sky/unreal-facade-b.png) |

## Låsta kontroller

Webben kördes i Chromium med Three r170 från bb9bf566. Unreal 5.8.4 kördes dolt i Windows med D3D12 och SM6 på den sparade ljusriggen och de sex Lighting-paketen från c3bc2f3a. Kameror, renderkod och webbkällor har samma bytes på denna huvudgrensrevision. Nattkompositionen landade tidigare i [518f967d](https://github.com/solwation/lunden-3d-apartment/commit/518f967df1a99a190878260d688121d3fb723c77). Det här provet ändrar inga källfiler eller tillgångar. Alla 5 439 Content-filer var byteidentiska före och efter Windowsprovet.

I varje kamera sparades standardbild, upprepning, månen under horisonten (bara shaderuniformen), procedurmolnen undertryckta med molntröskeln 10 och återställd standardbild. Månens riktning stämmer inom 0,000000024 i vektorlängd mellan motorernas koordinater. Alla webbpixlar är exakt återställda. I Unreal uteslöts pixlar som varierade minst fyra nivåer per RGB-kanal vid upprepning eller återställning när effekten räknades.

| Vy | Månrespons inom beräknad månskiva, webb / Unreal | Gemensamma månpixlar | Molnrespons, webb / Unreal |
| --- | ---: | ---: | ---: |
| Hus A | 674 / 862 | 575 | 1 681 / 1 076 |
| Hus B | 155 / 158 | 155 | 2 848 / 1 638 |

Fyra nivåer i minst en kanal används för att särskilja signalen i kontrollerna. Molnmaskerna har ingen gemensam pixel vid denna avläsning, trots samma tröskel, molnförskjutning och kamerapos. Resultatet verifierar att båda himmelsobjekten nu visas i båda vyerna. Pixelplaceringen för de procedurgenererade molnen skiljer sig.

[Scen och kameror](windows-scene.json) · [Webbens avläsning](web-readback.json) · [Unreals avläsning](unreal-readback.json) · [Mätdata](measurements.json) · [Tidigare Unrealbilder](../../2430/README.md).
