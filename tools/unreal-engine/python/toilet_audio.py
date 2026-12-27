"""#3346: the toilet's sounds from src/audio.js, baked into mono waves for BP_LundenToilet (build_toilet.py).

sfx.flush(pos, refill) at out(pos, 0.9): looped noise through a low-pass (Q 2 dB) gliding exponentially from 1800 to
260 Hz over 2.4 s, faded in over 0.15 s to 0.55 and out exponentially to 0.001 at 2.8 s (stopped at 3 s); six gurgles
(sines 220-340 -> 90 Hz, 0.12 s, gain 0.12) from 1.2 s every 0.22 s plus up to 0.1 s; and the tank refilling: noise
through a 3200 Hz band-pass (Q 1.2) rising to 0.08 from 1.5 to 2.2 s, held until refill - 0.6 s and gone at refill.
sfx.lid(pos, opening) at out(pos, 0.8), 0.4 s after the press (when the lid lands): a 0.04 s high-pass click (1800 Hz,
0.2 opening / 0.35 closing) and a 0.06 s tone 900 -> 600 Hz (0.08 / 0.14). The baked wave starts with those 0.4 s.
The web draws fresh noise each time; the game plays one fixed draw (seeded), so only the statistics match. Not baked: the
master gain, the room send and the panner (the Effects class and the storage attenuation, as the hand washing's).
The paper's sounds are the drawings' (paper_ball.py: sfx.paper, sfx.crumple) and the Nerf's splat (nerf_audio.py).
TRANSCRIBED holds the two web bodies; `web_drift` fails when src/audio.js no longer says them.
"""
import hashlib
import math
from pathlib import Path

from lift_audio import Mix, SAMPLE_RATE, write

FOLDER = "/Game/Lunden/Toilet/Audio"
SPEC_TAG = "Lunden.ToiletAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
TRANSCRIBED = {
    "lid": "  lid(p, opening) {\n    if (!ready()) return;\n    const t = ctx.currentTime + 0.4, d = out({ x: p.x, y: p.y + 0.5, z: p.z }, 0.8);\n"
           "    noise(t, 0.04, d, { type: 'highpass', freq: 1800, gain: opening ? 0.2 : 0.35 });\n"
           "    tone(t, 0.06, d, { from: 900, to: 600, gain: opening ? 0.08 : 0.14 });\n",
    "flush": "    lp.frequency.setValueAtTime(1800, t); lp.frequency.exponentialRampToValueAtTime(260, t + 2.4);\n"
             "    const g1 = ctx.createGain();\n"
             "    g1.gain.setValueAtTime(0, t); g1.gain.linearRampToValueAtTime(0.55, t + 0.15); g1.gain.exponentialRampToValueAtTime(0.001, t + 2.8);\n"
             "    rush.connect(lp).connect(g1).connect(d);\n"
             "    for (let i = 0; i < 6; i++) tone(t + 1.2 + i * 0.22 + Math.random() * 0.1, 0.12, d, { from: 220 + Math.random() * 120, to: 90, gain: 0.12 }); // gurgles\n"
             "    const bp = ctx.createBiquadFilter();\n"
             "    bp.type = 'bandpass'; bp.frequency.value = 3200; bp.Q.value = 1.2;\n"
             "    const g2 = ctx.createGain();\n"
             "    g2.gain.setValueAtTime(0, t + 1.5); g2.gain.linearRampToValueAtTime(0.08, t + 2.2);\n"
             "    g2.gain.setValueAtTime(0.08, t + refill - 0.6); g2.gain.linearRampToValueAtTime(0, t + refill);\n",
}
EFFECTS = ("Flush", "LidOpen", "LidClose")
LID_DELAY = 0.4  # s


def web_drift(repo):
    audio = (Path(repo) / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    missing = [k for k, body in TRANSCRIBED.items() if body not in audio]
    if missing:
        raise RuntimeError("The web's toilet sounds changed (src/audio.js " + ", ".join(missing) + "); update toilet_audio.py")


def low_sweep(x, first, last, glide, q_db):
    """A low-pass whose frequency glides exponentially from `first` to `last` over `glide` s, then stays (k-rate, per
    128 samples), as the flush's exponentialRampToValueAtTime on the filter."""
    y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for start in range(0, len(x), 128):
        t = min(1.0, start / SAMPLE_RATE / glide)
        hz = first * (last / first) ** t
        w0 = math.tau * hz / SAMPLE_RATE
        c, alpha = math.cos(w0), math.sin(w0) / (2 * 10 ** (q_db / 20))
        b0 = (1 - c) / 2
        b1, b2, a0, a1, a2 = 2 * b0, b0, 1 + alpha, -2 * c, 1 - alpha
        for v in x[start:start + 128]:
            o = (b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
            x2, x1, y2, y1 = x1, v, y1, o
            y.append(o)
    return y


def flush(refill):
    m = Mix(refill + 0.1, 3346)
    rng = m.rng
    n = round(3.0 * SAMPLE_RATE)
    rush = low_sweep([rng.uniform(-1, 1) for _ in range(n)], 1800.0, 260.0, 2.4, 2.0)
    for i, v in enumerate(rush):
        t = i / SAMPLE_RATE
        g = 0.55 * t / 0.15 if t < 0.15 else 0.55 * (0.001 / 0.55) ** ((t - 0.15) / (2.8 - 0.15)) if t < 2.8 else 0.001
        m.out[i] += v * g
    for i in range(6):
        m.tone(1.2 + i * 0.22 + rng.random() * 0.1, 0.12, 220 + rng.random() * 120, 90, 0.12)
    from lift_audio import biquad
    start, stop = round(1.5 * SAMPLE_RATE), min(len(m.out), round((refill + 0.1) * SAMPLE_RATE))
    fill = biquad([rng.uniform(-1, 1) for _ in range(stop - start)], "bandpass", 3200, 1.2)
    for i, v in enumerate(fill):
        t = 1.5 + i / SAMPLE_RATE
        if t < 2.2:
            g = 0.08 * (t - 1.5) / 0.7
        elif t < refill - 0.6:
            g = 0.08
        elif t < refill:
            g = 0.08 * (refill - t) / 0.6
        else:
            g = 0.0
        m.out[start + i] += v * g
    return [v * 0.9 for v in m.out]


def lid(opening):
    m = Mix(LID_DELAY + 0.1, 3347 if opening else 3348)
    m.noise(LID_DELAY, 0.04, "highpass", 1800, 1.0, 0.2 if opening else 0.35)
    m.tone(LID_DELAY, 0.06, 900, 600, 0.08 if opening else 0.14)
    return [v * 0.8 for v in m.out]


def bake(effect, refill):
    if effect == "Flush":
        return flush(refill)
    if effect in ("LidOpen", "LidClose"):
        return lid(effect == "LidOpen")
    raise ValueError(effect)


def build(project, refill):
    """The waves as SoundWave assets (Effects class, storage attenuation). Returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    web_drift(Path(project).resolve().parents[1])
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = Path(project) / "Saved" / "LundenToiletAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect in EFFECTS:
        spec = hashlib.sha256((SPEC + repr(float(refill))).encode()).hexdigest()
        name = "SW_LundenToilet" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(effect, refill))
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
        sounds[effect] = sound
    return sounds
