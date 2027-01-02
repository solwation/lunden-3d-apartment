"""#3188: bring the generated classes the versioned hand reads up to date before any step compiles the hand, and bake
the generated sounds an early step reads from a later one (#3339).

    run-python.ps1 tools/unreal-engine/python/build_hand_classes.py

/Game/Lunden/Player/BPC_LundenHand (versioned) reads three generated, unversioned Blueprints:
BP_LundenRiverFishing (UseCatch/EatCatch, build_river_fishing.py) and BP_LundenTurbo (FovHeld, build_turbo.py, #2897);
since #3581 also BP_LundenDigging (Dig, build_digging.py), by its stamp like the fishing.
A clone whose generated copy predates a new member then fails the first sync step that loads the hand: the editor logs
the hand's compile error, and run-python.ps1's #2867 recheck of the hand fails as well while either class is still old.
Both are rebuilt here, in one editor, so that recheck sees both current. Each skips itself when unchanged:
build_river_fishing.py by its stamp (it needs only the imported zone), build_turbo.py --class-only by its signature
(the turbo's level placement waits for build_interaction.py, in the ordinary build_turbo step).

#3339: build_indoor_cats.py plays the dishwasher's pling when Miele is found, but build_dishwasher.py must run much later
(it needs the drinks, which need the coffee and the waste). dishwasher_audio.build bakes the waves on their own and keeps
the current ones, so a clone that never built the dishwasher gets them here.
Ends with LUNDEN_HAND_CLASSES_OK.
"""

from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_digging  # noqa: E402
import build_river_fishing  # noqa: E402
import build_turbo  # noqa: E402
import dishwasher_audio  # noqa: E402
import generated_dependencies  # noqa: E402


def main():
    # #3405: restore packages before any generated class can load the hand, even on a warm sync.
    generated_dependencies.ensure(build_turbo.PROJECT)
    build_river_fishing.main([])
    build_digging.main([])
    build_turbo.main(["--class-only"])
    dishwasher_audio.build(build_turbo.PROJECT)
    u.log("LUNDEN_HAND_CLASSES_OK")


if __name__ == "__main__":
    main()
