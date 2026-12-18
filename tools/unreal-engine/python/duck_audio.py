"""#2939: a fed mallard's quack from src/audio.js sfx.quack (#2202), baked into one mono wave per sex.

sfx.quack(pos, female) plays src/ducklife.js duckCall(female) at out(pos, gain, DUCK_LIFE.sound.ref): `notes` sawtooth glides
(`from` -> `to`, each 4 % lower than the last, `gap` s apart, `dur` long, gain 0.22 x max(0.2, 1 - decay i)) and with each a
band-pass breath at `hz` (q 2.5 for the duck, 1.1 for the drake, gain 0.45 / 0.6 x the note's, attack 0.018 s). The
recipe comes from measurements.json site.riverDucks.feed.quack (export: tools/unreal-engine/river-duck-day.mjs).
Built with lift_audio.py's noise and pony_audio.py's band-limited sawtooth. Not baked: the master gain, the room send and
the panner (the Effects class and the storage attenuation, as the pony's whinny). The web's voice budget (two duck voices)
is the Blueprint's quack cooldown here.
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


def build(project, quack):
    """{True: the duck's SoundWave, False: the drake's} (Effects class, storage attenuation)."""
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
    for female in (True, False):
        name = "SW_LundenDuckQuack" + ("Female" if female else "Male")
        path = FOLDER + "/" + name
        spec = hashlib.sha256((SOURCE + json.dumps(quack, sort_keys=True) + str(female)).encode()).hexdigest()
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(quack, female))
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
        sounds[female] = sound
    return sounds
