# Hemmets TV-apparater, kanaler och fjärrkontroll i Unreal (#2687)

Alla tre TV-apparaterna i L1007 fungerar nu i Unreal: vardagsrummets, Sovrum 1:s och Sovrum 3:s. De visar webbens sju program i webbens ordning: färgvirvlar, rymdresa, undervattensvärld, superhjältar, enhörningssagan, neonracet och naturfilm. Varje TV ritar i sin egen canvasstorlek med 12 bilder per sekund: 384 × 216, 320 × 180 och 256 × 144. Fiskar och smällar följer samma slumpföljd som webben. Ett kanalbyte ger 0,35 s brus. [Webbens program](../../../src/screens.js) · [Shadern](../../../tools/unreal-engine/python/home_tv.hlsl) · [Byggaren](../../../tools/unreal-engine/python/build_lounge_tv.py)

Så styrs TV-apparaterna:

- **E** med tom hand slår på eller av TV:n i blickfånget. Påslagen TV visar ett slumpat program.
- **Mushjulet** och handkontrollens D-pad ned stegar till nästa eller föregående program, som i #2354.
- **Fjärrkontrollen** tas från soffbordet med E. Ett klick (RT) slår på TV:n den pekar mot. Ett nytt klick byter till ett slumpat annat program genom brus. Höger musknapp (LT) slår av och på.
- Räckvidden är webbens 9 m, och fjärrkontrollen fungerar inte genom väggar.

Ambilight är riktigt ljus: tre spotlights utan skuggor bakom varje TV, till vänster, till höger och ovanför. De följer programmets glödfärg på samma sätt som webbens glödplan (#2952). Filmväljaren i webbens fjärrkontroll ingår inte, den hör till #2678.

## Verifiering

Källrevisionen bygger på `origin/main` 3a0c0f7d och kördes med Unreal 5.8.4 på Windows (D3D12, 1280 × 720 offscreen).

- `node tools/unreal-engine/tv-contract.mjs --check` och `node --test tools/unreal-engine/tests/tv-contract.test.mjs` gick igenom (4/4). [Kontraktet](../../../tools/unreal-engine/tv-contract.json)
- `build_lounge_tv.py` och `--check` gick igenom: tre TV-apparater, sju program och kartans paketberoenden. `build_hand.py` och `--check` gick också igenom.
- PIE-testet `test_home_tvs.py` gav 32 godkända kontroller. [Spelresultat](result.json)
  - GlowAt och Colour avvek högst 2,1·10⁻⁶ från webbens 35 glödprover.
  - Tune valde webbens nästa kanal i alla nio fall.
  - Fjärrkontrollen togs med vanligt E.
  - Varje TV slogs på med ett klick, bytte program med ett nytt klick och stängdes av med höger musknapp. Varje gång ändrades bara den TV som fjärrkontrollen pekade mot.

- `test_lounge_tv.py` (#2354, nu med sju program) klarade alla TV-kontroller. Testet stannar sedan vid att plocka upp en frukt med E. Exakt samma fel kommer på `main` 3a0c0f7d med mainversionernas TV och hand, så felet fanns redan före den här ändringen och rapporteras separat.

## Bildpar (webben till vänster, Unreal till höger)

Unreal-bilderna har webbens öga och siktpunkt. Webbens bilder togs i Chromium med SwiftShader vid programtiden i [result.json](result.json).

| Webben | Unreal |
|---|---|
| ![Vardagsrummet, undervattensvärld (webben)](web-lounge-undervattensvarld.png) | ![Vardagsrummet, undervattensvärld (Unreal)](unreal-lounge-undervattensvarld.png) |
| ![Vardagsrummet, naturfilm (webben)](web-lounge-naturfilm.png) | ![Vardagsrummet, naturfilm (Unreal)](unreal-lounge-naturfilm.png) |
| ![Sovrum 1, superhjältar (webben)](web-bedroom1-superhjaltar.png) | ![Sovrum 1, superhjältar (Unreal)](unreal-bedroom1-superhjaltar.png) |
| ![Sovrum 1, neonracet (webben)](web-bedroom1-neonracet.png) | ![Sovrum 1, neonracet (Unreal)](unreal-bedroom1-neonracet.png) |
| ![Sovrum 3, enhörningssagan (webben)](web-bedroom3-enhorningssagan.png) | ![Sovrum 3, enhörningssagan (Unreal)](unreal-bedroom3-enhorningssagan.png) |
| ![Sovrum 3, färgvirvlar (webben)](web-bedroom3-fargvirvlar.png) | ![Sovrum 3, färgvirvlar (Unreal)](unreal-bedroom3-fargvirvlar.png) |

Fjärrkontrollen i spelet:

![Vardagsrummet efter fjärrkontrollens kanalbyte](unreal-lounge-remote-channel.png)
![Sovrum 1 avstängt med fjärrkontrollens strömknapp](unreal-bedroom1-off.png)
![Sovrum 3 påslaget med fjärrkontrollen](unreal-bedroom3-on.png)

## Kända skillnader

- **Avsiktlig skillnad (#2952):** Ambilight är riktigt ljus i tre lober, inte webbens elliptiska glödplan.
- **Bilden:** Skärmen är mörkare och mindre mättad än webbens bild utan tonmappning. Den följer kamerans exponering som i #2354.
- **Text och bubblor:** Superhjältarnas ord har blockbokstäver i stället för Impact. Undervattensvärldens tunna bubbelringar syns knappt.
- **Saknas än:** TV:ns standby-lampa (röd/vit), fjärrkontrollens blinkande lampa, klick- och brusljud samt filmväljaren (#2678).
