# #2332 Gardiner och plisségardiner i L1007

Windows 11 med Unreal Engine 5.8.4 och den sammansatta kartan `/Game/Lunden/Maps/L_Lunden`. Ordinarie spelprovet `Editor.Python.Lunden.test_interaction` kontrollerade de sju plisségardinerna och sex gardingrupperna i båda lägena och efter återställning. Mesharnas centrum och halvmått samt siktboxarnas centrum följde källans mått inom 1 cm. Endast det aktiva lägets siktyta kunde träffas, och båda lägenas siktytor ignorerade Pawn. De tolv alternativa tryckta tygdelarna använde samma rasterväg, materialkälla och glödvärde som originalen. Spelprovet registrerade 605 tillståndshändelser från 312 interaktörer, med noll avvikelser. [Spelprovets mätresultat](gardiner-test.json)

Bilderna togs i dolt spelläge med spelets klocka inställd på 15 november 2026 kl. 14.00 med samma kamera för respektive par. Kökskappan började fördragen och plisségardinen hopfälld. Med E minskade kappans bredd längs fönstret från 336,1 till 103,5 cm. Plisségardinens tyg växte från 3,5 till 176,0 cm på höjden. Ett andra tryck återställde respektive startläge. [Kamera, spelinmatning och synlig geometri](gardiner-capture.json)

![Kökskappan före och efter E](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/gardinkappa.jpg)

![Kökets plisségardin före och efter E](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/plissegardin.jpg)

E växlar mellan webbens exakta ändlägen. Gardinerna återgår till de exporterade startlägena när kartan laddas om. Mellanlägen, luftdrag, ljud, diffus ljustransmission och sparning följs i [#2529](https://github.com/solwation/lunden-3d-apartment/issues/2529). [Matchade webb- och Windowsvyer](inredning.md)
