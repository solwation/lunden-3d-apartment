"""#2348: what another player holds besides a weapon (the web's `hi`, src/heldcategory.js; src/ghosts.js setItem/animate).

tools/unreal-engine/avatar-held.mjs runs the web's proxies (src/ghostprops.js ghostItem) and carry poses
(src/avatarcarry.js): avatar-held.json and one GLB per category (Saved/avatar-held, not committed). Here the GLBs become
Network/Held/SM_LundenHeld_<key> and BP_LundenPeer gets:

  * ShowHeld (peer_torch.py) also calls PickHeld(Key): the category's mesh on HeldItem and its index;
  * HeldStep(), every tick after TorchStep: the arms' targets for the category at the gaze pitch go to the figure's
    BPC_LundenLook (HeldArm, HeldRAt ...; avatar_social.py StepCarryHeld), and the thing follows the right wrist (the
    flashlight's lamp and beam instead, for 'flashlight'). Hidden while riding, and a cue while the billiard table draws
    their aiming cue (CueAiming, from the "cq" row).

The player's own figure in the mirrors gets the same from BP_LundenMirror.UpdateHeld (build_avatar_looks.py), from the
key the game sends (BPC_LundenNetwork.HeldState), as src/ghosts.js showSelf does. Its thing is seen only by captures, and
the real one in front of the camera is hidden from the mirror's capture meanwhile. The first-person body shows no thing,
as the web's (setSelfView: the camera owns what is held).

A weapon (`h`) comes first, as on the web (src/avataraim.js; avatar-aim.json from avatar-aim.mjs): the same arrays with one
entry per weapon after the carried categories, without a mesh: both wrists follow the gaze pitch (the rifle and the Nerf
blaster two-handed, the bow drawn, the wand one-handed), the torso leans with it (AimLeanDeg), the saber and the ball keep
the forward hand with the saber's cut (SwingSw). peer_torch.py's props are placed at HeldItem, i.e. in the right hand.

The fingers close round it (HeldGrip, the web's grip for it; avatar_social.py StepCarryGrip) and a heavy thing leans the
torso back (CarryLeanTarget, src/avatarcarry.js `lean`, not while seated or lying).
"""

import hashlib
import json
import math
from pathlib import Path

import unreal as u

import tracked_assets
import player_parts as pp
import peer_ride
import peer_torch
from avatar_social import web_to_component

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
GLB_DIR = PROJECT / "Saved/avatar-held"
DATA = Path(__file__).resolve().parents[1] / "avatar-held.json"
AIM_DATA = Path(__file__).resolve().parents[1] / "avatar-aim.json"
# *guess*: the hand's middle beyond the wrist socket, where a weapon's grip sits (ahead, right, up; cm)
WEAPON_OFFSET_CM = (7.0, 0.0, 0.0)
FOLDER = "/Game/Lunden/Network/Held"
MATERIAL = FOLDER + "/M_LundenPeerHeld"
GLB_TAG = "Lunden.GlbSha256"
PEER = "/Game/Lunden/Network/BP_LundenPeer"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
CAPTURE = "/Script/Engine.SceneCaptureComponent2D"
FUNCTIONS = ("PickHeld", "HeldStep", "WeaponStep")
MIRROR_FUNCTION = "UpdateHeld"
MIRROR_EXTRA = ("WeaponStep", "PaintWeapons")
VECTORS = ("HeldRAt", "HeldRPole", "HeldLAt", "HeldLPole", "HeldOffset", "HeldSwingCm")
REALS = ("HeldSinCm", "HeldReachCm", "HeldLSinCm", "HeldLReachCm", "HeldPoleSinCm", "HeldLean", "HeldCarryLeanDeg")
BOOLS = ("HeldTwo", "HeldTilt")
M = "KismetMathLibrary:"
GRIPS = ("relaxed", "cylinder", "pistol", "pinch", "flat")  # HeldGrip's values (src/avatargrip.js)


def spec():
    return json.loads(DATA.read_text(encoding="utf-8"))


def stamp_bytes():
    return b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in (Path(__file__), Path(peer_torch.__file__), DATA, AIM_DATA))


def aim_items():
    return json.loads(AIM_DATA.read_text(encoding="utf-8"))["items"]


def mesh_path(key):
    return f"{FOLDER}/SM_LundenHeld_{key}"


def material():
    """The web's Lambert vertex colour: the linear colour out of UV0 and UV1.x, matte."""
    assets, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    mat = assets.load_asset(MATERIAL) if assets.does_asset_exist(MATERIAL) else None
    if mat is not None and tracked_assets.locked_out(MATERIAL):
        return mat
    if mat is None:
        folder, name = MATERIAL.rsplit("/", 1)
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    else:
        mel.delete_all_material_expressions(mat)
    first = mel.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -600, 0)
    second = mel.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -600, 200)
    second.set_editor_property("coordinate_index", 1)
    blue = mel.create_material_expression(mat, u.MaterialExpressionComponentMask, -400, 200)
    blue.set_editor_properties({"r": True, "g": False, "b": False, "a": False})
    colour = mel.create_material_expression(mat, u.MaterialExpressionAppendVector, -200, 100)
    mel.connect_material_expressions(second, "", blue, "")
    mel.connect_material_expressions(first, "", colour, "A")
    mel.connect_material_expressions(blue, "", colour, "B")
    rough = mel.create_material_expression(mat, u.MaterialExpressionConstant, -200, 300)
    rough.set_editor_property("r", 0.9)
    mel.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)
    if not assets.save_loaded_asset(mat, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return mat


def import_meshes():
    """One StaticMesh per category; an unchanged GLB hash keeps the asset. Returns {key: mesh}."""
    mat, meshes = material(), {}
    for item in spec()["items"]:
        meshes[item["key"]] = import_mesh(mesh_path(item["key"]), GLB_DIR / f"SM_LundenHeld_{item['key']}.glb", item["sha256"],
                                          mat, f"node tools/unreal-engine/avatar-held.mjs --out {GLB_DIR}")
    return meshes


def import_mesh(dst, src, sha256, mat, command):
    """The GLB `src` as the StaticMesh `dst` wearing `mat`; an unchanged GLB hash keeps the asset."""
    assets = u.EditorAssetLibrary
    mesh = assets.load_asset(dst) if assets.does_asset_exist(dst) else None
    if mesh is not None and assets.get_metadata_tag(mesh, GLB_TAG) == sha256:
        return mesh
    if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != sha256:
        raise RuntimeError(f"{src} is missing or stale: run {command}")
    pipe = u.InterchangeGenericAssetsPipeline()
    options = pipe.get_editor_property("mesh_pipeline")
    options.set_editor_property("build_nanite", False)
    options.set_editor_property("collision", False)
    options.set_editor_property("generate_lightmap_u_vs", False)  # (it would overwrite UV1, the blue)
    pipe.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("force_all_mesh_as_type", u.InterchangeForceMeshType.IFMT_STATIC_MESH)
    common.set_editor_property("recompute_normals", False)
    common.set_editor_property("use_full_precision_u_vs", True)
    stack = u.InterchangePipelineStackOverride()
    stack.add_pipeline(pipe)
    task = u.AssetImportTask()
    task.filename, task.destination_path, task.options = str(src), FOLDER, stack
    task.automated, task.save, task.replace_existing = True, False, True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh = assets.load_asset(dst)
    if not mesh:
        raise RuntimeError(f"{src} did not import as {dst}: {list(task.imported_object_paths)}")
    mesh.set_material(0, mat)
    assets.set_metadata_tag(mesh, GLB_TAG, sha256)
    if not assets.save_loaded_asset(mesh, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + dst)
    return mesh


def components(component):
    held = component("HeldItem", u.StaticMeshComponent)
    held.set_editor_property("visible", False)
    held.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    held.set_editor_property("mobility", u.ComponentMobility.MOVABLE)


def variables(bp):
    mesh = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
    pp.variables(bp, {"HeldKeys": pp.array(pp.STRING), "HeldMeshes": pp.array(mesh), "HeldIndex": pp.INT, "HeldGripIds": pp.array(pp.INT), "CueAiming": pp.BOOL,
                      **{n: pp.array(pp.VEC) for n in VECTORS}, **{n: pp.array(pp.REAL) for n in REALS},
                      **{n: pp.array(pp.BOOL) for n in BOOLS}, "SwingSw": pp.REAL, "HeldShownKey": pp.STRING})


def defaults(cdo, meshes):
    carried = spec()["items"]
    weapons = [dict(w, offsetCm=list(WEAPON_OFFSET_CM)) for w in aim_items()]
    items = carried + weapons
    vector = lambda values: [u.Vector(*web_to_component(*v)) for v in values]  # noqa: E731
    none = {"at": [0, 0, 0], "pole": [0, 0, 0]}
    for name, value in (
            ("HeldKeys", [i["key"] for i in items]), ("HeldMeshes", [meshes.get(i["key"]) for i in items]),
            ("HeldRAt", vector(i["R"]["at"] for i in items)), ("HeldRPole", vector(i["R"]["pole"] for i in items)),
            ("HeldLAt", vector((i["L"] or none)["at"] for i in items)), ("HeldLPole", vector((i["L"] or none)["pole"] for i in items)),
            ("HeldOffset", [u.Vector(*i["offsetCm"]) for i in items]),
            ("HeldSinCm", [i["sinM"] * 100.0 for i in items]), ("HeldReachCm", [i["reachM"] * 100.0 for i in items]),
            ("HeldLSinCm", [i.get("lSinM", 0.0) * 100.0 for i in items]),
            ("HeldLReachCm", [i.get("lReachM", 0.0) * 100.0 for i in items]),
            ("HeldPoleSinCm", [i.get("poleSinM", 0.0) * 100.0 for i in items]), ("HeldLean", [i.get("lean", 0.0) for i in items]),
            ("HeldSwingCm", vector(i.get("swingM", (0, 0, 0)) for i in items)),
            ("HeldCarryLeanDeg", [math.degrees(i["carryLean"]) for i in items]),
            ("HeldGripIds", [GRIPS.index(i["grip"]) for i in items]),
            ("HeldTwo", [i["L"] is not None for i in items]), ("HeldTilt", [i["tilt"] for i in items]), ("HeldIndex", -1)):
        cdo.set_editor_property(name, value)


def pose(g, look, figure, look_path, turn, pitch_deg, shown, lamp, posed):
    """The arms' targets for HeldIndex at the gaze pitch and the thing at the right wrist. `pitch_deg`, `shown` and `lamp`
    make fresh pins, as `turn` (the figure's rotation, its forward
    +X; the look's Figure mesh is turned from it); `lamp` (or None) says that the figure's own Torch stands in for the thing; `posed` is the figure's Pose (not 0: seated or lying)."""
    index = lambda name: g.item(g.get(name), g.get("HeldIndex"))  # noqa: E731
    visible = shown if lamp is None else (lambda: g.op("BooleanAND", A=shown(), B=g.op("Not_PreBool", A=lamp())))
    g.set("HeldArm", g.op("SelectFloat", A=1.0, B=0.0, bPickA=shown()), pp.class_path(look_path), look)
    g.set("AimLeanDeg", 0.0, pp.class_path(look_path), look)
    g.set("CarryLeanTarget", 0.0, pp.class_path(look_path), look)
    g.run("SceneComponent:SetVisibility", g.get("HeldItem"), bNewVisibility=visible(), bPropagateToChildren=False)
    g.branch(shown())
    limit = spec()["pitchLimit"] * 180.0 / 3.141592653589793
    pitch = lambda: g.op("FClamp", Value=pitch_deg(), Min=-limit, Max=limit)  # noqa: E731
    # y + sinM sin p (component Z), z + reachM (cos p - 1) (component Y, ahead)
    aim = lambda sin="HeldSinCm", reach="HeldReachCm": g.op("MakeVector", X=0.0,  # noqa: E731
                       Y=g.op("Multiply_DoubleDouble", A=index(reach),
                              B=g.op("Subtract_DoubleDouble", A=g.op("DegCos", A=pitch()), B=1.0)),
                       Z=g.op("Multiply_DoubleDouble", A=index(sin), B=g.op("DegSin", A=pitch())))
    elbow = lambda: g.op("MakeVector", X=0.0, Y=0.0,  # noqa: E731
                         Z=g.op("Multiply_DoubleDouble", A=index("HeldPoleSinCm"), B=g.op("DegSin", A=pitch())))
    cut = g.op("Multiply_VectorFloat", A=index("HeldSwingCm"), B=g.get("SwingSw"))  # the saber's cut (zero for the rest)
    g.set("HeldRAt", g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=index("HeldRAt"), B=aim()), B=cut), pp.class_path(look_path), look)
    g.set("HeldRPole", g.op("Add_VectorVector", A=index("HeldRPole"), B=elbow()), pp.class_path(look_path), look)
    g.set("HeldLAt", g.op("Add_VectorVector", A=index("HeldLAt"), B=aim("HeldLSinCm", "HeldLReachCm")), pp.class_path(look_path), look)
    g.set("HeldLPole", g.op("Add_VectorVector", A=index("HeldLPole"), B=elbow()), pp.class_path(look_path), look)
    # src/avataraim.js `lean` per rad of pitch (negative = back when looking up), as degrees of torso roll (+ = forward)
    g.set("AimLeanDeg", g.op("Multiply_DoubleDouble", A=index("HeldLean"), B=pitch()), pp.class_path(look_path), look)
    g.set("HeldTwo", index("HeldTwo"), pp.class_path(look_path), look)
    g.set("HeldGrip", index("HeldGripIds"), pp.class_path(look_path), look)
    g.set("CarryLeanTarget", g.op("SelectFloat", A=index("HeldCarryLeanDeg"), B=0.0, bPickA=g.op("EqualEqual_IntInt", A=posed(), B=0)),
          pp.class_path(look_path), look)
    # the thing at the right wrist (last frame's pose), its offset turned with the body; a tilting one follows the gaze
    yaw = lambda: pp.out(g.node_of(M + "BreakRotator", InRot=turn()), "Yaw")  # noqa: E731
    wrist = g.pure("SceneComponent:GetSocketLocation", figure, InSocketName="handR")
    at = lambda: g.op("Add_VectorVector", A=wrist,  # noqa: E731
                      B=g.op("GreaterGreater_VectorRotator", A=index("HeldOffset"), B=g.op("MakeRotator", Yaw=yaw())))
    turned = lambda: g.op("MakeRotator", Pitch=g.op("SelectFloat", A=pitch(), B=0.0, bPickA=index("HeldTilt")), Yaw=yaw())  # noqa: E731
    if lamp is None:
        chains = ((g, "HeldItem"),)
    else:
        rest = g.fork(g.branch(lamp()), 600)
        chains = ((g, "Torch"), (rest, "HeldItem"))
    for branch, name in chains:
        branch.run("SceneComponent:K2_SetWorldLocationAndRotation", branch.get(name), NewLocation=at(), NewRotation=turned(),
                   bSweep=False, bTeleport=True)


def install(bp, rig, rig_path, look_path, child_actor):
    """PickHeld(Key) before peer_torch's ShowHeld calls it; HeldStep after its TorchStep."""
    variables(bp)
    g, p = pp.function(bp, "PickHeld", [("Key", pp.STRING)])
    g.set("HeldIndex", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("HeldKeys"), ItemToFind=p["Key"]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("HeldIndex"), B=0))
    g.run("StaticMeshComponent:SetStaticMesh", g.get("HeldItem"), NewMesh=g.item(g.get("HeldMeshes"), g.get("HeldIndex")))

    g, _ = pp.function(bp, "HeldStep")
    if not (rig and look_path):
        return
    avatar = child_actor(g, rig)
    look = g.get("Look", pp.class_path(rig_path), avatar)
    figure = g.get("Figure", pp.class_path(look_path), look)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    cue = lambda: g.op("BooleanAND", A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("Holding"), B="cue"), B=g.get("CueAiming"))  # noqa: E731
    weapon = lambda: g.op("GreaterEqual_IntInt", A=g.get("HeldIndex"), B=len(spec()["items"]))  # noqa: E731
    ridden = lambda: g.op("BooleanAND", A=peer_ride.riding(g), B=g.op("Not_PreBool", A=weapon()))  # noqa: E731
    shown = lambda: g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("HeldIndex"), B=0),  # noqa: E731
                         B=g.op("Not_PreBool", A=g.op("BooleanOR", A=cue(), B=ridden())))
    lamp = lambda: g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("Holding"), B="flashlight")  # noqa: E731
    turn = lambda: g.pure("SceneComponent:K2_GetComponentRotation", g.get("Figure"))  # noqa: E731
    pose(g, look, figure, look_path, turn, lambda: g.get("ViewPitch"), shown, lamp, lambda: g.get("Pose"))

    def seated(w):
        clothing = w.get("Look", pp.class_path(rig_path), child_actor(w, rig))
        lean = w.get("AimLeanDeg", pp.class_path(look_path), clothing)
        w.set("AimLeanDeg", w.op("SelectFloat", A=lean, B=0.0, bPickA=w.op("EqualEqual_IntInt", A=w.get("Pose"), B=0)),
              pp.class_path(look_path), clothing)

    weapon_step(bp, seated)  # (pose ends inside its own branches, so the props are a second function)


def weapon_step(bp, seated=None):
    """WeaponStep, after HeldStep (the peer) or UpdateHeld (the mirror): the weapon's prop at HeldItem, the right hand;
    the saber turns with its cut (src/ghosts.js prop.rotation). `seated(g)`, the peer's, ends the weapon's torso lean while
    posed (ghosts.js carryOn); the mirror's (None) also shows the props, which the peer's ShowHeld does."""
    carried, keys = len(spec()["items"]), [w["key"] for w in aim_items()]
    g, _ = pp.function(bp, "WeaponStep")
    if seated:
        seated(g)
    else:
        g.run(pp.class_path(bp.get_path_name().split(".")[0]) + ":PaintWeapons")
        for key in peer_torch.ARMED:
            g.run("SceneComponent:SetVisibility", g.get(peer_torch.holder(key)),
                  bNewVisibility=g.op("EqualEqual_IntInt", A=g.get("HeldIndex"), B=carried + keys.index(key)),
                  bPropagateToChildren=True)
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("HeldIndex"), B=carried))
    item = lambda: g.get("HeldItem")  # noqa: E731
    at = lambda: g.pure("SceneComponent:K2_GetComponentLocation", item())  # noqa: E731
    turn = lambda: g.pure("SceneComponent:K2_GetComponentRotation", item())  # noqa: E731
    for key in peer_torch.ARMED:
        g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get(peer_torch.holder(key)), NewLocation=at(),
              NewRotation=turn(), bSweep=False, bTeleport=True)
    cut = json.loads(AIM_DATA.read_text(encoding="utf-8"))["cut"]
    degrees = lambda radians: g.op("Multiply_DoubleDouble", A=g.get("SwingSw"), B=radians * 57.29577951308232)  # noqa: E731
    yaw = pp.out(g.node_of(M + "BreakRotator", InRot=turn()), "Yaw")
    g.run("SceneComponent:K2_SetWorldRotation", g.get("Saber"),
          NewRotation=g.op("MakeRotator", Pitch=degrees(cut["propPitch"]),
                           Yaw=g.op("Subtract_DoubleDouble", A=yaw, B=degrees(cut["propYaw"]))),
          bSweep=False, bTeleport=True)


def paint_step(bp):
    """The mirror's PaintWeapons: the props' colours, once."""
    pp.variables(bp, {"Painted": pp.BOOL})
    g, _ = pp.function(bp, "PaintWeapons")
    g.branch(g.op("Not_PreBool", A=g.get("Painted")))
    g.set("Painted", True)
    peer_torch.paint_weapons(g)


def mirror_component(bp):
    """BP_LundenMirror's HeldItem and weapon props: seen only by scene captures, as the player's own figure."""
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    existing = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    root = existing.get("DefaultSceneRoot", handles[0])

    def component(name, cls, parent=root):
        handle = existing.get(name)
        if handle is None:
            handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
                parent_handle=parent, new_class=cls, blueprint_context=bp))
            if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text(name)):
                raise RuntimeError(f"Could not add {name} to {bp.get_name()}: {reason}")
            existing[name] = handle
        part = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
        if isinstance(part, u.StaticMeshComponent):
            part.set_editor_property("visible_in_scene_capture_only", True)
        return part

    held = component("HeldItem", u.StaticMeshComponent)
    held.set_editor_property("visible", False)
    held.set_editor_property("cast_shadow", False)
    held.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    held.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    peer_torch.weapon_components(component, lambda name: existing[name])
    for parts in (peer_torch.BLASTER, *peer_torch.WEAPONS.values()):
        for part in parts:
            component(part[0], u.StaticMeshComponent).set_editor_property("cast_shadow", False)


def install_mirror(bp, rig_path, look_path):
    """UpdateHeld(Pitch), called by the mirror's Update: our own figure holds what the others see us hold."""
    variables(bp)
    pp.variables(bp, {"HeldHidden": pp.array(pp.BP.get_object_reference_type(u.Actor.static_class()))})
    g, p = pp.function(bp, MIRROR_FUNCTION, [("Pitch", pp.REAL)])
    if not (u.load_class(None, pp.class_path(NETWORK)) and u.load_class(None, pp.class_path(HAND))):
        return
    valid = "KismetSystemLibrary:IsValid"
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(valid, Object=pawn))
    part = lambda path: pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(path)), path)  # noqa: E731
    network, hand = part(NETWORK), part(HAND)
    key = pp.out(g.node_of(pp.class_path(NETWORK) + ":HeldState", network), "Held")
    g.set("HeldIndex", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("HeldKeys"), ItemToFind=key))
    look = g.get("Look", pp.class_path(rig_path), g.get("Avatar"))
    figure = g.get("Figure", pp.class_path(look_path), look)
    g.branch(g.pure(valid, Object=figure))
    # (src/avatar.js: a held thing or weapon keeps the living rest from crossing the arms)
    g.set("IdleArmsBusy", g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=key)), pp.class_path(look_path), look)
    shown = lambda: g.op("GreaterEqual_IntInt", A=g.get("HeldIndex"), B=0)  # noqa: E731
    # the first-person arms (hand_arm.py) are the eye's only: the mirror has the figure's own arms
    for array in ("HandParts", "HandLeftParts", "HandExtraParts"):
        part_pin, _, done = g.loop(g.get(array, pp.class_path(HAND), hand))
        g.branch(g.pure(valid, Object=part_pin))
        g.run("SceneCaptureComponent:HideComponent", g.get("Capture"), InComponent=part_pin)
        g = g.fork(done, g.y + 500)
    # the thing in front of the camera is ours in the eye only: the mirror shows the figure's instead
    empty = g.fork(g.branch(shown()), 800)
    empty.run("KismetArrayLibrary:Array_Clear", TargetArray=empty.get("HeldHidden"))
    empty.set("HiddenActors", empty.get("HeldHidden"), CAPTURE, empty.get("Capture"))
    empty.set("HeldArm", 0.0, pp.class_path(look_path), look)
    empty.set("AimLeanDeg", 0.0, pp.class_path(look_path), look)
    empty.set("CarryLeanTarget", 0.0, pp.class_path(look_path), look)
    empty.run("SceneComponent:SetVisibility", empty.get("HeldItem"), bNewVisibility=False, bPropagateToChildren=False)
    g.run("StaticMeshComponent:SetStaticMesh", g.get("HeldItem"), NewMesh=g.item(g.get("HeldMeshes"), g.get("HeldIndex")))
    actor = g.get("HeldActor", pp.class_path(HAND), hand)
    none = g.branch(g.pure(valid, Object=actor))
    g.set("HeldHidden", g.pure("Actor:GetAttachedActors", target=actor, result="OutActors", bRecursivelyIncludeAttachedActors=True))
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=g.get("HeldHidden"), NewItem=actor)
    # the billiard cue is not the hand's thing (BP_LundenBilliards shows it at the camera): no HeldActor, only CueHeld
    cue = g.fork(none, g.y + 400)
    cue.set("HeldHidden", cue.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag="billiards:heldCue"))
    joined = g.named("Utilities|FlowControl|Sequence")
    g.step(joined, exec_out="then_0")
    pp.link(cue.exec, pp.inp(joined, "execute"))
    g.set("HiddenActors", g.get("HeldHidden"), CAPTURE, g.get("Capture"))
    turn = lambda: g.pure("Actor:K2_GetActorRotation", g.get("Avatar"))  # noqa: E731
    pose(g, look, figure, look_path, turn, lambda: p["Pitch"], shown, None,
         lambda: g.get("Pose", pp.class_path(rig_path), g.get("Avatar")))
