"""Build #3346's toilet lid, flush and paper (src/toilet.js #155/#321, src/toiletpaper.js #426) for the Windows game.

    run-python.ps1 tools/unreal-engine/python/build_toilet.py [--check | --force]

Data: tools/unreal-engine/toilet-contract.json (toilet-contract.mjs, from src/config.js TOILET / TOILET_PAPER) and the
export's toilets: the l1007 GLB's `int_toalettlocket_*` nodes (kind `interactive`) with their parts, told apart by what
they are, not by number: the hinge is the part with a child (the lid), the flush button the part in the chrome
material, the water the part in the toilet's water colour (TOILET.bowl.water).

BPC_LundenToilet (character row `Toilet` in player-extensions.json) spawns one BP_LundenToilet per toilet once its
level is in, attached to the toilet's own actor (so its frame is the toilet's: X along the wall, Y out of it, Z up),
and takes E through BPC_LundenHand.TryUse (toilet_hand.py):
- E on the toilet opens or shuts the lid (Toilet.toggle; sfx.lid, 0.4 s on as it lands); the hinge turns 93 degrees
  at 2.5 per s with a smoothstep. Opening counts `lids` (main.js bump('lids', 1, idOf(thing)), the toilet's id).
- E on the button's box over the tank flushes when the tank is full (Flush.toggle, TOILET.refill s): the button dips
  4 mm for 0.35 s, the water drains TOILET.bowl.flush.drop m in the first 15 % and rises again, sized to the bowl
  (the contract's samples of Flush.setLevel), sfx.flush plays; it counts `flushes` (the toilet's id + "#spola").
- Beside each toilet the holder with its roll (TOILET_PAPER, built from engine shapes): E on the roll pulls one sheet
  out (`pullTime` s, refused with the web's words: "Rullen är slut", "Riv av pappret först"), E on the strip hanging
  (once a sheet hangs and it is still) tears it off into the hand as a crumpled wad (sfx.crumple), sized by the sheets.
- With the wad in the hand E on a toilet (its lid or button) throws it in (the lid opens first, uncounted, as
  ToiletPaper.throwIn), it lands on the water (the Nerf's splat) and the toilet flushes (counted as a flush); as the
  flush runs it swirls away in TOILET_PAPER.swirl s and counts `toiletPaper`. E on a roll or strip with the wad in the
  hand says "Släng pappret i toaletten först". Taking anything else into the hand drops the wad (setHeld), as the web.
Not saved, as on the web's lid; the roll's sheets left start full every game (the web keeps them as a life item and
swaps a spent roll for a spare from the HAVBÄCK, #557, which is not in Unreal). Not built: the flush's swirl on the
water and the water running down the bowl (#321's emissive swirl and the sheet of runlets), the strip's perforation
texture and the hand's grip on the wad.
"""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import asset_reuse  # noqa: E402
import build_stats  # noqa: E402
import say_hud  # noqa: E402
import toilet_audio  # noqa: E402
from build_network_peers import local_value  # noqa: E402

ROOT = "/Game/Lunden/Toilet"
TOILET = ROOT + "/BP_LundenToilet"
COMPONENT = ROOT + "/BPC_LundenToilet"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
STATS = "/Game/Lunden/Stats/BPC_LundenStats"
WAD_MESH = "/Game/Lunden/Drawings/SM_LundenPaperBall"  # paper_ball.py: the drawings' crumpled ball (the web's wad is the same lumpy ball)
SOUNDS = {"Rustle": "/Game/Lunden/Drawings/SW_LundenPaperRustle", "Crumple": "/Game/Lunden/Drawings/SW_LundenPaperCrumple",
          "Splat": "/Game/Lunden/Nerf/Audio/SW_LundenNerfSplat"}  # sfx.paper, sfx.crumple (paper_ball.py), sfx.splat (nerf_audio.py)
REPO = Path(__file__).resolve().parents[3]
PROJECT = REPO / "unreal/Lunden"
CONTRACT = REPO / "tools/unreal-engine/toilet-contract.json"
GLB = PROJECT / "Import/l1007.glb"
SPEC_TAG = "Lunden.ToiletSpec"
T_FUNCTIONS = ("Init", "Shape", "Hang", "ToggleLid", "Flush", "Pull", "Tear", "Aim", "TakeWad", "DropWad", "WadIntoBowl",
               "SetLevel", "WadScale", "Step", "CountStat", "CountThing")
C_FUNCTIONS = ("Setup", "TryUse", "Step", "HandBusy", "Say", "CountStat", "CountThing")
K, A, S, G, M = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:", "KismetMathLibrary:"
TOL = 1.0  # cm round each E box when the hit point is sorted (the trace stops on the box's face)
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())


# --- the export's toilets ---------------------------------------------------------------------------------------------

def glb_json(path):
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise RuntimeError(f"{path} is no GLB")
    length, kind = struct.unpack_from("<II", data, 12)
    if kind != 0x4E4F534A:
        raise RuntimeError(f"{path}: the first chunk is not JSON")
    return json.loads(data[20:20 + length])


def toilets(water):
    """[{id, hinge, lid, button, pool}] from the export: the toilets and their parts' node ids."""
    gltf = glb_json(GLB)
    nodes, meshes, materials = gltf["nodes"], gltf.get("meshes", []), gltf.get("materials", [])

    def material(node):
        mesh = node.get("mesh")
        if mesh is None:
            return ""
        return " ".join(materials[p["material"]].get("name", "") for p in meshes[mesh]["primitives"] if "material" in p)

    found = []
    for node in nodes:
        extras = node.get("extras") or {}
        if extras.get("kind") != "interactive" or extras.get("name") != "toalettlocket":
            continue
        parts = [nodes[i] for i in node.get("children", [])]
        hinge = [p for p in parts if p.get("children")]
        button = [p for p in parts if material(p).startswith("std_d7dadc")]  # toilet.js chrome (0xd7dadc)
        pool = [p for p in parts if material(p).startswith("std_" + water)]  # its water (TOILET.bowl.water)
        if len(hinge) != 1 or len(hinge[0]["children"]) != 1 or len(button) != 1 or len(pool) != 1:
            raise RuntimeError(f"{node['name']}: cannot tell its hinge, button and water apart (re-export, or update build_toilet.py)")
        found.append({"id": node["name"], "hinge": hinge[0]["name"], "lid": nodes[hinge[0]["children"][0]]["name"],
                      "button": button[0]["name"], "pool": pool[0]["name"]})
    if not found:
        raise RuntimeError(f"No toilet (int_toalettlocket_*) in {GLB}")
    return sorted(found, key=lambda t: t["id"])


def read_spec():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    water = "%06x" % 0x3fa7d6
    return {"contract": contract, "toilets": toilets(water)}


# --- web metres in the toilet's frame -> Unreal centimetres in its actor's frame ------------------------------------------

def ue(p):
    """Web local [x, y, z] (m) -> the actor's [X, Y, Z] (cm): X along the wall, Y out of it, Z up (coordinates.mjs)."""
    return (100 * p[0], 100 * p[2], 100 * p[1])


def extent(size):
    return (50 * size[0], 50 * size[2], 50 * size[1])


# --- graph helpers ------------------------------------------------------------------------------------------------------

def num(g, value):
    """A constant through Conv_StringToDouble (a promotable operator drops a literal: unreal.md, the drawings' pitfalls)."""
    return g.pure(S + "Conv_StringToDouble", InString=repr(float(value)))


def inum(g, value):
    return g.pure(S + "Conv_StringToInt", InString=str(int(value)))


def d(g, v):
    return v if isinstance(v, u.BlueprintGraphPin) else num(g, v)


def i(g, v):
    return v if isinstance(v, u.BlueprintGraphPin) else inum(g, v)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=d(g, a), B=d(g, b))


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=d(g, a), B=d(g, b))


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=d(g, a), B=d(g, b))


def div(g, a, b):
    return g.op("Divide_DoubleDouble", A=d(g, a), B=d(g, b))


def less(g, a, b):
    return g.op("Less_DoubleDouble", A=d(g, a), B=d(g, b))


def lesseq(g, a, b):
    return g.op("LessEqual_DoubleDouble", A=d(g, a), B=d(g, b))


def greater(g, a, b):
    return g.op("Greater_DoubleDouble", A=d(g, a), B=d(g, b))


def ieq(g, a, b):
    return g.op("EqualEqual_IntInt", A=i(g, a), B=i(g, b))


def iless(g, a, b):
    return g.op("Less_IntInt", A=i(g, a), B=i(g, b))


def igeq(g, a, b):
    return g.op("GreaterEqual_IntInt", A=i(g, a), B=i(g, b))


def iadd(g, a, b):
    return g.op("Add_IntInt", A=i(g, a), B=i(g, b))


def both(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def either(g, a, b):
    return g.op("BooleanOR", A=a, B=b)


def no(g, a):
    return g.op("Not_PreBool", A=a)


def vec(g, x, y, z):
    return g.op("MakeVector", X=d(g, x), Y=d(g, y), Z=d(g, z))


def vadd(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def brk(g, v):
    node = g.node_of(M + "BreakVector", InVec=v)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def valid(g, obj):
    return g.pure(K + "IsValid", Object=obj)


def smooth(g, t):
    """t * t * (3 - 2 t)"""
    return mul(g, mul(g, t, t), sub(g, 3.0, mul(g, 2.0, t)))


def merge(g, *execs):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


def lset(g, name, value):
    """Set the function's local `name` (made by local_value) in the chain."""
    node = g.at(g.g.add_set_local_variable_node(name))
    g.step(node)
    pp.feed(node, name, value)


def sound_at(g, sound, location):
    g.run(G + "PlaySoundAtLocation", Sound=sound, Location=location)


def world_of(g, component):
    return g.pure("SceneComponent:K2_GetComponentLocation", target=component)


def text_vec(v):
    return f"(X={v[0]:.6f},Y={v[1]:.6f},Z={v[2]:.6f})"


# --- assets ---------------------------------------------------------------------------------------------------------------

def plain_material(name, hex_, roughness, metallic=0.0, two_sided=False):
    """A flat lit colour (the web's MeshStandardMaterial colour, roughness, metalness)."""
    path = f"{ROOT}/{name}"
    key = f"{hex_} {roughness} {metallic} {two_sided}"
    mat = pp.ASSETS.load_asset(path) if pp.ASSETS.does_asset_exist(path) else None
    if mat and pp.ASSETS.get_metadata_tag(mat, SPEC_TAG) == key:
        return mat
    mat = asset_reuse.fresh_material(path)
    edit = u.MaterialEditingLibrary
    mat.set_editor_property("two_sided", two_sided)
    srgb = [int(hex_[k:k + 2], 16) / 255 for k in (0, 2, 4)]
    colour = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in srgb]
    base = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -400, 0)
    base.set_editor_property("constant", u.LinearColor(*colour, 1.0))
    rough = edit.create_material_expression(mat, u.MaterialExpressionConstant, -400, 200)
    rough.set_editor_property("r", float(roughness))
    metal = edit.create_material_expression(mat, u.MaterialExpressionConstant, -400, 300)
    metal.set_editor_property("r", float(metallic))
    ok = all((edit.connect_material_property(base, "", u.MaterialProperty.MP_BASE_COLOR),
              edit.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS),
              edit.connect_material_property(metal, "", u.MaterialProperty.MP_METALLIC)))
    if not ok:
        raise RuntimeError("Could not wire " + path)
    edit.recompile_material(mat)
    pp.ASSETS.set_metadata_tag(mat, SPEC_TAG, key)
    save(mat)
    return mat


def save(asset):
    if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_name()}")


def fresh_blueprint(path, parent, functions):
    if pp.ASSETS.does_asset_exist(path):
        return pp.fresh_component(path, functions)
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    folder, name = path.rsplit("/", 1)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + path)
    return bp


def component(bp, name, cls):
    sub_ = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub_.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(sub_.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get(name)
    if handle is None:
        handle, reason = sub_.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=cls, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub_.rename_subobject(handle, u.Text(name)):
            raise RuntimeError(f"Could not add {name}: {reason}")
    return lib.get_object(sub_.k2_find_subobject_data_from_handle(handle))


# --- BP_LundenToilet ------------------------------------------------------------------------------------------------------

def toilet_actor(spec, mats, sounds):
    c = spec["contract"]
    T, P = c["toilet"], c["paper"]
    R = P["roll"]
    bp = fresh_blueprint(TOILET, u.Actor, T_FUNCTIONS)
    shapes = {"cylinder": "/Engine/BasicShapes/Cylinder", "sphere": "/Engine/BasicShapes/Sphere", "plane": "/Engine/BasicShapes/Plane"}
    axis_rot = {"x": u.Rotator(roll=0, pitch=90, yaw=0), "z": u.Rotator(roll=90, pitch=0, yaw=0)}  # the shape's Z onto X / Y

    def mesh(name, shape, at, rotation, scale, material, shadow=True):
        comp = component(bp, name, u.StaticMeshComponent)
        comp.set_editor_property("static_mesh", u.load_asset(shapes[shape]) if shape in shapes else shape)
        comp.set_material(0, material)
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", shadow)
        comp.set_editor_property("relative_location", u.Vector(*at))
        comp.set_editor_property("relative_rotation", rotation)
        comp.set_editor_property("relative_scale3d", u.Vector(*scale))
        return comp

    def box(name, centre, ext):
        comp = component(bp, name, u.BoxComponent)
        comp.set_editor_property("relative_location", u.Vector(*centre))
        comp.set_editor_property("box_extent", u.Vector(*ext))
        comp.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
        comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        comp.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
        comp.set_editor_property("generate_overlap_events", False)
        comp.set_editor_property("hidden_in_game", True)
        return comp

    for part in P["holder"]:
        at = ue(part["at"])
        if part["shape"] == "sphere":
            mesh(part["part"].capitalize(), "sphere", at, u.Rotator(), [2 * part["radius"]] * 3, mats["steel"])
        else:
            mesh(part["part"].capitalize(), "cylinder", at, axis_rot[part["axis"]],
                 [2 * part["radius"], 2 * part["radius"], part["length"]], mats["steel"])
    axis = ue(R["axis"])
    mesh("Paper", "cylinder", axis, axis_rot["x"], [2 * R["radius"], 2 * R["radius"], R["width"]], mats["paper"])
    mesh("Core", "cylinder", axis, axis_rot["x"], [2 * R["core"], 2 * R["core"], R["width"] + 0.001], mats["card"])
    mesh("Hole", "cylinder", axis, axis_rot["x"], [2 * R["hole"], 2 * R["hole"], R["width"] + 0.002], mats["hole"], False)
    mesh("Strip", "plane", axis, axis_rot["z"], [P["strip"]["width"], P["tail"], 1], mats["strip"], False)
    wad_mesh = u.load_asset(WAD_MESH)
    wad = mesh("Wad", wad_mesh, (0, 0, 0), u.Rotator(), (1, 1, 1), mats["paper"])
    wad.set_editor_property("visible", False)
    box("BodyBox", ue(T["bodyBox"]["centre"]), extent(T["bodyBox"]["size"]))
    box("FlushBox", ue(T["flushBox"]["centre"]), extent(T["flushBox"]["size"]))
    box("RollBox", ue(P["rollBox"]["centre"]), extent(P["rollBox"]["size"]))
    box("StripBox", axis, (50 * P["stripBox"]["width"], 50 * P["stripBox"]["depth"], 50 * P["tail"]))
    pp.compiled(bp)
    pp.variables(bp, {
        "Id": pp.STRING, "Base": ACTOR, "Hinge": ACTOR, "Lid": ACTOR, "Button": ACTOR, "Pool": ACTOR,
        "HingeRest": pp.ROT, "ButtonRest": pp.VEC, "PoolRest": pp.VEC, "PoolScaleRest": pp.VEC,
        "LidOpen": pp.BOOL, "LidT": pp.REAL, "LidMoves": pp.INT, "Refill": pp.REAL, "FlushT": pp.REAL, "Flushes": pp.INT,
        "Drop": pp.REAL, "Left": pp.INT, "Len": pp.REAL, "From": pp.REAL, "To": pp.REAL, "Anim": pp.REAL, "Radius": pp.REAL,
        "Pulls": pp.INT, "Tears": pp.INT, "StripCentre": pp.VEC, "StripExtent": pp.VEC,
        "WadState": pp.INT, "Sink": pp.REAL, "WadSheets": pp.INT, "WadSize": pp.REAL, "WadUnit": pp.REAL, "Thrown": pp.INT,
        "PoolScales": pp.array(pp.REAL), "PoolShifts": pp.array(pp.REAL),
        "FlushSound": SOUND, "LidOpenSound": SOUND, "LidCloseSound": SOUND, "RustleSound": SOUND, "CrumpleSound": SOUND,
        "SplatSound": SOUND})
    for name in ("LidOpen", "LidT", "Refill", "FlushT", "Flushes", "Drop", "Left", "Len", "Anim", "WadState", "Sink",
                 "WadSheets", "Thrown", "Pulls", "Tears", "Id"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # the test reads them
    me = pp.class_path(TOILET) + ":"
    install_toilet(bp, me, c)
    pp.compiled(bp)
    dflt = u.get_default_object(bp.generated_class())
    samples = T["flush"]["pool"]
    extent_max = max(wad_mesh.get_bounds().box_extent.x, wad_mesh.get_bounds().box_extent.y, wad_mesh.get_bounds().box_extent.z)
    for name, value in {"PoolScales": [float(s["scale"]) for s in samples], "PoolShifts": [100.0 * s["dz"] for s in samples],
                        "FlushSound": sounds["Flush"], "LidOpenSound": sounds["LidOpen"], "LidCloseSound": sounds["LidClose"],
                        "RustleSound": u.load_asset(SOUNDS["Rustle"]), "CrumpleSound": u.load_asset(SOUNDS["Crumple"]),
                        "SplatSound": u.load_asset(SOUNDS["Splat"]), "FlushT": 1.0, "Left": int(P["sheets"]),
                        # the ball's lumps reach about 1.1 x its radius (paper_ball.py lumpy(), the web's 0.72-1.12)
                        "WadUnit": 1.1 / extent_max}.items():
        dflt.set_editor_property(name, value)
    return bp


def install_toilet(bp, me, c):
    T, P = c["toilet"], c["paper"]
    R = P["roll"]
    ax, ay, az = ue(R["axis"])
    sheets, sheet, tail, hang = P["sheets"], 100 * P["sheet"], 100 * P["tail"], P["hang"]
    stats = c["stats"]
    build_stats.count_function(bp)
    build_stats.thing_function(bp)

    # Hang() -> N: the sheets hanging beyond the tail (Holder.hang)
    g, _ = pp.function(bp, "Hang", outputs=[("N", pp.INT)])
    g.ret(N=g.op("Round", A=div(g, sub(g, g.get("To"), tail), sheet)))

    # Shape(): Holder.shape: the roll's radius for the paper left, the strip from its front down Len, its E box
    g, _ = pp.function(bp, "Shape")
    k = g.op("Sqrt", A=div(g, g.op("Conv_IntToDouble", InInt=g.get("Left")), float(sheets)))
    g.set("Radius", add(g, 100 * R["core"], mul(g, 100 * (R["radius"] - R["core"]), k)))
    two_r = div(g, mul(g, g.get("Radius"), 2.0), 100.0)
    g.run("SceneComponent:SetRelativeScale3D", target=g.get("Paper"), NewScale3D=vec(g, two_r, two_r, R["width"]))
    g.run("SceneComponent:SetVisibility", target=g.get("Paper"), bNewVisibility=igeq(g, g.get("Left"), 1), bPropagateToChildren=False)
    shown = either(g, igeq(g, g.get("Left"), 1), greater(g, g.get("Len"), tail + 0.1))
    g.run("SceneComponent:SetVisibility", target=g.get("Strip"), bNewVisibility=shown, bPropagateToChildren=False)
    mid = sub(g, az, div(g, g.get("Len"), 2.0))
    g.run("SceneComponent:K2_SetRelativeLocation", target=g.get("Strip"), bSweep=False, bTeleport=True,
          NewLocation=vec(g, ax, add(g, ay, add(g, g.get("Radius"), 100 * P["strip"]["gap"])), mid))
    g.run("SceneComponent:SetRelativeScale3D", target=g.get("Strip"), NewScale3D=vec(g, P["strip"]["width"], div(g, g.get("Len"), 100.0), 1.0))
    g.set("StripCentre", vec(g, ax, add(g, ay, g.get("Radius")), mid))
    g.set("StripExtent", vec(g, 50 * P["stripBox"]["width"], 50 * P["stripBox"]["depth"], div(g, g.get("Len"), 2.0)))
    g.run("SceneComponent:K2_SetRelativeLocation", target=g.get("StripBox"), NewLocation=g.get("StripCentre"), bSweep=False, bTeleport=True)
    g.run("/Script/Engine.BoxComponent:SetBoxExtent", target=g.get("StripBox"), InBoxExtent=g.get("StripExtent"), bUpdateOverlaps=False)

    # Init(Id, Base, Hinge, Lid, Button, Pool): the export's actors; the moving ones made movable, their rest poses kept
    names = ("Id", "Base", "Hinge", "Lid", "Button", "Pool")
    g, p = pp.function(bp, "Init", [("For" + n, pp.STRING if n == "Id" else ACTOR) for n in names])
    for name in names:
        g.set(name, p["For" + name])
    for name in ("Hinge", "Lid", "Button", "Pool"):
        g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=p["For" + name]), NewMobility="Movable")

    def rest(actor):
        node = g.node_of(M + "BreakTransform", InTransform=g.pure("SceneComponent:GetRelativeTransform",
                                                                   target=g.pure("Actor:K2_GetRootComponent", target=actor)))
        return node
    g.set("HingeRest", pp.out(rest(p["ForHinge"]), "Rotation"))
    g.set("ButtonRest", pp.out(rest(p["ForButton"]), "Location"))
    pool = rest(p["ForPool"])
    g.set("PoolRest", pp.out(pool, "Location"))
    g.set("PoolScaleRest", pp.out(pool, "Scale"))
    for name, value in (("LidOpen", False), ("LidT", 0.0), ("Refill", 0.0), ("FlushT", 1.0), ("Drop", 0.0), ("Left", sheets),
                        ("Len", tail), ("From", tail), ("To", tail), ("Anim", 0.0), ("WadState", 0), ("Sink", -1.0)):
        g.set(name, value)
    g.run(me + "Shape")
    g.run("SceneComponent:SetVisibility", target=g.get("Wad"), bNewVisibility=False, bPropagateToChildren=False)

    # ToggleLid() -> Opened: Toilet.toggle and main.js's sfx.lid (as it lands, 0.4 s on: baked into the wave)
    g, _ = pp.function(bp, "ToggleLid", outputs=[("Opened", pp.BOOL)])
    g.set("LidOpen", no(g, g.get("LidOpen")))
    g.set("LidMoves", iadd(g, g.get("LidMoves"), 1))
    at = vadd(g, g.pure("Actor:K2_GetActorLocation", target=g.get("Base")), vec(g, 0.0, 0.0, 50.0))  # out({ y: p.y + 0.5 })
    shut = g.branch(g.get("LidOpen"))
    sound_at(g, g.get("LidOpenSound"), at)
    g.ret(Opened=True)
    f = g.fork(shut, 300)
    sound_at(f, f.get("LidCloseSound"), at)
    f.ret(Opened=False)

    # Flush() -> Flushed: Flush.toggle: only with a full tank
    g, _ = pp.function(bp, "Flush", outputs=[("Flushed", pp.BOOL)])
    filling = g.branch(lesseq(g, g.get("Refill"), 0.0))
    g.set("Refill", float(T["refill"]))
    g.set("FlushT", 0.0)
    g.set("Flushes", iadd(g, g.get("Flushes"), 1))
    sound_at(g, g.get("FlushSound"), g.pure("Actor:K2_GetActorLocation", target=g.get("Button")))
    g.ret(Flushed=True)
    g.fork(filling, 300).ret(Flushed=False)

    # Pull() -> Refusal: Holder.pull and the roll's blockedText (the hand's own refusal is the component's)
    g, _ = pp.function(bp, "Pull", outputs=[("Refusal", pp.STRING)])
    left = g.branch(igeq(g, g.get("Left"), 1))
    room = g.branch(iless(g, g.pure(me + "Hang", result="N"), hang))
    g.set("Left", iadd(g, g.get("Left"), -1))
    g.set("From", g.get("Len"))
    g.set("To", add(g, g.get("To"), sheet))
    g.set("Anim", float(P["pullTime"]))
    g.set("Pulls", iadd(g, g.get("Pulls"), 1))
    sound_at(g, g.get("RustleSound"), world_of(g, g.get("Paper")))
    g.ret(Refusal="")
    g.fork(left, 300).ret(Refusal=c["texts"]["empty"])
    g.fork(room, 500).ret(Refusal=c["texts"]["tearFirst"])

    # Tear() -> Sheets: Holder.tear: torn off at the perforation by the roll, the strip back to its tail
    g, _ = pp.function(bp, "Tear", outputs=[("Sheets", pp.INT)])
    n = local_value(g, "N", pp.INT, g.pure(me + "Hang", result="N"))
    none = g.branch(both(g, igeq(g, n, 1), lesseq(g, g.get("Anim"), 0.0)))
    for name in ("Len", "From", "To"):
        g.set(name, tail)
    g.set("Anim", 0.0)
    g.run(me + "Shape")
    g.set("Tears", iadd(g, g.get("Tears"), 1))
    sound_at(g, g.get("CrumpleSound"), world_of(g, g.get("Paper")))
    g.ret(Sheets=n)
    g.fork(none, 300).ret(Sheets=0)

    # Aim(HitActor, Mine, Point) -> Target: 0 not this toilet, 1 the toilet (its lid), 2 the flush button, 3 the roll,
    # 4 the strip (only once a sheet hangs and it is still: Holder.targets). `Mine`: the hit is one of this actor's boxes.
    g, p = pp.function(bp, "Aim", [("HitActor", ACTOR), ("Mine", pp.BOOL), ("Point", pp.VEC)], [("Target", pp.INT)])
    other = g.branch(p["Mine"])
    local = local_value(g, "Local", pp.VEC, g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform"), Location=p["Point"]))
    tol = vec(g, TOL, TOL, TOL)

    def inside(h, centre, ext):
        return h.op("IsPointInBox", Point=local, BoxOrigin=centre, BoxExtent=vadd(h, ext, tol))
    strip = g.branch(inside(g, g.get("StripCentre"), g.get("StripExtent")))
    still = g.branch(both(g, igeq(g, g.pure(me + "Hang", result="N"), 1), lesseq(g, g.get("Anim"), 0.0)))
    g.ret(Target=4)
    g.fork(still, 300).ret(Target=3)
    r = g.fork(strip, 500)
    roll = r.branch(inside(r, text_vec(ue(P["rollBox"]["centre"])), text_vec(extent(P["rollBox"]["size"]))))
    r.ret(Target=3)
    f = r.fork(roll, 700)
    button = f.branch(inside(f, text_vec(ue(T["flushBox"]["centre"])), text_vec(extent(T["flushBox"]["size"]))))
    f.ret(Target=2)
    f.fork(button, 900).ret(Target=1)
    # not a box of ours: one of the toilet's own actors (the lid, the porcelain), up to two attachments under its node
    o = g.fork(other, 1200)
    o.x = 300
    base = o.get("Base")
    direct = o.branch(o.op("EqualEqual_ObjectObject", A=p["HitActor"], B=base))
    o.ret(Target=1)
    o = o.fork(direct, 1400)
    up1 = local_value(o, "Up1", ACTOR, o.pure("Actor:GetAttachParentActor", target=p["HitActor"]))
    lost = o.branch(valid(o, up1))
    one = o.branch(o.op("EqualEqual_ObjectObject", A=up1, B=base))
    o.ret(Target=1)
    o = o.fork(one, 1600)
    up2 = o.pure("Actor:GetAttachParentActor", target=up1)
    two = o.branch(o.op("EqualEqual_ObjectObject", A=up2, B=base))
    o.ret(Target=1)
    o.fork(two, 1800).ret(Target=0)
    o.fork(lost, 2000).ret(Target=0)

    # WadScale(): the wad's mesh at its size (Wad.take's C.wad[0] .. C.wad[1] by the sheets)
    g, _ = pp.function(bp, "WadScale")
    k = g.op("FMin", A=1.0, B=div(g, g.op("Conv_IntToDouble", InInt=iadd(g, g.get("WadSheets"), -1)), float(hang - 1)))
    r0, r1 = 100 * P["wad"]["radius"][0], 100 * P["wad"]["radius"][1]
    g.set("WadSize", add(g, r0, mul(g, r1 - r0, k)))
    s = mul(g, g.get("WadSize"), g.get("WadUnit"))
    g.run("SceneComponent:SetWorldScale3D", target=g.get("Wad"), NewScale=vec(g, s, s, s))

    # TakeWad(Sheets): Wad.take: into the hand, crumpled
    g, p = pp.function(bp, "TakeWad", [("Sheets", pp.INT)])
    g.set("WadSheets", p["Sheets"])
    g.set("WadState", 1)
    g.set("Sink", -1.0)
    g.run(me + "WadScale")
    g.run("SceneComponent:SetVisibility", target=g.get("Wad"), bNewVisibility=True, bPropagateToChildren=False)

    # DropWad(): Wad.hide (thrown into another toilet, or something else taken into the hand)
    g, _ = pp.function(bp, "DropWad")
    g.set("WadState", 0)
    g.set("Sink", -1.0)
    g.run("SceneComponent:SetVisibility", target=g.get("Wad"), bNewVisibility=False, bPropagateToChildren=False)

    # WadIntoBowl(Sheets): Wad.drop: floating on this toilet's water (sfx.splat) until it flushes
    g, p = pp.function(bp, "WadIntoBowl", [("Sheets", pp.INT)])
    g.set("WadSheets", p["Sheets"])
    g.set("WadState", 2)
    g.set("Sink", 0.0)
    g.run(me + "WadScale")
    on = vadd(g, g.pure("Actor:K2_GetActorLocation", target=g.get("Pool")), vec(g, 0.0, 0.0, mul(g, g.get("WadSize"), P["wad"]["float"])))
    g.run("SceneComponent:K2_SetWorldLocation", target=g.get("Wad"), NewLocation=on, bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetVisibility", target=g.get("Wad"), bNewVisibility=True, bPropagateToChildren=False)
    sound_at(g, g.get("SplatSound"), g.pure("Actor:K2_GetActorLocation", target=g.get("Pool")))

    # SetLevel(DropM): Flush.setLevel: the water `DropM` m down, at the bowl's height there and sized to it
    samples = T["flush"]["pool"]
    last = len(samples) - 1
    g, p = pp.function(bp, "SetLevel", [("DropM", pp.REAL)])
    g.set("Drop", p["DropM"])
    at = local_value(g, "At", pp.REAL, g.op("FClamp", Value=div(g, p["DropM"], float(T["flush"]["sampleStep"])), Min=0.0, Max=float(last)))
    i0 = local_value(g, "I0", pp.INT, g.op("Min", A=g.op("FFloor", A=at), B=last - 1))
    frac = sub(g, at, g.op("Conv_IntToDouble", InInt=i0))
    scale = g.op("Lerp", A=g.item(g.get("PoolScales"), i0), B=g.item(g.get("PoolScales"), iadd(g, i0, 1)), Alpha=frac)
    shift = g.op("Lerp", A=g.item(g.get("PoolShifts"), i0), B=g.item(g.get("PoolShifts"), iadd(g, i0, 1)), Alpha=frac)
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Pool"), bSweep=False, bTeleport=True,
          NewRelativeLocation=vadd(g, g.get("PoolRest"), vec(g, 0.0, shift, mul(g, p["DropM"], -100.0))))
    g.run("Actor:SetActorRelativeScale3D", target=g.get("Pool"),
          NewRelativeScale=g.op("Multiply_VectorVector", A=g.get("PoolScaleRest"), B=vec(g, scale, scale, scale)))

    # Step(Delta): Toilet.update, Flush.update, Holder.update and Wad.update
    g, p = pp.function(bp, "Step", [("Delta", pp.REAL)])
    dt = p["Delta"]
    target = g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("LidOpen"))
    gap = sub(g, target, g.get("LidT"))
    g.set("LidT", add(g, g.get("LidT"), mul(g, g.op("SignOfFloat", A=gap), g.op("FMin", A=g.op("Abs", A=gap), B=mul(g, dt, float(T["lid"]["rate"]))))))
    turn = g.op("MakeRotator", Roll=mul(g, smooth(g, g.get("LidT")), -float(T["lid"]["degrees"])), Pitch=0.0, Yaw=0.0)
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("Hinge"), bSweep=False, bTeleport=True,
          NewRelativeRotation=g.op("ComposeRotators", A=turn, B=g.get("HingeRest")))
    g.set("Refill", g.op("FMax", A=0.0, B=sub(g, g.get("Refill"), dt)))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    then = [pp.out(seq, "then_1")]
    # the flush (Flush.update)
    g.branch(less(g, g.get("FlushT"), 1.0))
    g.set("FlushT", g.op("FMin", A=1.0, B=add(g, g.get("FlushT"), div(g, dt, float(T["refill"])))))
    secs = mul(g, g.get("FlushT"), float(T["refill"]))
    down = g.op("SelectFloat", A=100 * T["button"]["dip"], B=0.0, bPickA=less(g, secs, float(T["button"]["seconds"])))
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("Button"), bSweep=False, bTeleport=True,
          NewRelativeLocation=g.op("Subtract_VectorVector", A=g.get("ButtonRest"), B=vec(g, 0.0, 0.0, down)))
    t = g.get("FlushT")
    split = float(T["flush"]["drainUntil"])
    k = g.op("SelectFloat", A=div(g, t, split), B=sub(g, 1.0, div(g, sub(g, t, split), 1.0 - split)), bPickA=less(g, t, split))
    g.run(me + "SetLevel", DropM=mul(g, float(T["flush"]["drop"]), g.op("FMax", A=0.0, B=k)))
    # the paper coming off the roll (Holder.update)
    h = pp.Graph(g.g, then[0], bp)
    h.x, h.y = 300, 900
    seq2 = h.named("Utilities|FlowControl|Sequence")
    h.step(seq2, exec_out="then_0")
    h.branch(greater(h, h.get("Anim"), 0.0))
    h.set("Anim", h.op("FMax", A=0.0, B=sub(h, h.get("Anim"), dt)))
    e = smooth(h, sub(h, 1.0, div(h, h.get("Anim"), float(P["pullTime"]))))
    h.set("Len", add(h, h.get("From"), mul(h, sub(h, h.get("To"), h.get("From")), e)))
    h.run(me + "Shape")
    # the wad: in the hand on the camera; on the water; swirling away once the flush runs (Wad.update)
    w = pp.Graph(g.g, pp.out(seq2, "then_1"), bp)
    w.x, w.y = 300, 1500
    held = w.branch(ieq(w, w.get("WadState"), 1))
    cam = w.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    w.branch(valid(w, cam))
    frame = w.op("MakeTransform", Location=w.pure("PlayerCameraManager:GetCameraLocation", target=cam),
                 Rotation=w.pure("PlayerCameraManager:GetCameraRotation", target=cam), Scale="1,1,1")
    hx, hy, hz = P["wad"]["held"]  # the web camera's x right, y up, -z ahead
    w.run("SceneComponent:K2_SetWorldLocationAndRotation", target=w.get("Wad"), bSweep=False, bTeleport=True,
          NewLocation=w.op("TransformLocation", T=frame, Location=text_vec((-100 * hz, 100 * hx, 100 * hy))),
          NewRotation=w.op("ComposeRotators", A="(Pitch=40.0,Yaw=46.0,Roll=11.0)",
                           B=w.pure("PlayerCameraManager:GetCameraRotation", target=cam)))  # (rotation.set(0.4, 0.8, 0.2))
    b = w.fork(held, 1900)
    b.branch(ieq(b, b.get("WadState"), 2))
    start = b.branch(both(b, b.op("NearlyEqual_FloatFloat", A=b.get("Sink"), B=0.0, ErrorTolerance=0.0000001), less(b, b.get("FlushT"), 1.0)))
    b.set("Sink", 0.001)
    b2 = pp.Graph(b.g, None, bp)
    b2.x, b2.y = b.x, 2100
    node = merge(b2, start)
    pp.link(b.exec, pp.inp(node, "execute"))
    pool_at = b2.pure("Actor:K2_GetActorLocation", target=b2.get("Pool"))
    floating = b2.branch(greater(b2, b2.get("Sink"), 0.0))
    b2.set("Sink", add(b2, b2.get("Sink"), dt))
    kk = local_value(b2, "K", pp.REAL, b2.op("FMin", A=1.0, B=div(b2, b2.get("Sink"), float(P["swirl"]))))
    ang = mul(b2, b2.get("Sink"), float(P["wad"]["spin"]))
    rr = mul(b2, 100 * P["wad"]["swirlRadius"], sub(b2, 1.0, kk))
    b2.set("WadSize", b2.op("FMax", A=0.1, B=mul(b2, b2.get("WadSize"), sub(b2, 1.0, mul(b2, dt, float(P["wad"]["shrink"]))))))
    s = mul(b2, b2.get("WadSize"), b2.get("WadUnit"))
    b2.run("SceneComponent:SetWorldScale3D", target=b2.get("Wad"), NewScale=vec(b2, s, s, s))
    px, py, pz = brk(b2, pool_at)
    b2.run("SceneComponent:K2_SetWorldLocation", target=b2.get("Wad"), bSweep=False, bTeleport=True,
           NewLocation=vec(b2, add(b2, px, mul(b2, b2.op("Cos", A=ang), rr)), add(b2, py, mul(b2, b2.op("Sin", A=ang), rr)),
                           sub(b2, add(b2, pz, mul(b2, b2.get("WadSize"), P["wad"]["float"])), mul(b2, 100 * P["wad"]["sink"], kk))))
    b2.branch(b2.op("GreaterEqual_DoubleDouble", A=kk, B=num(b2, 1.0)))
    b2.run(me + "DropWad")
    b2.set("Thrown", iadd(b2, b2.get("Thrown"), 1))
    b2.run(me + "CountStat", Key=stats["paper"], Amount=1)  # main.js onThrown: bump('toiletPaper')
    fl = b2.fork(floating, 2500)
    fl.run("SceneComponent:K2_SetWorldLocation", target=fl.get("Wad"), bSweep=False, bTeleport=True,
           NewLocation=vadd(fl, pool_at, vec(fl, 0.0, 0.0, mul(fl, fl.get("WadSize"), P["wad"]["float"]))))

    ev = pp.events(bp)
    tick = pp.event(ev, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    ev.run(me + "Step", Delta=pp.out(tick, "DeltaSeconds"))


# --- BPC_LundenToilet -------------------------------------------------------------------------------------------------------

def toilet_component(spec, toilet_bp):
    c = spec["contract"]
    tclass = toilet_bp.generated_class()
    tpath = tclass.get_path_name()
    tref = pp.BP.get_object_reference_type(tclass)
    bp = fresh_blueprint(COMPONENT, u.ActorComponent, C_FUNCTIONS)
    pp.variables(bp, {"Ids": pp.array(pp.STRING), "BaseTags": pp.array(pp.NAME), "HingeTags": pp.array(pp.NAME),
                      "LidTags": pp.array(pp.NAME), "ButtonTags": pp.array(pp.NAME), "PoolTags": pp.array(pp.NAME),
                      "Toilets": pp.array(tref), "Ready": pp.BOOL, "Wait": pp.REAL, "Uses": pp.INT})
    for name in ("Ready", "Uses"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(COMPONENT) + ":"
    hand = pp.class_path(HAND)
    build_stats.count_function(bp)
    build_stats.thing_function(bp)
    say_hud.build(bp)

    def t_get(g, name, toilet):
        return g.get(name, tpath, toilet)

    def t_run(g, fn, toilet, **args):
        return g.run(tpath + ":" + fn, target=toilet, **args)

    # Setup() : the toilets' actors (their level streams in after BeginPlay); one BP_LundenToilet each, reused after a respawn
    g, _ = pp.function(bp, "Setup")
    have = g.pure(G + "GetAllActorsOfClass", result="OutActors", ActorClass=tpath)
    fresh = g.branch(g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=have),
                          B=g.pure(A + "Array_Length", TargetArray=g.get("BaseTags"))))
    g.run(A + "Array_Clear", TargetArray=g.get("Toilets"))
    old, _, got = g.loop(have)
    typed = g.cast(old, ["CastToActor"], u.Actor.static_class(), tclass)
    g.run(A + "Array_Add", TargetArray=g.get("Toilets"), NewItem=typed)
    gg = pp.Graph(g.g, got, bp)
    gg.x, gg.y = g.x, 300
    gg.set("Ready", True)
    s = g.fork(fresh, 600)
    s.x = 300
    tag, _, all_there = s.loop(s.get("BaseTags"))
    s.branch(s.op("Less_IntInt", A=s.pure(A + "Array_Length", TargetArray=s.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)), B=inum(s, 1)))
    s.ret()
    m = pp.Graph(s.g, all_there, bp)
    m.x, m.y = 300, 1000
    m.run(A + "Array_Clear", TargetArray=m.get("Toilets"))
    tag, j, done = m.loop(m.get("BaseTags"))

    def first(h, tags):
        return h.item(h.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=h.item(h.get(tags), j)), 0)
    base = local_value(m, "BaseActor", ACTOR, m.item(m.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag), 0))
    action = next(str(n) for n in m.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = m.named(action)
    pp.feed(spawn, "Class", tpath)
    pp.feed(spawn, "SpawnTransform", m.pure("Actor:GetTransform", target=base))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    m.step(spawn)
    made = local_value(m, "Made", tref, pp.out(spawn, "ReturnValue"))
    m.run("Actor:K2_AttachToActor", target=made, ParentActor=base, SocketName="None", LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    t_run(m, "Init", made, ForId=m.item(m.get("Ids"), j), ForBase=base, ForHinge=first(m, "HingeTags"),
          ForLid=first(m, "LidTags"), ForButton=first(m, "ButtonTags"), ForPool=first(m, "PoolTags"))
    m.run(A + "Array_Add", TargetArray=m.get("Toilets"), NewItem=made)
    d2 = pp.Graph(m.g, done, bp)
    d2.x, d2.y = 300, 1300
    d2.set("Ready", True)

    # HandBusy() -> Busy: something in the hand (a carried thing or a drawing sheet: the hand's HasHeld)
    g, _ = pp.function(bp, "HandBusy", outputs=[("Busy", pp.BOOL)])
    comp = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=hand)
    none = g.branch(valid(g, comp))
    typed = pp.cast_component(g, comp, HAND)
    g.ret(Busy=either(g, igeq(g, g.get("Held", hand, typed), 0), g.get("SheetHeld", hand, typed)))
    g.fork(none, 300).ret(Busy=False)

    # Step(Delta): find the toilets; a wad in the hand is gone once something else is taken (Wad.hide on setHeld)
    g, p = pp.function(bp, "Step", [("Delta", pp.REAL)])
    ready = g.branch(no(g, g.get("Ready")))
    g.set("Wait", sub(g, g.get("Wait"), p["Delta"]))
    g.branch(lesseq(g, g.get("Wait"), 0.0))
    g.set("Wait", 1.0)
    g.run(me + "Setup")
    r = g.fork(ready, 400)
    r.branch(r.pure(me + "HandBusy", result="Busy"))
    toilet, _, _ = r.loop(r.get("Toilets"))
    r.branch(ieq(r, t_get(r, "WadState", toilet), 1))
    t_run(r, "DropWad", toilet)

    # TryUse(HasHeld, HitActor, HitPoint) -> Used: E on a toilet, its button, a roll or a strip (main.js use(), ToiletPaper.aim)
    g, p = pp.function(bp, "TryUse", [("HasHeld", pp.BOOL), ("HitActor", ACTOR), ("HitPoint", pp.VEC)], [("Used", pp.BOOL)])
    nothing = g.branch(both(g, g.get("Ready"), valid(g, p["HitActor"])))
    target = local_value(g, "Target", pp.INT, 0)
    at = local_value(g, "At", pp.INT, -1)
    held_by = local_value(g, "HeldBy", pp.INT, -1)
    toilet, idx, done = g.loop(g.get("Toilets"))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    g.branch(ieq(g, t_get(g, "WadState", toilet), 1))
    lset(g, "HeldBy", idx)
    a = pp.Graph(g.g, pp.out(seq, "then_1"), bp)
    a.x, a.y = g.x, 300
    aimed = local_value(a, "Aimed", pp.INT, a.pure(tpath + ":Aim", target=toilet, result="Target", HitActor=p["HitActor"],
                                                    Mine=a.op("EqualEqual_ObjectObject", A=p["HitActor"], B=toilet), Point=p["HitPoint"]))
    a.branch(both(a, igeq(a, aimed, 1), ieq(a, target, 0)))
    lset(a, "Target", aimed)
    lset(a, "At", idx)
    h = pp.Graph(g.g, done, bp)
    h.x, h.y = 300, 700
    missed = h.branch(igeq(h, target, 1))
    h.set("Uses", iadd(h, h.get("Uses"), 1))
    b = local_value(h, "B", tref, h.item(h.get("Toilets"), at))
    # the wad in the hand at a toilet: in it goes, the lid up first, and it flushes (ToiletPaper.throwIn, main.js onFlush)
    not_throw = h.branch(both(h, igeq(h, held_by, 0), iless(h, target, 3)))
    sheets = local_value(h, "Sheets", pp.INT, t_get(h, "WadSheets", h.item(h.get("Toilets"), held_by)))
    t_run(h, "DropWad", h.item(h.get("Toilets"), held_by))
    shut = h.branch(no(h, t_get(h, "LidOpen", b)))
    t_run(h, "ToggleLid", b)
    hh = pp.Graph(h.g, None, bp)
    hh.x, hh.y = h.x, h.y
    node = merge(hh, shut)
    pp.link(h.exec, pp.inp(node, "execute"))
    t_run(hh, "WadIntoBowl", b, Sheets=sheets)
    flushed = hh.branch(hh.pure(tpath + ":Flush", target=b, result="Flushed"))
    hh.run(me + "CountThing", Key=c["stats"]["flush"], Id=hh.pure(S + "Concat_StrStr", A=t_get(hh, "Id", b), B="#spola"))
    hh.ret(Used=True)
    hh.fork(flushed, hh.y + 200).ret(Used=True)
    # the roll or the strip
    q = h.fork(not_throw, 1300)
    q.x = 300
    lid_or_button = q.branch(igeq(q, target, 3))
    wad = q.branch(igeq(q, held_by, 0))
    q.run(me + "Say", Text=c["texts"]["wadFirst"])
    q.ret(Used=True)
    q = q.fork(wad, 1500)
    busy = q.branch(no(q, p["HasHeld"]))
    strip = q.branch(ieq(q, target, 3))
    refusal = local_value(q, "Refusal", pp.STRING, q.pure(tpath + ":Pull", target=b, result="Refusal"))
    quiet = q.branch(q.pure(S + "NotEqual_StrStr", A=refusal, B=""))
    q.run(me + "Say", Text=refusal)
    q.ret(Used=True)
    q.fork(quiet, 1700).ret(Used=True)
    q.fork(busy, 1900).ret(Used=False)
    tq = q.fork(strip, 2100)
    n = local_value(tq, "Torn", pp.INT, tq.pure(tpath + ":Tear", target=b, result="Sheets"))
    none = tq.branch(igeq(tq, n, 1))
    t_run(tq, "TakeWad", b, Sheets=n)
    tq.ret(Used=True)
    tq.fork(none, 2300).ret(Used=True)
    # the toilet (its lid) or the flush button (main.js use(): kind 'lid' / 'flush')
    l = q.fork(lid_or_button, 2600)
    l.x = 300
    button = l.branch(ieq(l, target, 1))
    opened = l.branch(l.pure(tpath + ":ToggleLid", target=b, result="Opened"))
    l.run(me + "CountThing", Key=c["stats"]["lid"], Id=t_get(l, "Id", b))
    l.ret(Used=True)
    l.fork(opened, 2800).ret(Used=True)
    fb = l.fork(button, 3000)
    ok = fb.branch(fb.pure(tpath + ":Flush", target=b, result="Flushed"))
    fb.run(me + "CountThing", Key=c["stats"]["flush"], Id=fb.pure(S + "Concat_StrStr", A=t_get(fb, "Id", b), B="#spola"))
    fb.ret(Used=True)
    fb.fork(ok, 3200).ret(Used=True)
    h.fork(missed, 3400).ret(Used=False)
    g.fork(nothing, 3600).ret(Used=False)

    ev = pp.events(bp)
    tick = pp.event(ev, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    ev.run(me + "Step", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    dflt = u.get_default_object(bp.generated_class())
    rows = spec["toilets"]
    for name, value in {"Ids": [t["id"] for t in rows], "BaseTags": [u.Name(t["id"]) for t in rows],
                        "HingeTags": [u.Name(t["hinge"]) for t in rows], "LidTags": [u.Name(t["lid"]) for t in rows],
                        "ButtonTags": [u.Name(t["button"]) for t in rows], "PoolTags": [u.Name(t["pool"]) for t in rows],
                        "Wait": 0.5}.items():
        dflt.set_editor_property(name, value)
    return bp


def build(spec):
    for path in (pp.class_path(STATS), pp.class_path(HAND)):
        if not u.load_class(None, path):
            raise RuntimeError(f"Build {path} first (build_stats.py, build_hand.py)")
    for path in (WAD_MESH, *SOUNDS.values()):
        if not pp.ASSETS.does_asset_exist(path):
            raise RuntimeError(f"Missing {path} (build_drawings.py, build_nerf.py)")
    if not pp.ASSETS.does_directory_exist(ROOT):
        pp.ASSETS.make_directory(ROOT)
    col = spec["contract"]["paper"]["colours"]
    mats = {"steel": plain_material("M_LundenToiletSteel", col["steel"], col["steelRoughness"], col["steelMetalness"]),
            "paper": plain_material("M_LundenToiletPaper", col["paper"], col["paperRoughness"]),
            "strip": plain_material("M_LundenToiletStrip", col["paper"], col["paperRoughness"], 0.0, True),  # DoubleSide
            "card": plain_material("M_LundenToiletCard", col["card"], col["cardRoughness"]),
            "hole": plain_material("M_LundenToiletHole", col["hole"], col["holeRoughness"])}
    sounds = toilet_audio.build(PROJECT, spec["contract"]["toilet"]["refill"])
    actor = toilet_actor(spec, mats, sounds)
    save(actor)
    comp = toilet_component(spec, actor)
    save(comp)
    return actor, comp


def main(argv):
    spec = read_spec()
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + toilet_audio.SPEC.encode()
                           + json.dumps(spec, sort_keys=True).encode()).hexdigest()
    have = [pp.ASSETS.load_asset(p) if pp.ASSETS.does_asset_exist(p) else None for p in (TOILET, COMPONENT)]
    if all(have) and all(pp.ASSETS.get_metadata_tag(a, SPEC_TAG) == stamp for a in have) and "--force" not in argv:
        for a in have:
            pp.compiled(a)
    elif "--check" in argv:
        raise RuntimeError("Rebuild the toilet from the current export and contract (build_toilet.py)")
    else:
        built = build(spec)
        for a in built:
            pp.ASSETS.set_metadata_tag(a, SPEC_TAG, stamp)
            save(a)
    u.log(f"LUNDEN_TOILET_OK toilets={len(spec['toilets'])} ids={[t['id'] for t in spec['toilets']]} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
