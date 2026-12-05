# Vinterskuggorna över Hus C:s fasad (#2502)

Låst vy enligt ärendet: 16 november 2026 kl. 14, klart väder, lampor av, molnförskjutning 0. Webben: öga
[-63, 1,62, 41,35], gir 0°, lutning 20°, VFOV 72, 1 440 × 810 (SwiftShader, Ultra), nedskalad till 640 × 360 för
mätning. Unreal Engine 5.8.4 på Windows, D3D12/SM6 med virtuella skuggkartor (spelets profil), main `92d67dbb`
(solskiva 0° från #2423), kamera [-6300, 4135, 162], gir −90°, lutning 20°, 640 × 360, spelets låsta exponering.
Ingen produktändring: detta är en ommätning.

Metod som i #2423: solens skuggflagga slås av och på i samma bild. Webbmasken (frusen före Unreal-mätningen) är rött
tegel där webben förlorar minst 0,005 linjär luminans och 5 % med skuggan på. Kvoten är Unreals medelförlust i samma
pixlar delad med webbens. Relativ kvot delar förlusten med respektive bilds oskuggade ljushet. Kantskärpa är
medelgradienten i förlustbilden över teglet i utsnittet, normerad med medelförlusten, Unreal / webb.

| Unreal-läge | Övre grenstråk: kontrast | relativ | kantskärpa | Nedre fläckar: kontrast | relativ | kantskärpa |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| VSM, solskiva 0° (main) | 1,209 | 1,011 | 0,865 | 1,074 | 0,934 | 1,261 |
| VSM, solskiva 0° efter återställning | 1,208 | 1,017 | 0,834 | 1,055 | 0,929 | 1,259 |
| VSM, solskiva 0,5357° (före #2423) | 1,201 | 1,013 | 0,821 | 1,006 | 0,895 | 1,234 |
| VSM utan SMRT-filtrering (prov) | 1,247 | 1,043 | 0,862 | 1,090 | 0,948 | 1,299 |
| CSM, fångstens tidigare standard | 1,257 | 1,064 | 0,680 | 1,065 | 0,952 | 1,070 |

Maskpixlar: 5 936 (övre) och 2 754 (nedre), över gränsen 200. En andra körning gav samma `vsm-on`-värden.

**Slutsats.** Ärendets bild togs med fångstens standardprofil (`capture_lighting.py` slår av virtuella skuggkartor),
inte spelets. Den profilen ger tydligt mjukare kanter (0,68 av webbens skärpa i grenstråken). I spelets profil med
solskivan 0° ligger kanterna på 0,83–0,87 (övre) och 1,26 (nedre), och grenarnas tunna skuggstreck syns som på webben.
Den relativa skuggkontrasten ligger inom 0,85–1,15 i båda utsnitten (1,01 och 0,93). Den absoluta förlusten är 1,21
gånger webbens i det övre utsnittet eftersom det solbelysta teglet är 1,11–1,16 gånger ljusare i Unreal; skuggan är
alltså lika djup i förhållande till sin omgivning. Varken SMRT-filtret eller solskivan är kvarvarande orsak.
Kastarna är de två kala stammarna framför fasaden; husskuggorna från #2438 ligger utanför utsnitten och är orörda.

![Webb, Unreal nu och ärendets bild; övre utsnittet förstorat](facade-c-november.jpg)

[Mätvärden](scores.json) · [Unreal-avläsning](readbacks.json) · [Mätskript](score.py) · [Bildmontage](montage.py) ·
[Fångstskript](capture-saved.py) (sista versionen, med provlägena) · [Kameror och lägen](scene.json) · [provkörningens lägen](scene-trial.json)
