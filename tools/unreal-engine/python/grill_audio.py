"""#2873: the kettle grills' sounds from src/audio.js, baked into mono waves for BP_LundenGrill (build_grill.py).

src/grill.js plays them at the kettle's top (Grill.where):
  * sfx.ignite (out 1) when it is lit (Grill.set(true)): a low-passed whoomp (500 Hz, 0.7 s, attack 0.08) and a 70 -> 45 Hz
    sine (0.4 s, 0.3).
  * sfx.fire (out 0.9) while it burns: the noise through a 380 Hz band-pass (Q 0.6) at 0.22, ramped in over 1.5 s and out
    over 1.5 s when it goes out. Baked as a seamless loop (FIRE_SECONDS); the grill fades it in and out.
  * sfx.crackle (out 0.9) every 0.15 + 0.45 x random s while it burns (Grill.update): 1 + floor(4 x random) pops of
    high-passed noise (1500 + 2500 x random Hz, 6-18 ms, 0.25 + 0.35 x random), each within 0.12 s.
  * sfx.lid(at, false) (out 0.8) when it goes out (Grill.set(false)): the clack 0.4 s later, a 1800 Hz high-passed tick
    (0.04 s, 0.35) and a 900 -> 600 Hz tone (0.06 s, 0.14).

Not baked: the master gain, the room send and the panner, which the project's Effects class and the storage attenuation
(inverse within 1.2 m, rolloff 1.2: the web's out()) do in Unreal. The web draws fresh noise and fresh random pops for each
crackle; Unreal plays one of CRACKLES fixed draws (seeded), picked at random, so their statistics match.
"""
import hashlib
import math
from pathlib import Path
import random

from lift_audio import Mix, SAMPLE_RATE, biquad, write

FOLDER = "/Game/Lunden/Generated/Outdoor/GrillAudio"
SPEC_TAG = "Lunden.GrillAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
FIRE_SECONDS = 3.0      # the roar's loop length (noise: any length loops once cross-faded)
FIRE_FADE_IN = 1.5      # s, sfx.fire's linear ramp to 0.22
FIRE_FADE_OUT = 1.5     # s, its stop()
CRACKLE_MIN = 0.15      # s, src/grill.js update: crackleT = 0.15 + random x 0.45
CRACKLE_SPAN = 0.45
CRACKLES = 6            # baked draws of sfx.crackle
EFFECTS = ("Ignite", "Fire", "Lid") + tuple(f"Crackle{i}" for i in range(CRACKLES))


def fire():
    """sfx.fire at full level (after its ramp), out()'s 0.9 included; the last 80 ms cross-faded into the start."""
    fade = round(0.08 * SAMPLE_RATE)
    n = round(FIRE_SECONDS * SAMPLE_RATE)
    rng = random.Random(2873)
    white = [rng.uniform(-1, 1) for _ in range(n + fade)]
    raw = [v * 0.22 * 0.9 for v in biquad(white, "bandpass", 380, 0.6)]
    out = raw[:n]
    for i in range(fade):  # the tail past n blends into the head, so the loop point carries no step
        k = i / fade
        out[i] = raw[i] * k + raw[n + i] * (1 - k)
    return out


def bake(effect):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Ignite":  # sfx.ignite at out 1
        m = Mix(0.72, 2873)
        m.noise(0, 0.7, "lowpass", 500, gain=0.5, attack=0.08)
        m.tone(0, 0.4, 70, 45, 0.3)
        return m.out
    if effect == "Fire":
        return fire()
    if effect == "Lid":  # sfx.lid(p, false) at out 0.8: the clack lands 0.4 s after the call
        m = Mix(0.48, 2874)
        m.noise(0.4, 0.04, "highpass", 1800, gain=0.35)
        m.tone(0.4, 0.06, 900, 600, 0.14)
        return [v * 0.8 for v in m.out]
    if effect.startswith("Crackle"):  # sfx.crackle at out 0.9
        m = Mix(0.14, 2880 + int(effect[7:]))
        for _ in range(1 + math.floor(m.rng.random() * 4)):
            m.noise(m.rng.random() * 0.12, 0.006 + m.rng.random() * 0.012, "highpass", 1500 + m.rng.random() * 2500,
                    gain=0.25 + m.rng.random() * 0.35, attack=0.001)
        return [v * 0.9 for v in m.out]
    raise ValueError(effect)


_BUILT = {}


def build(project):
    """The waves as SoundWave assets (Effects class, storage attenuation); returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    if _BUILT:
        return _BUILT
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenGrillAudio"
    staging.mkdir(parents=True, exist_ok=True)
    for effect in EFFECTS:
        name = "SW_LundenGrill" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            wav = staging / (name + ".wav")
            write(wav, bake(effect))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", effect == "Fire")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        _BUILT[effect] = sound
    return _BUILT
