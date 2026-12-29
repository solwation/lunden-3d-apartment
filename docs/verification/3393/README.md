# Published web acceptance for Windows comparison (#3393, #2327)

The [published client](https://solwation.github.io/lunden-3d-apartment/?splash&cloud=&mp=0&time=12&month=7&freeze&weather=clear)
runs from GitHub Pages with the shared world and multiplayer off. The link keeps the
welcome screen and fixes the scene to a clear July noon. Each test uses a newly created
local Chromium profile, with no account, imported save or shared player state.

## Results from 29 December 2026

GitHub Pages served [a21138a](https://github.com/solwation/lunden-3d-apartment/commit/a21138ab985824fa7999a7736ff7afbbe8077141),
content `2ac7d1fddd9e`, built 05:40:19 UTC. Each visit checked the loaded modules against
the live version manifest. The test used Linux Chromium 156.0.8078.4 with SwiftShader,
a Chrome 145 user agent and low graphics. Images are captured at CSS resolution.

- **Touch** (852 × 393 landscape, DPR 3, Android 14 user agent). A joystick drag moved
  the player 2.16 m to z −9.84. A right-side swipe changed yaw to 2.91659 radians.
  The panel counted two steps and rounded the distance to 2 m. The master signal peaked
  at 0.06048 during movement. Both speaker taps changed the mute state and button label.
  [Measurements](mobile.json).
- **Desktop** (1024 × 576, DPR 1). Holding W moved the player 1.68 m to z −10.32.
  With the pointer locked, the mouse changed yaw to 2.43569 radians and pitch to
  0.24363 radians. The panel counted two steps and rounded the distance to 2 m.
  The master signal peaked at 0.06685. Both M presses changed the mute state and
  button label. [Measurements](desktop.json).

**Restart passed in both profiles.** After exiting Chromium and launching it again,
each profile restored its own position, yaw, pitch, two steps and low graphics exactly.
Neither profile reported an uncaught page error. The WebGL context was active at
all measured checkpoints. The walking distance and turn depend on frame timing, so compare the saved
and restored views within each profile.

The entrance starts at the same position and angle in both profiles. The green doors,
curved brick stairwell and hedge line up. The wider phone view shows more of the street
and the on-screen joystick. Several windows that show recesses or details on desktop
appear as plain blue panes on the phone.

| Checkpoint | Desktop | Touch |
| --- | --- | --- |
| Quality selection | [Welcome](desktop-welcome.jpg) | [Welcome](mobile-welcome.jpg) |
| Initial view | [Entrance](desktop-start.jpg) | [Entrance](mobile-start.jpg) |
| After walking and turning | [Facade](desktop-walk.jpg) | [Facade](mobile-walk.jpg) |
| Statistics | [Step count](desktop-stats.jpg) | [Step count](mobile-stats.jpg) |
| After relaunch | [Saved view](desktop-restored.jpg) | [Saved view](mobile-restored.jpg) |

**Historical observation [#3394](https://github.com/solwation/lunden-3d-apartment/issues/3394)**.
On desktop, [K alone](desktop-map.jpg) shows a legible floor plan. Holding Tab or
tapping the statistics icon on mobile opens the panel. In both profiles the map canvas
has painted pixels, but the statistics panel covers its centre
with a 94% opaque background at z-index 30. The map is unreadable in this state.
Check the screenshots as well as the layer order. The map ignores pointer events
in this build, so the recorded centre hit alone cannot prove visibility.

The user subsequently requested removal of the map in
[#3400](https://github.com/solwation/lunden-3d-apartment/issues/3400).
The repeatable route below now checks just the statistics. The saved JSON and
screenshots retain the additional observations from a21138a.

The simulated phone uses Chromium's mobile layout and touch events. This leaves real
touch ergonomics, browser chrome, hardware GPU limits, frame rate, heat, audio output
and iOS Safari untested. Missing emoji in the statistics screenshots reflect the test
environment's available fonts. No installed version, update or shared session was tested.

## Repeat the route

1. Open the link in a clean profile. Select **Låg**, choose **Spela online** and skip the
   optional name. Use **Mus & tangentbord** on desktop or **Börja** on the phone.
   If prompted, click the game view once to give it mouse control.
2. Capture the entrance from the initial position, looking at House L. In web plan metres
   this is x 2.875, z −12, yaw 180°, pitch 8°. Check the front door, brickwork, windows,
   ground contact and overlays at the same aspect ratio.
3. Walk straight towards the facade for at least 1.6 m with W or by dragging the left
   stick upwards. Stop, mute and unmute with M or the speaker button. Turn with the
   mouse or a horizontal swipe on the right. Check movement, footstep count and view.
4. Hold Tab or tap the statistics button. Read the step counter.
   Release Tab or close the panel. Record the player position and direction.
5. Leave the page and quit the browser. Relaunch the same profile and open the same
   link from scratch. Check that the selected quality, position, direction and steps
   survived without a previous tab. Repeat with a separate profile on the other layout.

For the installed Windows comparison in #2327, record the signed build, revision and
graphics settings. Use a disposable save and the equivalent native actions at each
checkpoint. Match scene time, camera and crop where available. Record differences in
lighting, visible geometry, audio, control response and restored state. Use the same
Windows save across the update test. The shared session needs a separate coordinated
run in both directions.

## Automation

Run from the repository root with Playwright available via `PLAYWRIGHT_MODULE` or Node
module resolution. Each command launches full Chromium twice. Use an empty output folder.

```sh
tools/browsertest.sh node tools/publishedwebtest.cjs desktop /tmp/lunden-web-check
tools/browsertest.sh node tools/publishedwebtest.cjs mobile /tmp/lunden-web-check
```

The test allows only GETs to the public site and the Three r170 CDN, excludes music
requests, blocks service workers and closes WebSockets. The pages run the production
simulation and render loop. The probe reads the app's camera, statistics and renderer,
and connects an analyser to the existing Web Audio master gain. It samples signal peaks
during the walk and checks mute state and the HUD label on each toggle.
Gain snapshots can fall within the fade and do not establish settled silence. The
measurement combines all active game sounds and does not isolate footsteps or test
speaker playback.
