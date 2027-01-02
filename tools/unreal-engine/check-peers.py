"""Verify the peer Blueprints and badge material against their build stamps, without loading Unreal (#3361).

build_network_peers.py tags both Blueprints with Lunden.NetworkPeerBuild: a hash of its sources, the peer modules, their
contracts and the parts of measurements.json they read (door centres, shared thing ids, rides, swim, torch, fishing).
A change to any of those that is pushed without the rebuilt assets makes every later build_player.py run want to
rewrite them. This runs the builder's real digest() with a stand-in `unreal` module and reads the tag from the
committed packages (check-lighting.py's reader), so CI catches the stale pair on the push that caused it.
"""
import argparse
import importlib.util
from pathlib import Path
import struct
import sys
from unittest import mock

TOOLS = Path(__file__).resolve().parent
PROJECT = TOOLS.parents[1] / "unreal/Lunden"
CONTENT = PROJECT / "Content"
STALE_EXIT = 3  # #3513: waits for the rebuild on Windows, as in check-lighting.py


class Stale(ValueError):
    """The saved assets are readable but older than their sources."""


def asset_file(package):
    return CONTENT / (package.removeprefix("/Game/") + ".uasset")


def stand_in_unreal():
    """Enough of `unreal` for the peer modules to import and for digest(): real paths, vectors and names."""
    u = mock.MagicMock(name="unreal")
    u.Paths.project_dir.return_value = str(PROJECT) + "/"
    u.Paths.convert_relative_path_to_full.side_effect = lambda path: path

    class Vector:
        static_struct = staticmethod(lambda: None)

        def __init__(self, x=0.0, y=0.0, z=0.0):
            self.x, self.y, self.z = x, y, z

    u.Vector = Vector
    u.Name = str  # peer_reach hashes str(Name("carry:<id>"))
    return u


def peer_signature(measurements):
    sys.modules["unreal"] = stand_in_unreal()
    sys.path.insert(0, str(TOOLS / "python"))
    import build_network_peers as peers
    for name, module in list(sys.modules.items()):
        # every module that reads the export reads Import/measurements.json; point them at the given file
        if hasattr(module, "MEASUREMENTS") and str(getattr(module, "__file__", "")).startswith(str(TOOLS / "python")):
            module.MEASUREMENTS = Path(measurements)
    # bool(ref(path)): whether the avatar rig, its looks and the indoor cat exist (all versioned)
    exists = [asset_file(path).is_file() for path in (peers.RIG, peers.LOOK, peers.CAT)]
    return peers, peers.digest(*exists)


def lighting_reader():
    spec = importlib.util.spec_from_file_location("check_lighting", TOOLS / "check-lighting.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("measurements", type=Path, help="measurements.json from the current export")
    args = parser.parse_args()
    peers, expected = peer_signature(args.measurements)
    reader = lighting_reader()
    stale = []
    for package, stamp in ((peers.PEER, expected), (peers.RECEIVER, expected),
                           (peers.peer_badge.MATERIAL, peers.peer_badge.stamp())):
        blob = asset_file(package).read_bytes()
        if blob.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
            raise ValueError(f"{asset_file(package)} is an LFS pointer: git lfs pull it first")
        actual = reader.blueprint_signature(blob, package, peers.TAG)
        if actual != stamp:
            stale.append(f"{package} has {actual}, expected {stamp}")
    if stale:
        raise Stale("stale remote player assets: " + "; ".join(stale) + ". "
                         "On Windows lock both peer Blueprints and M_LundenPeerBadge, run tools/unreal-engine/run-python.ps1 "
                         "tools/unreal-engine/python/build_network_peers.py with the current export in unreal/Lunden/Import, "
                         "and commit the rebuilt assets.")
    print(f"Peer Blueprints and badge material {peers.TAG} match the current peer sources: {expected}")


if __name__ == "__main__":
    try:
        main()
    except Stale as error:
        print(f"Peer check: {error}", file=sys.stderr)
        sys.exit(STALE_EXIT)
    except (ValueError, OSError, RuntimeError, struct.error, KeyError) as error:
        sys.exit(f"Peer check failed: {error}")
