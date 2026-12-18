"""#2939: a fed mallard's quack from src/audio.js sfx.quack (#2202), baked into one mono wave per sex.

sfx.quack(pos, female) plays src/ducklife.js duckCall(female) at out(pos, gain, DUCK_LIFE.sound.ref): `notes` sawtooth glides
(`from` -> `to`, each 4 % lower than the last, `gap` s apart, `dur` long, gain 0.22 x max(0.2, 1 - decay i)) and with each a
band-pass breath at `hz` (q 2.5 for the duck, 1.1 for the drake, gain 0.45 / 0.6 x the note's, attack 0.018 s). The
recipe comes from measurements.json site.riverDucks.feed.quack (export: tools/unreal-engine/river-duck-day.mjs).
Built with lift_audio.py's noise and pony_audio.py's band-limited sawtooth. Not baked: the master gain, the room send and
the panner (the Effects class and the storage attenuation, as the pony's whinny). The web's voice budget (two duck voices)
is the Blueprint's quack cooldown here.

#2943: the same quack for the baked calls, and sfx.duckWings(pos, water) for the take-off and its landing: a sine whistle
`whistle` -> `whistleEnd` Hz over `dur` s (gain 0.1), `beats` band-pass beats at 1600 Hz (q 0.7, 0.12 s, gain 0.4,
attack 0.018) `gap` s apart and on water a low-pass splash at `splash` Hz (0.25 s, gain 0.65, attack 0.012), all x
`gain` (DUCK_LIFE.sound.wingGain); one wave on water, one ashore. The recipe is measurements.json site.riverDucks.wings.
"""
import hashlib
import json
from pathlib import Path

from lift_audio import Mix, write
from pony_audio import saw

FOLDER = "/Game/Lunden/Generated/RiverDucks/Audio"
SPEC_TAG = "Lunden.DuckAudioSpec"
SOURCE = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def bake(quack, female):
    """The float samples (-1..1) of sfx.quack for one sex, out()'s gain included."""
    c = quack["female" if female else "male"]
    gain = quack["femaleGain" if female else "maleGain"]
    m = Mix((c["notes"] - 1) * c["gap"] + c["dur"] + 0.05, 2939 + int(female))
    for i in range(c["notes"]):
        t, g = i * c["gap"], max(0.2, 1 - c["decay"] * i)
        saw(m, t, c["dur"], c["from"] * (1 - 0.04 * i), c["to"] * (1 - 0.04 * i), 0.22 * g)
        m.noise(t, c["dur"], "bandpass", c["hz"], 2.5 if female else 1.1, (0.45 if female else 0.6) * g, attack=0.018)
    return [v * gain for v in m.out]


def bake_wings(wings, water):
    """The float samples of sfx.duckWings, out()'s gain included (#2943)."""
    m = Mix(wings["dur"] + 0.05, 2943 + int(water))
    m.tone(0, wings["dur"], wings["whistle"], wings["whistleEnd"], 0.1)
    for i in range(wings["beats"]):
        m.noise(i * wings["gap"], 0.12, "bandpass", 1600, 0.7, 0.4, attack=0.018)
    if water:
        m.noise(0, 0.25, "lowpass", wings["splash"], 1.0, 0.65, attack=0.012)
    return [v * wings["gain"] for v in m.out]


def build(project, quack, wings=None):
    """{True: the duck's SoundWave, False: the drake's, "wings": {True: on water, False: ashore}} (Effects class,
    storage attenuation)."""
    import unreal as u
    from tap_audio import EFFECTS
    import storage_audio

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenDuckAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    jobs = [(female, "SW_LundenDuckQuack" + ("Female" if female else "Male"), quack, lambda f=female: bake(quack, f))
            for female in (True, False)]
    if wings:
        jobs += [(("wings", water), "SW_LundenDuckWings" + ("Water" if water else "Land"), wings,
                  lambda w=water: bake_wings(wings, w)) for water in (True, False)]
    for key, name, recipe, samples in jobs:
        path = FOLDER + "/" + name
        spec = hashlib.sha256((SOURCE + json.dumps(recipe, sort_keys=True) + str(key)).encode()).hexdigest()
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, samples())
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds[key] = sound
    return sounds
