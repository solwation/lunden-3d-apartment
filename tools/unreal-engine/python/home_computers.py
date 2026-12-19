"""The home computers as shared stations (#3024): the gaming desk's curved monitor (`pc-home`, Speldatorn) and Tilly's
laptop on the vanity (`laptop-home`, Laptopen) get the clubhouse computers' BP_LundenLime (#2691, #2693): power, control,
app choice (start page, Klossar, Meteoriter) and the controller's picture through the room, a local Klossar computer
without it.

The web (src/config.js COMPUTER_MEDIA.stations, src/furniture.js gamingdesk's `appScreen`, src/laptop.js `screen`) draws
the app on a flat plane in front of each set's own screen. Here the plane stands where the imported set's screen glass is
(found by its exported material, as build_lounge_tv.py finds a TV's screen), facing the room: the gaming monitor's plane
just in front of its curve's edges (the web's COMPUTER_MEDIA.desk.homePlaneOffset puts it there too), the laptop's on its
glass, leaning back with the open lid (LAPTOP.open). Every part is attached to the furniture's root, so a rearranged desk
or laptop takes its computer along (furniture_layout.py moves the root).

The Lime canvas (clubhouseBlocks.canvas) keeps its own aspect: on the 0.8 x 0.34 m ultrawide it is drawn 0.58 m wide in
the middle (the rest of the curve stays dark glass); the web stretches its app canvas over the whole curve.
`pc-olof` (Olofs dator) is not here: its monitor lives inside the Berdi secretary's writing flap (src/tillydesk.js), which
does not open in Unreal yet.
"""

import math
import re
from pathlib import Path

import unreal as u

import patio_glass_runtime as patio
from build_interaction import KIND_BUTTON, interactable, qmul, visibility_pick, yaw

REPO = Path(__file__).resolve().parents[3]
TAG = "home-computers:3024"
FRONT_GAP = 0.4  # cm in front of the glass (the curve's edges for the gaming monitor), so the picture never flickers
                 # through it (*guess*, like the clubhouse stations' 1 cm)


def web_sizes():
    """The screens' sizes and the laptop's lid angle, read from the web's own builders (src/furniture.js, src/config.js)."""
    furniture = (REPO / "src/furniture.js").read_text(encoding="utf-8")
    config = (REPO / "src/config.js").read_text(encoding="utf-8")
    monitor = re.search(r"const R = ([\d.]+), sw = ([\d.]+), sh = ([\d.]+), ang = sw / R", furniture)
    laptop = re.search(r"export const LAPTOP = \{ w: ([\d.]+), d: ([\d.]+), base: [\d.]+, lid: [\d.]+, open: (\d+), px: \[(\d+), (\d+)\]",
                       config)
    stations = dict(re.findall(r"\{ id:'(pc-home|laptop-home)', name:'([^']+)'", config))
    colours = dict(re.findall(r"\{ id:'(pc-home|laptop-home)'.*?color:'#([0-9a-f]{6})'", config))
    if not (monitor and laptop and len(stations) == 2 and len(colours) == 2):
        raise RuntimeError("Could not read the home computers' screens from src/furniture.js and src/config.js")
    w, _, open_deg, px, py = (float(v) for v in laptop.groups())
    sw = w - 0.026  # src/laptop.js: const sw = w - 0.026, shh = sw * L.px[1] / L.px[0]
    return {
        "pc-home": {"furniture": "f-gamingdesk-", "glass": "std_07080a_r12_m40_ds", "label": stations["pc-home"],
                    "accent": int(colours["pc-home"], 16), "screen": (100 * float(monitor.group(2)), 100 * float(monitor.group(3))),
                    "lean": 0.0, "curved": True},
        "laptop-home": {"furniture": "f-laptop-", "glass": "std_07080a_r10_m50", "label": stations["laptop-home"],
                        "accent": int(colours["laptop-home"], 16), "screen": (100 * sw, 100 * sw * py / px),
                        "lean": open_deg - 90, "curved": False},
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


def axis_angle(axis, degrees):
    s = math.sin(math.radians(degrees) / 2)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(math.radians(degrees) / 2))


def placement(root, glass, info, canvas):
    """(centre, rotation, size cm, bearing, front) of the station's picture plane."""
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
        glass = glass_of(available, root, info["glass"])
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
        for actor in (face, button, receiver):  # (the pick hangs on the button)
            actor.attach_to_actor(root, "", keep, keep, keep, False)
        # the button puts itself at its Open/Closed pose as its parent's relative pose: on the furniture, that is its
        # place relative to the furniture's root (world values would send it, and its pick, far away at the first E)
        rel = button.root_component
        here, turn = rel.get_editor_property("relative_location"), rel.get_editor_property("relative_rotation")
        button.set_editor_properties({"OpenLocation": here, "ClosedLocation": here, "OpenRotation": turn, "ClosedRotation": turn})
        made[ident] = receiver
    if not u.EditorLoadingAndSavingUtils.save_map(world, patio.LEVEL):
        raise RuntimeError("Could not save the home computers in the L1007 interaction level")
    return made


def check(actors):
    """The saved level: four parts per home station (surface, button, pick, receiver), the station's own, on its furniture."""
    live = list(actors.get_all_level_actors())
    for ident in web_sizes():
        parts = [a for a in live if a.actor_has_tag("computer:" + ident) and a.actor_has_tag(TAG)]
        if len(parts) != 4:
            raise RuntimeError(f"Expected the four parts of {ident}, found {len(parts)}")
        receiver = next((a for a in parts if a.actor_has_tag(f"clubhouse-blocks:{ident}:receiver")), None)
        if receiver is None or receiver.get_editor_property("Station") != ident or not receiver.get_attach_parent_actor():
            raise RuntimeError(f"{ident}: its receiver must be its own and ride on its furniture")
        button = next((a for a in parts if a.actor_has_tag(f"interact:{ident}-blocks-local")), None)
        if button is None or (button.get_editor_property("ClosedLocation")
                              - button.root_component.get_editor_property("relative_location")).length() > .1:
            raise RuntimeError(f"{ident}: its button must stay where it is on its furniture")
    return len(web_sizes())
