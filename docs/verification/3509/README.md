# First-person torso and the hall mirror (#3509)

Chromium, SwiftShader, Three.js r170. The isolated browser scene used the real
`buildHallWall()`, `Ghosts`, `showStandBody()` and `updateReflections()` with the
Nissedal reflector, neutral floor, walls and light. The full apartment took
longer than the five-minute browser slot. No physical phone or Windows run.

At (1.05, 0, 1.115) facing east with the 185 cm test figure, wait for
`avatar.ensurePortrait()` and draw the same pose twice at each downward angle.
Refresh the mirror first and then hold it. Each pair of 840 × 556 PNGs matched
byte for byte. The main draw used x = 0.85 m both times, 20 cm behind the eye.
Only one image of each pair is kept here.

- [16°](mirror-16.png) shows the whole reflection.
- [42°](mirror-42.png) shows a clear foreground while the mirror is in view.
- [68°](mirror-68.png) retains the shirt, legs and shoes in the direct view.

In a separate browser check with the same rig and a 50° downward view, the
collar no longer crossed the eye during the start of a 3.2 m/s indoor sprint.
The 4.8 m/s outdoor case also showed the stepping foot without the collar.
Run `node --test tools/{self2211test,avatarselfviewtest}.mjs` to check the bone
matrices, torso rotation, masks and rest path. On the old source the mirror
test failed because the main draw retained the mirror's bone matrices.
