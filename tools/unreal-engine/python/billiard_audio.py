"""#3000: the billiard impacts of src/audio.js sfx.billiard, baked into four mono waves for BP_LundenBilliards.

sfx.billiard(pos, kind, strength): a triangle tone from the kind's frequency gliding exponentially to pitchDrop times it
(toneGain) plus band-pass noise at that frequency (Q 1; pocketNoise or hitNoise), hitDuration long (pocketDuration for a
pocket), and for a pocket a second band-pass noise at pocketRattleHz after pocketRattleDelay: the ball rattling in the
pocket. The kind's frequency: cue cueHz, ball ballHz, rail railHz, pocket pocketHz (PLAYROOM.sound, billiard-contract.json
`sound`). Each wave is baked at out() gain 1; build_billiards.py plays it at impactGain x max(minGain, min(1, strength)),
the web's out(pos, ...) gain, with the storage attenuation (inverse within 1.2 m, as out()). Not baked: the master gain,
the room send and the panner. The web draws fresh noise on every hit; each wave is one fixed draw.
web_drift fails the build when the web body no longer says this.
"""
import hashlib
import math
from pathlib import Path
import re

from lift_audio import SAMPLE_RATE, Mix, write

FOLDER = "/Game/Lunden/Generated/Billiards/Audio"
KINDS = ("cue", "ball", "rail", "pocket")  # the order of BP_LundenBilliards.Sounds and its Sound(Kind) index
SPEC_TAG = "Lunden.BilliardAudioSpec"
SEED = 3000


def web_drift(repo):
    """The web's sfx.billiard body as transcribed above; a RuntimeError when it changed."""
    text = (repo / "src/audio.js").read_text(encoding="utf-8")
    body = re.search(r"  billiard\(pos,kind,strength=1\) \{\n(.*?)\n  \},", text, re.S)
    want = ("const t=ctx.currentTime,d=out(pos,C.impactGain*Math.max(C.minGain,Math.min(1,strength)));",
            "const hz=kind==='cue'?C.cueHz:kind==='ball'?C.ballHz:kind==='rail'?C.railHz:C.pocketHz;",
            "const duration=kind==='pocket'?C.pocketDuration:C.hitDuration;",
            "tone(t,duration,d,{type:'triangle',from:hz,to:hz*C.pitchDrop,gain:C.toneGain});",
            "noise(t,duration,d,{type:'bandpass',freq:hz,q:1,gain:kind==='pocket'?C.pocketNoise:C.hitNoise});",
            "if(kind==='pocket')noise(t+C.pocketRattleDelay,C.pocketRattleDuration,d,{type:'bandpass',freq:C.pocketRattleHz,q:1,gain:C.pocketRattleGain});")
    if not body or any(w not in body.group(1) for w in want):
        raise RuntimeError("src/audio.js sfx.billiard changed; update billiard_audio.py")


def triangle(phase):
    """Web Audio's triangle oscillator: -1..1, rising from 0 at phase 0 (period tau)."""
    x = (phase / math.tau) % 1.0
    return 4 * x if x < 0.25 else 2 - 4 * x if x < 0.75 else 4 * x - 4


def bake(kind, s):
    """The float samples (-1..1) of one impact at out() gain 1."""
    hz = s[kind + "Hz"]
    duration = s["pocketDuration"] if kind == "pocket" else s["hitDuration"]
    tail = s["pocketRattleDelay"] + s["pocketRattleDuration"] if kind == "pocket" else 0
    m = Mix(max(duration, tail) + 0.05, SEED + KINDS.index(kind))
    phase = 0.0  # the tone: a triangle with an exponential glide and an exponential fade from toneGain
    for i in range(round(duration * SAMPLE_RATE)):
        t = i / SAMPLE_RATE
        m.out[i] += triangle(phase) * s["toneGain"] * (0.0001 / s["toneGain"]) ** (t / duration)
        phase += math.tau * hz * s["pitchDrop"] ** (t / duration) / SAMPLE_RATE
    m.noise(0, duration, "bandpass", hz, 1.0, s["pocketNoise"] if kind == "pocket" else s["hitNoise"], 0.005)
    if kind == "pocket":
        m.noise(s["pocketRattleDelay"], s["pocketRattleDuration"], "bandpass", s["pocketRattleHz"], 1.0, s["pocketRattleGain"], 0.005)
    return m.out


def build(project, contract):
    """The four waves as SoundWaves (Effects class, storage attenuation), in KINDS order."""
    import unreal as u
    from tap_audio import EFFECTS
    import storage_audio

    web_drift(project.parents[1])
    s = contract["sound"]
    spec = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                          + repr(sorted((k, v) for k, v in s.items() if k != "fixtures")).encode()).hexdigest()
    assets = u.EditorAssetLibrary
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenBilliardAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = []
    for kind in KINDS:
        name = "SW_LundenBilliard" + kind.capitalize()
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(kind, s))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds.append(sound)
    return sounds
