# #2342 Vattning i L1007 på Windows

Windows 11, Unreal Engine 5.8.4 (58902052), D3D12 och RTX 3080. Testet kördes den 4 december 2026 kl. 10.46–10.47 UTC i den ordinarie spelarkartan med en separat syntetisk profil. Editorfönstret renderades dolt och ljudet var av. Provkoden finns i [test_watering.py](../../../tools/unreal-engine/tests/test_watering.py). [Automationresultatet](result.json) har 19 godkända kontroller. Editorn avslutade med kod 0. Automation registrerade en varning från bakgrundsproben `https://www.google.com/generate_204` (HTTP-timeout).

Ordinarie E tog vattenkannan, öppnade den vanliga kökskranen, fyllde från 0 till 1 000 ml och stängde kranen. En riktig E-vattning gav den torra zamiakallan 120 ml och lämnade den andra växten torr. Upprepad vattning av samma redan våta planta drog ingen ny dos. Profilen hade kaffevatten 0,25 före vattningen. Vattningen behöll värdet i den faktiska SaveGame-filen. Kaffets ordinarie fyll-, överförings- och sparfunktioner skrev därefter 1,0 till samma profil. Diskläsning och ny PIE visade samma 880 ml, samma blöta jord och kaffets nya värde.

Alla tre bilder är från samma kamera. Före vattning var medelljusheten 56,1264 på 252 pixlar av jordytan. Efter vattning var den 37,4826. Bilden efter omstart har samma PNG-hash som den nyvattnade. [RGB-mätning och bildhashar](soil-pixels.json).

| Torr jord | Nyvattnad jord | Efter omstart |
| --- | --- | --- |
| ![Torr jord](soil-before.png) | ![Nyvattnad jord](soil-after.png) | ![Våt jord efter omstart](soil-after-restart.png) |

Vid spelprovet användes den komponerade originalkartan och den avgränsade webbläsarexporten av L1007 över basrevision `89eec1c935ec60a32089c0fdbdcc8951d59d987a`. Exportens källhash var `eb06d81f9364c7799bcb4c4a1e5456aa7a52539383a687f09630cc607f151706` och L1007-GLB hade SHA-256 `395cfe7b8484e3e3596381bac2b7b98de7b754bf39f3e1006d875cec83d463c1`. I den avgränsade kontrollen matchade 2 652 tidigare L1007-noder geometri, transform och materialidentitet. Tre noder för kannan tillkom. Fem separata GLB för kaffe, duschar, kranreglage, tappvatten och avskärmningar matchade föregående godkända avgränsade export byte för byte. Den lokala provmiljön använde denna exports L1007-mätningar tillsammans med tidigare komplett metadata utanför den avgränsade zonen. [SHA-256 för samtliga sex byggda och provade paket](authored-packages.sha256).

Huvudärendet omfattar även samarbete med webbklienten, övriga plantor och hemvårdsflödena för disk, tvätt, städning, sängar, post, avfall, hygien, förbrukningsvaror och hall.
