"""#2910: the washing up's scrub sound, src/audio.js sfx.handwash(pos, LIFE.wash.seconds), baked into one mono wave for
BPC_LundenDishes (build_dishes.py).

sfx.handwash: wet splashy swishes every 0.16-0.24 s until 0.1 s before the end, each a 0.14 s band-pass noise at
1700-3300 Hz (Q 1.2, gain 0.16-0.24, attack 0.02); a 35 % chance of a 0.05 s high-pass splash at 4200 Hz (gain 0.08)
0.05 s after it; all at out(pos, 0.9). The web draws fresh random swishes on every wash; the wave is one fixed draw.
Not baked: the master gain, the room send and the panner, which the Effects class and the storage attenuation do in
Unreal (as coffee_audio.py). web_drift fails the build when the web body no longer says this.
"""
import hashlib
from pathlib import Path
import re

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/Generated/Kitchen/DishesAudio"
NAME = "SW_LundenDishesScrub"
SPEC_TAG = "Lunden.DishesAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
SEED = 2910


def web_drift(repo):
    """The web's sfx.handwash body as transcribed above; a RuntimeError when it changed."""
    text = (repo / "src/audio.js").read_text(encoding="utf-8")
    body = re.search(r"  handwash\(pos, dur = 2\) \{\n(.*?)\n  \},", text, re.S)
    want = ("const t = ctx.currentTime, d = out(pos, 0.9);",
            "for (let s = 0; s < dur - 0.1; s += 0.16 + Math.random() * 0.08) {",
            "noise(t + s, 0.14, d, { type: 'bandpass', freq: 1700 + Math.random() * 1600, q: 1.2, gain: 0.16 + Math.random() * 0.08, attack: 0.02 });",
            "if (Math.random() < 0.35) noise(t + s + 0.05, 0.05, d, { type: 'highpass', freq: 4200, gain: 0.08 });")
    if not body or any(w not in body.group(1) for w in want):
        raise RuntimeError("src/audio.js sfx.handwash changed; update dishes_audio.py")


def bake(seconds):
    """The float samples (-1..1), out()'s 0.9 included."""
    m = Mix(seconds + 0.05, SEED)
    s = 0.0
    while s < seconds - 0.1:
        m.noise(s, 0.14, "bandpass", 1700 + m.rng.random() * 1600, 1.2, 0.16 + m.rng.random() * 0.08, 0.02)
        if m.rng.random() < 0.35:
            m.noise(s + 0.05, 0.05, "highpass", 4200, 1.0, 0.08, 0.005)
        s += 0.16 + m.rng.random() * 0.08
    return [v * 0.9 for v in m.out]


def build(project, seconds):
    """The scrub wave as a SoundWave (Effects class, storage attenuation)."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    web_drift(project.parents[1])
    spec = hashlib.sha256((SPEC + repr(float(seconds))).encode()).hexdigest()
    assets = u.EditorAssetLibrary
    path = FOLDER + "/" + NAME
    sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if sound and assets.get_metadata_tag(sound, SPEC_TAG) == spec:
        return sound
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    staging = project / "Saved" / "LundenDishesAudio"
    staging.mkdir(parents=True, exist_ok=True)
    wav = staging / (NAME + ".wav")
    write(wav, bake(seconds))
    task = u.AssetImportTask()
    for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": NAME,
                 "automated": True, "replace_existing": True}.items():
        task.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = assets.load_asset(path)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError(f"Could not import {wav}")
    sound.set_editor_property("looping", False)
    sound.set_editor_property("sound_class_object", effects)
    sound.set_editor_property("attenuation_settings", assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage"))
    assets.set_metadata_tag(sound, SPEC_TAG, spec)
    if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {path}")
    return sound
