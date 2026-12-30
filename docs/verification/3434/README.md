# Spindeldräkten efter möbelbyte i Windows (#3434)

## Upprepa provet

1. Kör `node --test tools/unreal-engine/tests/graph-literals.test.mjs`. Med koden från `7616e4e41` slog kontrollen larm för både −1 och 22,8 på ingång B i `furniture_media_listener.py`. Med `MakeLiteralDouble` i båda fallen gick båda delproven igenom.
2. I ett synkat Windowsprojekt, kör `tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_new_year.py` och upprepa med `--check`. Steget skapar `BP_LundenFurnitureMedia`. Ombygget och kontrollen av dess placering gav samma stämpel `7eab534bbcec18a3`.
3. Öppna `L_Lunden` i PIE med en tom sparprofil. Gå till MALM i sovrum 2, öppna den andra lådan och sikta på den vikta dräkten. Dölj möblerna i pausmenyn. Återgå till spelet och visa möblerna igen. Öppna lådan om den stängts och jämför från samma plats.

## Mätning

Ett tillfälligt prov i Unreal Engine 5.8.4 körde menyn via `Open(false)`, `ShowSettings`, `ToggleFurniture` och `Close`. Provet öppnade lådan via `OpenDoor`. Kameran stod i (505, 859, 487,85) cm med yaw 90° och pitch −40,527° den 15 juni klockan 14 i spelet. Positionerna nedan är i lådans lokala koordinater i cm och vinkeln är modellens yaw i världen.

| Läge | Modellens rot | Träffyta för E | Vinkel |
| --- | --- | --- | --- |
| Öppen låda från början | (0, −22,8, 3) | (0, −22,8, 13,6) | 180° |
| Efter av och på med tidigare graf | (0, 0, 3) | (0, 0, 13,6) | −90° |
| Efter av och på med rättad graf | (0, −22,8, 3) | (0, −22,8, 13,6) | 180° |

Med den tidigare grafen stack dräkten genom lådfronten efter bytet. Med rättningen låg dräkten kvar i lådan och var fortfarande fäst i lådan. När möblerna doldes blev alla fyra modelldelar osynliga och träffytan inaktiv. Båda tillstånden återställdes när möblerna visades igen. Provet kontrollerade träffytans läge och kollision men tryckte inte på E för att ta på dräkten.

`before.png` och `after.png` visar samma vy efter växlingen i respektive bygge. Förebilden bevaras i ärendets bildkommentar. `game.png` visar den rättade spelvyn utan redigerarens gränssnitt.

Windowsprovet med grafik gick igenom med varningar för bland annat den befintliga dryckesnivåns tomma `BeerLounge`, ett föråldrat namn i provets golvsökning och en tidsgräns för en nätverkskontroll. Synken omfattade det berörda byggsteget i en redan importerad arbetskopia.
