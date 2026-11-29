# Enskild trädstam i uteplatsens vinterskugga

Windows Unreal 5.8.4, D3D12 SM6, uteplatsens låsta kamera, 640 × 360, 24 december 2026 kl. 14.00, klart väder och lamporna släckta. Den fysiska solen var den enda skuggkastande solkomponenten. Källbas `3fc9908e` med de verifierade Lighting-paketen i `c3bc2f3a`.

Exportens träd `mesh_tree-trunks-0-0_l0_x776_z2034_y239` hittades på sin exporterade position som instans 83 i den testade barkkomponenten. Endast denna instans av 812 flyttades tillfälligt 1 km ned och återställdes sedan. Sol, komponentens skuggflaggor och övriga instanstransformer behöll sina värden. Instansträden byggdes färdigt synkront före varje bild, inklusive den extra oförändrade kontrollen.

Förflyttningen gav **12 299 ändrade RGB-pixlar**, bland annat i de synliga grenskuggorna på tegelväggen kring nedre glasdörren. Originalets kontrollbild och den återställda bilden gav vardera **0 ändrade RGB-pixlar**. Renderingen avslutades med kod 0. Content-filerna kontrollerades byte för byte före och efter.

| Original | En stam flyttad | Återställd |
| --- | --- | --- |
| ![Original](unreal-winter-original.png) | ![En stam tillfälligt flyttad](unreal-winter-single-trunk-relocated.png) | ![Återställd](unreal-winter-restored.png) |

[Native-avläsning](native-readback.json) · [Pixeljämförelse](pixel-diff.json). Vinterprovet identifierar en faktisk skuggkastare i den tidigare undersökta barkgruppen. #2423 har kvar jämförelsen mot webbens tegelkontrast i båda årstiderna.
