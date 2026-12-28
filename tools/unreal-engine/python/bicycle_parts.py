"""#3033: split a parked bicycle's imported parts into what turns while it is ridden: the two wheels, the crank and the
two pedals (src/bikeride.js bikeVertexParts / bikeVertexAt, src/bikeshader.js). The web turns these in a vertex shader
from a per-vertex class; Unreal turns separate mesh actors on pivots instead (build_yard_bicycle.py), so each exported
part (frame, tyres, metal, spokes, or the courtyard's and bike rooms' merged solid and spokes) is cut into its turning
pieces and a fixed remainder.

The cut is by connected piece rather than by vertex: the exported triangles are unwelded, so the vertices are welded by
position and every welded piece (a tyre's torus, a rim, a hub, a spoke card, a crank arm, a pedal) goes whole to one
class, as the web's position rules place it (bike frame: x forward, y up, z right; the hubs at x -0.50 / 0.42 and
y 0.34, the crank axle at (-0.05, 0.36), the pedals on the right, z > 0.05, BIKE_RIDE / bikeride.js HUB_R, HUB_F, CRANK).
A whole piece never stretches between a turning and a fixed vertex as a per-vertex cut would.

#3226: the own bike's steered pieces (bikeVertexParts `steered`: the vertices forward of x 0.28) turn about the vertical
axis at BIKE_RIDE.steerPivotX. By whole piece, a fixed piece lying wholly forward of x 0.28 (the fork legs, the stem, the
handlebar and its grips, the front fender and the lamp) is "steer"; the front wheel's pieces hang on their hub pivot under
the steering pivot. The frame itself (its tubes welded into one piece reaching the head tube) stays fixed, as on a real
bike; the web's per-vertex rule bends the tubes' front ends with the bar.
"""

import math

import unreal as u

ASSETS = u.EditorAssetLibrary
# bikeride.js (HUB_R, HUB_F, HUB_Y, CRANK) and the pedals' centres in bikeVertexAt (c0y 0.53 / 0.19), in cm
HUBS = {"rear": -50.0, "front": 42.0}
HUB_Y = 34.0
CRANK = (-5.0, 36.0)
PEDAL_Y = {"pedal-up": 53.0, "pedal-down": 19.0}
PEDAL_Z = 11.5  # the pedal boxes' centre to the right (bikeGeometry: z 0.115)
WHEEL_HALF_WIDTH = 5.6  # bikeVertexParts 'metal': |z| < 0.056 (the hubs reach 0.05, the fork legs start at 0.035)
WHEEL_SPAN = 37.0  # a wheel piece's half extent: the tyre's outer radius 0.35 m, the spoke card 0.33 m
CENTRED = 3.0  # a wheel piece is centred on its hub (the fenders and the lamp are not)
CRANK_REACH = 20.0  # bikeVertexParts: within 0.2 m of the crank axle and |z| > 0.05 (the bike rooms' bikes have a left arm and pedal too)
PEDAL_OFF = 12.0  # a pedal's centre is 0.17 m from the axle, an arm's 0.085 m
STEER_X = 28.0  # bikeVertexParts: steered = x > 0.28 (bicycle-contract.json turn.steerXCm)
STEER_PIVOT = (37.5, 0.0, HUB_Y)  # BIKE_RIDE.steerPivotX (turn.steerPivotXCm), on the vertical axis through the fork
CLASSES = ("fixed", "rear", "front", "crank", "pedal-up", "pedal-down", "steer")
PIVOTS = {"rear": (HUBS["rear"], 0.0, HUB_Y), "front": (HUBS["front"], 0.0, HUB_Y), "crank": (CRANK[0], 0.0, CRANK[1]),
          "pedal-up": (CRANK[0], PEDAL_Z, PEDAL_Y["pedal-up"]), "pedal-down": (CRANK[0], PEDAL_Z, PEDAL_Y["pedal-down"])}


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
    for name, hx in HUBS.items():
        if (abs(cx - hx) < CENTRED and abs(cy - HUB_Y) < CENTRED and max(abs(min(zs)), abs(max(zs))) < WHEEL_HALF_WIDTH
                and max(xs) - min(xs) < 2 * WHEEL_SPAN and max(ys) - min(ys) < 2 * WHEEL_SPAN):
            return name
    if abs(cz) > 5 and all(math.hypot(x - CRANK[0], y - CRANK[1]) < CRANK_REACH for x, y in zip(xs, ys)):
        if abs(cy - CRANK[1]) > PEDAL_OFF:
            return "pedal-up" if cy > CRANK[1] else "pedal-down"
        return "crank"
    return "fixed"


def steered(points):
    """#3226: a fixed piece wholly forward of STEER_X turns with the handlebar."""
    return min(p[0] for p in points) > STEER_X


def split(mesh, transform, home, yaw_deg):
    """{class: [triangle index]} for one imported part at its world transform, the bike at `home` turned `yaw_deg`
    (#3226: a fixed piece forward of the head tube is "steer")."""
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
