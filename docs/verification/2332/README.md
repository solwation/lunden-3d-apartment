# #2332 Förvaring och brytarvippor i L1007

På Windows 11, Unreal Engine 5.8.4 och den sammansatta spelkartan `/Game/Lunden/Maps/L_Lunden` verifierade den ordinarie `Editor.Python.Lunden.test_interaction` båda ändlägena för 49 lådor, 21 gångjärnsfronter och 3 tippluckor. De importerade mesharna och deras siktytor följde källans ändlägen inom 1 cm och 1°. Ett verkligt E-tryck flyttade den uppmätta kökslådans X-position från 495,12 till 453,52 cm. Nästa tryck återställde 495,12 cm. Alla 13 vippor slog 20,626° och gick tillbaka till startläget. Testet registrerade 575 tillståndshändelser från 299 interaktörer, lika många som deras sammanlagda `ChangeCount`, med noll fel. [Spelprovets mätresultat](interaction-result.json)

Sparad kollisionsavläsning visar 73 rörliga siktytor som blockerar Visibility och ignorerar Pawn. De 319 berörda primitiverna behöll sina ursprungliga Pawn-svar och kollisionslägen. Samma läsning gav en byteidentisk JSON i två separata körningar. Det extra lässkriptet drabbades båda gångerna av ett fel vid nedstängning i Unreal Editors Python-plugin efter avläsningen. Ombyggnaden, omläsningen med `--check` och det ordinarie spelprovet avslutades separat med exit 0. [Kollisionsavläsning](collision-readback.json)

Här finns de första proven av förvaring och brytare. Se även [matchade köksvyer](inredning.md), [prov för gardiner och plisségardiner](gardiner.md), [blandarvred](blandare.md) och [rinnande vatten, stänk och avloppsgaller](vatten.md). Elcentralens spelväg fortsätter i [#2531](https://github.com/solwation/lunden-3d-apartment/issues/2531).

## Bilder från ordinarie E-ingång

Dold bildautomation i samma spelkarta, 15 november 2026 kl. 14.00. Varje par använder samma kamera. Kökslådan återgick när E trycktes igen. Köksbrytarens vippa lutade åt andra hållet när båda kökslamporna tändes. Nästa E-tryck återställde vippan och släckte båda lamporna. [Kameror, positioner och registrerade tillstånd](capture.json)

![Kökslådan stängd och öppnad med E](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/lada.jpg)

![Köksbrytaren av och på efter E](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2332/brytare.jpg)
