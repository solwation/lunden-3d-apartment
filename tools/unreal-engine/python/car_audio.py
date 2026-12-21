"""#3229: our car's sounds from src/audio.js, baked into mono waves for BP_LundenCar (build_car.py).

- SW_LundenCarWhine   sfx.evHum's whine: a 300 Hz sine at 0.025 (one second, 300 whole cycles: a seamless loop). The car
                      sets the pitch to move()'s 220 + 70 x speed (m/s) Hz / 300, eased with setTargetAtTime's 0.2 s.
- SW_LundenCarTyres   sfx.evHum's tyre noise: the noise buffer, looped, through the 500 Hz low-pass (Q 1 dB) at 0.05. The
                      car sets the volume to move()'s (0.01 + 0.012 x speed) / 0.05, eased the same.
                      Both loops carry ATT_LundenCarHum (evHum's own panner: inverse, 3 m reference, rolloff 1); the car
                      fades them in over 0.8 s when it sets off and out over 0.6 s when it stops (the web's ramps).
- SW_LundenCarBeep    sfx.carBeep (keycabinet.js press): the button's 3200 Hz square chirp of 0.03 s at 0.04, then two
                      2050 Hz square beeps of 0.11 s, 0.2 s apart from 0.12 s, at 0.12; through out(pos, 0.8).
- SW_LundenCarDoorOpen / SW_LundenCarDoorShut  sfx.carDoor (car.js toggleDoor), out(pos, 0.9): opening, the handle's latch
                      (0.35) and the seal (600 Hz low-pass noise of 0.12 s at 0.25, 0.03 s in); shutting, a soft 300 Hz
                      band-pass swish over the 0.45 s delay and then the chunk: a 110 -> 55 Hz sine of 0.18 s at 0.7, a
                      450 Hz low-pass noise of 0.12 s at 0.6 and the latch (0.25).
The one-shots carry the storage attenuation (inverse within 1.2 m, as the web's out() panner). Not baked: the master
gain and the room send, which the project's Effects class does in Unreal.
"""
import hashlib
import math
from pathlib import Path
import random

from lift_audio import SAMPLE_RATE, Mix, biquad, write

FOLDER = "/Game/Lunden/Generated/Car/Audio"
SPEC_TAG = "Lunden.CarAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Whine", "Tyres", "Beep", "DoorOpen", "DoorShut")
LOOPS = ("Whine", "Tyres")
WHINE_HZ = 300.0       # evHum: the oscillator's frequency before the first move()
WHINE_GAIN = 0.025
TYRE_GAIN = 0.05       # the noise gain before the first move()
FADE_IN, FADE_OUT = 0.8, 0.6   # s: evHum's linear ramp up, stop()'s ramp down
SMOOTH = 0.2           # s: move()'s setTargetAtTime constant for the pitch and the tyre noise
HUM_REF = 300.0        # cm: evHum's panner refDistance (3 m, rolloff 1)
DOOR_DELAY = 0.45      # s: carDoor's default delay before the shutting chunk


def whine_hz(speed):
    """evHum move(): the whine's target for the car's speed in m/s."""
    return 220 + speed * 70


def tyre_gain(speed):
    return 0.01 + speed * 0.012


def square(m, start, duration, hz, gain):
    """tone() with type 'square': the band-limited Fourier series (odd harmonics below Nyquist), exponential release."""
    harmonics = range(1, int(SAMPLE_RATE / 2 / hz) + 1, 2)
    offset = round(start * SAMPLE_RATE)
    for i in range(min(round(duration * SAMPLE_RATE), len(m.out) - offset)):
        t = i / SAMPLE_RATE
        phase = math.tau * hz * t
        v = 4 / math.pi * sum(math.sin(k * phase) / k for k in harmonics)
        m.out[offset + i] += v * gain * (0.0001 / gain) ** (t / duration)


def latch(m, t, gain):
    m.noise(t, 0.03, "highpass", 2500, gain=gain)
    m.tone(t, 0.05, 1900, 1500, gain * 0.25)


def bake(effect):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Whine":
        return [math.sin(math.tau * WHINE_HZ * i / SAMPLE_RATE) * WHINE_GAIN for i in range(SAMPLE_RATE)]
    if effect == "Tyres":  # the 2 s noise buffer, looped: the third pass of the filter is periodic
        rng = random.Random(3229)
        white = [rng.uniform(-1, 1) for _ in range(2 * SAMPLE_RATE)]
        return [v * TYRE_GAIN for v in biquad(white * 2, "lowpass", 500, 1.0)[2 * SAMPLE_RATE:]]
    if effect == "Beep":
        m = Mix(0.12 + 0.2 + 0.11 + 0.02, 3229)
        square(m, 0, 0.03, 3200, 0.04)
        for k in (0, 1):
            square(m, 0.12 + k * 0.2, 0.11, 2050, 0.12)
        return [v * 0.8 for v in m.out]
    if effect == "DoorOpen":
        m = Mix(0.17, 3230)
        latch(m, 0, 0.35)
        m.noise(0.03, 0.12, "lowpass", 600, gain=0.25)
        return [v * 0.9 for v in m.out]
    if effect == "DoorShut":
        m = Mix(DOOR_DELAY + 0.2, 3231)
        m.noise(0, DOOR_DELAY, "bandpass", 300, 0.7, 0.05, DOOR_DELAY * 0.8)
        m.tone(DOOR_DELAY, 0.18, 110, 55, 0.7)
        m.noise(DOOR_DELAY, 0.12, "lowpass", 450, gain=0.6)
        latch(m, DOOR_DELAY + 0.01, 0.25)
        return [v * 0.9 for v in m.out]
    raise ValueError(effect)


def build(project):
    """The waves as SoundWave assets (Effects class); returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    storage = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    hum_path = FOLDER + "/ATT_LundenCarHum"
    hum = assets.load_asset(hum_path) if assets.does_asset_exist(hum_path) else None
    if not hum:
        hum = tools.create_asset("ATT_LundenCarHum", FOLDER, u.SoundAttenuation, u.SoundAttenuationFactory())
    if not hum:
        raise RuntimeError(f"Could not create {hum_path}")
    if assets.get_metadata_tag(hum, SPEC_TAG) != SPEC:
        settings = hum.get_editor_property("attenuation")
        settings.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.INVERSE)
        settings.set_editor_property("attenuation_shape_extents", u.Vector(HUM_REF, 0, 0))
        settings.set_editor_property("falloff_distance", 8000.0)
        hum.set_editor_property("attenuation", settings)
        save(assets, hum)
    staging = project / "Saved" / "LundenCarAudio"
    staging.mkdir(parents=True, exist_ok=True)
    built = {}
    for effect in EFFECTS:
        name = "SW_LundenCar" + effect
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
            sound.set_editor_property("looping", effect in LOOPS)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", hum if effect in LOOPS else storage)
            save(assets, sound)
        built[effect] = sound
    return built


def save(assets, asset):
    assets.set_metadata_tag(asset, SPEC_TAG, SPEC)
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")
