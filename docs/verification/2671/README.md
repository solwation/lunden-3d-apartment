# Avatar gaze, expressions and weather reactions in Unreal (#2671)

Windows Unreal Engine 5.8.4-58902052, D3D12 (`run-tests.ps1 -WithRhi`), Play in Editor on `L_Lunden` in a checkout
without the imported world. The web reference is the same branch's `tools/unreal-engine/avatar-gaze-weather.html`
(Chrome on Windows), captured with `capture-avatar-gaze-weather.cjs`.

`test_avatar_gaze_weather.py` passed ([result](unreal-test-result.json)):

- Unit parity with the web reference vectors in `avatar-life.json`: gaze solve, blink curve, sunglasses suppression,
  expressions (smile, surprise, grimace, flinch), talking mouth, wet/snow rates, the automatic coat (pieces and the coat
  colour of the top's palette entry, kept 2 s indoors, off after 4 s) and the 30 s run's heat, flush and sheen.
- PIE: one look code (`012340100177m6`, automatic coat) on the hall mirror figure, the first-person body and a peer
  spawned by the production receiver (`BPC_LundenNetworkPeers.ApplyPeers`). A chat line through `TalkPeer` opens the
  peer's mouth while it looks at the player. Outdoors at the start spot under the shared `BP_LundenSky` (snow, -6 °C), all
  three figures put the coat on, gather the same snow (0.032) and the peer exhales cold breath.

The test checkout has no imported world: the test adds two floor slabs (hall mirror view and start spot) and a
`BP_LundenSky`, which normally lives in the generated `Level_lighting`.

| | Web | Unreal |
|---|---|---|
| Gaze and smile | ![](web-gaze-smile.png) | ![](unreal-gaze-smile.png) |
| Talking, surprise | ![](web-talk-surprise.png) | ![](unreal-talk-surprise.png) |
| Blink and exertion flush | ![](web-blink-flush.png) | ![](unreal-blink-flush.png) |
| Rain, wet jacket | ![](web-rain-jacket.png) | ![](unreal-rain-jacket.png) |
| Snow, coat and cold breath | ![](web-snow-coat-breath.png) | ![](unreal-snow-coat-breath.png) |

Known differences in these pictures: the Unreal captures frame the figure closer and under a sky and sun instead of the
web page's flat background. The skin is paler and the exertion flush weaker than on the web. The hairline shows a dark
edge, and the nostrils are darker. The cold breath puff is hard to see in the snow picture.
