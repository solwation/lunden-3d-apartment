# Simmat i Unreal för Windows

Den ordinarie spelaren simmade i Höje å på `L_Lunden` i Unreal Engine 5.8.4 med D3D12 och fast steg på 0,05 s. Provet använde W, A, D och vänster Ctrl. Avstånd, dyktid och statistikmenyn kontrollerades i samma körning. Den äldre profilfixturen hade fyra sparade teckningar.

Webbens `Player.swimStep` tillämpar strömmen först och mäter godkänd egen horisontell rörelse i nästa delsteg. Unreal använder samma ordning med två kapselsvep. Startpositionen för det egna svepet samplas efter strömmen och efter lyftet över botten. Krediten begränsas till svepets framsteg, simtagets avsikt och webbens maxhastighet. Påbörjad överlappning ger ingen kredit. En delvis blockerad rörelse sparar bara det avstånd kapseln kom framåt. Kapselns sänkning, bankklättring och positionsjusteringar ligger utanför den uppmätta rörelsen.

Statistikens befintliga tvåsekunderssparning tar hela meter till Åsimmare och topplistorna och sparar delmetern i samma profil. Simmat avrundas först i menyn.

| Spelprov | Mätvärde |
| --- | --- |
| Strömdrift utan simtag | 21,0 cm förflyttning och 0 m krediterat |
| W rakt uppströms | 40,5 cm netto uppströms och 0,720 m egen rörelse |
| A och D | 40,5 cm åt vardera sidan och 0,405 m krediterat per riktning |
| Delvis blockerat simtag | Kapseln kom fram 2,0455 cm och fick samma sträcka tillgodoräknad |
| Fortsatt W mot väggen | 0 m till |
| Positionsjustering samt klättring och gång på banken | 0 m till |
| Sparning och omstart | 8 hela meter, 0,23646 m sparad del och fyra tidigare teckningar i samma profil |
| Dyktid | 8,55 s helt under ytan, sparad genom omstart |

D3D12-provet klarade 37 av 37 kontroller och avslutades med exitkod 0. Den riktade ombyggnaden av simmaren använde simmätvärden identiska med den aktuella webbexporten. Testkartans lokalt genererade ugnsnivå uppdaterades från den publicerade ugnsklassen och verifierad köksexport. Loggen innehåller varningar från ankornas äldre animationsdata.

[Rådata från spelprovet](unreal-result-simmat.json)

![Statistikmenyn efter omstart visar Simmat 8 m och Tid under ytan 0:08](unreal-statistik-simmat.png)
