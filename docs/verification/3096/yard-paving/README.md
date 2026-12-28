# Cykelgårdens plattor vid hus L

Webben använder samma halvförskjutna plattmönster på gången och under cykelställen. Cykelställens yta har en ljusare beige ton. [Webbvy över ställen](web-yard-aisle.jpg) och [webbvy över gränsen](web-yard-boundary.jpg).

## Mått och färg

I `src/streetlife.js` har båda planen en UV-enhet per 2,4 meter. `pavingTexture()` i `src/patio.js` ritar sex plattor per textur och sätter en upprepning per 2,4 UV-enheter. På de här planen upptar varje platta därför 0,4 UV-enheter eller 0,96 meter. Den tidigare Unreal-instansen fördelade sex plattor över en UV-enhet och gav 0,40 meter.

En fog är en texel bred på originalets 384 × 384-canvas. Det ger 2,4 / 384 = 0,00625 UV-enheter. Gångens och cykelställens glTF-material behåller sina olika linjära färgfaktorer, men saknar canvastexturen. `MI_LundenStreetPaving` och `MI_LundenBikePlacePaving` multiplicerar vardera den ursprungliga betongens och fogens färg med rätt faktor. Färgerna i materialkartan är i sRGB. Shadermönstret approximerar den korniga betongen.

## Prov

[Kamerorna](views.json) står med ögat 1,62 meter över marken. Webbreferenserna är från skrivbordsversionen på Ultra, med 72° vertikalt synfält, klart väder och datum 15 juli 2026 kl. 14. Gränsvyn mäter fogarna längs z-axeln genom att projicera punkter från marken till bilden. Inom cykelplatsens spann x = −57,8 till −53,9 m jämförs medianen av luminansskillnaden mot punkterna 6 cm före och efter varje fog. I webbilden syns sju toppar mellan z = 1,78 och 7,58 m. Avståndet mellan intilliggande toppar är 0,96–0,98 m.

Kontrollera regler, färgfaktorer, råhet och UV-mått mot en verklig omgivningsexport:

```sh
node tools/unreal-engine/tests/yard-paving.test.mjs /sökväg/till/export
python3 tools/unreal-engine/tests/test_materials.py /sökväg/till/export
```

Windowsprovet kördes i den sammansatta spelkartan `L_Lunden` med Unreal Engine 5.8.4 och samma kamera, datum och timme. [Windowsvy över ställen](windows-yard-aisle.jpg) och [Windowsvy över gränsen](windows-yard-boundary.jpg). Vid kanten visar bilden tre tydliga fogar vid z = 1,79, 2,75 och 3,72 m, alltså 0,96–0,97 m mellan dem. I solskenet intill gränsen är gångens och cykelställens medianfärger RGB (237, 225, 203) respektive (241, 233, 215) i Windows och (226, 213, 193) respektive (237, 228, 211) på webben. Båda ytorna är beige, den ljusare hör till cykelställen. Betongkorn, avståndskontrast och byggnadsskugga skiljer fortfarande mellan renderarna.

Editorn byggde de två instanserna från materialkartan och kontrollerade därefter båda paketens parametrar och Nanite-inställningar. Efter sparning lästes materialplatsen i de två meshpaketen tillbaka: gångens `mesh_l0_xm5617_z305_y1` använder `MI_LundenStreetPaving` och `mesh_l0_xm5605_z485_y2` under cykelställen använder `MI_LundenBikePlacePaving`. En ordinarie synkimport av omgivningen sätter samma materialplatser från kartan.
