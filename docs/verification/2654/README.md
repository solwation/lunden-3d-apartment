# De andra utekatterna i Unreal (#2654)

Elva av webbens tolv utekatter finns nu i Unreal: Sotis, Findus, Smulan, Greta, Misan, Musse, Tiger, Snöboll, Ludde, Molly och Pelle. Kanel behåller sin gårdspatrull från #2344. Varje katt har sin egen modell med katalogens ras och päls. Den har nio klipp ur webbens utekattsanimation: gång, smygande, jakt efter fjäril, klättring, spaning, tvätt, sömn, nosande och språng.

Webbens kattbeteende är en ren funktion av väggklockan. Exporten kör därför webbens egen `OutdoorCatBrain.schedulePose` för varje katt i ett helt dygn, var halv sekund och för två årstider. Den ena är en fjärilsmånad (juli) och den andra en månad utan fjärilar (april). Exporten använder main.js mark-, gångbarhets- och fritester och behåller bara de nycklar som rak interpolering behöver (2 cm, 2°, byte av klipp). Dygnet innehåller rundorna, vilorna och alla utflykter: utforskande, smygjakt med språng, fjärilsjakt, trädklättring, sömn och tvätt. Totalt blev det 217 550 nycklar. I Unreal spelar `BP_LundenOutdoorCat` upp dygnet efter himlens timme. Sommardygnet gäller maj–september och vårdygnet resten av året. Katten göms i regn över 0,12 och när snö ligger (`SnowLies`).

## Prov

- Export från källrevisionen `06dab7c2` (samma exportkällor som leveranscommiten). `check-export.mjs`: aktuell, 37 filer, 10 754 noder, 407 källor. Kanels GLB var byte för byte oförändrad (`0586153f…`).
- Unreal Engine 5.8.4, Windows, lokal klon. `import_world.py --zones gard` importerade de elva kattzonerna (24 paket var) och `build_outdoor_cats.py` gav `LUNDEN_OUTDOOR_CATS_OK 11 cats, 217550 schedule keys`. Play-in-Editor i ordinarie `L_Lunden` med D3D12 och `-RenderOffScreen` (`test_outdoor_cats`): **Success**. Inget paketerat Windowsbygge provades.
- I alla fem scenerna stod katten exakt där dygnet anger (avvikelse 0,0 cm) med rätt klipp. Benen rörde sig 3,7–24,4 cm på 0,5 s i bild.
- Jaktsekvensen med klockan i gång visade klippen Smyg → Språng → Spana i den ordningen.
- Regn 0,8 gömde alla elva katterna, och torrt väder visade dem igen. Liggande snö gömde katterna och de kom tillbaka när snön var borta. I klonen saknas `BP_LundenRealWeather`, så provet satte `MPC_LundenVegetation` `SnowLies` direkt. April laddade vårdygnet (5 015 nycklar för Greta).
- Webbens app placerade samma katt vid samma sekund av samma dygn på exakt samma plats och med samma aktivitet i alla fem scenerna (`web-pairs.json`).

## Bilder från samma möte

Webb till vänster och Unreal till höger. Ögat står på samma förskjutning från katten och tittar på den. Båda har samma timme och månad. Webben är 1280 × 720 och Unreals bildfångst 1014 × 550.

| Scen | Webb | Unreal |
|---|---|---|
| Greta tvättar sig på gräsmattan mellan Hus A och Hus B (13:01, juli) | ![](greta-wash-web.png) | ![](greta-wash-unreal.png) |
| Pelle går sin runda på södra åstranden (14:01) | ![](pelle-walk-web.png) | ![](pelle-walk-unreal.png) |
| Greta smyger (jakt, 10:12) | ![](greta-creep-web.png) | ![](greta-creep-unreal.png) |
| Greta tar språnget (10:12:21) | ![](greta-pounce-web.png) | ![](greta-pounce-unreal.png) |
| Tiger jagar en fjäril vid hästhagen (11:07) | ![](tiger-chase-web.png) | ![](tiger-chase-unreal.png) |

## Mätbar skillnad i skala och päls

- Skala: i krypbilden är Greta 53 av 720 pixlar hög i webben (7,4 %) och 39 av 550 i Unreal (7,1 %). Bredden är 75 av 1280 pixlar (5,9 %) mot 57 av 1014 (5,6 %). Skillnaden ligger inom bildutsnittet. Modellen och benen är samma.
- Päls: Unreal ritar bara hörnfärgerna. Webbens riktade stråtussar och glans från `catfur.js` saknas och följs i #2921.

## Synliga skillnader

- Fjärilen syns inte i Unreal. Katten jagar luft.
- Pälsens strån och glans saknas (#2921).
- Ljus, himmel och gräs: webben är ljusare och disigare och har webbens gräsfläckar. Unreal har tydligare skuggor. Det hör till de allmänna ljusärendena.
- Webbens HUD finns i webbilderna.
- Bildformatet skiljer: 1280 × 720 mot 1014 × 550.

## Inte portat

- Varje dag i Unreal är det bakade dygnet. Webbens dagar skiljer sig efter datum: varvets riktning, behoven och utforskardagen.
- Mötet med besökaren saknas: katten lägger inte märke till besökaren, kommer inte fram, följer inte efter och flyr inte. Den blir inte heller den vanliga katten. Fisk, gnuggning, skall mot fåglar och jakt på verkliga ekorrar och fåglar saknas också.
- Snödagarnas utflykter (`catOut`), intoningen och fjärran-LOD saknas.
- Utforskarna (Sotis, Findus, Smulan) går lika långt som i webben, Findus till exempel till (−155, −343). Där kan Unreals värld sakna mark.
