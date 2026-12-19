"""#3007: the basketball's sounds of src/audio.js, baked into mono waves for BP_LundenBasketball (build_basketball.py).

sfx.bounce(pos, k): a sine 150 -> 75 Hz over 0.14 s at 0.4 k and low-passed noise (700 Hz) over 0.04 s at 0.3 k (attack 1 ms);
out(pos, 0.9). Baked at k = 1: the ball plays it at volume k (none under 0.05), as the web's gains are linear in k.
sfx.swish(pos): band-passed noise (2600 Hz, Q 0.7) over 0.35 s at 0.3 (attack 40 ms) and high-passed noise (4000 Hz) from 50 ms
over 0.25 s at 0.12 (attack 30 ms); out(pos, 0.9).
The shot (Basketball.onUse plays sfx.nerf) is nerf_audio.nerf. Not baked: the master gain and the panner (the ball plays them at its
place with the web's inverse distance model). basket-contract.json carries the web bodies' hashes; build_basketball.py refuses to
build when they differ from TRANSCRIBED.
"""
from lift_audio import Mix, write  # noqa: F401 (write is re-exported for the builder)
import nerf_audio

TRANSCRIBED = {"bounce": "52f716ba1e1354b604c48a73245be6135bd35bfa6188f22299aaa553d449e3b9",
               "swish": "8100ea28ef96611e5de2ec7da3e5a87408b0b45d94940200748e8959e457e985",
               "nerf": "d188bb8f875737667784c5302350d4bc16ae1cde5dc02a3ec33cafba43da7699"}


def bounce():
    m = Mix(0.2, 3007)
    m.tone(0, 0.14, 150, 75, 0.4)
    m.noise(0, 0.04, "lowpass", 700, 1.0, 0.3, attack=0.001)
    return [v * 0.9 for v in m.out]


def swish():
    m = Mix(0.36, 3008)
    m.noise(0, 0.35, "bandpass", 2600, 0.7, 0.3, attack=0.04)
    m.noise(0.05, 0.25, "highpass", 4000, 1.0, 0.12, attack=0.03)
    return [v * 0.9 for v in m.out]


BAKED = (("Bounce", bounce), ("Swish", swish), ("Shot", nerf_audio.nerf))
