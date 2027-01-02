"""#3405: generated packages referenced directly by versioned Blueprints, outside the imported zones.

Run before the hand and before the builder survey. A current Blueprint stamp says nothing about
the unversioned assets it references. --check only reads files and loads the packages.
"""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
GROUPS = json.loads((HERE.parent / "generated-dependencies.json").read_text(encoding="utf-8"))
ROOT = "/Game/Lunden/Generated/"


def rebuild(project, missing):
    """Reuse the asset generators without loading or rebuilding their Blueprint owners."""
    measurements = project / "Import/measurements.json"
    if "taskArt" in missing:
        import tasks_window
        tasks_window.mark_textures()  # checks the six individual texture stamps
    if "statsArt" in missing:
        import stats_window
        stats_window.pictures()  # (the same: each picture's own stamp)
    if "bestiaryArt" in missing:
        import bestiary_ui
        bestiary_ui.pictures()
    if "taskAudio" in missing:
        import tasks_audio
        for package in missing["taskAudio"]:
            tasks_audio.build(project, package.rsplit("/", 1)[1])
    if "dishes" in missing:
        import build_dishes
        import dishes_audio
        dishes_audio.build(project, float(build_dishes.read_spec(measurements)["seconds"]))
    if "pony" in missing:
        import pony_voice
        voice = json.loads(measurements.read_text(encoding="utf-8"))["site"]["paddockPonies"]["voice"]
        pony_voice.material(voice, voice["puff"])
    if "saber" in missing:
        import build_saber as saber
        # Same digest as build_saber.build. The controller's stamp includes the whole builder,
        # so this repair must not change its source or require rebuilding a versioned controller.
        stamp = hashlib.sha256(json.dumps(saber.contract(), sort_keys=True).encode())
        for module in (saber, saber.lift_audio, saber.saber_burn):
            stamp.update(Path(module.__file__).read_bytes().replace(b"\r\n", b"\n"))
        saber.saber_burn.smoke_material(saber.GEN + "/M_LundenSaberSmoke", saber.fresh_material, saber._save,
                                        stamp.hexdigest(), saber._stamped)


def missing_files(project):
    generated = project / "Content/Lunden/Generated"
    missing = {}
    for group, packages in GROUPS.items():
        for package in packages:
            file = generated / (package + ".uasset")
            if not file.is_file() or not file.stat().st_size:
                missing.setdefault(group, []).append(package)
    return missing


def ensure(project, check=False):
    import unreal as u
    missing = missing_files(project)
    count = sum(map(len, missing.values()))
    if missing and not check:
        rebuild(project, missing)
        missing = missing_files(project)
    if missing:
        raise RuntimeError("Missing generated Blueprint dependencies: " +
                           ", ".join(ROOT + name for group in missing.values() for name in group))
    packages = [ROOT + name for group in GROUPS.values() for name in group]
    for path in packages:
        if not u.EditorAssetLibrary.load_asset(path):
            raise RuntimeError("Cannot load generated Blueprint dependency " + path)
    u.log(f"LUNDEN_GENERATED_DEPENDENCIES_OK checked={len(packages)} restored={count}")


if __name__ == "__main__":
    import unreal as u
    sys.path.insert(0, str(HERE))
    ensure(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())), "--check" in sys.argv[1:])
