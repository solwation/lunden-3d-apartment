# Inläsning av en delad möbelpose

Den ordinarie spelkartan i Unreal 5.8.4 och webbläsarens spelarvy läste samma syntetiska layout för garderobsblomman i L1007. Revision 12 flyttade växten 50 cm österut och 50 cm norrut samt vred den 45 grader. Revision 11 ändrade ingenting. Revision 13 återställde växten. Det största positionsfelet mellan koordinatsystemen var 0,00004 cm. Unreal kontrollerade även aktorns utgångsaxlar mot exporten.

| Spelarvy | Före | Efter |
| --- | --- | --- |
| Webb | [Ursprunglig pose](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/e50371b767ef3c8f93ea4bec04af567cdf561a19/docs/verification/2339/web-before.jpg) | [Ny pose](web-after.jpg) |
| Unreal | [Ursprunglig pose](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/e50371b767ef3c8f93ea4bec04af567cdf561a19/docs/verification/2339/unreal-before.png) | [Ny pose](unreal-after.png) |

Webbens riktiga layoutinläsning hämtade den isolerade fixturen. Unreal fick data via den ordinarie timerstyrda läsningen av startprogrammets filutbyte. Launcherprov verifierade HTTP-hämtning, avgränsning och filformat mot lokal fixtur. Det nativa provet verifierade att spelkartan sände möbelförfrågan, spelade upp den nya posen och behöll den när en gammal version kom. [Webbmätning](web-poses.json) · [Unrealmätning](native-poses.json)

## Flytt och tygval i den ordinarie spelkartan

E väljer garderobsblomman när spelaren siktar på krukan i möbleringsläget. Förhandsvisningen avvisar ett sikte utanför golvet och snäpper giltig placering till webbens 10-centimetersrutnät. `/möblera vrid` vrider växten 45 grader. E skickar den visade posen och basrevisionen. När Launcher-bryggan kvitterar revision 14 placeras den riktiga växten där förhandsvisningen stod.

Den runda mattan i sovrummet använder webbens 15 färg- och mönsterval inklusive sin oförändrade originalyta. `/möblera tyg Sand` visar Sand. `/möblera avbryt` återställer originalytan. E skickar mattans material-id och den enskilda ytans basrevision. Kvittensen för Sand flyttade ytans revision från 2 till 3.

| Spelbild i Unreal 5.8.4, D3D12 | Förhandsvisning | Efter kvittens |
| --- | --- | --- |
| Garderobsblomman | [Placering med 45 graders vridning](plant-preview.png) | [Växten på sparad plats](plant-placed.png) |
| Rund sovrumsmatta | [Sand](rug-preview.png) | [Sparad Sand](rug-applied.png) |

[Originalytan efter avbryt](rug-original.png) · [Pose, textilrevision, paket och export](edit-and-fabric.json)

Den dolda spelkörningen använde originalets `L_Lunden` och en isolerad filbrygga. Separata Launcher-prov verifierade att skrivning kräver upplåsning, att en konflikt läser in den senaste revisionen och att mattans materialrevision lämnar växtens pose orörd. Sex L1007-GLB-filer var byteidentiska med den jämförda webbexporten.

När den första delen publicerades återstod fler möbler, tygytor och omstart av den signerade Windows-installationen.

## Slutkontroll den 20 december 2026

I en ny webbklient på `2791a92ef4018356cbf8c3e0503bf8adce7e9651` läste spelet ett hem från den lokala Workern.
Provdatan kombinerade den sparade växtposen från signerade Windows 0.2.19 med mattans sparade Sand från 0.2.16.
Klienten visade växten på [80, 1100, 0] cm i Unreal-axlar med vridning −135° och mattans val `rug-sand` vid revision 1.
[Webbens växt](web-saved-plant.png) · [Webbens matta](web-saved-rug.png) · [Klientens mätning](web-saved.json).
De signerade installationernas omstarter och den avvisade sparningen från gammal revision prövades i
[#2649](../2649/README.md).

På samma källrevision passerade 13 Launcher-prov för delad möblering och material. Den låsta bryggan avvisade en flytt före
upplåsning och efter återlåsning. Den andra klientens gamla revision skrev inte över gruppen. Sex riktade Worker-prov
kontrollerade bland annat fel kod, konflikt och att möbelpose och tygval bevarades var för sig.
De återstående möbelgrupperna följdes i #2647 och #2845, textilytorna i #2648 och #2860, offlineinläsningen i #2885
och dubbelsängens höjd på mattluggen i #3182. Samtliga är stängda.

En ytterligare ny webbklient startades med touchkontroller. Efter en ogiltig inmatning i spelterminalen förblev
Möblera dold och redigeringen låst. Ett E-tryck gav noll PUT-anrop till möbleringen och den lokala Workern behöll revision 1.
