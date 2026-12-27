# Mörk triangel bakom Hus L:s fasta sidoruta (#2562)

**Orsak.** Passagen från portiken till trapphusets vilplan har två väggar och ett tak från `src/core.js`: väggarna på
`OP0`/`OP1` och överstycket 2,2–2,25 m. Portikens massiva kropp i `src/exterior.js` lämnar samma passage öppen
(`portikPlan().connector`). Dess lådytor låg i exakt samma plan, i z på `OP0`/`OP1` och i höjd på 2,2 m. På webben
vann trapphusets obelysta vägg, men i Unreal tävlade de två ytorna om djupet. Den mörka tegelytan vann i ena
triangeln av passagens norra vägg. Genom den fasta sidorutan syntes det som ett mörkt triangelfält. Samma fel gav
en svart kil vid dörrens södra karm och ett mörkt band i passagens tak.

**Ändring.** Passagens väggar i `core.js` står nu 1 cm innanför öppningen. Kollisionen ligger kvar på `OP0`/`OP1`.
`exterior.js` delar sin kropp 3 cm över passagens 2,2 m, alltså inne i överstycket. Ingen yta är längre koplanär.
Webbens bild är oförändrad: utsnittet [767, 527, 793, 590] gav 210/218/219 sRGB före och 210/218/219 efter
ändringen.

**Prov.** Kameran är `portik-l` från [#2431](../2431/views.json), 16 november 2026, klart väder, kl. 14.00 och 18.15.
Unreal 5.8.4 kördes i PIE med grafikprofil Hög (`r.ShadowQuality` 5, VSM 1, Nanite 1), 1440 × 810 och alla 21
skymningslampor tända kl. 18.15. Fixturen är [`test_pane2562.py`](test_pane2562.py). Före-bilderna togs på
`c1e4439c70` med den sparade importen. Efter-bilderna togs efter en lokal export och `import_world.py --zones hus-l`
(`hus-l.glb` 86922e8cc3d3). `kvarteret.glb`, alltså Hus A, B och C, fick samma hash före och efter ändringen.

| Utsnitt [767, 527, 793, 590], medel sRGB | 18.15 | 14.00 |
| --- | ---: | ---: |
| Webben | 210/218/219 | 232/240/242 |
| Unreal före | 109/123/127 | 209/220/223 |
| Unreal efter | **210/216/216** | **234/241/241** |

![Sidorutan: webben, Unreal före och efter, kl. 18.15 och 14.00](comparison-sidelight.jpg)

| Före | Efter |
| --- | --- |
| ![](unreal-before-portik-l-dusk.jpg) | ![](unreal-after-portik-l-dusk.jpg) |
| ![](unreal-before-portik-l-day.jpg) | ![](unreal-after-portik-l-day.jpg) |
| ![](unreal-before-close-dusk.jpg) | ![](unreal-after-close-dusk.jpg) |

I kontrollbilden [`unreal-before-portik-l-dusk-door-pane-hidden.jpg`](unreal-before-portik-l-dusk-door-pane-hidden.jpg)
är den rörliga rutan dold. Triangeln bakom sidorutan är där nästan svart, så felet låg bakom glaset och inte i
glasets material. Webbens referensbilder är [`web-portik-l-dusk.jpg`](web-portik-l-dusk.jpg) och
[`web-portik-l-day.jpg`](web-portik-l-day.jpg).

**Hus A, B och C.** Deras entréer byggs av `src/corehouse.js` och entréskalen. De har ingen passage genom en
massiv kropp som Hus L:s portik. Exporten av `kvarteret` är byte-identisk före och efter ändringen. I #2454:s
kvällsbilder från Hus A och C syns inget triangelfält vid entréglaset.
