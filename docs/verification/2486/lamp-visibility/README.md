# Lampornas siktmask i hela L1007 (#2486, prov)

Det här är ett prov. Produkten är oförändrad och #2486 är fortfarande öppet.

Den tidigare diagnosen visade att ändpanelen på Tillys skrivbord blir 3,5 gånger ljusare än på webben. Det beror på
att Hallens och WC/duschens taklampor i Unreal lyser genom väggarna. På webben når en lampas ljus bara de punkter som
lampan ser i planen. Det gäller både den skuggfria vandringen (`src/lampwash.js`) och urvalet av punktljus
(`Lights.update`), som hoppar över lampor bakom väggar. Unreal har redan samma siktpolygon som ljusfunktion på de 30 lampor som har en
exporterad profil (`stairVisibility`, 192 strålar). Den används dock bara inne i trapphusets lådor (`stair.lightBounds`),
och utanför dem släpper `stair_lamp.shader` igenom allt ljus.

Provet ([candidate.patch](candidate.patch)) tar bort trapphusgränsen, så att profilen gäller överallt. Ändringen gjordes
bara i Windows-klonen. `build_lighting.py` sparade då om sex författade ljuspaket. Klonen är återställd och återbyggd.

## Mätning

Kameran är densamma som i #2480 och #2486: `[175,795,487]` cm, yaw 100°, pitch −3°, 640 × 360, 21 juni kl. 22 med alla
lampor tända. Bilderna är dolda UE 5.8.4 D3D12/SM6-editorfångster via `capture_lighting.py`. Fälten kommer från
[../measurements.json](../measurements.json). Tabellen visar Unreal genom webben per linjär R/G/B-kanal.

| Fält | Unreal nu | Prov med siktmask överallt |
| --- | --- | --- |
| Ändpanel | 3,51 / 3,44 / 4,56 | 1,54 / 1,64 / 1,94 |
| Bordsskiva | 1,30 / 1,41 / 1,89 | 0,85 / 0,97 / 1,31 |
| Träklaff | 0,94 / 1,00 / 1,22 | 0,89 / 0,96 / 1,16 |
| Kontrollvägg | 0,74 / 0,81 / 0,91 | 0,73 / 0,80 / 0,90 |

Provet ger samma värde som det tidigare spelprovet med webbens två punktljus, där ändpanelen låg på 1,60 × i Y. Hela
bilden mot webbens #2480-referens påverkas så här:

| Vy kl. 22 | Hela bilden nu → prov |
| --- | --- |
| Övre plan | 0,909 → 0,832 |
| Trappan | 0,896 → 0,878 |
| Vardagsrummet | 0,911 → 0,904 |

Övre planets nedre rutor kommer närmare webben (3,25 → 1,54, 1,37 → 1,08). Övre rutor blir mörkare (1,06 → 0,87,
0,88 → 0,78), eftersom läckaget genom väggarna även bar en del av rummets allmänna ljus. `CANDELA_PER_WEB` = 2,8 sattes
med läckaget inräknat.

[Webben, Unreal nu och provet med mätfälten](upper-22.jpg) · [Fångstdata före](unreal-capture-before.json) ·
[Fångstdata prov](unreal-capture-candidate.json)

## Varför det inte är levererat

- Kravet 0,90–1,10 per kanal nås inte. Det som återstår, ändpanelen 1,5–1,9 × med blått högst, kommer enligt den
  tidigare diagnosen från det diffusa fönsterfillet `WindowAmbientFill`. Det är oriktat i Unreal, medan panelen vänder
  ryggen mot fönstret (cos −0,999).
- Ändringen påverkar alla 30 lampor med profil i hela L1007, inte bara skrivbordet. Övre planets helbild sjunker till
  0,83 ×, nära kalibreringsgränsen 0,8. Den behöver omkalibreras tillsammans med `CANDELA_PER_WEB` och verifieras i alla
  sparade kvällsvyer.
- 32 lampor saknar profil, bland dem Bestå, Sovrum 4:s spegel, vägglamporna och alla lampor i L1004 och L1201. De läcker
  fortfarande. En hel lösning kräver att exporten ger alla lampor en siktprofil.
