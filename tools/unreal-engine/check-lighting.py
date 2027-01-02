"""Verify the versioned sky Blueprint against measurements from export-world, without loading Unreal (#2385)."""
import argparse
import ast
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import sys
import types

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS / "python"))
from season_tags import season_tags
import sky_clouds
import stair_lamp
import window_light
import parasol_control
import patio_tone
import patio_glass_geometry
import lamp_emissive
import wet_ground  # #2611: pure (wet-params.json); the receipt hashes its PARAMS and file

PACKAGE = "/Game/Lunden/Lighting/BP_LundenSky"
ASSET = TOOLS.parents[1] / "unreal/Lunden/Content/Lunden/Lighting/BP_LundenSky.uasset"


# #3513: sources are pushed without the editor and rebuilt on Windows afterwards (#3467). "Waits for that rebuild" has its
# own exit code, so that CI can tell it from a broken check; it is still not zero for a release or a person who runs this.
STALE_EXIT = 3


class Stale(ValueError):
    """The saved asset is readable but older than its sources."""


def lighting_signature(measurements):
    # Run the actual pure specification and its dependencies. Importing the whole editor builder
    # would initialise reflected editor subsystems. Its raw file bytes are part of every existing signature.
    builder = TOOLS / "python/build_lighting.py"
    tree = ast.parse(builder.read_bytes(), filename=str(builder))
    definitions = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            definitions[node.name] = node
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            definitions[node.targets[0].id] = node
    wanted = set()
    pending = ["load_measurements", "spec_of", "spec_hash"]
    while pending:
        node = definitions[pending.pop()]
        if node not in wanted:
            wanted.add(node)
            pending.extend(n.id for n in ast.walk(node) if isinstance(n, ast.Name) and n.id in definitions)
    tree.body = [node for node in tree.body if node in wanted]
    # neutral_tonemap.py (#2396) builds an editor material and imports `unreal`; the specification only hashes its file.
    neutral_tonemap = types.SimpleNamespace(__file__=str(TOOLS / "python/neutral_tonemap.py"))
    build_window_light = types.SimpleNamespace(__file__=str(TOOLS / "python/build_window_light.py"))
    # The garage contract validator is pure, but its module's Blueprint tools require Unreal.
    garage_path = TOOLS / "python/garage_camera_exposure.py"
    garage_tree = ast.parse(garage_path.read_bytes(), filename=str(garage_path))
    garage_tree.body = [node for node in garage_tree.body if isinstance(node, ast.FunctionDef) and node.name == "checked"]
    garage_ns = {"math": math}
    exec(compile(garage_tree, str(garage_path), "exec"), garage_ns)
    garage_camera_exposure = types.SimpleNamespace(__file__=str(garage_path), checked=garage_ns["checked"])
    ns = dict(__file__=str(builder), Path=Path, hashlib=hashlib, json=json, math=math, season_tags=season_tags,
              sky_clouds=sky_clouds, stair_lamp=stair_lamp, neutral_tonemap=neutral_tonemap,
              window_light=window_light, build_window_light=build_window_light,
              parasol_control=parasol_control, patio_tone=patio_tone, patio_glass_geometry=patio_glass_geometry,
              lamp_emissive=lamp_emissive, garage_camera_exposure=garage_camera_exposure,
              wet_ground=wet_ground)
    exec(compile(tree, str(builder), "exec"), ns)
    return ns["spec_hash"](ns["spec_of"](ns["load_measurements"](measurements)))


class PackageReader(io.BytesIO):
    """The few UE 5.8 editor-package types needed by the summary and linker metadata tables."""

    def integer(self):
        return struct.unpack("<i", self.read(4))[0]

    def count(self):
        value = self.integer()
        if not 0 <= value <= len(self.getbuffer()) // 4:
            raise ValueError("invalid package table count")
        return value

    def string(self):
        length = self.integer()
        size = length if length >= 0 else -2 * length
        if size == 0:
            return ""
        raw = self.read(size)
        if len(raw) != size:
            raise ValueError("truncated FString")
        value = raw.decode("ascii" if length > 0 else "utf-16-le")
        if not value.endswith("\0"):
            raise ValueError("invalid FString terminator")
        return value[:-1]

    def utf8_string(self):
        length = self.count()  # the soft path serializes its UTF-8 subpath without a terminator
        raw = self.read(length)
        if len(raw) != length:
            raise ValueError("truncated soft object subpath")
        return raw.decode("utf-8")

    def name(self, names):
        index, number = self.integer(), self.integer()
        if not 0 <= index < len(names) or number < 0:
            raise ValueError("invalid FName")
        return names[index] if number == 0 else f"{names[index]}_{number - 1}"


def blueprint_signature(blob, package=PACKAGE, tag="Lunden.SpecHash"):
    # FPackageFileSummary, FLinkerLoad::SerializeSoftObjectPathList and SerializePackageMetaData.
    # The tag belongs to the Blueprint itself; arbitrary hashes or tags on other objects are irrelevant.
    # check-peers.py (#3361) reads BP_LundenPeer's and BPC_LundenNetworkPeers' Lunden.NetworkPeerBuild the same way.
    r = PackageReader(blob)
    if r.read(4) != bytes.fromhex("c1832a9e") or r.integer() != -9:
        raise ValueError(f"expected an Unreal 5.8 editor package (git lfs pull {package})")
    r.seek(16)
    if r.integer() != 1018:
        raise ValueError("unsupported Unreal package version (expected UE 5.8)")
    r.seek(48)
    versions = r.count()
    r.seek(20 * versions, 1)
    if r.string() != package or r.integer() & 0x80000000:
        raise ValueError(f"expected the uncooked {package} editor asset")
    name_count, name_offset = r.count(), r.integer()
    path_count, path_offset = r.count(), r.integer()
    r.string()  # localization ID
    r.seek(4 * 10, 1)  # gatherable text, exports, imports, cell exports and cell imports (count + offset)
    metadata_offset = r.integer()
    if not 0 < name_offset < path_offset < metadata_offset < len(blob):
        raise ValueError("invalid package table offsets")
    r.seek(name_offset)
    names = []
    for _ in range(name_count):
        names.append(r.string())
        r.seek(4, 1)  # name hashes
    r.seek(path_offset)
    paths = [(r.name(names), r.name(names), r.utf8_string()) for _ in range(path_count)]
    r.seek(metadata_offset)
    objects = r.count()
    r.count()  # number of root metadata entries, following the per-object entries
    found = []
    target = (package, package.rsplit("/", 1)[1], "")
    for _ in range(objects):
        index = r.integer()
        if not 0 <= index < len(paths):
            raise ValueError("invalid object metadata path")
        for _ in range(r.count()):
            name, value = r.name(names), r.string()
            if paths[index] == target and name == tag:
                found.append(value)
    if len(found) != 1 or not re.fullmatch(r"[0-9a-f]{64}", found[0]):
        raise ValueError(f"{package} needs exactly one valid {tag}")
    return found[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path, help="measurements.json from the current export")
    parser.add_argument("--sky-asset", type=Path, default=ASSET, help="hydrated BP_LundenSky.uasset for this checkout")
    args = parser.parse_args()
    expected = lighting_signature(args.measurements)
    blob = args.sky_asset.read_bytes()
    # A WSL checkout may hold only a pointer. An explicit hydrated copy must match that versioned object.
    if args.sky_asset != ASSET:
        pointer = ASSET.read_bytes()
        if pointer.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
            oid = re.search(rb"^oid sha256:([0-9a-f]{64})$", pointer, re.M)
            if not oid or hashlib.sha256(blob).hexdigest() != oid[1].decode():
                raise ValueError("--sky-asset does not match this checkout's LFS object")
        elif pointer != blob:
            raise ValueError("--sky-asset differs from this checkout's hydrated Blueprint")
    actual = blueprint_signature(blob)
    if actual != expected:
        raise Stale(f"stale Lighting assets: BP_LundenSky has {actual}, current lighting inputs require {expected}. "
                         "On Windows take the Lighting LFS locks, run tools/unreal-engine/run-python.ps1 "
                         "tools/unreal-engine/python/build_lighting.py with the current measurements.json, "
                         "and commit the rebuilt assets in unreal/Lunden/Content/Lunden/Lighting.")
    print(f"BP_LundenSky Lunden.SpecHash matches current lighting inputs: {actual}")


if __name__ == "__main__":
    try:
        main()
    except Stale as error:
        print(f"Lighting check: {error}", file=sys.stderr)
        sys.exit(STALE_EXIT)
    except (ValueError, OSError, RuntimeError, struct.error, KeyError, NameError) as error:
        sys.exit(f"Lighting check failed: {error}")
