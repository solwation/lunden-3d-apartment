# Gemensam huvudberäkning i spegeln · #3440

[Foundry v0.13.0](https://github.com/solwation/realism-foundry-3d/tree/b40d7c26885d2327704ed03235e9e89f874f582b)
var redan låst vid `d18f76889`. Med samma versions synkverktyg lades modulen
`human` till. Den läser hm08 och målformerna, väljer vikter, blandar
vertexpositioner och triangulerar ytorna för alla tolv former i
[huvudbygget](../../../tools/build-avatar-heads.mjs). Blandningen av grundformer är
densamma för varje hudton. Spelardata och porträtt ingår aldrig i Foundrys underlag.
[Ursprung och bygge](../../../models/ATTRIBUTION.md) beskriver CC0-underlaget.

Lunden läser UV per hörn för hudens sömmar och tar snittet på en enda
referensform. Ögonens mitt beräknas genom att summera först och dela sist.
Att dela varje term före summering som i `eyeOf` ändrade den kvantiserade
filen i första försöket. Gränser, landmärken, kantlåsning och LHD1 är kvar.

## Före och efter

Spegelns riktiga förhandsvisning i Chromium med Three.js r170. Från vänster
visas smalt ansikte, markerad käke med leende och hjärtformat ansikte under tal.
Provet väljer genom `chooseFace`, växlar kroppsbyggnad och ålder och vrider
figuren 0, 0,35 och 0,70 radianer. Det kontrollerar leendets vikt 1 och
talets vikt 0,7. Samma bild på respektive rad gäller både före och efter.
Båda PNG-paren jämfördes med `cmp` och granskades visuellt.

| Chromiumvy | SHA-256 före och efter |
| --- | --- |
| [Dator 1280 × 720](desktop.png) | `cfa14f10eb02c4f515219d85c690447d25d415a486113df03c11593c5f7137db` |
| [Pekemulering 390 × 844, dubbel pixeltäthet och låg minnesbudget](phone.png) | `ae041a074f3594e0d4763b63d46d1bc2a5e52b70b593c1cae5daad40956e5789` |

Varje bild är tre ritbuffertar från samma kamera. Provet använder spelets
modell och scenbelysningen i AvatarPreview, utan hela kvarteret eller en fysisk telefon.
De befintliga [Windowsvyerna](../3425/README.md) gäller oförändrade tillgångar.
Ingen ny Windowskörning.

| Fil | Hörn | Trianglar | Byte |
| --- | ---: | ---: | ---: |
| Huvud dator | 4 239 | 8 424 | 132 871 |
| Huvud telefon | 2 627 | 5 200 | 86 213 |
| Hud dator | | | 113 898 |
| Hud telefon | | | 32 096 |

Alla fyra filer är byteidentiska. Pages kopierar hela `src` och får därför en ny
innehållsversion (+24 135 byte TypeScript och 97 byte låsfil). Inget av dessa
tillägg hämtas av spelet. Unreal-exportens 591 källor är orörda
(`unreal-export-1d6df47e929534ef`). Avatarjobbets sökvägsfilter i
[GitHub Actions](../../../.github/workflows/avatar-parts.yml) följer de färdiga
modellerna. Det genererar inte huvudena.

## Kvar för hela figuren

[Rapport till Foundry #17](https://github.com/solwation/realism-foundry-3d/issues/17#issuecomment-8216711488).
Under provet släpptes [v0.14.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.14.0)
med #41. Dess `models.json` och diff visar att endast `people` ändrades.
Ingen av våra fyra valda moduler ändrades. Hela figuren testades separat i Node
med r170 och påhittade profiler. Ingen parallell modell installerades i spelet.

- `human({skeleton:'humanoid'})` ur `people.js` ger 52 ben, nio nät och 35 274 trianglar.
  På plant golv var lägsta y 0 m, vid `stand:'step'` inom 10⁻¹⁵ m från noll.
  Den saknar gångklipp. Behåll rigg, handgrepp och kontaktlösare tills gång,
  trappor, sittande och grepp fungerar i samma rörelsesystem.
- Ansiktsbredd, längd, käke, ögonstorlek, nässtorlek och näsbredd finns.
  `eyeShape`, `noseForm` och `kiss` avvisades. Leende, tal och blinkning
  väljs vid generering. Inga uttrycksmål följde med näten. Spelaren behöver
  kunna röra blicken och byta uttryck på samma ansikte under gång.
- Frisyr och skägg är valbara. Filthatt med läderskor gav 34 738 respektive
  36 788 trianglar vid låg och hög tillbehörsdetalj, lägsta y 0 i båda fallen.
  Jacka avvisades. Kjol, klänning, ytterplagg och passning mot lokala
  tillbehör behöver fortfarande bevaras. Telefonens lägre huvudupplösning
  saknar direkt motsvarighet. De tolv källfilerna för `people` väger
  1 919 205 byte före komprimering inklusive den redan installerade fotmodulen.
  Det måttet säger inget om bildfrekvens.

## Upprepa

Med Node 24, meshoptimizer 1.1.1, sharp 0.33.5 och lokala data enligt
[bygganvisningen](../../../models/ATTRIBUTION.md), Three.js 0.170.0 i
`node_modules` och Playwright enligt [provreglerna](../../development/verification.md).
Kör webbservern från projektroten på 127.0.0.1:8440. Använd samma
[bildskript](../../../tools/avatar3440browser.cjs) på basrevisionen och efter ändringen,
med olika utdatakataloger. Kör webbläsarproven ett i taget.

```sh
NO_NETWORK=1 node tools/build-avatar-heads.mjs --skin --check
node --test --test-concurrency=1 tools/avatarheads339{6,7,8}.test.mjs tools/{avatarcustomizer,olofname,avatarbuild,avatarbody,avatarfootik}test.mjs
for part in contract parts looks; do node tools/unreal-engine/avatar-$part.mjs --check || exit 1; done
BROWSERTEST_SLOTS=1 tools/browsertest.sh node tools/avatar3440browser.cjs http://127.0.0.1:8440 /tmp/3440-after
BROWSERTEST_SLOTS=1 tools/browsertest.sh node tools/unreal-engine/tests/avatar-editor.cjs
```

Bygget med hud kördes på Node 24.18.1. Båda huvudena verifierades även på
CI:s Node 22.23.5 och 24.15.0 i Linux. 72 tester godkända. Exportproven
verifierade 710 strålar, 103 delar, 809 utseenden och 202 800 menyändringar.
Editorns nätfilter behövde tillåta de två befintliga modulerna för kroppsform
och fotkontakt från #3428. Sedan stämde alla fem flikar, 51 reglage och sex vyer.
