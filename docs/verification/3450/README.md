# Foundry v0.19.0 i vinterrummet och huvudbygget (#3450)

Basen var `56cb9b4a2` med v0.18.1. [v0.19.0](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.19.0)
är låst till `3022194786ff47663b326e3f8d53d321d8ee8d62`. Med Node 24 i
den taggens källkopia gav `node tools/sync.js verify "$HOST"` kod 0
och `node tools/sync.js check "$HOST" v0.19.0` kod 3. Efter
`node tools/sync.js update "$HOST" v0.19.0` gav båda kod 0.
Av de fem installerade modulerna ändrades `winter` och `human`.
Licensen (MIT), stycket för AGENTS.md och publika `timber` är oförändrade.

[Proveniens](https://github.com/solwation/realism-foundry-3d/blob/v0.19.0/PROVENANCE.md)
för Foundry #86 beskriver komposition och gruppering av vinterdelar,
med referenser till UntappdBolagets vinterdekorationer och Lundens gran.
#87 delar beräkningen av profiler och tillval från det fristående
huvudbygget. Inga nya persondata, kroppar eller bildkällor ingår.

## Gran och ljus

Spelet bygger fortfarande en enskild gran med hög detaljgrad på båda
skärmstorlekarna. Den nya möjligheten att använda färre och bredare barr
är avstängd. Three r170 gav samma serialiserade modell som [#3448](../3448/README.md)
när slumpade objekt-id:n ersattes i ordning. Vinterfilen ökade från 40 002
till 45 875 byte, från 12 221 till 13 472 byte med gzip −9.
Samma [vardagsrum](../3448/desktop-room.png) och [telefonvy](../3448/phone-room.png)
gäller. Inga nya granbilder togs.

[Ljusprovet](lights.mjs) gav identiska mätdata före och efter. Det jämför
också färgerna vid släckt, tänt och halv styrka samt två tidpunkter med
minskad rörelse. Granen står vid x 0,82 och z 8,45 m, vriden −135°.
Golvytan är 84 × 84 cm och den omslutande lådan når 2,754 m.
De 109 ljusens positioner och punktljusets inställningar stämmer.
Punktljuset står 1,20 m upp, 0,85 m framför granen, med styrka 0,9
och räckvidd 4 m.

## Huvuden och hud

`humanBuilder` ersätter den lokala slingan för hämtning och cachning av
målformer. Spelet väljer fortfarande de tolv profilerna, läser de låsta
CC0-filerna, hanterar UV-sömmarna och kvantiserar till LHD1.
[Huvudbygget](../../../tools/build-avatar-heads.mjs) med `NO_NETWORK=1`
gav samma fyra filer med både tidigare och ny anropskod på Node 24.18.1.
De två huvudena verifierades också på Node 22.23.5 och 24.15.0.

| Resultat | Dator | Telefon |
| --- | ---: | ---: |
| Huvud i byte | 132 871 | 86 213 |
| Trianglar | 8 424 | 5 200 |
| Hud i byte | 113 898 | 32 096 |

## Windows

Bland de 593 källfilerna för [#3449](https://github.com/solwation/lunden-3d-apartment/issues/3449)
ändrades endast `src/foundry-winter.js`. Därför blir nästa exporterade
källhash ny även om granens mätdata och modell är desamma. Säsongsprovet
mot den befintliga exporten väntade fyra dolda möbler men saknade den
lösa boken på brickbordet (#2595). Exportören använder redan
`christmasCoverage.loose` för den. Provet kräver nu också att boken och
bordet har samma synlighetsdatum. Alla 93 kontroller gick igenom,
inklusive jämförelser över 366 dagar samt golvlampans och granens
ljusfönster. Avatarproven kontrollerade 710 strålar, 103 delar, 809
utseenden och 202 800 menyändringar. Ingen ny världsexport eller
Windowskörning gjordes.

## Omprov

Använd [byggmiljön och den lokala cachen](../../../models/ATTRIBUTION.md),
Three r170 och Node 24. `EXPORT` pekar här på den fulla exporten från #3449.

```sh
bash tools/build-winter.sh --check
node docs/verification/3448/patch.mjs
node docs/verification/3450/lights.mjs
NO_NETWORK=1 node tools/build-avatar-heads.mjs --skin --check
node --test --test-concurrency=1 tools/avatarheads339{6,7,8}.test.mjs tools/{avatarcustomizer,olofname,avatarbuild,avatarbody,avatarfootik,xmastree}test.mjs
node tools/unreal-engine/tests/season-rule.test.mjs --export "$EXPORT"
for part in contract parts looks; do node tools/unreal-engine/avatar-$part.mjs --check || exit 1; done
```

Alla 78 Nodeprov gick igenom. `tools/christmastest.html` kördes i Chromium
som i [#3448](../3448/README.md), med `?test=lazy` i tre omgångar.
Alla 42 kontroller (35 + 4 + 3) gick igenom, inklusive ljusomkopplaren,
möblering, omladdning, datumgränser, äldre sparningar och avbruten flytt.
Högsta minnesanvändning var 3 239 MiB av 3 500 MiB.

[Spegelns datorbild](../3440/desktop.png) och [emulerade telefonvy](../3440/phone.png)
skapades om med [samma prov](../3440/README.md), granskades och var
byteidentiska med referenserna (`cmp`). Förhandsvisningarna visade ansikte
1, 3 och 8, med leende 1 i andra bilden och tal 0,7 i tredje. De fem
flikarna, 51 reglagen och sex kameravyerna i `avatar-editor.cjs` stämde.
