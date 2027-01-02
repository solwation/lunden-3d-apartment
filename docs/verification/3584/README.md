# Foundry v0.40.3 and the player pose (#3584)

The previous pin was v0.40.0 (99f2fda51d359146ded6cc948edb8f5638d88370).
[Release v0.40.3](https://github.com/solwation/realism-foundry-3d/releases/tag/v0.40.3)
points to 45918b128ba1d39a341435960d695c46355878c1 on Foundry main.
The release manifest lists only `people` as newer among the installed modules.
The two interim releases changed Studio. The sync tool, MIT license and
provenance file are unchanged. Of the installed files, only `live-pose.js`
changed. Its new optional controls let a standing figure move its hips for a
grip and limit wrist bend ([Foundry #369](https://github.com/solwation/realism-foundry-3d/issues/369)).

Lunden supplies its own grips and joint targets. The adapter in
`src/avatarhuman.js` uses `followPose` from `tools/foundry-people-entry.js`.
That entry point does not import `live-pose.js`. The latter grew from 36,920
to 41,041 bytes in the offline snapshot. The browser bundle is unchanged
at 2,006,687 bytes (SHA-256 `3cd76534f442affc332ebfc4736e869f588f64b95134bcad57cf931b613a42ea`).
No new geometry, requests, pose controls or fallback rules reach the player.
The public project does not install this module.

From the clean host checkout, with Node 24 and the reviewed Foundry tag
in `$FOUNDRY`, run the first two commands before and after the update.
The old pin returns 3 on the version check. Use the same tool for the update.

```sh
node "$FOUNDRY/tools/sync.js" verify "$PWD"
node "$FOUNDRY/tools/sync.js" check "$PWD" v0.40.3
node "$FOUNDRY/tools/sync.js" update "$PWD" v0.40.3
node tools/foundry-parameters.mjs "$FOUNDRY"
node tools/foundry-parameters.mjs "$FOUNDRY" --check
bash tools/build-people.sh --check
node --test tools/avatarhuman3440.test.mjs tools/foundry-only.test.mjs
node --test tools/piececonfig.test.mjs
node tools/unreal-engine/avatar-person.mjs
node --max-old-space-size=6500 tools/unreal-engine/avatar-person-pieces.mjs
```

The initial Windows export check flagged the previous release number.
After regenerating both JSON files, substituting v0.40.3 for v0.40.0 in the
release field of the two files at 79630e9f5 gives byte-identical results.
That includes all 159 pieces (at most 9,276 triangles each). The automated
tests above passed (16 figure and dependency tests, 7 piece tests).
Windows itself was not run.

## Hands and phone

Serve the checkout on port 8534 with Three.js r170 in `node_modules/three`.
Run `node tools/avatarhuman3440browser.cjs http://127.0.0.1:8534 OUT hold,phone desktop,phone`
with Playwright available as in `tools/browsertest.sh`. Chromium on Linux with
SwiftShader, including a touch viewport with the low-memory option. No physical
phone. The left column uses a cylindrical grip and the right holds a phone.
Rows 1 and 3 use the local fallback, rows 2 and 4 the default Foundry figure.
The same game bundle runs on both pins. These are comparisons of the two figure
paths at the new pin. The handset is mostly hidden by the shared hand from this angle.

| View | Fallback triangles and draws | Foundry triangles and draws |
| --- | ---: | ---: |
| Desktop, grip | 19,706 / 5 | 41,632 / 14 |
| Desktop, phone | 19,706 / 5 | 41,906 / 14 |
| Low memory, grip | 13,774 / 5 | 6,955 / 2 |
| Low memory, phone | 13,774 / 5 | 7,229 / 2 |

![Desktop poses](poses-desktop.jpg)
![Low memory poses](poses-phone.jpg)

## Editor

`node tools/avatarhuman3440game.cjs http://127.0.0.1:8534 OUT editor` passed
with both the fallback and the shared figure. The shared adult stayed on the
Foundry path for the hat and braid choices and after changing to a child.
The editor fetched the people bundle only when the shared figure was in use.

![Adult in the editor](editor-foundry.jpg)
![Child in the editor](editor-foundry-barn.jpg)

## In the apartment

The phone run of `tools/avatarhuman3440game.cjs` passed in Chromium with
a 390 × 844 touch viewport. For this run a temporary copy selected only
the Foundry path and allowed 850 seconds for loading. The shared figure
was active in both views. The player view took 250 draws and 675,443
triangles for the scene. The mirror view took 328 draws and 1,202,659
triangles. The optional private todo file was absent.

![Player in the hall](phone-foundry-player.jpg)
![Mirror](phone-foundry-mirror.jpg)

The full pose sweep exceeded a 15-minute limit on this loaded Linux machine.
The desktop apartment run timed out during loading with the fallback.
The Foundry-only desktop retry exceeded the 20-minute overall limit.
The desktop results above cover the targeted poses and editor only.
