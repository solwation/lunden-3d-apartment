"""#2888: the task's pling from src/audio.js, baked into a mono wave for BPC_LundenTasks (build_tasks.py).

sfx.pling(null, 1.2) (src/tasks.js triggerTaskComplete, when one of the player's own tasks is done): four sine tones at
880 x 1.2 x (1, 1.26, 1.5, 2) Hz, 50 ms apart, each 0.35 s with the web's exponential fall from 0.06, through out(null, 0.8).
#3055: the hidden fishing quest's completion (src/main.js fishQuest onDone) plays sfx.pling(null, 1.4): the same tones at
880 x 1.4 x (1, 1.26, 1.5, 2) Hz, baked as SW_LundenQuestPling.
The web plays it without a position (no panner), so the wave has no attenuation and BPC_LundenTasks plays it in 2D.
sfx.paper (src/main.js showTaskNote, the note read): four band-passed noise rustles 50 ms apart (+ up to 30 ms), each 70 ms
at 3000–5500 Hz, Q 0.8, 0.12, through out(pos, 0.7); BP_LundenTaskNote plays it at the note with the storage attenuation
(inverse within 1.2 m, as the web's out()). The web draws fresh noise and timing each time; Unreal plays one seeded draw.

Not baked: the master gain and the room send, which the project's Effects class does in Unreal.
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/Generated/Tasks/Audio"
NAME = "SW_LundenTaskPling"
PAPER = "SW_LundenTaskPaper"
QUEST = "SW_LundenQuestPling"  # #3055
SPEC_TAG = "Lunden.TaskAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
PITCH = 1.2  # src/tasks.js: sfx.pling?.(null, 1.2)
QUEST_PITCH = 1.4  # src/main.js fishQuest onDone: sfx.pling?.(null, 1.4)


def bake(pitch=PITCH):
    """sfx.pling at `pitch`, out()'s 0.8 included."""
    m = Mix(0.55, 2888)
    for i, k in enumerate((1, 1.26, 1.5, 2)):
        m.tone(i * 0.05, 0.35, 880 * pitch * k, gain=0.06)
    return [v * 0.8 for v in m.out]


def paper():
    """sfx.paper at out 0.7 (one seeded draw of its random rustles)."""
    m = Mix(0.3, 2889)
    for i in range(4):
        m.noise(i * 0.05 + m.rng.random() * 0.03, 0.07, "bandpass", 3000 + m.rng.random() * 2500, 0.8, 0.12)
    return [v * 0.7 for v in m.out]


def build(project, name=NAME):
    """One wave as a SoundWave asset (Effects class; the paper with the storage attenuation); returns it."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS

    assets = u.EditorAssetLibrary
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    path = FOLDER + "/" + name
    sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
        staging = project / "Saved" / "LundenTaskAudio"
        staging.mkdir(parents=True, exist_ok=True)
        wav = staging / (name + ".wav")
        write(wav, bake() if name == NAME else bake(QUEST_PITCH) if name == QUEST else paper())
        task = u.AssetImportTask()
        for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                     "automated": True, "replace_existing": True}.items():
            task.set_editor_property(k, v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        sound = assets.load_asset(path)
        if not isinstance(sound, u.SoundWave):
            raise RuntimeError(f"Could not import {wav}")
        sound.set_editor_property("sound_class_object", effects)
        if name == PAPER:
            import storage_audio
            storage_audio.build(project)
            sound.set_editor_property("attenuation_settings", assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage"))
        assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
        if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save {path}")
    return sound
