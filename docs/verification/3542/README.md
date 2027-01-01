# #3542: our own body and trained arms are Foundry's person

Made with `tools/avatarhuman3542browser.cjs` in the running game. In every pair the local figure is above and Foundry's person below.

- `own-body-desktop.jpg`, `own-body-phone.jpg`: looking down, standing, walking, running and crouching in seven sets of clothes.
- `rest.jpg`: in the armchair, on the chaise and in bed (in bed the local figure stays, its thighs fit under the duvet).
- `arms-desktop.jpg`, `arms-phone.jpg`: each figure untrained and fully trained.

Own body on a computer: 23 400–36 500 triangles in 9–16 draw calls. On a phone: 6 900–12 700 in 2. The software renderer's times say nothing useful.
Following the pose costs under 1 ms, with a skirt about 5 ms of processor time each time it is laid, so seen from above it is laid at most 20 times a second.
