# Hedge colour and Entrance A sign in the saved Windows map (#2411)

The diffuse world lighting in #2424 brings the hedge and sign inside all three
original acceptance ranges, with the direct sun specular setting from #2391.
The actual map was reloaded from `e9b3bb2ffe6d4447ba4437753b9dd3c35899a03e`
in stock Windows UE 5.8.4 with D3D12/SM6. Both locked cameras use June 21, 2026,
14:00, clear weather, game exposure and lamps off. The verification used the
established in-memory Nanite fallback and conventional shadows.

| Metric | Windows / web | Required |
| --- | ---: | ---: |
| Patio hedge red / blue | 1.0979 | 0.85–1.15 |
| Patio hedge saturation | 1.0344 | 0.85–1.15 |
| Entrance A sign linear luminance | 1.2232 | 0.80–1.25 |

The [original measurement contract](../measurement-contract.json) and its
[hedge](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2411/web-patio-lawn.jpg) and [sign](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2411/web-entrance-a.jpg) reference
frames are unchanged. The stock commandlet, runner and supervisor exited
0/0/0. For each view the two frames, 24 and 192, are byte-identical.
The normal Chromium crop tool decoded the images and measured the fixed
regions. The active material/texture pairs were read from the loaded
components, including the sRGB texture flag. All 5,545 tracked inputs and
generated artifacts checked in the Windows copy retained their hashes.
All 259 authored packages remained read-only.

Whole-image review records the existing hedge pattern (#2461), distant
brick appearance (#2428), lawn and tree shading (#2437), paving dots
(#2497), and light edges at distant windows (#2498). The last two also
appear in this Windows image test. These are visual observations from the
locked capture and do not establish which render setting produced them.

[Capture](capture.json) · [Material and lighting state](saved-state.json) ·
[Crop measurements](crop-stats.json) · [Acceptance score](score.json) ·
[File guard](file-guard.json)

![Hedge in the saved Windows map](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2411/windows-saved-map/unreal-patio-lawn.png)

![Entrance A sign in the saved Windows map](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2411/windows-saved-map/unreal-entrance-a.png)
