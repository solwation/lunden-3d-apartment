# Lokal boule på gården i Windows

Stå i den vita ringen på gårdens boulebana. Sikta mot gruset och tryck E för att kasta lillen eller ett klot för laget som står på tur. Pulpeten visar tur, antalet klot och poängen. Efter en avgjord omgång samlar E in kloten från ringen. Laget som vann börjar nästa omgång. Vid 13 poäng startar nästa insamling ett nytt parti.

## Spelprov på ordinarie karta

Windows 11, Unreal Engine 5.8.4 (58902052), RTX 3080 och D3D12. Provet kördes den 4 december 2026 kl. 13.23–13.24 UTC från `70c01749f912ccdae78b6a6305bc0061bcd233f7` i vanliga `L_Lunden` med separat syntetisk profil, dolt fönster och avstängt ljud. Automation och editor avslutade med kod 0. Den första varningen gällde en HTTP-timeout i editorns bakgrundsprob. Den andra gällde automatisk Nanite-kompilering av tavlans nya material och ledde till den separata paketkontrollen nedan.

Åtta riktiga E-kast använder samma målpunkter som webbprovet. En för kort lille måste kastas om. Fas, tur, antal klot kvar och ställning matchade efter varje kast. Omgången slutade 3–0 och nästa omgång startade med 3–0 kvar och tre klot per lag. E provades också utanför ringen, med buren basketboll och med aktiv muspekare. Stockbanan behöll den befintliga ankan, som förflyttade sig 42,0 cm under provets 0,6 sekunder. [Spelresultat](result.json).

Fyra fysikfall jämfördes med webbens `BoulePhysics` i steg om 1/240 sekund. Rullning, klot mot klot, klot mot lille och sargstuds gav som mest 1,37 × 10⁻¹² cm positionsavvikelse och 2,85 × 10⁻¹⁴ cm/s fartavvikelse. Webbens 17 spelprov passerade. [Mätvärden för fysiken](physics.json).

| Lillen i luften | Alla klot efter omgången | Pulpeten med 3–0 |
| --- | --- | --- |
| ![Den gula lillen syns i luften över gårdsbanan](jack-flight.png) | ![Lillen och kloten ligger kvar på banan](scored-court.png) | ![Pulpeten visar 3–0 till lag 1 och uppmanar spelaren att samla in med E](scoreboard.png) |

Bilderna är 960 × 600 pixlar från den vanliga spelkameran. Den importerade tavelytan på pulpeten fick ny materialyta i spel. Vid samma kameravinkel gick antalet ljusa pixlar i de gamla knapparnas bildområde från 329 till 0. Det nya poängområdets ljusa text innehöll 1 245 pixlar. [Bildmätningar](board-pixels.json) · [SHA-256 för bilderna](images.sha256).

## Paketkontroll

Efter spelprovet sparades tavlans Nanite-flagga från `6b070489422b6a6038bd9dfe2044150d40de8e0a`. Stockbygget uppdaterade den föregående tavleversionen. Det bygget och en färsk null-RHI-körning bekräftade båda den sparade flaggan den 4 december 2026 kl. 13.28–13.29 UTC. Återöppningen återanvände de 38 genererade paketen och verifierade stämpeln. Materialets färg, spelgrafen och tavlans geometri är desamma som i det visuella provet. Alla 287 spårade UAsset- och UMap-filer hade samma SHA-256 och storlek före och efter. Standardexporten med gårdsgeometrin är aktuell för källrevisionen. [Paket- och exportkontroll](package-check.json).

## Fortsättning i #2350

Biljarden behöver komplett Windowsstöd för kö, laddad stöt, bollar, regler och resultattavla från det befintliga webbspelet. Boule behöver sina separata funktioner för att starta om en pågående omgång eller ett parti från pulpeten. Båda spelen behöver stöd för sina befintliga rumsprotokoll, åskådare och återanslutning samt varsin verifierad omgång mellan Windows och webben. [#2350](https://github.com/solwation/lunden-3d-apartment/issues/2350)
