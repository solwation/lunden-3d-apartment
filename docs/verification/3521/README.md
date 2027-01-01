# #3521: möbelns linjer i Möblera om

`tools/ghostlines3521browser.cjs` tog bilderna på dator (1280 × 720) och i telefonformat (844 × 390, touch). Bilder av
samma vyer före ändringen, där möbeln försvann när den inte fick plats, finns i [1362b17bc](https://github.com/solwation/lunden-3d-apartment/tree/1362b17bca45b5f22c3537320c77ade76b532f28/docs/verification/3521/before).

| Bild | Visar |
|---|---|
| `dator-soffa-mot-vagg`, `telefon-soffa-mot-vagg` | siktet mot väggen: röd, det som är inne i väggen syns svagare |
| `dator-soffa-fritt-golv`, `telefon-soffa-fritt-golv` | fritt golv: vit, knappen säger Placera soffan |
| `dator-tavla-pa-vagg` | tavla på vit vägg: vit med mörk kant |
| `dator-tavla-mot-golv`, `telefon-tavla-mot-golv` | samma tavla med siktet på soffan: röd |
| `dator-hogtalare-pa-bord`, `telefon-hogtalare-pa-bord` | högtalare på soffbordet: vit |
| `dator-hogtalare-i-vagg` | samma högtalare med siktet på väggen: röd på golvet nedanför |
| `dator-byra-i-vagg` | byrå med saker på, övervåningen: röd |
| `dator-ingen-yta` | siktet ovanför golvet: röd vid väggen framför |

Mätt i Chromium med SwiftShader på en belastad dator (bara jämförelser är användbara): linjerna kostar fyra ritanrop
oavsett möbel (soffa 287 → 291, våningssäng 316 → 320, byrå 284 → 288) och inget nytt shaderprogram. Soffan har 8 095
linjer, våningssängen 13 435, skrivbordet med datorn flest, 23 366. Första gången en möbel lyfts söks linjerna fram i steg
om 6 ms per bild (soffan 6–8 bilder, våningssängen 10–11, byrån 15–21); nästa gång tar det under 1 ms.
