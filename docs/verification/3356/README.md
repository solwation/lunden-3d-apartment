# Klossar på datorerna

På webben och i Windows kan den som styr datorn välja Startsida, YouTube eller Klossar. Ett sparat val som har utgått öppnar startsidan. Sparade poäng för äldre spel lämnas kvar.

## Webb

Med en lokal webbserver på port 8556 och en tom lokal Worker på port 8557 körs följande från projektroten.

```sh
node --test cloudflare/*.test.mjs
node --test src/screenshare.test.mjs tools/arcadegamestest.mjs
tools/browsertest.sh node tools/computer3356.cjs http://127.0.0.1:8556 OUT
COMPONENT_ONLY=1 tools/browsertest.sh node tools/computerpowertest.cjs http://127.0.0.1:8556 none OUT
MONITOR_ONLY=1 tools/browsertest.sh node tools/computergamestest.cjs http://127.0.0.1:8556 http://127.0.0.1:8557 OUT
```

[Menyn](web/meny.png) och [kontrollerna](web/kontroller.png) kommer från datorns riktiga webbgränssnitt. Två Chromium-sessioner med lokal meddelandetransport visade samma skärmbild vid 60 poäng för [spelaren](web/klossar.png) och [åskådaren](web/askadare.png). [Slutresultatet](web/poang.png) hamnade i den lokala listan. Strömprovet omfattar alla sju datorerna.

I lägenheten gav tangentbordsstyrning på [Speldatorn](web/klossar-texture.png) [180 poäng](web/klossar-topplista-texture.png) både på skärmen och hos den lokala Worker-instansen. Med simulerad pekskärm på Lime och blockerad resultatserver sparades 200 poäng lokalt. Spela igen gick att använda. Bilderna är skärmens egen textur. Provet kördes utan helbild av rummet.

## Windows

```sh
node tools/unreal-engine/game-catalogue.mjs --check
dotnet test unreal/Launcher.Tests --filter "FullyQualifiedName~Computer|FullyQualifiedName~KlossarPictures|FullyQualifiedName~OnlookersRecords|FullyQualifiedName~TopListsAre"
```

Startprogrammet och webbklienten delar bilder och resultat via en lokal Worker. Provet omfattar även byte av spelare och återanslutning. Den delade topplistan i produktion får inga provresultat.

I Unreal Editor 5.8.4 kördes test_lime_catalogue och test_lime_screens med rendering och simulerade rumsmeddelanden. [Fem spelkontroller](windows/LimeCatalogue2694.json) och [elva delningskontroller](windows/LimeScreens2695.json) gick igenom. Tre varningar gällde Googles anslutningskontroll som tog för lång tid.

[Spelet](windows/unreal-klossar-playing.png) behöll 36 poäng efter återöppning. [Åskådaren](windows/unreal-watch-klossar.png) fick tillbaka spelbilden efter återanslutning. När topplistan kom sent ritades [båda namnen och poängen](windows/unreal-klossar-shared-top-screen.png) direkt. Provet kontrollerar även att texten försvinner och återkommer med listan utan att någon byter program.
