"""#3033: split a parked bicycle's imported parts into what turns while it is ridden: the two wheels, the crank and the
two pedals. The web turns these in a vertex shader from Foundry's per-vertex class (src/bikemodel.js, `cyclePart`); Unreal
turns separate mesh actors on pivots instead (build_yard_bicycle.py), so each exported part (paint, fittings and spokes, or
the courtyard's and bike rooms' merged solid and spokes) is cut into its turning pieces and a fixed remainder.

The cut is by connected piece: the exported triangles are unwelded, so the vertices are welded by position and every welded
piece (a tyre, a rim, a hub, one side's spokes, a crank arm, a pedal block) goes whole to one class. Foundry's classes never
split a piece either, and tests/bicycle_parts_test.py compares every piece of the real model with them. The places come from
bicycle-contract.json `model`, which the web's own model writes (#3526), in the bike's frame: x forward, y up, z right.

#3226, #3526: what turns with the handlebar (fork, mudguard and its stays, lamp, stem, bar, grips, bell and cables) is
"steer", about the leaning steering axis STEER_PIVOT / STEER_TILT; the front wheel's pieces hang on their hub pivot under it.
"""

import json
import math
from pathlib import Path

import unreal as u

ASSETS = u.EditorAssetLibrary
CONTRACT = Path(__file__).resolve().parents[1] / "bicycle-contract.json"
MODEL = json.loads(CONTRACT.read_text(encoding="utf-8"))["model"]  # cm, bike frame: x forward, y up, z right
HUBS = {"rear": MODEL["rear"][0], "front": MODEL["front"][0]}
HUB_Y = MODEL["rear"][1]
CRANK = tuple(MODEL["crank"])
PEDALS = {"pedal-up": MODEL["right"], "pedal-down": MODEL["left"]}  # at rest the right pedal is up
WHEEL_HALF_WIDTH = 5.85  # a wheel piece's half width: the hubs reach 5.8, the frame's ends and axle nuts stand outside them
CENTRED = 1.0  # a wheel piece is centred on its hub (the mudguards, the lamp and the chain guard are not)
WHEEL_REACH = 34.0  # ... or is a reflector: small, flat between the spokes and wholly within the rim
REFLECTOR = 6.0
CRANK_SIDE = 4.0  # the chainring and the axle end outside this; the frame's bracket shell is narrower
PEDAL_SIDE = 10.0  # a pedal's pieces are centred farther out than the arms
STEER_PIVOT = (MODEL["steerAt"][0], 0.0, MODEL["steerAt"][1])
STEER_TILT = MODEL["steerTiltDeg"]  # how far the steering axis leans back from the vertical
STEER_AHEAD = 1.0  # a piece centred this far ahead of the steering axis turns with it (the head tube and its cups are on it)
GUARD_REACH = 38.5  # ... and so does all that stays this near the front hub (the mudguard and its stays)
BAR_Y, BAR_X = 87.5, 14.0  # ... and all that reaches above the head tube in front of the saddle (the stem and the bar)
CLASSES = ("fixed", "rear", "front", "crank", "pedal-up", "pedal-down", "steer")
PIVOTS = {"rear": (HUBS["rear"], 0.0, HUB_Y), "front": (HUBS["front"], 0.0, HUB_Y), "crank": (CRANK[0], 0.0, CRANK[1]),
          **{name: (x, z, y) for name, (x, y, z) in PEDALS.items()}}


def frame(home, yaw_deg):
    """World cm -> the bike's own frame (cm: forward, up, right) at `home` turned `yaw_deg`."""
    a = math.radians(yaw_deg)
    f, r = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    hx, hy, hz = home

    def local(p):
        dx, dy = p.x - hx, p.y - hy
        return (dx * f[0] + dy * f[1], p.z - hz, dx * r[0] + dy * r[1])
    return local


def world(home, yaw_deg, at):
    """The bike's own frame (forward, right, up in cm) -> a world point."""
    a = math.radians(yaw_deg)
    x, right, up = at
    return u.Vector(home[0] + x * math.cos(a) - right * math.sin(a), home[1] + x * math.sin(a) + right * math.cos(a),
                    home[2] + up)


def pieces(desc, positions):
    """Triangles grouped by connected piece (vertices welded by position to 0.01 cm), each triangle's welded corners and
    the welded points."""
    weld, points = {}, []
    keys = []
    for p in positions:
        key = (round(p[0], 2), round(p[1], 2), round(p[2], 2))
        if key not in weld:
            weld[key] = len(points)
            points.append(p)
        keys.append(weld[key])
    parent = list(range(len(weld)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    triangles = []
    for t in range(desc.get_triangle_count()):
        # (the binding returns the three corners last, after three uninitialised slots)
        raw = list(desc.get_triangle_vertices(u.TriangleID(t)))
        if len(raw) < 3 or any(v.id_value >= len(keys) for v in raw[-3:]):
            raise RuntimeError(f"triangle {t} of {len(keys)} vertices: {[v.id_value for v in raw]}")
        corners = [keys[v.id_value] for v in raw[-3:]]
        triangles.append(corners)
        a = root(corners[0])
        for c in corners[1:]:
            b = root(c)
            if a != b:
                parent[b] = a
    groups = {}
    for t, corners in enumerate(triangles):
        groups.setdefault(root(corners[0]), []).append(t)
    return groups, triangles, points


def classify_piece(points):
    xs, ys, zs = zip(*points)
    cx, cy, cz = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2
    side = max(abs(min(zs)), abs(max(zs)))
    small = max(max(xs) - min(xs), max(ys) - min(ys)) < REFLECTOR
    for name, hx in HUBS.items():
        if side < WHEEL_HALF_WIDTH and (abs(cx - hx) < CENTRED and abs(cy - HUB_Y) < CENTRED
                                        or small and all(math.hypot(x - hx, y - HUB_Y) < WHEEL_REACH for x, y in zip(xs, ys)) and side < 2):
            return name
    if abs(cz) > PEDAL_SIDE:
        for name, (x, y, z) in PEDALS.items():
            if cz * z > 0 and abs(cx - x) < 5 and abs(cy - y) < 2:
                return name
    arm = abs(PEDALS["pedal-up"][1] - CRANK[1]) / 2
    if side > CRANK_SIDE and abs(cx - CRANK[0]) < CENTRED and (abs(cy - CRANK[1]) < CENTRED or side > 5 and abs(abs(cy - CRANK[1]) - arm) < CENTRED):
        return "crank"
    return "fixed"


def steered(points):
    """#3226: whether a fixed piece turns with the handlebar."""
    xs, ys, _ = zip(*points)
    lean = math.radians(STEER_TILT)
    ahead = ((min(xs) + max(xs)) / 2 - STEER_PIVOT[0]) * math.cos(lean) + ((min(ys) + max(ys)) / 2 - STEER_PIVOT[2]) * math.sin(lean)
    return (ahead > STEER_AHEAD or max(ys) > BAR_Y and min(xs) > BAR_X
            or all(math.hypot(x - HUBS["front"], y - HUB_Y) < GUARD_REACH for x, y in zip(xs, ys)))


def split(mesh, transform, home, yaw_deg):
    """{class: [triangle index]} for one imported part at its world transform, the bike at `home` turned `yaw_deg`
    (#3226: a fixed piece that turns with the handlebar is "steer")."""
    desc = mesh.get_static_mesh_description(0)
    local = frame(home, yaw_deg)
    positions = [local(transform.transform_location(desc.get_vertex_position(u.VertexID(i))))
                 for i in range(desc.get_vertex_count())]
    groups, triangles, points = pieces(desc, positions)
    out = {}
    for tris in groups.values():
        corner_ids = {c for t in tris for c in triangles[t]}
        corners = [points[c] for c in corner_ids]
        kind = classify_piece(corners)
        if kind == "fixed" and steered(corners):
            kind = "steer"
        out.setdefault(kind, []).extend(tris)
    return out


def build_mesh(source, path, keep, check):
    """A copy of `source` holding only the triangles `keep` (its materials, normals, uv and colours kept)."""
    if check:
        if not ASSETS.does_asset_exist(path):
            raise RuntimeError("Build the bicycle part " + path + " before checking it")
        return ASSETS.load_asset(path)
    if ASSETS.does_asset_exist(path):
        target = ASSETS.load_asset(path)
        # (an earlier cut of the same piece is kept: cutting takes a few seconds a mesh)
        if target and target.get_static_mesh_description(0).get_triangle_count() == len(keep):
            return target
    else:
        target = ASSETS.duplicate_asset(source.get_path_name(), path)
    if not target:
        raise RuntimeError("Could not create " + path)
    # (a mesh hands out its own mesh description, not a copy: cut a scratch copy so the source stays whole for its other
    # classes and the other bikes sharing it)
    scratch_path = path + "_Cut"
    if ASSETS.does_asset_exist(scratch_path):
        ASSETS.delete_asset(scratch_path)
    scratch = ASSETS.duplicate_asset(source.get_path_name(), scratch_path)
    desc = scratch.get_static_mesh_description(0)
    wanted = set(keep)
    for t in range(desc.get_triangle_count()):
        if t not in wanted:
            desc.delete_polygon(u.PolygonID(t))
    target.build_from_static_mesh_descriptions([desc], False, False)
    ASSETS.delete_loaded_asset(scratch)
    if not ASSETS.save_loaded_asset(target, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return target
