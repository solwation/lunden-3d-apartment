# Rinnande vatten, stänk och avlopp i L1007

Fyra kranar använder webbens genomskinliga strålmeshar med rullande textur. Båda duscharna behåller sina separata strålar. Alla sex utlopp har en stänkring som syns när vattnet är på. Duscharnas ringar ligger 3 mm ovanför kaklets ovansida, 7 mm ovanför det underliggande golvet. Varken strålar eller stänk blockerar rörelse eller siktstrålar. [Spelprovets mätresultat](vatten-interaction-result.json)

Unreal-materialen använder webbens hastighet på 2,2 texturrepetitioner per sekund och stänkets radiepuls på ±15 procent vid 23 radianer per sekund. Strålar och stänk i Unreal drivs av speltiden i materialet. Ringen på webben räknar sin egen tid medan kranen är öppen, så de sparade bilderna visar olika faser.

Bilderna togs i Windows med Unreal Engine 5.8.4, CL 58902052, D3D12, och i Chromium. Kamerorna hade samma position, siktriktning och bildförhållande. E öppnade och stängde blandaren och handduschen på övre plan i Windows. Spelprovet växlade dessutom alla sex utlopp ett i taget och kontrollerade återställning, material, siktstrålar och felräkning. [Kameror, inmatning och bildrutor](vatten-capture.json)

![Blandaren och stänket av respektive på i samma webb- och Windowsvy](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/vatten-blandare.jpg)

![Handduschen och stänket av respektive på i samma webb- och Windowsvy](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/vatten-handdusch.jpg)

Kökets, tvättens och badrummens diskhoar och handfat har statiska avloppsdelar i inredningsmesharna. Golvgallren i tvätten och båda duscharna finns i den gemensamma inredningsgeometrin. Webbens gatubrunnar är fördelade över gårds- och omgivningszonerna. De tidigare 13 GLB-filerna var byteidentiska i den uppdaterade exporten, inklusive de zoner där de statiska avloppen ligger. Övre duschens golvgaller och handfatets avlopp syns i jämförelsen.
