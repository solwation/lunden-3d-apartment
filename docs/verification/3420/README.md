# Webben och Windowslänken (#3420)

## Startvyn

Chromium kördes lokalt i WSL med separata profiler för webbläsarens
systemuppgifter, skärmstorlek och pekstöd.

| Profil | Resultat |
| --- | --- |
| [Windows](splash-windows.png) | Spela online eller ladda ned för Windows. Installationslänken är densamma som i Inställningar och README. Hjälpen leder till avsnittet om Windows. |
| [Linux](splash-linux.png) och Mac | Spela online startar laddningen. Inga nedladdningslänkar. Bilderna från båda profilerna var identiska. |
| [Android](splash-phone.png) | Ett tryck på Spela online startar laddningen. Auto, Låg och Medel är tillgängliga. |
| iPhone | Ett tidigare sparat Hög visas och sparas som Medel när spelet startas. |

Webbläsaren hämtar varken `main.js` eller `config.js` före Spela online.
Provet täcker också grafikval vid nästa besök, delade länkar, omladdning
med F5 och återstart från hemskärmen.

## Spelstart på Linux

En separat körning använde Chromium med sin vanliga Linuxidentitet
i WSL och programvarurendering via SwiftShader. Öppna den lokala adressen
`/?splash&cloud=&mp=0&time=12&month=7&freeze&weather=clear`, välj Låg
och Spela online, hoppa över namnvalet och starta med mus. Provet körde
utan spelets testläge och med externa anrop blockerade.

[Spelbilden](linux-play.png) visar huset och spelkontrollerna. Musen
låstes och W flyttade spelaren 0,16 meter. [Mätvärdena](linux-play.json)
visar en aktiv WebGL-kontext och inga JavaScript-fel. Bildräknaren visar
0 FPS i den här miljön. Provet kontrollerar funktion och ger inget mått
på prestanda med ett grafikkort.

## Windowslänken vid nästa utgåva

I en lokal förhandsvisning skrev `stable-download.mjs` en provlänk i
minnet. Startvyn och [Inställningar](desktop-preview.png) använde den nya
adressen. Både nedladdningen och hjälpen gick att nå med tangentbord och
[på en Windowspekplatta](touch-preview.png). På Android var båda dolda.
Länkskrivarens enhetstest kontrollerade bland annat saknad signatur,
fel filinnehåll och upprepad körning. Vi publicerade eller installerade
inget i dessa prov.

## Upprepa kontrollerna

Starta `python3 tools/devserve.py 8420` i projektroten. Kör sedan följande
i en annan terminal med projektets Playwright-miljö.

```sh
tools/browsertest.sh node tools/splashtest.cjs http://127.0.0.1:8420 /tmp/startvy
tools/browsertest.sh node tools/unreal-engine/tests/stable-menu.cjs http://127.0.0.1:8420 /tmp/windowsmeny
node --test --test-name-pattern='player links need' tools/unreal-engine/tests/promote-release.test.mjs
```
