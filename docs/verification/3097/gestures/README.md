# Vinkning, axlar och kram i Windows (#3097, #2993, #2999)

Alla bilder använder figurkod `012340100177`, 600 × 800 pixlar och 40° horisontellt synfält.
Kameran står 3,2 m framför figuren, 1,05 m över golvet. Vinkningen och kramen visas efter 1,0 sekund.
I kramen står figurerna vända mot varandra med 34 cm mellan fötternas mittpunkter, som i webbens `HUG.gap`.

| Pose | Webb | Windows före (284ce4764) | Windows efter |
| --- | --- | --- | --- |
| Vinkning | ![Vinkning på webben](web-wave.png) | ![Vinkning före](before/unreal-wave.png) | ![Vinkning efter](unreal-wave.png) |
| Kram | ![Kram på webben](web-hug.png) | ![Kram före](before/unreal-hug.png) | ![Kram efter](unreal-hug.png) |
| Vila | ![Vila på webben](web-standing.png) | ![Vila före](before/unreal-standing.png) | ![Vila efter](unreal-standing.png) |

| Mått | Webb | Windows före | Windows efter |
| --- | ---: | ---: | ---: |
| Fingrarnas vinkel från webben (°) | 0,00 | 136,02 | 0,23 |
| Handflatans vinkel från webben (°) | 0,00 | 137,01 | 0,49 |
| Handledens avstånd från webbens läge (cm) | 0,00 | 3,24 | 2,25 |
| Största djupskillnad mellan axlarna (cm) | 0,00 | 15,90 | 0,00 |
| Avstånd mellan halslederna (cm) | 34,03 | 15,88 | 34,18 |
| Avstånd mellan huvudenas mätpunkter (cm) | 29,37 | 11,00 | 29,20 |

I Windows vinkade armen redan åt rätt håll, men handleden behöll viloposen. Nu fortsätter handen
i underarmens riktning. Handflatan lutar snett uppåt som på webben. Den förenklade handen och
fingrarna i Windows är en separat punkt (#2821).

Den tidigare viloposen vred axlarna och sköt fram båda huvudena. Nu riktar figuren bålen och
huvudet framåt när den står still. Vid en kram kompenserar överkroppen för höftens lilla rörelse
i djupled. Fötterna står fortfarande bredare isär i Windows och benen är rakare än på webben.
Skillnader i ljus, skuggor och bakgrund kommer från de båda provscenerna.

## Så mäts bilderna

JSON-filen bredvid varje bild innehåller ledernas lägen i centimeter från figurens rot.
Axlarna i filerna pekar åt figurens vänster, framåt och uppåt. Vi jämför fingrarnas riktning och
handflatans normal var för sig. Då syns också om handen roterats kring en rak underarm.
Halsleden är skelettets `head`. Huvudavståndet mäts mellan punkterna 10 cm upp längs respektive
huvuds lokala axel. Hud och hår kan ligga närmare varandra. I vila jämför vi axlarnas djup under tio bildrutor.

Gränserna för jämförelsen är 4° för vardera handvinkeln, 4 cm för handleden, 1 cm mellan axlarna och
2 cm mot webbens mått för halsleder respektive huvuden. Före ändringen klarade bara handleden sin
gräns. Efteråt klarar samtliga sex mått sina gränser.

I den spelbara kartan klarade `test_social_greet` hälsningen. Under fem bildrutor mitt i vinkningen
var skalärprodukten mellan underarmens och fingrarnas enhetsvektorer minst 0,99998. Även
`test_avatar_idle` gick igenom. Båda kördes före den sista justeringen av överkroppen under kramen.

Efter slutbygget godkändes bildprovet, kontrollen av alla 124 figurresurser och de 17 kontrollerna
i `test_player_kiss`. Spegelbilden tog ett steg på 38,0 cm vid kramen och förstapersonsfiguren
48,63 cm från sitt eget utgångsläge. Båda släppte när motspelaren gick undan. Pussen gav hjärtan
och en kärlekspoäng vid kontakt. Längdskillnaden mellan Olof (186 cm) och Sarah (177 cm) gav
7,71 cm höjdkompensation för Olof. För den andra spelaren på 195 cm blev det 15,43 cm mot Sarah.

## Upprepa jämförelsen

1. Servera repots rot lokalt på port 8397. Med Playwright tillgängligt kör
   `tools/browsertest.sh node tools/unreal-engine/capture-avatar-gaze-weather.cjs http://127.0.0.1:8397 web wave,hug,standing`.
2. Kopiera `tools/unreal-engine/tests/capture_avatar_gaze_weather.py` till
   `unreal/Lunden/Content/Python/test_avatar_gaze_weather_capture.py` i Windows provkopia.
   Kör `tools/unreal-engine/run-tests.ps1 -WithRhi -FixedFps 30 -Filter Editor.Python.Lunden.test_avatar_gaze_weather_capture -ExtraArgs '-LundenSocialPoses'`.
3. Kör `python3 tools/unreal-engine/tests/compare-social-poses.py web unreal/Lunden/Saved/AvatarLifeCapture`.
   Samma jämförelse kan köras direkt på de sparade filerna med `.` som båda katalogerna från den här mappen.
