# #3044: the slide's timber and other players on the slide (Unreal)

Web: `src/courtyard.js` (`woodGrain`, `grain`), `src/slidemovement.js`, `src/ghosts.js`. Windows build: UE 5.8.4 editor PIE
(`-WithRhi -FixedFps 20`), stock `/Game/Lunden/Maps/L_Lunden`, 14:00 on 15 June, clear. Import from the "Unreal export"
artifact of `f97a5eeab` (the courtyard timber's grain map in `gard.glb`).

## Pictures (web left, Unreal right)

| | Web | Unreal |
|---|---|---|
| The timber beside the ladder (grain on the ladder, posts and deck) | ![](web-slide-wood.jpg) | ![](unreal-slide-wood.jpg) |
| Another player on the deck (the ride's 1.8 s) | ![](web-sees-rider-deck.jpg) | ![](unreal-sees-web-deck.jpg) |
| Another player in the chute (2.2 s) | ![](web-sees-rider-chute.jpg) | ![](unreal-sees-web-chute.jpg) |

Before: the plain brown ladder and deck in [#2708's picture](https://github.com/solwation/lunden-3d-apartment/blob/b9819a4c4/docs/verification/2708/unreal-ladder.jpg).
The web pictures come from `tools/unreal-engine/tests/peer-slide-web.cjs` (the page's own `Ghosts.message`, the same rows
and camera places), [`web-peer-slide.json`](web-peer-slide.json).

## Checks

- `tests/test_peer_slide.py` (PIE), [`unreal-peer-slide.json`](unreal-peer-slide.json):
  - deck and chute: the other player's figure stands at the last row's feet (0.0 and 0.01 cm) and is shown;
  - our own ride: `LocalFrame` sends the pawn's feet in each of 70 frames, up to 105 cm (deck 100 cm).
- `tests/test_slide_ride.py` (PIE): the #2708 checks again (eye within 0.97 cm of the web's `slideSample`, phases, exit,
  cancel, blocked line), plus a 30 cm box between the feet and the ladder's foot that blocks the start (`ClearPath`), and
  the start once the box is gone.
- `node tools/unreal-engine/slide-contract.mjs --check` and `slide-contract.test.mjs`; `graph-literals.test.mjs`.
- `sync-import.ps1 -ExportFrom` (the CI artifact): the import (`gard` with the grain map on M_Default's frost copy
  `M_LundenGltfFrostWood`) and the builders through `build_picnic` passed. The run was stopped by its own 90-minute
  shell limit in `build_changelog_note`. The last three builders and `build_rest_exit.py` then ran on their own (exit 0).
  `-ChecksOnly` stopped at its first check, `build_rest_exit.py --check` ("Stock BPC_LundenRest is missing its current
  standing-location graph"). That component is versioned and read-only outside a full sync, and this work does not
  touch it.

## Differences

- The other player's pose: the web's ghost does not know the slide as ground (`player.groundAt`), so it shows its jump
  and fall pose on the deck and in the chute. Unreal's peer jump keeps a figure held over the ground standing. This is
  a documented deviation, and a seated pose for both versions is noted in #3097.
- The web's name tag reads "Anonym" because the injected rows carry no name the web shows. Unreal's reads "Åkare". This
  comes from the test, not the game.
- `life.interrupt` is not ported: the web's chore runner (G13) is not in Unreal.
