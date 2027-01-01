# Standard glTF translucency in Unreal (#2459)

The shared forward master draws the standard lit alpha-blended glTF instances. Bestå crystal, the small
entrance-door pane and the frosted shower glass share it with the patio pint glasses. The patio beer keeps
its intentional opaque override. [The import rule](../../development/unreal.md#surface-materials-2282)
describes the scope.

## Comparison

Unreal Engine 5.8.4 on Windows 11, D3D12/SM6, Nanite and virtual shadow maps enabled. The native PNGs are
1440 × 810 screenshots of the actual Play In Editor game viewport, from the composed map after a full
import. The sky and the game's seasonal component both use 2026-06-21 at 14:00, with clear weather.
Interior views switch on the lamps. The patio view uses daylight. The web camera uses the same pose,
field of view and calendar date. Each colour comparison uses the pixels in a fixed region where hiding
the web glass changes at least one sRGB channel by five levels. The exact rectangles and pixel counts
are in [colour measurements](colours.json). The volume controls temporarily change the master in memory
to the older lighting mode with the same scene and input parameters. The forward frames use the saved
materials directly.

The initial SceneCapture2D runs and the actual game viewport disagreed strongly at the same camera and
material bindings. [Capture comparison](capture-comparison.json) gives their RGB values and the hidden-glass
controls. Use the actual game viewport to qualify this change.

| View | Web mask pixels | Volume control, R / G / B | Saved forward master, R / G / B |
|---|---:|---|---|
| Bestå crystal | 5,239 | -0.8% / -3.0% / -5.9% | +0.2% / -3.0% / -7.4% |
| Entrance pane | 5,232 | -10.1% / -12.8% / -17.1% | +0.9% / -4.2% / -10.8% |
| Frosted shower glass | 47,850 | +11.9% / +6.4% / -1.5% | +7.2% / +1.6% / -7.1% |

Bestå and the shower glass meet the 10% allowance in all channels. The entrance pane's blue remains about
10.8% below the web, compared with about 17.1% below using the previous lighting mode in the same game
viewport. The scene shown through the pane also differs. With the glass hidden in both renderers, the same
respective masks have different backgrounds. The result uses one lighting rule and records the residual.

## Indirect lighting and the patio

The frosted pane also becomes dark in the game viewport when direct lighting is disabled. Its mean drops
from about 198 / 189 / 170 to 71 / 72 / 69 sRGB. With its glass hidden and direct light disabled, the same
pixels are still about 181 / 182 / 178. Toggling Lumen's translucency volume changes the glass contribution
by less than 0.04 sRGB levels per channel with direct lighting either enabled or disabled, after subtracting
the hidden-glass control. This records the small contribution of that volume in the tested configuration. The natural-light check continues in [#2577](https://github.com/solwation/lunden-3d-apartment/issues/2577).
With normal lighting the game result remains much brighter than the earlier diagnostic SceneCapture2D.

The seasonal June game view contains both beers. The four glass parts use the shared master and the two
beer meshes use the intended opaque blend. On 594 interior beer pixels, the game is about 169 / 113 / 21
sRGB and the web is 167 / 126 / 58. Hiding only the glass changes red and green, while blue stays about 21.
The remaining beer colour difference is visible with the opaque control. It is tracked in [#2578](https://github.com/solwation/lunden-3d-apartment/issues/2578).
[Exact control measurements](lighting-controls.json).

## Images

| View | Web | Unreal game viewport |
|---|---|---|
| Bestå crystal | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/web-besta.png) | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/unreal-besta.png) |
| Entrance pane | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/web-entry-glass.png) | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/unreal-entry-glass.png) |
| Frosted shower glass | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/web-shower-glass.png) | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/unreal-shower-glass.png) |
| Patio pint glasses | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/web-patio.png) | [Full frame](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/unreal-patio.png) |

[Shower with direct light disabled](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/unreal-shower-direct-off.png) and
[the same shot with its glass hidden](https://github.com/solwation/lunden-3d-apartment/blob/d669125cabf4539c4b817454dbc6063c9192a467/docs/verification/2459/unreal-shower-direct-off-no-glass.png).
[Volume control for Bestå](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/0d2f7fc63910e93163d230e0b5f71f4246189979/docs/verification/2459/before/unreal-besta-volume.png),
[volume control for the entrance](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/0d2f7fc63910e93163d230e0b5f71f4246189979/docs/verification/2459/before/unreal-entry-glass-volume.png) and
[volume control for the shower](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/0d2f7fc63910e93163d230e0b5f71f4246189979/docs/verification/2459/before/unreal-shower-glass-volume.png).

## Checks

- The full Windows sync imports and reloads 14 zones, with 9,446 IDs and 49 saved instances on the shared master.
  The foyer fixture preserves all nine markers to 0.000 cm.
- The standalone material coverage suite reports the same lunden_tap_splash unlit-label error on the base and
  changed sources (#2561). The patio glass per-key entry disappears and the one intentional opaque beer rule remains.
- The game-viewport automation passed all 18 frames. It verified the installed master in the game world,
  all seven textured double-sided materials kept their textures, and all 5,557 protected input files matched
  byte for byte before and after the run. [Native receipt](saved-view-receipt.json).
