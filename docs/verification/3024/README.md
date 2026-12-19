# Hemdatorerna delas i Unreal (#3024)

Speldatorn (`pc-home`, den böjda skärmen på gamingskrivbordet) och Laptopen (`laptop-home`, Tillys laptop på sminkbordet) är nu datorer i Unreal, med samma `BP_LundenLime` som klubbhusets fyra datorer. Ström, kontroll, appval och Klossar- eller Meteoriter-bilden går via rummet, som på webben. Utan rummet är de lokala Klossar-datorer, precis som klubbhusets.
[Byggaren](../../../tools/unreal-engine/python/build_home_computers.py) · [Placeringen](../../../tools/unreal-engine/python/home_computers.py) · [PIE-testet](../../../tools/unreal-engine/tests/test_home_computers.py) · [Livetestet](../../../unreal/Launcher.Tests/SharedHomeComputersTests.cs)

- **Bilden** ligger på den importerade skärmens glas. Glaset hittas på sitt exporterade material, på samma sätt som TV-skärmarna. På den böjda skärmen står bilden framför kurvans kanter, som webbens `homePlaneOffset`. På laptopen lutar den bakåt 20° med locket (`LAPTOP.open`). Måtten läses från `src/furniture.js` och `src/config.js`.
- **Möblera om:** alla delar sitter fast i möbeln, så datorn följer med när skrivbordet eller laptopen flyttas. Knappens läge räknas relativt möbeln. Annars hoppade knappen iväg vid första E.
- **Startappen** kände redan till alla sju datorerna (`SharedComputers.Stations`), så launchern behövde ingen ny kod.

## Verifiering

Källrevisionen bygger på `origin/main` 568f2701 och kördes med Unreal 5.8.4 på Windows (D3D12, offscreen).

- **Livetest** mot en lokal Worker (`cloudflare/dev.mjs` på loopback) med en webbspelare byggd på webbens egen kod (`pc-web-client.mjs`). `SharedHomeComputersTests` gick igenom ([rader](live-rows.txt)). Samma steg kördes först för Speldatorn och sedan för Laptopen:
  - spelets E slår på datorn även för webben;
  - webben tar kontrollen och spelar Klossar, och spelet ser webbens bild;
  - webben släpper, spelet tar kontrollen, och webben ser spelets egen bild;
  - spelet släpper och stänger av, och webbens dator är av.
- **Befintliga tester.** `TheGameAndWebPlayersShareTheComputersThroughTheLocalWorker` (klubbhuset) och testerna av datorernas kommandon och rader gick också igenom.
- **PIE-testet** `test_home_computers.py` gav 14 godkända kontroller ([resultat](result.json)):
  - bilden har canvasens proportioner inom webbens skärmmått, vänder sig mot rummet och lutar som locket;
  - E öppnar bara den här datorn, mellanslag spelar och E lämnar;
  - ström, anspråk, app och släpp går via rummet och nämner bara den här datorn;
  - en annan spelares Klossar ritas på skärmen;
  - när möbeln flyttas följer bild och knapp med 40 × −30 cm.
- **Byggkontroll.** `build_home_computers.py` byggde om stationerna, och `--check` kontrollerar den sparade nivån.

## Bildpar (webben till vänster, Unreal till höger)

Bilderna är tagna stående 1,1 m framför skärmen. Webbens dator är avstängd. På webben kan en dator inte slås på utan rummet, och i PIE-testet finns inget rum innan rummet kopplas in, så Unreal visar här den lokala Klossar-datorns startbild.

![Hemdatorerna, webben och Unreal](home-pairs.png)

Unreal-bilder: Speldatorn spelar Klossar, startsidan via rummet, Saras Klossar visas för en åskådare på Speldatorn och på Laptopen.

![Hemdatorerna i Unreal](unreal-shared.png)

## Kända skillnader

- **Canvasens proportioner.** Canvasen behåller klubbhusets proportioner 512 × 299. På den 0,8 × 0,34 m breda skärmen blir bilden därför 0,58 m bred i mitten, och resten av kurvan förblir mörkt glas. Webben sträcker ut sin canvas över hela kurvan. Detta är en avsiktlig avvikelse.
- **Datorn utan rum.** I Unreal är en hemdator utan rum en lokal Klossar-dator, som klubbhusets (#2353). På webben förblir den avstängd utan rum.
- **Spegeln.** Sminkbordets spegel visar en verklig spegelbild i Unreal, medan webben visar en frostad yta. Avvikelsen är avsiktlig enligt #2952.
- **Ljusare möbler.** Gamingskrivbordet och stolen är mörkgrå i Unreal men nästan svarta på webben. Skillnaden är tillagd i #3095.
- **Återstår (#3221):** Olofs dator, som sitter i Berdi-sekretärens skrivklaff som inte går att öppna än, YouTube på datorerna, Ormstriden och NES.
