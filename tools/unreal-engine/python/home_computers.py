"""The home computers as shared stations (#3024): the gaming desk's curved monitor (`pc-home`, Speldatorn) and Tilly's
laptop on the vanity (`laptop-home`, Laptopen) get the clubhouse computers' BP_LundenLime (#2691, #2693): power, control,
app choice (start page, Klossar, YouTube) and the controller's picture through the room, a local Klossar computer
without it.

The web (src/config.js COMPUTER_MEDIA.stations, src/furniture.js gamingdesk's `appScreen`, src/laptop.js `screen`) draws
the app on a flat plane in front of each set's own screen. Here the plane stands where the imported set's screen glass is
(found by its exported material, as build_lounge_tv.py finds a TV's screen), facing the room: the gaming monitor's plane
just in front of its curve's edges (the web's COMPUTER_MEDIA.desk.homePlaneOffset puts it there too), the laptop's on its
glass, leaning back with the open lid (LAPTOP.open). Every part is attached to the furniture's root, so a rearranged desk
or laptop takes its computer along (furniture_layout.py moves the root).

The Lime canvas (clubhouseBlocks.canvas) keeps its own aspect: on the 0.8 x 0.34 m ultrawide it is drawn 0.58 m wide in
the middle (the rest of the curve stays dark glass); the web stretches its app canvas over the whole curve.

#3221, #3508: Olofs dator (`pc-olof`) is the landscape monitor on his desk (src/tillydesk.js computerStation,
TILLY_DESK.monitors[0]; the straight desk, which the export has). Both monitors' pictures are one mesh, so the
plane stands where TILLY_DESK puts the main monitor's glass in the desk's frame (its furniture root), checked against that
mesh, facing the desk's front. #3514: in the form for a corner (furniture_shape.py) the main monitor stands elsewhere, so
this computer hangs on a carrier of its own, which the desk slides there (ShapeCarrier), and that form's own parts light up
too.
"""

import json
import math
import re
from pathlib import Path

import unreal as u

import asset_reuse
import patio_glass_runtime as patio
from build_interaction import KIND_BUTTON, interactable, qmul, visibility_pick, yaw

REPO = Path(__file__).resolve().parents[3]
TAG = "home-computers:3024"
LIGHTS = "/Game/Lunden/Generated/HomeComputers"  # #3221: the lit materials of Olof's computer
KEYS_UP = 1.0    # cm: half the laptop base's pick height, over the base's 1.4 cm (LAPTOP.base; the pick sits on it)
FRONT_GAP = 0.4  # cm in front of the glass (the curve's edges for the gaming monitor), so the picture never flickers
                 # through it (*guess*, like the clubhouse stations' 1 cm)


def web_sizes():
    """The screens' sizes and the laptop's lid angle, read from the web's own builders (src/furniture.js, src/config.js)."""
    furniture = (REPO / "src/furniture.js").read_text(encoding="utf-8")
    config = (REPO / "src/config.js").read_text(encoding="utf-8")
    monitor = re.search(r"const R = ([\d.]+), sw = ([\d.]+), sh = ([\d.]+), ang = sw / R", furniture)
    laptop = re.search(r"export const LAPTOP = \{ w: ([\d.]+), d: ([\d.]+), base: [\d.]+, lid: [\d.]+, open: (\d+), px: \[(\d+), (\d+)\]",
                       config)
    stations = dict(re.findall(r"\{ id:'(pc-home|laptop-home|pc-olof)', name:'([^']+)'", config))
    colours = dict(re.findall(r"\{ id:'(pc-home|laptop-home|pc-olof)'.*?color:'#([0-9a-f]{6})'", config))
    desk = re.search(r"monitors: \[ \{ at: \[([-\d.]+),([-\d.]+),([-\d.]+)\], size: \[([\d.]+),([\d.]+),([\d.]+)\] \}", config)
    bezel = re.search(r"export const TILLY_DESK = \{.*?\n  bezel: ([\d.]+),", config, re.S)
    lights = re.findall(r"\b(blue|pink): 0x([0-9a-f]{6})", config[config.index("export const TILLY_DESK"):])[:2]
    if len(lights) != 2:
        raise RuntimeError("Could not read TILLY_DESK's light colours from src/config.js")
    if not (monitor and laptop and desk and bezel and len(stations) == 3 and len(colours) == 3):
        raise RuntimeError("Could not read the home computers' screens from src/furniture.js and src/config.js")
    w, d, open_deg, px, py = (float(v) for v in laptop.groups())
    sw = w - 0.026  # src/laptop.js: const sw = w - 0.026, shh = sw * L.px[1] / L.px[0]
    return {
        "pc-home": {"furniture": "f-gamingdesk-", "glass": "std_07080a_r12_m40_ds", "label": stations["pc-home"],
                    "accent": int(colours["pc-home"], 16), "screen": (100 * float(monitor.group(2)), 100 * float(monitor.group(3))),
                    "lean": 0.0, "curved": True},
        "laptop-home": {"furniture": "f-laptop-", "glass": "std_07080a_r10_m50", "label": stations["laptop-home"],
                        "accent": int(colours["laptop-home"], 16), "screen": (100 * sw, 100 * sw * py / px),
                        "lean": open_deg - 90, "curved": False,
                        # #3221: the keyboard's own E (src/laptop.js powerT: the base), half its depth and width in cm
                        "keys": (100 * d / 2, 100 * w / 2)},
        # #3221: the main monitor's glass in the desk's frame (metres: x across, y up, z out of the front; src/tillydesk.js:
        # the picture sits on the monitor's front face, inside its bezel)
        "pc-olof": {"furniture": "f-tillydesk-", "glass": "bas_000000_", "label": stations["pc-olof"],
                    "accent": int(colours["pc-olof"], 16), "lean": 0.0, "curved": False,
                    "screen": tuple(100 * (float(desk.group(i)) - 2 * float(bezel.group(1))) for i in (4, 5)),
                    "unlit": "bas_24272e_", "lights": {k: int(v, 16) for k, v in lights},
                    "local": (float(desk.group(1)), float(desk.group(2)), float(desk.group(3)) + float(desk.group(6)) / 2)},
    }


def roots(available):
    """{webId prefix: furniture root} by its webId tag."""
    found = {}
    for actor in available:
        for tag in map(str, actor.tags):
            if tag.startswith("webId:f-"):
                found.setdefault(tag[6:], actor)
    return found


def glass_of(available, root, key):
    name = next(str(t) for t in root.tags if str(t).startswith("furn_") and "__" not in str(t))
    parts = [a for a in available if "parent:" + name in map(str, a.tags) and isinstance(a, u.StaticMeshActor)]
    def source(a, i):
        found = patio.binding_source(a.static_mesh_component, i)
        return found.get_name() if found else ""
    glass = [a for a in parts if any(source(a, i) == key for i in range(a.static_mesh_component.get_num_materials()))]
    if len(glass) != 1:
        raise RuntimeError(f"{name}: expected one screen glass {key}, found {len(glass)}")
    return glass[0]


def desk_parts(available, root):
    """The desk's own meshes with the name of the exported material of each: [(actor, name)]."""
    name = next(str(t) for t in root.tags if str(t).startswith("furn_") and "__" not in str(t))
    def source(a):
        found = patio.binding_source(a.static_mesh_component, 0)
        return found.get_name() if found else ""
    return [(a, source(a)) for a in available if isinstance(a, u.StaticMeshActor) and "parent:" + name in map(str, a.tags)]


def desk_screens(available, root, info):
    """The one mesh of both monitors' pictures (the web's switched-off screen atlas)."""
    screens = [a for a, source in desk_parts(available, root) if source.startswith(info["glass"]) and "_tex_" in source]
    if len(screens) != 1:
        raise RuntimeError(f"{info['label']}: expected one exported screen mesh on the desk, found {len(screens)}")
    return screens[0]


def desk_screen(available, root, info):
    """#3221: the main monitor's glass centre in the world, from the desk's root; it must lie on the exported screen mesh.
    (centre, extent, front)"""
    centre, extent = desk_screens(available, root, info).get_actor_bounds(False)
    x, y, z = info["local"]
    transform = root.get_actor_transform()
    glass = u.MathLibrary.transform_location(transform, u.Vector(100 * x, 100 * z, 100 * y))  # (web x, y, z -> engine x, y, z)
    front = u.MathLibrary.transform_direction(transform, u.Vector(0, 1, 0))
    front = u.Vector(front.x, front.y, 0).normal()
    sw, sh = info["screen"]
    across = abs(glass.x - centre.x) * abs(front.y) + abs(glass.y - centre.y) * abs(front.x)
    depth = abs(glass.x - centre.x) * abs(front.x) + abs(glass.y - centre.y) * abs(front.y)
    # (the two monitors' glasses stand a little behind each other: the mesh's own depth, and what rounding adds)
    if (depth > extent.x * abs(front.x) + extent.y * abs(front.y) + .5
            or across + sw / 2 > extent.x * abs(front.y) + extent.y * abs(front.x) + 1 or abs(glass.z - centre.z) + sh / 2 > extent.z + 1):
        raise RuntimeError(f"{info['label']}: the monitor's glass from TILLY_DESK is not on the exported screen: {glass} vs {centre} {extent}")
    return glass, u.Vector(.1, .1, .1), front


def light_parts(available, root, info):
    """#3221: the desk's meshes that light up with the computer (src/tillydesk.js deskPower): [(actor, "screens" | "blue" |
    "pink")]. The unlit (off) colour is shared, so the strip is told by its length, the mouse mark by its size and the two
    ring sets by which fan is larger."""
    def size(a):
        _, extent = a.get_actor_bounds(False)
        return 2 * max(extent.x, extent.y, extent.z)
    unlit = sorted((a for a, source in desk_parts(available, root) if source.startswith(info["unlit"])), key=size)
    if len(unlit) != 4 or not (size(unlit[0]) < 4 and size(unlit[-1]) > 90):
        raise RuntimeError(f"{info['label']}: expected the mouse mark, two fan ring sets and the LED strip, "
                           f"found {[round(size(a), 1) for a in unlit]}")
    mark, pink, blue, strip = unlit
    corner = [(a, str(tag)[6:]) for a in root.get_attached_actors() for tag in a.tags if str(tag).startswith("light:")]  # #3514
    if len(corner) != 5:
        raise RuntimeError(f"{info['label']}: expected five parts to light on the desk for a corner, found {len(corner)}")
    return [(desk_screens(available, root, info), "screens"), (strip, "blue"), (blue, "blue"), (pink, "pink"), (mark, "pink"), *corner]


def carrier(actors, available, root, tags):
    """#3514: what the computer hangs on, at the desk's own origin; the desk's form moves it (furniture_shape.py SetShape)."""
    web_id = next(str(t)[6:] for t in root.tags if str(t).startswith("webId:"))
    desk = next((a for a in available if a.get_actor_label() == "Shared furniture layout " + web_id), None)
    if desk is None:
        raise RuntimeError("No furniture layout for " + web_id)
    actor = actors.spawn_actor_from_class(u.StaticMeshActor, root.get_actor_location(), root.get_actor_rotation())
    actor.set_actor_label(f"Dator {web_id} plats")
    actor.tags = tags
    component = actor.static_mesh_component
    component.set_mobility(u.ComponentMobility.MOVABLE)
    component.set_collision_profile_name("NoCollision")
    snap = u.AttachmentRule.SNAP_TO_TARGET
    actor.attach_to_actor(root, "", snap, snap, snap, False)
    x, y = json.loads((REPO / "tools/unreal-engine/desk-corner.json").read_text(encoding="utf-8"))["screen"]
    desk.set_editor_properties({"ShapeCarrier": actor, "ShapeCarrierAt": u.Vector(x, y, 0)})
    return actor


def lit_material(name, off, colour):
    """An instance of the part's own (unlit) material with the web's lit colour; it keeps the screen texture."""
    lit = asset_reuse.fresh_instance(f"{LIGHTS}/MI_LundenDeskLight_{name}", off)
    u.MaterialEditingLibrary.set_material_instance_vector_parameter_value(lit, "BaseColorFactor", colour)
    u.MaterialEditingLibrary.update_material_instance(lit)
    got = u.MaterialEditingLibrary.get_material_instance_vector_parameter_value(lit, "BaseColorFactor")
    if max(abs(got.r - colour.r), abs(got.g - colour.g), abs(got.b - colour.b)) > 1e-3:
        raise RuntimeError(f"{off.get_path_name()}: the lit colour did not take: {got}")
    if not u.EditorAssetLibrary.save_loaded_asset(lit, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + lit.get_path_name())
    return lit


def axis_angle(axis, degrees):
    s = math.sin(math.radians(degrees) / 2)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(math.radians(degrees) / 2))


def placement(root, glass, info, canvas):
    """(centre, rotation, size cm, bearing, front) of the station's picture plane. `glass`: the set's screen actor, or
    (centre, extent, front) where the screen has no actor of its own (desk_screen)."""
    if isinstance(glass, tuple):
        centre, extent, front = glass
    else:
        centre, extent = glass.get_actor_bounds(False)
        here = root.get_actor_location()
        front = u.Vector(here.x - centre.x, here.y - centre.y, 0)
        if front.length() < 1:
            raise RuntimeError(f"{info['label']}: the screen stands at the root; no facing")
        front = front.normal()
    bearing = math.degrees(math.atan2(front.y, front.x))
    # the canvas's own aspect, as large as the set's screen allows
    sw, sh = info["screen"]
    aspect = canvas[0] / canvas[1]
    width, height = (sh * aspect, sh) if sw / sh > aspect else (sw, sw / aspect)
    # (the clubhouse plane's turn: the engine plane's U along screen-right, then upright)
    upright = u.Rotator(pitch=-90, yaw=bearing).quaternion()
    turned = yaw(-90).quaternion()
    q = qmul((upright.x, upright.y, upright.z, upright.w), (turned.x, turned.y, turned.z, turned.w))
    if info["lean"]:
        across = (-front.y, front.x, 0.0)
        for sign in (1, -1):
            lean = qmul(axis_angle(across, sign * info["lean"]), q)
            if u.Quat(*lean).rotate_vector(u.Vector(0, 0, 1)).z > 0:  # the lid leans back: its face looks up a little
                q = lean
                break
    rotation = u.Quat(*q).rotator()
    normal = u.Quat(*q).rotate_vector(u.Vector(0, 0, 1))
    depth = abs(front.x) * extent.x + abs(front.y) * extent.y
    out = depth if info["curved"] else 0.0  # (in front of the curve's edges; a flat glass is its own centre)
    at = u.Vector(centre.x, centre.y, centre.z) + front * out + normal * FRONT_GAP
    return at, rotation, (width, height), bearing, front, normal


def install(world, actors, canvas, cls, door, material, font, defaults, lime_tag, rgb):
    """Replace the home stations in the L1007 interaction level (`defaults`: the receiver's rules, catalogue and palette as
    the clubhouse stations get them; `lime_tag`: the tag BP_LundenLime's use event asks of its button); {station: receiver}."""
    available = list(actors.get_all_level_actors())
    for actor in available:
        if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace an old home computer part")
    available = list(actors.get_all_level_actors())
    pieces = roots(available)
    made = {}
    keep = u.AttachmentRule.KEEP_WORLD
    for ident, info in web_sizes().items():
        root = next((a for web_id, a in pieces.items() if web_id.startswith(info["furniture"])), None)
        if root is None:
            raise RuntimeError(f"The L1007 level has no {info['furniture']} for {ident}")
        glass = desk_screen(available, root, info) if "local" in info else glass_of(available, root, info["glass"])
        centre, rotation, (width, height), bearing, _, _ = placement(root, glass, info, canvas)
        role = f"clubhouse-blocks:{ident}:"
        portal = f"{ident}-blocks-local"
        tags = [u.Name(TAG), u.Name(lime_tag), u.Name("computer:" + ident)]
        face = actors.spawn_actor_from_class(u.StaticMeshActor, centre, rotation)
        face.set_actor_label(f"Dator {info['label']} · Klossar")
        face.tags = [*tags, u.Name(role + "surface")]
        component = face.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Plane"))
        component.set_material(0, material)
        component.set_collision_profile_name("NoCollision")
        face.set_actor_scale3d(u.Vector(width / 100, height / 100, 1))
        xyz = (centre.x, centre.y, centre.z)
        button = interactable(actors, door, portal, KIND_BUTTON, xyz, yaw(0), TargetOpen=False,
                              OpenLocation=centre, ClosedLocation=centre, OpenRotation=yaw(0), ClosedRotation=yaw(0))
        button.tags = [*button.tags, *tags]
        pick = visibility_pick(actors, button, f"Dator {info['label']} use", role + "pick", xyz,
                               (1.0, width / 2, height / 2), yaw(bearing))
        pick.tags = [*pick.tags, *tags]
        receiver = actors.spawn_actor_from_class(cls, centre)
        receiver.set_actor_label(f"{info['label']} Klossar controller")
        receiver.tags = [*tags, u.Name(role + "receiver")]
        receiver.set_editor_properties({"Surface": face, "Font": font, **defaults, "Station": ident, "Portal": portal,
                                        "Label": info["label"], "Accent": rgb(info["accent"])})
        if "lights" in info:  # #3221: lit while on (lime_lights.py)
            colours = {"screens": u.LinearColor(1, 1, 1, 1), **{k: rgb(v) for k, v in info["lights"].items()}}
            parts, on, off, made_lit = [], [], [], {}
            for part, kind in light_parts(available, root, info):
                dark = part.static_mesh_component.get_material(0)
                if kind not in made_lit:
                    made_lit[kind] = lit_material(kind, dark, colours[kind])
                parts.append(part)
                on.append(made_lit[kind])
                off.append(dark)
            receiver.set_editor_properties({"LightParts": parts, "LightOn": on, "LightOff": off})
        extra = []
        if "keys" in info:  # #3221: Laptopen's keyboard: on / off (lime_clips KeysPortal), the base under the open lid
            keys_portal = f"{ident}-keys"
            base = root.get_actor_location() + u.Vector(0, 0, KEYS_UP)
            at = (base.x, base.y, base.z)
            keys = interactable(actors, door, keys_portal, KIND_BUTTON, at, yaw(0), TargetOpen=False,
                                OpenLocation=base, ClosedLocation=base, OpenRotation=yaw(0), ClosedRotation=yaw(0))
            keys.tags = [*keys.tags, *tags]
            keys_pick = visibility_pick(actors, keys, f"Dator {info['label']} keys", role + "keys", at,
                                        (info["keys"][0], info["keys"][1], KEYS_UP), yaw(bearing))
            keys_pick.tags = [*keys_pick.tags, *tags]
            receiver.set_editor_property("KeysPortal", keys_portal)
            extra.append(keys)
        holder = carrier(actors, available, root, [u.Name(TAG)]) if "lights" in info else root
        for actor in (face, button, receiver, *extra):  # (the pick hangs on the button)
            actor.attach_to_actor(holder, "", keep, keep, keep, False)
        # the button puts itself at its Open/Closed pose as its parent's relative pose: on the furniture, that is its
        # place relative to the furniture's root (world values would send it, and its pick, far away at the first E)
        rel = button.root_component
        here, turn = rel.get_editor_property("relative_location"), rel.get_editor_property("relative_rotation")
        button.set_editor_properties({"OpenLocation": here, "ClosedLocation": here, "OpenRotation": turn, "ClosedRotation": turn})
        for keys in extra:  # (the same for the keyboard's button)
            rel = keys.root_component
            here, turn = rel.get_editor_property("relative_location"), rel.get_editor_property("relative_rotation")
            keys.set_editor_properties({"OpenLocation": here, "ClosedLocation": here, "OpenRotation": turn, "ClosedRotation": turn})
        made[ident] = receiver
    if not u.EditorLoadingAndSavingUtils.save_map(world, patio.LEVEL):
        raise RuntimeError("Could not save the home computers in the L1007 interaction level")
    return made


def check(actors):
    """The saved level: four parts per home station (surface, button, pick, receiver; #3221: Laptopen's keyboard button and
    pick too), the station's own, on its furniture."""
    live = list(actors.get_all_level_actors())
    for ident in web_sizes():
        parts = [a for a in live if a.actor_has_tag("computer:" + ident) and a.actor_has_tag(TAG)]
        want = 6 if "keys" in web_sizes()[ident] else 4  # (#3221: Laptopen's keyboard button and its pick)
        if len(parts) != want:
            raise RuntimeError(f"Expected the {want} parts of {ident}, found {len(parts)}")
        receiver = next((a for a in parts if a.actor_has_tag(f"clubhouse-blocks:{ident}:receiver")), None)
        if receiver is None or receiver.get_editor_property("Station") != ident or not receiver.get_attach_parent_actor():
            raise RuntimeError(f"{ident}: its receiver must be its own and ride on its furniture")
        button = next((a for a in parts if a.actor_has_tag(f"interact:{ident}-blocks-local")), None)
        if button is None or (button.get_editor_property("ClosedLocation")
                              - button.root_component.get_editor_property("relative_location")).length() > .1:
            raise RuntimeError(f"{ident}: its button must stay where it is on its furniture")
        lights = len(receiver.get_editor_property("LightParts"))
        if lights != (10 if "lights" in web_sizes()[ident] else 0):
            raise RuntimeError(f"{ident}: {lights} parts to light")
    return len(web_sizes())
