# #2650: the other plants and the watering shared with the web

Windows 11, Unreal Engine 5.8.4, D3D12 (hidden `-RenderOffScreen`), `L_Lunden` in PIE with an isolated profile.
The base revision is 3718561c (main). The rebuilt `BPC_LundenWatering` is from this commit's `build_watering.py`, with spec
stamp `2b90ec7612830ee9` and the six-plant export below. No packaged Windows build was made.

## What changed

- `export-watering.js` adds the pot plants that furniture carries to `interaction.watering.plants`, with the web's
  `src/watering.js` ids. There are four in the l1007 export: `thing:yuccapalmen:sekretären`,
  `thing:blomkrukan:stringhyllan`, `thing:blomkrukan:byrån` and `thing:kaktusen:byrån`. The palm and the zamioculcas
  keep their rows. The export (`--zones l1007`, 2,884 ids) has the same node names and soil materials as before.
  `check-export.mjs --allow-missing` passed.
- `BPC_LundenWatering` makes those soils wet or dry again. It shares the list as the web's LifeParts `watering` part
  through the launcher's new `wat` row and `shared\tlx\twatering` command (`unreal/Launcher/SharedRoom.cs`).
- The window boards' pots are not exported. Their `sill:<i>:<k>` ids are kept and sent back unchanged.

## Checks

- `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Water`: 2/2 passed.
  - `SharedWateringUsesTheWebPartProtocol` checks the wire format: an ASCII-only `d`, the part rate, and the room's
    `lx a` welcome and broadcasts.
  - `WebAndWindowsShareTheWateredPlantsThroughTheLocalWorker` runs a private `cloudflare/dev.mjs` on a loopback port.
    The web player is `tools/unreal-engine/tests/watering-web-client.mjs`, using the web's own `LifeParts`. The test
    covers normal watering from the web, a late Windows connection, a Windows watering heard on the web (including
    the non-ASCII yucca id), a web reconnection, a Windows reconnection with a new welcome, and a later change.
  - The neighbouring thing, room and bridge tests (14 in all) passed. One unrelated test failed once and passed on
    the rerun: `LauncherAndWebPeerExchangeMovementAndResumeOneIdentityOnLocalWorker`, a local-Worker timing flake.
- `build_watering.py --check` passed: the asset matches the export and the script.
- `test_watering.py`: 31/31 checks passed in PIE (`unreal-result.json`). It covers #2342's 19 checks plus the shared
  steps:
  - The room's word replaces ours, keeps `sill:3:1` and dries the zamioculcas again.
  - The profile keeps the room's word.
  - An unchanged word is not answered.
  - Normal E waters the palm, which is told as the whole list.
  - Every pot plant in furniture gets wet soil.
  - A reconnection loads the room's word.
  - After an offline restart the zamioculcas and the cactus are wet with 760 ml in the can.

## Pictures (same camera on both)

The web pictures come from `web-shots.cjs`, using the web's `Watering.load`. The Unreal pictures come from
`test_watering.py`.

- `zamia-wet-web-unreal-restart.png`: the watered zamioculcas, web on the left and Unreal after the restart on the right.
- `web-zamia-dry-wet.png`: the web's darkening, dry then wet.
- `unreal-pothos-dry-wet.png`: Unreal's string-shelf pothos, dry then wet from the room's word. Its vertex-coloured
  soil darkens.
- `web-pothos-dry-wet.png`: the same pot on the web.
- `dresser-pot-web-unreal.png` and `yucca-web-unreal.png`: dry, web then Unreal. Neither pot's soil shows from above on
  either side.

## Visible differences

- Window-board pots: not in Unreal at all, since the export has none.
- Leaves perking up: on the web, watering also lifts and brightens the window pots' leaves. Unreal has no window pots.
- Can rack and pour: the can's rack (`wateringCanRack`) and the visible stream, tilt and pour sound are web-only.
- QR card: the web pictures show the "Skanna för mobil" card, a web-only overlay.
- Colour and lighting: the web's tones are a little warmer on the dresser and the parquet. Unreal's dresser top is
  greyer.
- Leaf edges: the web's zamioculcas leaves show light edges that Unreal's do not.
- Not verified: no web client in a real browser joined a room with a Windows game. The web side was the web's own
  `LifeParts` in Node. The PIE test fed the launcher's rows to the component, as #2616 does.
