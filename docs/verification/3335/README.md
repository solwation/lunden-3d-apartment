# Simma i hela Höje å (#3335)

Windows Editor 5.8.4 (RTX 3080, dold D3D12, `-WithRhi -WithSound -FixedFps 20 -ExtraArgs -d3d12`) körde ordinarie
spelkarta. Simningen gäller nu hela ån i två sträckor, uppströms och nedströms om bil- och GC-bron: 151 bitar och
ungefär 600 m vatten (`site.riverSwim.chain` från `export-river-swim.js`).

## Bildpar, webb och Unreal

Simmaren ligger i åns mitt och tittar nedströms. Vatten, stränder och träd stämmer på alla tre platserna.

| Plats (webbens x, z) | Webben | Unreal |
| --- | --- | --- |
| Uppströms broarna (244, 54) | ![webb](web-upstream.png) | ![Unreal](unreal-upstream.png) |
| Nedströms broarna (−40, 147) | ![webb](web-downstream.png) | ![Unreal](unreal-downstream.png) |
| Långt nedströms (−200, 216) | ![webb](web-far-downstream.png) | ![Unreal](unreal-far-downstream.png) |

Skillnader som är visuell finputs (inte fel i simningen): Unreals vattenyta är vitare mot horisonten och visar mörka
reflexfläckar av träden långt nedströms. Editorns varning om flera riktade ljus syns i PIE-bilderna (#2754).

## Prov

`tests/test_river_swim_chain.py`: 16 av 16 kontroller gick igenom ([mätvärden](unreal-result.json)). På varje plats:

| Plats | Ström | Flytande öga | Simtag nedströms | Ögat ner vid dykning | Uppe på stranden |
| --- | ---: | ---: | --- | ---: | ---: |
| Uppströms | 35,0 cm/s | 13,2 cm | 741 cm, bit 17 → 19 | 149 cm | 149 cm över vattnet |
| Nedströms | 35,0 cm/s | 13,2 cm | 741 cm, bit 85 → 87 | 146 cm | 148 cm över vattnet |
| Långt nedströms | 35,0 cm/s | 13,2 cm | 741 cm, bit 124 → 126 | 146 cm | 134 cm över vattnet |

Spelaren gick från stranden ut i vattnet med W, strömmen bar nedströms och simtaget gick över bitarnas skarvar.
Vänster Ctrl tog ner till gränsen vid botten och upp igen, och simmaren klev upp på den torra stranden. Strömmen stannade
också vid den uppströms sträckans slut före bilbron. Webbens öga i samma läge: 11,1 cm över vattnet ([webbens värden](web-result.json)),
och Unreal ligger inom gungningen (`SWIM.bob` 1,5 cm) plus de 2 cm som #2358 också mätte.

Samma session (10 av 10 gröna): `test_river_swim`, `test_river_dive`, `test_dive_effects`, `test_peer_swim`,
`test_peer_swim_stroke`, `test_slide_ride`, `test_jetpack`, `test_spider_suit`, `test_fixture_material` och
`test_river_swim_chain`. Node: `river-swim-export.test.mjs` (5 av 5, kedjan mot webbens vatten, broar och stränder),
`graph-literals.test.mjs` och `export-ci.test.mjs` (15 av 15 sammanlagt).

## Avvikelser och kvar

- Under bil- och GC-bron simmar man inte. Webben låter simmaren passera under dem.
- Vid två bitar i den inre kurvan vid x ≈ 131–136 finns ingen torr utgång rakt över på ena stranden. Simmaren hålls då
  vid vattenkanten. Webben letar runt plasket och räddar efter `SWIM.rescueAfter`.
- Spelprovet använde basens export med `site.riverSwim` beräknat av samma webbexportfunktion. `check-export.mjs` säger
  INVALID för basens export (v1 saknar `chain`) och för den lappade filen (SHA-256). En full export behövs vid integrationen.
