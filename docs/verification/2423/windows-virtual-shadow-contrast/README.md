# Uteplatsens solskuggor med virtuella skuggkartor

Samma uteplatskamera, 24 december och 21 juni 2026 kl. 14.00, klart väder. Parasollet var fällt i december och utfällt i juni i båda versionerna. Windows körde Unreal 5.8.4 med D3D12/SM6 och den ordinarie bildfångstens spelexponering i 640 × 360. Båda skuggkartorna kördes i samma karta med färdigbyggt ljus, samma sol och samma AA- och kvalitetsinställningar. Provets geometri följde fångstens vanliga inställning med Nanite avstängt i minnet. `DefaultEngine.ini` väljer virtuell skuggkarta i spelet. Den ordinarie `capture_lighting.py` väljer kaskadskuggkarta.

Solens skuggkastning slogs av parvis medan solljuset behöll sin styrka. Med skuggorna på visade Unreal en enda aktiv skuggkastande riktad ljuskälla, `Sun`. Kontrasten mäts i [samma frysta webbpixlar](../windows-solar-contrast/web-shadow-masks.json) som tidigare. Målet är 0,80–1,20 gånger webbens skuggkontrast.

| Årstid och tegelutsnitt | Kaskadskuggkarta | Virtuell skuggkarta | Pixlar |
| --- | ---: | ---: | ---: |
| December, ovanför dörren | 0,717 | 0,885 | 527 |
| December, mellan dörrarna | 1,086 | 1,142 | 2094 |
| Juni, ovanför dörren | 0,116 | 3,613 | 51 |
| Juni, mellan dörrarna | 0,144 | 2,334 | 66 |

Båda decemberutsnitten klarade intervallet med virtuella skuggkartor. Båda juniutsnitten översteg intervallet. Återställningen av solens skuggkastning avlästes på ljuskomponenten. Den största genomsnittliga skillnaden mellan startbild och återställningsbild var 0,047 RGB8 per kanal över hela bilden.

## Isolerade skuggkastare i juni

Att tillfälligt stänga av skuggkastningen på byggnadens 1 052 skalkomponenter gav 0,005 respektive 0,020 gånger webbens kontrast. Separata kontroller av parasoll, uteplatsdetaljer, växter och lägenhetens komponenter ändrade utsnitten i samma storleksordning som upprepade prov med alla skuggor på.

Två enskilda Unreal-komponenter gav huvudeffekten. Med loftgångens framkant `mesh_l0_xm1518_z634_y666` av föll det övre utsnittet från 3,555 till 0,005 gånger webbens låsta värde. Med armaturhöljena `mesh_l0_xm1480_z635_y665` av föll det nedre utsnittet från 2,349 till 0,393. De övriga skuggkastarna var aktiva i båda proven. En separat tillfällig sänkning av `r.Shadow.Virtual.NormalBias` från 0,5 till cirka 0,0043 gav juni 3,617 och 2,382. Webben använder en normalförskjutning i meter. Unreal-variabeln skalar med projektionsavståndet, så motsvarigheten varierar med avståndet.

Webbläsarprovet körde ordinarie Ultra med `PCFSoftShadowMap` i 4096 × 4096. Med samma två källobjekt tillfälligt isolerade återstod 4,65 % av den ordinarie webbskuggan i det övre utsnittet när loftgångens framkant var av. I det nedre återstod 1,70 % när armaturhöljena var av. Den andra regionens kontrast behölls till 99,82 % eller mer i respektive prov. Den nya webbseriens ordinarie kontrast var 0,986 och 1,023 gånger de frysta värdena. Hela webbens återställningsbild var pixelidentisk med startbilden. Skuggkastarna har alltså den avsedda rollen på båda plattformarna.

## Virtuell skuggkarta med spelets Nanite-inställning

En separat körning lämnade den sparade Nanite-geometrin intakt, med `r.Nanite=1` och `r.Nanite.ProjectEnabled=1` avlästa inför varje bild. De numeriska decembervärdena för de två utsnitten var 1,171 och 1,144. Efter återställningen av solens skuggkastning gav samma utsnitt 0,882 och 1,092. Vinterbilden ändrades i genomsnitt 0,846 RGB8 per kanal mellan start och återställning, så båda kontrollerna redovisas. I juni var motsvarande kontrast 0,109 ovanför dörren och 2,242 mellan dörrarna, med samma avrundade värden efter återställning. I hela juni- och vinterbilderna med Nanite kvar syns stora ljusa trianglar runt dörrar och fönster. De finns även när solens skuggkastning är av. Provserien visar därmed en separat bildavvikelse och räcker inte för att godkänna spelets skuggprojektion. Den kan jämföras med det historiska reservmeshfelet #2298, vars orsak och kollisionsföljder behöver verifieras separat för det aktuella fyndet.

Alla 39 Unreal-bilder kom från fyra slutförda körningar med nollkoder. De 5 536 bevakade sparade indatafilerna hade samma SHA-256 efter samtliga prov. Windows använde en verifierad lokal kartkopia från den tidigare ljuskedjan. Detta är ett bildprov i dold Windows-editor, utan validering i en ny spelpaketering. Samtliga ändringar gjordes i provets arbetsminne. #2423 är fortsatt öppet för sommarens projektion och kontrast med spelets aktiva geometri. Den tidigare rapporten om grässkuggor för Hus A/B i november mättes inte här.

![December med Nanite kvar](winter-nanite.png)

![Juni med Nanite kvar](summer-nanite.png)

## Sparade bilder och avläsningar

![December med båda skuggkartorna](winter-projection.png)

![Juni med båda skuggkartorna](summer-projection.png)

![Isolerade skuggkastare i Unreal i juni](summer-native-casters.png)

![Samma isolerade skuggkastare på webben i juni](summer-web-casters.png)

De hela vinterbilderna visar den låga solens skuggor över fasaden och att parasollet är fällt. I junibilderna bildar loftgångens framkant en smal skugga längs tegelbandet. Armaturhöljena ger lokala skuggor under armaturerna mellan dörrarna. Utanför tegelutsnitten är Unreal-panelen med solskuggan av tydligt ljusare i stora delar av uteplatsen. Montage visar hela den fasta kamerabilden i varje ruta.

[Mätvärden](score.json) · [Unreal-avläsningar, körkoder och SHA-256](native-readbacks.json) · [Webbavläsningar och PNG-hashar](web-readbacks.json).
