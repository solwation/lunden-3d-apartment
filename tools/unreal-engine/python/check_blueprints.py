"""#2867: compile the named Blueprints as they are saved, without saving anything.

run-python.ps1 runs this in a fresh editor when a builder finished but Blueprints calling the one it rebuilt logged
compile errors meanwhile. Errors that remain here are real: they make this run fail.
"""

import sys

import unreal as u


def main(packages):
    if not packages:
        raise RuntimeError("check_blueprints.py needs at least one /Game/... package")
    broken = []
    for package in packages:
        bp = u.EditorAssetLibrary.load_asset(package)
        if not isinstance(bp, u.Blueprint):
            raise RuntimeError(f"Not a Blueprint: {package}")
        u.BlueprintEditorLibrary.compile_blueprint(bp)
        if not u.BlueprintEditorLibrary.generated_class(bp):
            broken.append(package)
    if broken:
        raise RuntimeError(f"Blueprints without a class after compiling: {broken}")
    u.log(f"LUNDEN_BLUEPRINTS_CHECKED {len(packages)}")


if __name__ == "__main__":
    main(sys.argv[1:])
