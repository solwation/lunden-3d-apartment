"""The home computers as shared stations (#3024): Speldatorn and Laptopen get BP_LundenLime (home_computers.py).

Runs after build_clubhouse_blocks.py (which builds the receiver class) and build_lounge_tv.py's level; --check builds
nothing and checks the saved L1007 interaction level."""

import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_clubhouse_blocks as blocks
import clubhouse_blocks_rules as rules
import clubhouse_blocks_screen as screen
import home_computers
import lime_catalogue
import patio_glass_runtime as patio
import player_parts as pp
from build_clubhouse import PROJECT, rgb_linear
from build_interaction import DOOR


def build(check):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"].get("clubhouseBlocks")
    if not spec:
        u.log("LUNDEN_HOME_COMPUTERS skipped, not part of this export")
        return
    cls = u.load_class(None, pp.class_path(blocks.ACTOR))
    door = u.load_class(None, pp.class_path(DOOR))
    world = u.EditorLoadingAndSavingUtils.load_map(patio.LEVEL)
    if not world or not cls or not door:
        raise RuntimeError("The L1007 interaction level and BP_LundenLime (build_clubhouse_blocks.py) are required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        defaults = {**rules.defaults(spec["rules"]), **lime_catalogue.DEFAULTS,
                    "Palette": [rgb_linear(piece["colour"]) for piece in spec["rules"]["pieces"]]}
        home_computers.install(world, actors, spec["canvas"], cls, door, screen.create_material(blocks.MATERIAL),
                               u.EditorAssetLibrary.load_asset("/Engine/EngineFonts/Roboto"), defaults, blocks.TAG, rgb_linear)
    u.log(f"LUNDEN_HOME_COMPUTERS_OK stations={home_computers.check(actors)}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
