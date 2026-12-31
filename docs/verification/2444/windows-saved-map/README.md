# Gårdens trädskuggor i den sparade Windows-kartan

Den låsta gårdskameran från #2325 fångades 15 januari och 21 juni 2026 kl. 14.00, klart och snöfritt. Den sparade kartan var `a0264445`. UE 5.8.4 körde dolt med D3D12/SM6 och virtuella skuggkartor i 1 440 × 810. En körning använde provverktygets konventionella mesh-LOD:er och den andra behöll Nanite aktivt. [Kameror, GPU-avläsningar, filhashar och mätningar](measurements.json).

Det finns två skuggkastande stamgrupper med 812 stammar respektive 15 björkar och kronkomponenter med 3 129 instanser. Provet stängde av stammarna och björkarna tillsammans och kronorna separat, och återställde varje tillfällig ändring. Den faktiska solen höll 19,989 lux i januari och 20,0 lux i juni. Den var skild från atmosfärljuset i båda proven.

| Januari, låst jämförelse | Maskpixlar | Konventionella mesh-LOD:er | Nanite |
| --- | ---: | ---: | ---: |
| Gräs, äldre diagnosutsnitt | 80 | 64, kontrast ×1,134 | 64, ×1,160 |
| Gräs, höger | 202 | 194, ×1,181 | 194, ×1,207 |
| Staketkant, tidigare explorativ mask | 335 | 319, ×1,088 | 318, ×1,087 |

Talen i de två sista kolumnerna anger hur många av webbens skuggpixlar som ljusnade minst 0,003 i linjär Rec.709-luminans när stamskuggorna togs bort, följt av medelkontrasten dividerad med webbens. De publicerade webbmåtten och maskerna behölls. Windowsbilderna skalades vid mätning till 640 × 360 med boxfilter. Den ursprungliga låsta staketrutan hade ingen specifik stamskugga i webbreferensen, så staketkontrollen använder den tidigare explorativa kantmasken från samma kamera. [Tidigare mätning](../windows-branch-shadows/README.md) och [webbmasker](../windows-branch-shadows/web-masks.json).

De fulla januaribilderna visar skuggor från kala stammar och grenar på gräset och vid staketet. De tunnaste konturerna i den avsiktliga byggnadsskuggan från #2438 skiljer sig från webben. Virtuell skuggfiltrering gav vissa pixelvariationer vid återställningen i januari. Med återställd bild som vinterbas återstår ungefär ×0,93, ×1,20 och ×1,08 i de tre konventionella kontrollerna. Nanitebildens ljusa fasadtrianglar följs i #2547.

Junis fulla bild blev pixelidentisk med sin baslinje efter återställning, i båda profilerna. Med enbart kronornas skuggor av ändras cirka 137 000 pixlar. Med bara stammarnas skuggor av ändras cirka 4 100. Kronornas skugga syns på samma gräsyta som i den [äldre junibilden före ändringen av solljuset](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/f69d98994f09b96d559c9c9d9e91fa05e602be92/docs/verification/2416/unreal-june.jpg). Den äldre bilden och den aktuella har olika färg och skuggfiltrering. Vegetationsbyggaren, de författade vegetationspaketen och webbens träd- och säsongskällor är identiska med den tidigare mätningen vid `3fc9908e`.

Båda provens tre processer avslutade 0/0/0. Alla 5 551 sparade paket och exportindata var byteidentiska, varav 259 författade paket kontrollerades även för skrivskydd. Grenskuggorna finns i det sparade produktunderlaget efter solljuset i #2398 och diffuspasset i #2424. Ingen ny ändring av kartan behövs för att återställa dem.

| Prov | Ordinarie bild | Stam- och björkskuggor av i minnet |
| --- | --- | --- |
| Januari, konventionella mesh-LOD:er | ![Januari med grenskuggor](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-saved-map/january.png) | ![Januari med stamskuggor av](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-saved-map/january-branches-off.png) |
| Januari, Nanite | ![Januari med grenskuggor och Nanite](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-saved-map/nanite-january.png) | ![Januari med stamskuggor av och Nanite](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-saved-map/nanite-january-branches-off.png) |

![Junis kontrollbild](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-saved-map/june.png)

![Junis kontrollbild med Nanite](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-saved-map/nanite-june.png)
