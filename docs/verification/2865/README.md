# #2865: the put-down ghost's outline, the ghost at a home or store slot, walkable roofs

Design: [Unreal docs, putting down outdoors, the turn and the ghost](../../development/unreal.md) (`hand_place.py`).
Unreal Editor 5.8.4, Windows (solwation-w11), Play In Editor on `L_Lunden` in an import-only checkout (the official
export of this revision's parent, `BP_LundenFruit` rebuilt), `M_LundenPlaceGhost` and `BPC_LundenHand` rebuilt.

## Checks

| Check | Result |
|---|---|
| `build_hand.py --reuse-art` (after the ghost material) | `LUNDEN_HAND_OK`; the dependants compile again (`LUNDEN_BLUEPRINTS_CHECKED`) |
| `test_place` (`-WithRhi`) | 23 of 23 steps, [result](place-result.json): #2623's 20 and the new roof (OnRoof 1e-5 on `L-loftgang`, MinUp 0.8192 on the grass and above the roof's range, a place with the ghost on the roof) and home steps (the ghost at the remote's home on the coffee table, within 0.5 cm and 0.5°, and E puts it back there) |
| web reference | [`web2865.cjs`](web2865.cjs) (`tools/browsertest.sh node web2865.cjs <repo> <url> <out>`), [result](web-2865.json): the ghost on the grass and, looking at the home, `focused === remote.backTarget` with the ghost at `homeMatrix` |

## Pictures

[`web-vs-unreal.jpg`](web-vs-unreal.jpg): the ghost on the grass (web / Unreal) and zoomed, the ghost at the remote's home
on the coffee table (web / the game's own Unreal frame) and zoomed, and the ghost on Hus L's loftgång (Unreal).

Deviations: the web draws the ghost's crease edges as lines (`ghostOutlineMat`); Unreal's translucent ghost has no mesh
edges and shows the outline as a Fresnel rim towards the silhouette, so the inner lines (the buttons) are missing (a
polish line in #3096). The black remote standing mid-frame in the scene-capture pictures is the capture's view of the
held remote; the game's own frame (the home row) has none. The touch ⟳ button is not applicable: Unreal has no touch
controls (R and the pad's RB turn).
