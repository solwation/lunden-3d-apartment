"""#3048: the New Year's sounds from src/audio.js, baked into mono waves for BP_LundenNewYear (build_new_year.py).

- SW_LundenFireworkLaunch   sfx.firework(pos, 'launch'): 0.9 s of noise through a 1800 Hz band-pass (Q 0.8) at 0.25,
                            a slow 0.3 s attack (the rising whoosh).
- SW_LundenFireworkBang     sfx.firework(pos, 'bang'): a 0.5 s 600 Hz low-passed thump at 0.9, a 0.12 s 1800 Hz
                            high-passed crack at 0.7 and a 0.4 s sine falling 110 -> 38 Hz at 0.5.
- SW_LundenFireworkCrackle  sfx.firework(pos, 'crackle'): the bang and 14 short (20 ms) high-passed cracks
                            (2500-5000 Hz, 0.25-0.5) spread over 0.2-1.8 s (the web draws them afresh; one seeded draw).
- SW_LundenGlassClink       sfx.clink(pos): starting 0.1 s on, a 20 ms 4000 Hz high-passed tick at 0.2 and three sine
                            partials (2350, 3520 and, 70 ms later, 2790 Hz, each gliding 20 Hz down) at out 0.9; the web's
                            random 0.95-1.05 detune is the player's PitchMultiplier.
The fireworks' waves carry FIREWORKS.volume (0.5: the bang's sum would clip at 1); the Blueprint plays them with the
rest of out()'s gain, soundPos's distance and indoor factor, as the VolumeMultiplier. All are in the Effects class (the settings' effect volume), with the storage attenuation (inverse
within 1.2 m, as out()'s panner), played at the web's near stand-in position (soundPos: at most FIREWORKS.soundDistance
m from the camera in the shell's direction). The synthesis is lift_audio.py's (noise: white noise through the Web Audio
biquad, linear attack, exponential release; tone: an exponential glide with the same release).
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/Generated/NewYear/Audio"
SPEC_TAG = "Lunden.NewYearAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("FireworkLaunch", "FireworkBang", "FireworkCrackle", "GlassClink")


def _bang(m):
    m.noise(0, 0.5, "lowpass", 600, gain=0.9, attack=0.003)
    m.noise(0, 0.12, "highpass", 1800, gain=0.7, attack=0.001)
    m.tone(0, 0.4, 110, 38, 0.5)


def bake(effect, volume=0.5):
    """The float samples (-1..1) of one effect; `volume`: FIREWORKS.volume, baked into the fireworks' waves."""
    if effect.startswith("Firework"):
        return [v * volume for v in _firework(effect)]
    if effect == "GlassClink":
        m = Mix(0.6, 3051)
        m.noise(0.1, 0.02, "highpass", 4000, gain=0.2)
        m.tone(0.1, 0.5, 2350, 2330, 0.1)
        m.tone(0.1, 0.35, 3520, 3500, 0.06)
        m.tone(0.17, 0.4, 2790, 2770, 0.05)
        return [v * 0.9 for v in m.out]
    raise ValueError(effect)


def _firework(effect):
    if effect == "FireworkLaunch":
        m = Mix(0.95, 3048)
        m.noise(0, 0.9, "bandpass", 1800, q=0.8, gain=0.25, attack=0.3)
        return m.out
    if effect == "FireworkBang":
        m = Mix(0.55, 3049)
        _bang(m)
        return m.out
    if effect == "FireworkCrackle":
        m = Mix(1.9, 3050)
        _bang(m)
        for _ in range(14):
            at, hz, gain = 0.2 + m.rng.random() * 1.6, 2500 + m.rng.random() * 2500, 0.25 + m.rng.random() * 0.25
            m.noise(at, 0.02, "highpass", hz, gain=gain, attack=0.001)
        return m.out
    raise ValueError(effect)


def build(project, volume, check=False):
    """The waves as SoundWave assets (Effects class, storage attenuation); returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    built = {}
    for effect in EFFECTS:
        name = "SW_Lunden" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        spec = hashlib.sha256(f"{SPEC}|{volume!r}".encode()).hexdigest()
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            if check:
                raise RuntimeError(f"{path} is missing or stale (build_new_year.py)")
            storage_audio.build(project)
            effects = assets.load_asset(EFFECTS_CLASS)
            if not effects:
                raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
            attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
            staging = project / "Saved" / "LundenNewYearAudio"
            staging.mkdir(parents=True, exist_ok=True)
            wav = staging / (name + ".wav")
            write(wav, bake(effect, volume))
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
        built[effect] = sound
    return built


if __name__ == "__main__":
    for e in EFFECTS:
        s = bake(e)
        print(e, len(s), round(max(abs(v) for v in s), 3))
