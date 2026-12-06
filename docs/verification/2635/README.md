# Dagsljus i besökslägenheterna och L1007 (#2635)

Unreal 5.8.4 på Windows med Direct3D 12 och den riktiga spelarkameran i `L_Lunden`. Körningen var PIE med `HighResShot` 960 × 540
och dold rendering via `-RenderOffScreen`. Vyerna är #2606:s fyra besöksvyer och L1007:s kontrollvy, med samma ögonpunkt, gir och lutning
(`../2606/native-after.json`). Tiden var 15 oktober 2026 kl. 14.00 i klart väder med alla lampor släckta. Testet är
`tools/unreal-engine/tests/test_visit_daylight_2635.py` och dess `report.json` innehåller kamera, väderparametrar och ljusstyrkor per bild.
Webbens bilder togs med `capture-web.cjs` på samma ögonpunkter (`web/web-capture.json`). Webbilderna är pixelidentiska med #2606:s.

Kameran låses till #2606:s 90° vågräta synfält. Spelet visar sedan #2620 webbens 72° lodräta synfält.
Med den fasta vyn hamnar Unreal och webben på samma pixlar, så båda mäts i #2606:s `web`-rutor (`../2606/crops.json`) och
`crops-l1007.json`. Ärendets siffror (0,466 osv.) kom från #2606:s egna Unreal-rutor och från tiden före kontakt-AO (#2489).
`before/` var därför huvudgrenen `1e881068` mätt på samma sätt; bilderna togs bort när ärendet stängdes och finns kvar i [`a1526914`](https://github.com/solwation/lunden-3d-apartment/tree/a1526914/docs/verification/2635/before) (mätvärdena står kvar i `before/report.json`).

`measure.py` ger Y, alltså medelluminansen i den sparade bilden (sRGB avkodat, Rec. 709-vikter), och X, samma värde före
Neutral-tonmappningen. X är linjärt i ljuset, så delarna i en isoleringsserie kan dras ifrån varandra. Alla värden finns i `luminance.json`.

## Isolering

Unreal togs också utan fönsterljus (`WindowSkyStrength`/`WindowSunStrength` 0), utan hemisfärfyllnad (`WindowAmbientFill` 0) och
utan direkt ljus (solen och fill-ljuset 0, `isolation/variants.json`). Webben togs utan fönsterväg (`nowin`) och med bara den kvarvarande
basandelen (`base`, fönstrens källor 0). Resultat före ändringen, i X:

- **Direkt ljus och lokala skuggor:** ingen av de tolv ytorna får direkt sol i någon av motorerna (Unreal `nodirect` = `day`).
- **Fyllnadsljuset inne (#2519, basandelen):** 1,17–1,24 × webbens bas på alla ytor i alla tre lägenheterna. Orsaken var att
  `M_LundenWindowDaylight` lade den delade `DIFFUSE_GAIN`-förstärkningen 0,12 × H ovanpå webbens 0,6 × H. Den ensamma
  basandelen H × 0,6 stämmer med webben.
- **Fönsterljuset:** 0,60–0,66 × webbens (medel 0,633) på alla tio belysta ytor. Webben låter fönsterljuset gå genom sin
  exponering 1,575 (1,5 × 1,05) och Unreals `irradiance / π` saknade den faktorn.
- **Exponeringen** är låst och lika i båda motorerna (#2313). Ingen ändring behövdes där.

## Ändring

Inom ett fönsterområde används basandelen utan `DIFFUSE_GAIN` på full dag. Förstärkningen tonar tillbaka mot skymningen så att
området inte slår om med ett steg. Fönsterljuset multipliceras med `WINDOW_GAIN` 1,575 (*guess*, anpassat till mätningen).
Ändringen gäller alla tre fönsterområdena (L1007, L1004 och L1201), eftersom felet var gemensamt.

## Resultat kl. 14 (Y, kvot mot webben)

| Yta | Webb | Unreal före | Unreal efter |
| --- | ---: | ---: | ---: |
| L1004 hall, dörrblad | 0,730 | 0,681 (0,93) | 0,728 (1,00) |
| L1004 hall, skuggad vägg | 0,252 | 0,303 (1,20) | 0,248 (0,98) |
| L1201 hall, mellanvägg | 0,739 | 0,682 (0,92) | 0,731 (0,99) |
| L1201 hall, skuggad vägg | 0,370 | 0,446 (1,21) | 0,364 (0,98) |
| L1004 vardagsrum, mellan öppningarna | 0,744 | 0,695 (0,93) | 0,743 (1,00) |
| L1004 vardagsrum, sidovägg | 0,790 | 0,746 (0,94) | 0,772 (0,98) |
| L1004 vardagsrum, parkett | 0,579 | 0,493 (0,85) | 0,574 (0,99) |
| L1201 vardagsrum, mellan öppningarna | 0,859 | 0,818 (0,95) | 0,841 (0,98) |
| L1201 vardagsrum, vänster vägg | 0,798 | 0,744 (0,93) | 0,783 (0,98) |
| L1007 vardagsrum, tak | 0,805 | 0,769 (0,95) | 0,792 (0,98) |
| L1007 vardagsrum, vägg över dörren | 0,583 | 0,538 (0,92) | 0,567 (0,97) |
| L1007 vardagsrum, golv | 0,524 | 0,456 (0,87) | 0,521 (1,00) |

Kontrasten mellan belyst och skuggad vägg i hallen var 2,25 i L1004 och 1,53 i L1201. Nu är den 2,93 och 2,01, mot webbens 2,90 och 2,00.
Efter ändringen ligger basandelen på 0,95–1,04 × webben och fönsterljuset på 0,88–1,00 × webben (lägst på L1004:s sidovägg och L1007:s tak). L1201:s vardagsrum och L1007:s
kontrollvy kom närmare webben.

## Kvar

- Solfläckarna på golvet och sidoväggen i L1004:s vardagsrum syns på webben men saknas i Unreal. Mätytorna ligger utanför dem.
  Följs i ett eget buggärende.
- Prickiga ljusa linjer längs tak- och väggkanter i Unreal. Följs i ett eget buggärende.
- Mulet väder (exponering 1,0) och skymning är inte uppmätta. `WINDOW_GAIN` är fast.

## Kontroller

- `build_lighting.py --check` i Unreal: `LUNDEN_LIGHTING_OK` med 52 ljusfunktioner för lampor. `check-lighting.py` mot exporten
  `d636d68e`: BP_LundenSky:s spec-hash stämmer. Kontrollen behövde en tillfällig lokal import av `wet_ground`, se buggärendet.
- Ingen exportkälla ändrades, så `check-export.mjs` behövs inte. Exporten var CI-artefakten för källhash `b01977cb`, med full `sync-import.ps1`.
