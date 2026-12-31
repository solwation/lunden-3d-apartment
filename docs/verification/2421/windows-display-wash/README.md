# Entréernas fasadsken i Windows

START den 16 november 2026 kl. 18.15. Samma kamera, 640 × 360 och klart väder i Windows och i den låsta webbreferensen.

![Webben](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-display-wash/web-start-night.jpg)

![Unreal före](unreal-start-night-before.png)

![Unreal med den sparade fasadnivån](unreal-start-night.png)

Webben adderar de färdigkodade färgerna från fasadmaskerna i bilden. Windowsprovet med det tidigare materialet visade ungefär samma rödkanal som webben i entréskenen, medan blåkanalen var lägre. Den ordinarie fasadbyggaren komponerar nu de exporterade väggtrianglarnas färg och radiella falloff efter tonkurvan. Trianglarna avgränsar skenet vid öppningarna och bildens djup stoppar det bakom framförliggande geometri. Utgången följer fasadstyrningens befintliga WallLevel, inklusive skymningsspärr, toning och ström.

| Låst utsnitt | R/B relativt webben, före | R/B relativt webben, efter | Linjär luminans relativt webben, efter |
| --- | ---: | ---: | ---: |
| Första entréskenet | 3,42 | 1,06 | 1,10 |
| Andra entréskenet | 3,92 | 1,10 | 1,14 |
| Tredje entréskenet | 3,36 | 1,04 | 1,13 |
| Himlen | 1,03 | 1,03 | 0,99 |

Himlens luminans ligger inom den behållna gränsen 0,8–1,25. Grannfönstret till vänster är synligt tänt och når 0,56 gånger webbens luminans i det nya diagnostiska utsnittet. Övervåningen ligger på cirka 1,85 gånger webbens luminans i första resultatbilden och bollplanen på 0,43. De två ytorna återstår i #2421.

Den sparade nivån kontrollerades i UE 5.8.4 med NullRHI, inklusive 1 497 fasadplan, markljus, de två pergolorna och styrenhetens steg för tillslag, toning och strömavbrott. En ny dold D3D12/SM6-process laddade sedan nivån och sparade fem bilder. Fasadmaskens WallLevel lästes direkt som 1 → 0 → 1 i nattvyn och 0 i dagsvyn. Den avsedda avgränsningen är skenet på väggarna vid entréer och loftgångar.

![Strömavbrott i START-vyn](unreal-start-night-power-off.png)

![Närbild av väggskenet vid normal ström](unreal-near-night.png)

[Renderingsdata](capture.json), [bildmätning](crop-stats.json), [orundade värden](unrounded-stats.json) och [ändrade paket i byggkopian](package-changes.json). Bygg- och bildprocesserna hade vardera native-, runner- och yttre status 0. Byggkopians område före delprovet kom från d470b710:s fasadkod och den redan verifierade belysningskedjan för #2388. Ett tidigare försök att omspara de genererade statiska mesharna med D3D12 gav ett motorfel i BuildFromStaticMeshDescriptions. Den färdiga nivåfilen byggdes med NullRHI och renderades sedan med D3D12. Unreal-arbetet gäller originalprojektet.
