"""#2598: the lifts' sounds from src/audio.js, baked into mono waves for BP_LundenLift (lift_control.py).

One-shots: sfx.click (a button press, out gain 0.6), sfx.slide (the doors start to open or close, one wave per exported
doorTime) and sfx.liftChime (arriving: two notes, higher going up; passing a floor: the quiet single note, out gain 0.35
instead of 0.9). The drive, sfx.liftHum, is two seamless loops the lift plays while it drives under power: the 58 Hz
sawtooth through its 260 Hz low-pass, baked at the cruising 78 Hz (the lift sets the pitch to the web's 50 + 14 x speed
Hz / 78, so the filter, which moves with the pitch, is exact at full speed) and the cable whirr,
the noise through the 700 Hz band-pass at 0.02 (the lift sets the volume to the web's (0.008 + 0.006 x speed) / 0.02);
the web's speed is twice the car's |v| in m/s. Not baked: the master gain, the room send and the panner, which the
project's Effects class and the attenuation do in Unreal.

The synthesis follows the Web Audio graph sample by sample at 48 kHz: noise() = white noise through a BiquadFilterNode
(the spec's coefficients: Q in dB for low/high-pass, linear for band-pass) with a linear attack and an exponential
release to 0.0001; tone() = a sine with an exponential glide and the same release. The web draws fresh noise, so only
the noise's statistics can match; tests/lift-audio-compare.py renders the real web functions offline in Chromium and
compares level, length, envelope and spectrum with these waves.
"""
import hashlib
import math
from pathlib import Path
import random
import struct
import wave

SAMPLE_RATE = 48000
FOLDER = "/Game/Lunden/Generated/Interaction/LiftAudio"
SPEC_TAG = "Lunden.LiftAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
HUM_HZ = 58.0          # liftHum's oscillator before the first move()
HUM_BAKED_HZ = 78.0    # the loop's pitch: move()'s 50 + 14 x 2 m/s at the exported 1 m/s, so the low-pass is exact while cruising
HUM_GAIN = 0.05        # its gain node
WHIRR_GAIN = 0.02      # the noise gain before the first move()
FADE_IN, FADE_OUT = 0.6, 0.5   # s, liftHum's linear ramps up and (stop) down
SMOOTH = 0.3           # s, move()'s setTargetAtTime constant for the pitch and the whirr
HUM_REF = 200.0        # cm, liftHum's own panner refDistance (2 m, rolloff 1)
ONE_SHOTS = ("Click", "ChimeUp", "ChimeDown", "TickUp", "TickDown")


def biquad(x, kind, hz, q):
    """Web Audio BiquadFilterNode (Audio EQ Cookbook as the spec gives it)."""
    w0 = math.tau * hz / SAMPLE_RATE
    c, s = math.cos(w0), math.sin(w0)
    if kind == "bandpass":
        alpha = s / (2 * q)
        b0, b1, b2 = alpha, 0.0, -alpha
    else:
        alpha = s / (2 * 10 ** (q / 20))
        b0 = b2 = (1 - c) / 2 if kind == "lowpass" else (1 + c) / 2
        b1 = 2 * b0 if kind == "lowpass" else -2 * b0
    a0, a1, a2 = 1 + alpha, -2 * c, 1 - alpha
    y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for v in x:
        o = (b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
        x2, x1, y2, y1 = x1, v, y1, o
        y.append(o)
    return y


def release(t, attack, duration, gain):
    """setValueAtTime(0) / linearRamp(gain, attack) / exponentialRamp(0.0001, duration)."""
    if t < attack:
        return gain * t / attack
    return gain * (0.0001 / gain) ** ((t - attack) / (duration - attack))


class Mix:
    def __init__(self, seconds, seed):
        self.out = [0.0] * round(seconds * SAMPLE_RATE)
        self.rng = random.Random(seed)

    def noise(self, start, duration, kind="bandpass", hz=1000, q=1.0, gain=1.0, attack=0.005, to_hz=None):
        n = round(duration * SAMPLE_RATE)
        white = [self.rng.uniform(-1, 1) for _ in range(n)]
        if to_hz is None:
            filtered = biquad(white, kind, hz, q)
        else:  # the slide's linearRampToValueAtTime on the band-pass frequency, recomputed every 128-sample quantum
            filtered = sweep(white, hz, to_hz, q)
        offset = round(start * SAMPLE_RATE)
        for i, v in enumerate(filtered[:len(self.out) - offset]):
            self.out[offset + i] += v * release(i / SAMPLE_RATE, attack, duration, gain)

    def tone(self, start, duration, first, last=None, gain=0.5):
        last = first if last is None else last
        offset, phase = round(start * SAMPLE_RATE), 0.0
        for i in range(min(round(duration * SAMPLE_RATE), len(self.out) - offset)):
            t = i / SAMPLE_RATE
            self.out[offset + i] += math.sin(phase) * gain * (0.0001 / gain) ** (t / duration)
            phase += math.tau * first * (last / first) ** (t / duration) / SAMPLE_RATE


def sweep(x, first, last, q):
    """A band-pass whose centre moves linearly from `first` to `last` over the input (k-rate, per 128 samples)."""
    y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for start in range(0, len(x), 128):
        hz = first + (last - first) * start / len(x)
        w0 = math.tau * hz / SAMPLE_RATE
        c, alpha = math.cos(w0), math.sin(w0) / (2 * q)
        a0 = 1 + alpha
        for v in x[start:start + 128]:
            o = (alpha * v - alpha * x2 + 2 * c * y1 - (1 - alpha) * y2) / a0
            x2, x1, y2, y1 = x1, v, y1, o
            y.append(o)
    return y


def bake(effect, door_time=1.4):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Click":  # sfx.click
        m = Mix(0.04, 2598)
        m.noise(0, 0.02, "highpass", 3000, gain=0.4)
        m.tone(0, 0.03, 2400, 1800, 0.08)
        gain = 0.6
    elif effect == "Door":  # sfx.slide(pos, { dur: doorTime })
        m = Mix(door_time + 0.06, 2599)
        m.noise(0, door_time, "bandpass", 900, 0.9, 0.25, 0.08, to_hz=650)
        m.noise(door_time - 0.03, 0.06, "highpass", 1800, gain=0.25)
        m.tone(door_time - 0.03, 0.08, 160, 90, 0.25)
        gain = 1.0
    elif effect.startswith(("Chime", "Tick")):  # sfx.liftChime(pos, dir, soft)
        up, soft = effect.endswith("Up"), effect.startswith("Tick")
        a, b = (880, 1175) if up else (1175, 880)
        g = 0.03 if soft else 0.1
        m = Mix(0.45 if soft else 0.92, 2600)
        m.tone(0, 0.45, a, gain=g)
        if not soft:
            m.tone(0.22, 0.7, b, gain=g)
        gain = 0.35 if soft else 0.9
    elif effect == "Hum":  # sawtooth -> low-pass 260 Hz (Q 1 dB) at 0.05: one second = 78 whole periods
        n = SAMPLE_RATE
        saw = [SAW[int(((i * HUM_BAKED_HZ / SAMPLE_RATE) % 1.0) * len(SAW))] for i in range(n)]
        filtered = biquad(saw * 3, "lowpass", 260, 1.0)[2 * n:]  # the third pass is periodic: a seamless loop
        return [v * HUM_GAIN for v in filtered]
    elif effect == "Whirr":  # the 2 s noise buffer, looped, through the band-pass 700 Hz Q 0.8, at 0.02
        rng = random.Random(2601)
        white = [rng.uniform(-1, 1) for _ in range(2 * SAMPLE_RATE)]
        filtered = biquad(white * 2, "bandpass", 700, 0.8)[2 * SAMPLE_RATE:]
        return [v * WHIRR_GAIN for v in filtered]
    else:
        raise ValueError(effect)
    return [v * gain for v in m.out]


def saw_table(size=8192, hz=HUM_BAKED_HZ):
    """The Web Audio sawtooth: its Fourier series up to the Nyquist frequency, normalised to a peak of 1 (the spec's
    PeriodicWave normalisation; the Gibbs overshoot makes that about -1.4 dB against a plain ramp)."""
    harmonics = int(SAMPLE_RATE / 2 / hz)
    table = [sum((-1) ** (k + 1) * math.sin(k * math.tau * i / size) / k for k in range(1, harmonics + 1)) * 2 / math.pi
             for i in range(size)]
    peak = max(abs(v) for v in table)
    return [v / peak for v in table]


SAW = saw_table()


def hum_hz(speed):
    """liftHum move(): the oscillator's target for the web's speed (2 x |v| in m/s)."""
    return 50 + speed * 14


def whirr_gain(speed):
    return 0.008 + speed * 0.006


def write(path, samples):
    pcm = [round(32767 * max(-1.0, min(1.0, v))) for v in samples]
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        output.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))


def names(door_times):
    """Asset name per effect; one door wave per distinct doorTime."""
    out = {e: "SW_LundenLift" + e for e in ONE_SHOTS + ("Hum", "Whirr")}
    for t in sorted(set(door_times)):
        out[("Door", t)] = f"SW_LundenLiftDoor{round(t * 1000)}ms"
    return out


_BUILT = {}


def build(project, door_times):
    """The waves as SoundWave assets (Effects class); returns {effect or ("Door", t): SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS
    import storage_audio

    key = tuple(sorted(set(door_times)))
    if key in _BUILT:
        return _BUILT[key]
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)  # (its attenuation: inverse within 1.2 m, as the web's out())
    effects = assets.load_asset(EFFECTS)
    storage = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    hum_path = FOLDER + "/ATT_LundenLiftHum"
    hum_att = assets.load_asset(hum_path) if assets.does_asset_exist(hum_path) else None
    if not hum_att:
        hum_att = tools.create_asset("ATT_LundenLiftHum", FOLDER, u.SoundAttenuation, u.SoundAttenuationFactory())
    if assets.get_metadata_tag(hum_att, SPEC_TAG) != SPEC:
        settings = hum_att.get_editor_property("attenuation")
        settings.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.INVERSE)
        settings.set_editor_property("attenuation_shape_extents", u.Vector(HUM_REF, 0, 0))
        settings.set_editor_property("falloff_distance", 5000.0)
        # #2790: liftHum bypasses the web room bus. Keep a little return in the car and
        # let the stairwell carry the motor again beyond the landing. Leave out() sounds alone.
        settings.set_editor_property("enable_reverb_send", True)
        settings.set_editor_property("reverb_send_method", u.ReverbSendMethod.LINEAR)
        settings.set_editor_property("reverb_distance_min", 250.0)
        settings.set_editor_property("reverb_distance_max", 500.0)
        settings.set_editor_property("reverb_wet_level_min", 0.025)
        settings.set_editor_property("reverb_wet_level_max", 0.3)
        hum_att.set_editor_property("attenuation", settings)
        save(assets, hum_att)
    staging = project / "Saved" / "LundenLiftAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect, name in names(door_times).items():
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        loop = effect in ("Hum", "Whirr")
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            wav = staging / (name + ".wav")
            write(wav, bake("Door", effect[1]) if isinstance(effect, tuple) else bake(effect))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", loop)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", hum_att if loop else storage)
            save(assets, sound)
        sounds[effect] = sound
    _BUILT[key] = sounds
    return sounds


def save(assets, asset):
    assets.set_metadata_tag(asset, SPEC_TAG, SPEC)
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")
