"""#2835: Kaffeturbo audio assets under /Game/Lunden/Generated/Turbo/.

- SM_LundenTurbo        dedicated SoundSubmix (routed under the default main submix) so tests/test_turbo.py can record
                        only the Kaffeturbo music silently via AudioMixerLibrary.
- SW_LundenTurboMusic   imported from MUSIC.game[0] (music/inertia.ogg, Josh Woodward, CC BY 4.0, music/CREDITS.md),
                        assigned SC_LundenMusic (the game's Musik volume class) and SM_LundenTurbo, looping=True,
                        PLAY_WHEN_SILENT.
- SW_LundenCoffeeGulp   transcribed from src/audio.js sfx.gulp(pos) using lift_audio.py's Mix primitives, assigned
                        SC_LundenEffects (2D sip sound when drinking coffee).

No bound Unreal methods are stored at module level (#2401).
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/Generated/Turbo"
SUBMIX = FOLDER + "/SM_LundenTurbo"
MUSIC_WAVE = FOLDER + "/SW_LundenTurboMusic"
GULP_WAVE = FOLDER + "/SW_LundenCoffeeGulp"
MUSIC_CLASS = "/Game/Lunden/Audio/SC_LundenMusic"
EFFECTS_CLASS = "/Game/Lunden/Audio/SC_LundenEffects"
TAG = "Lunden.TurboAudioSpec"

# SHA-256 of src/audio.js sfx.gulp() body; checked against turbo-contract.json so a changed web sound fails the build.
TRANSCRIBED_GULP = "6892951279a42239f598104e6a0801e7f47a8b39e3856c0eabb962a7ba8b05b4"


def bake_gulp():
    """Transcribe src/audio.js sfx.gulp(pos): out gain 0.9 included (masterGain applied at playback)."""
    # t = ctx.currentTime + 0.25, d = out(pos, 0.9)
    # tone(t, 0.12, d, { type: 'sine', from: 180, to: 90, gain: 0.25 })
    # noise(t, 0.08, d, { type: 'lowpass', freq: 600, gain: 0.25 })
    # tone(t + 0.18, 0.1, d, { type: 'sine', from: 150, to: 80, gain: 0.15 })
    m = Mix(0.65, 2835)
    t = 0.25
    m.tone(t, 0.12, 180, 90, 0.25)
    m.noise(t, 0.08, "lowpass", 600, 1.0, 0.25, 0.001)
    m.tone(t + 0.18, 0.10, 150, 80, 0.15)
    return [v * 0.9 for v in m.out]


def _digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(project, repo, contract):
    """Build or reuse SM_LundenTurbo, SW_LundenTurboMusic and SW_LundenCoffeeGulp; returns dict of assets."""
    import unreal as u
    from build_drawings import ensure_asset, save

    got_gulp = contract["sounds"]["gulp"]["sha256"]
    if got_gulp != TRANSCRIBED_GULP:
        raise RuntimeError(f"src/audio.js sfx.gulp changed ({got_gulp[:16]} != {TRANSCRIBED_GULP[:16]}): "
                           "re-transcribe bake_gulp() in turbo_audio.py")

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    music_class = assets.load_asset(MUSIC_CLASS)
    if not music_class:
        raise RuntimeError(f"Missing sound class {MUSIC_CLASS} (run build_audio.py first)")
    effects_class = assets.load_asset(EFFECTS_CLASS)
    if not effects_class:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (run build_audio.py first)")

    submix = ensure_asset(SUBMIX, u.SoundSubmix, u.SoundSubmixFactory())
    save(submix)

    ogg = repo / contract["track"]["files"][0]
    if not ogg.is_file():
        raise RuntimeError(f"Missing turbo music recording: {ogg}")
    music_spec = hashlib.sha256((_digest(ogg) + "|v1").encode()).hexdigest()
    music_wave = assets.load_asset(MUSIC_WAVE) if assets.does_asset_exist(MUSIC_WAVE) else None
    if not music_wave or assets.get_metadata_tag(music_wave, TAG) != music_spec:
        task = u.AssetImportTask()
        for k, v in {"filename": str(ogg), "destination_path": FOLDER,
                     "destination_name": MUSIC_WAVE.rsplit("/", 1)[1],
                     "automated": True, "replace_existing": True, "save": False}.items():
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        music_wave = assets.load_asset(MUSIC_WAVE)
        if not isinstance(music_wave, u.SoundWave):
            raise RuntimeError(f"Could not import {ogg}")
        assets.set_metadata_tag(music_wave, TAG, music_spec)
    music_wave.set_editor_property("sound_class_object", music_class)
    music_wave.set_editor_property("sound_submix_object", submix)
    music_wave.set_editor_property("looping", True)
    music_wave.set_editor_property("virtualization_mode", u.VirtualizationMode.PLAY_WHEN_SILENT)
    save(music_wave)

    gulp_spec = hashlib.sha256((Path(__file__).read_bytes().replace(b"\r\n", b"\n") + b"|gulp").replace(b"\r\n", b"\n")).hexdigest()
    gulp_wave = assets.load_asset(GULP_WAVE) if assets.does_asset_exist(GULP_WAVE) else None
    if not gulp_wave or assets.get_metadata_tag(gulp_wave, TAG) != gulp_spec:
        staging = project / "Saved" / "LundenTurboAudio"
        staging.mkdir(parents=True, exist_ok=True)
        wav = staging / "SW_LundenCoffeeGulp.wav"
        write(wav, bake_gulp())
        task = u.AssetImportTask()
        for k, v in {"filename": str(wav), "destination_path": FOLDER,
                     "destination_name": GULP_WAVE.rsplit("/", 1)[1],
                     "automated": True, "replace_existing": True, "save": False}.items():
            task.set_editor_property(k, v)
        tools.import_asset_tasks([task])
        gulp_wave = assets.load_asset(GULP_WAVE)
        if not isinstance(gulp_wave, u.SoundWave):
            raise RuntimeError(f"Could not import {wav}")
        assets.set_metadata_tag(gulp_wave, TAG, gulp_spec)
    gulp_wave.set_editor_property("sound_class_object", effects_class)
    gulp_wave.set_editor_property("looping", False)
    save(gulp_wave)

    return {"submix": submix, "music": music_wave, "gulp": gulp_wave}
