# Övervåningen och bollplanen i START-nattvyn

Samtliga prov använder den tidigare låsta kameran och 16 november 2026 kl. 18.15. Windows Unreal 5.8.4 renderade med D3D12/SM6 i en isolerad nivå som utgick från den verifierade belysningen i #2388. Provvarianterna tillämpades i minnet. De sparade entrébilderna finns i den [ordinarie leveransen](../windows-display-wash/README.md).

| Ändring under fångsten | Övervåning Y mot webben | Bollplan Y mot webben |
| --- | ---: | ---: |
| Ordinarie Unreal | 1,78–1,86 | 0,427 |
| Månskuggor av, i övrigt ordinarie | 1,77 | 0,427 |
| Omgivningskub av | 0,51 | 0,072 |
| Källans diffusa omgivningsljus på putsen och asfalten, kub av | 0,970 | 0,179 |
| Exportens Interchange-asfalt på samma mesh, ordinarie ljus | 1,81 | 4,833 |
| Interchange-asfalt, källans diffusa omgivning och månens diffusa term | 0,51 | 2,339 |

Inaktiverade månskuggor ger samma bollplansvärde som före ändringen. Webbläsarprovet med avstängd månriktlampa ger 0,000097 mot 0,001557 med lampan på, med övriga lampor och kamera lika. Windows använder samma månfärg, riktning och månfas. Under delprovet för asfalt gav det handbyggda materialet och det importerade originalmaterialet olika respons på samma mesh under samma belysning. Importmaterialet gjorde bollplanen betydligt ljusare i stora fält. När källans direkta och diffusa ljus isolerades blev den importerade asfalten blåare och fortfarande för ljus. Den handbyggda asfalten förblev för mörk.

För övervåningen nådde källans diffusa omgivningsljus ungefär rätt luminans på det faktiskt bundna putsmeshet. Färgen och den fullständiga bilden har fortfarande avvikelser. Provet bekräftar att omgivningsljuset behövs i den gemensamma lösningen i #2424. För bollplanen måste den lösningen verifiera samspelet med den faktiska asfaltens färgtextur, normal och direkta månrespons. Det här provet lämnar #2421 öppet.

![Webben med månriktlampan aktiv](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-night-diagnostics/web-night-stock.png)

![Webben med månriktlampan släckt](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-night-diagnostics/web-night-without-moon.png)

![Unreal med ordinarie ljus och det importerade asfaltmaterialet](unreal-asphalt-gltf.png)

![Unreal med det importerade asfaltmaterialet och källans diffusa månterm](unreal-asphalt-gltf-source-moon.png)

[Resultat, bildhashar och körutfall](result.json) · [Avläsning för de två faktiskt bundna materialen](diffuse-readbacks.json) · [Avläsning för asfaltproven](asphalt-readbacks.json). Samtliga tre avslutande prov gav native-, runner- och yttre status 0. De 5 536 skyddade indatafilerna var SHA-256-identiska före och efter. Två tidigare privata körningar avbröts efter fel i provskripten för avläsning av omgivningsljuset respektive den handmappade MI_LundenAsphalt.
