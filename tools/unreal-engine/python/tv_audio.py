"""#3013: the home TVs' and the TV remote's sounds from src/audio.js, baked into mono waves for BP_LundenLoungeTV
(build_lounge_tv.py).

- SW_LundenTvClickOn / Off  sfx.tvClick(pos, on): a 15 ms high-passed (2500 Hz) noise tick at 0.25 and, 30 ms later, a
                            0.18 s sine sweep at 0.05, rising 520 -> 780 Hz when the set goes on and falling 780 -> 520
                            Hz when it goes off, through out(pos, 0.7) at the set (E, the remote's power button, the
                            remote's click on a set that is off).
- SW_LundenTvStatic         sfx.tvStatic(pos): 0.3 s of noise high-passed at 2200 Hz at 0.08 (10 ms attack), through
                            out(pos, 0.7) at the set (the remote's click on a set that is on, and Unreal's wheel).
- SW_LundenTvRemoteClick    sfx.click(pos) at the remote on every press (Remote.press), at out 0.6 (as lift_audio's).

All carry the storage attenuation (inverse within 1.2 m, as the web's out() panner). Not baked: the master gain and the
room send, which the project's Effects class does in Unreal.
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/Generated/LoungeTV/Audio"
SPEC_TAG = "Lunden.TvAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("ClickOn", "ClickOff", "Static", "RemoteClick")


def bake(effect):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect in ("ClickOn", "ClickOff"):  # sfx.tvClick
        on = effect == "ClickOn"
        m = Mix(0.25, 3013)
        m.noise(0, 0.015, "highpass", 2500, gain=0.25)
        m.tone(0.03, 0.18, 520 if on else 780, 780 if on else 520, 0.05)
        return [v * 0.7 for v in m.out]
    if effect == "Static":  # sfx.tvStatic
        m = Mix(0.32, 3014)
        m.noise(0, 0.3, "highpass", 2200, gain=0.08, attack=0.01)
        return [v * 0.7 for v in m.out]
    if effect == "RemoteClick":  # sfx.click
        m = Mix(0.04, 3015)
        m.noise(0, 0.02, "highpass", 3000, gain=0.4)
        m.tone(0, 0.03, 2400, 1800, 0.08)
        return [v * 0.6 for v in m.out]
    raise ValueError(effect)


def build(project, check):
    """The waves as SoundWave assets (Effects class, storage attenuation); returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    built = {}
    for effect in EFFECTS:
        name = "SW_LundenTv" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            if check:
                raise RuntimeError(f"{path} is missing or stale (build_lounge_tv.py)")
            storage_audio.build(project)
            effects = assets.load_asset(EFFECTS_CLASS)
            if not effects:
                raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
            attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
            staging = project / "Saved" / "LundenTvAudio"
            staging.mkdir(parents=True, exist_ok=True)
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
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        built[effect] = sound
    return built
