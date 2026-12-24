"""#2348: what another player holds besides a weapon (the web's `hi`, src/heldcategory.js; src/ghosts.js setItem/animate).

tools/unreal-engine/avatar-held.mjs runs the web's proxies (src/ghostprops.js ghostItem) and carry poses
(src/avatarcarry.js): avatar-held.json and one GLB per category (Saved/avatar-held, not committed). Here the GLBs become
Network/Held/SM_LundenHeld_<key> and BP_LundenPeer gets:

  * ShowHeld (peer_torch.py) also calls PickHeld(Key): the category's mesh on HeldItem and its index;
  * HeldStep(), every tick after TorchStep: the arms' targets for the category at the gaze pitch go to the figure's
    BPC_LundenLook (HeldArm, HeldRAt ...; avatar_social.py StepCarryHeld), and the thing follows the right wrist (the
    flashlight's lamp and beam instead, for 'flashlight'). Hidden while riding, and a cue while the billiard table draws
    their aiming cue (CueAiming, from the "cq" row).

Not carried: the web's lean under a heavy load and the curled fingers round the thing (avatar.js setGrip).
"""

import hashlib
import json
from pathlib import Path

import unreal as u

import tracked_assets
import player_parts as pp
import peer_ride
from avatar_social import web_to_component

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
GLB_DIR = PROJECT / "Saved/avatar-held"
DATA = Path(__file__).resolve().parents[1] / "avatar-held.json"
FOLDER = "/Game/Lunden/Network/Held"
MATERIAL = FOLDER + "/M_LundenPeerHeld"
GLB_TAG = "Lunden.GlbSha256"
PEER = "/Game/Lunden/Network/BP_LundenPeer"
FUNCTIONS = ("PickHeld", "HeldStep")
VECTORS = ("HeldRAt", "HeldRPole", "HeldLAt", "HeldLPole", "HeldOffset")
REALS = ("HeldSinCm", "HeldReachCm")
BOOLS = ("HeldTwo", "HeldTilt")
M = "KismetMathLibrary:"


def spec():
    return json.loads(DATA.read_text(encoding="utf-8"))


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + DATA.read_bytes().replace(b"\r\n", b"\n")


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
    assets, mat, meshes = u.EditorAssetLibrary, material(), {}
    for item in spec()["items"]:
        dst = mesh_path(item["key"])
        mesh = assets.load_asset(dst) if assets.does_asset_exist(dst) else None
        if mesh is None or assets.get_metadata_tag(mesh, GLB_TAG) != item["sha256"]:
            src = GLB_DIR / f"SM_LundenHeld_{item['key']}.glb"
            if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != item["sha256"]:
                raise RuntimeError(f"{src} is missing or stale: run node tools/unreal-engine/avatar-held.mjs --out {GLB_DIR}")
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
            assets.set_metadata_tag(mesh, GLB_TAG, item["sha256"])
            if not assets.save_loaded_asset(mesh, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + dst)
        meshes[item["key"]] = mesh
    return meshes


def components(component):
    held = component("HeldItem", u.StaticMeshComponent)
    held.set_editor_property("visible", False)
    held.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    held.set_editor_property("mobility", u.ComponentMobility.MOVABLE)


def variables(bp):
    mesh = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
    pp.variables(bp, {"HeldKeys": pp.array(pp.STRING), "HeldMeshes": pp.array(mesh), "HeldIndex": pp.INT, "CueAiming": pp.BOOL,
                      **{n: pp.array(pp.VEC) for n in VECTORS}, **{n: pp.array(pp.REAL) for n in REALS},
                      **{n: pp.array(pp.BOOL) for n in BOOLS}})


def defaults(cdo, meshes):
    items = spec()["items"]
    vector = lambda values: [u.Vector(*web_to_component(*v)) for v in values]  # noqa: E731
    none = {"at": [0, 0, 0], "pole": [0, 0, 0]}
    for name, value in (
            ("HeldKeys", [i["key"] for i in items]), ("HeldMeshes", [meshes[i["key"]] for i in items]),
            ("HeldRAt", vector(i["R"]["at"] for i in items)), ("HeldRPole", vector(i["R"]["pole"] for i in items)),
            ("HeldLAt", vector((i["L"] or none)["at"] for i in items)), ("HeldLPole", vector((i["L"] or none)["pole"] for i in items)),
            ("HeldOffset", [u.Vector(*i["offsetCm"]) for i in items]),
            ("HeldSinCm", [i["sinM"] * 100.0 for i in items]), ("HeldReachCm", [i["reachM"] * 100.0 for i in items]),
            ("HeldTwo", [i["L"] is not None for i in items]), ("HeldTilt", [i["tilt"] for i in items]), ("HeldIndex", -1)):
        cdo.set_editor_property(name, value)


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
    index = lambda name: g.item(g.get(name), g.get("HeldIndex"))  # noqa: E731
    cue = g.op("BooleanAND", A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("Holding"), B="cue"), B=g.get("CueAiming"))
    shown = lambda: g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("HeldIndex"), B=0),  # noqa: E731
                         B=g.op("Not_PreBool", A=g.op("BooleanOR", A=cue, B=peer_ride.riding(g))))
    lamp = lambda: g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("Holding"), B="flashlight")  # noqa: E731
    g.set("HeldArm", g.op("SelectFloat", A=1.0, B=0.0, bPickA=shown()), pp.class_path(look_path), look)
    g.run("SceneComponent:SetVisibility", g.get("HeldItem"), bNewVisibility=g.op("BooleanAND", A=shown(), B=g.op("Not_PreBool", A=lamp())),
          bPropagateToChildren=False)
    g.branch(shown())
    limit = spec()["pitchLimit"] * 180.0 / 3.141592653589793
    pitch = lambda: g.op("FClamp", Value=g.get("ViewPitch"), Min=-limit, Max=limit)  # noqa: E731
    # y + sinM sin p (component Z), z + reachM (cos p - 1) (component Y, ahead)
    aim = lambda: g.op("MakeVector", X=0.0,  # noqa: E731
                       Y=g.op("Multiply_DoubleDouble", A=index("HeldReachCm"),
                              B=g.op("Subtract_DoubleDouble", A=g.op("DegCos", A=pitch()), B=1.0)),
                       Z=g.op("Multiply_DoubleDouble", A=index("HeldSinCm"), B=g.op("DegSin", A=pitch())))
    g.set("HeldRAt", g.op("Add_VectorVector", A=index("HeldRAt"), B=aim()), pp.class_path(look_path), look)
    g.set("HeldRPole", index("HeldRPole"), pp.class_path(look_path), look)
    g.set("HeldLAt", index("HeldLAt"), pp.class_path(look_path), look)
    g.set("HeldLPole", index("HeldLPole"), pp.class_path(look_path), look)
    g.set("HeldTwo", index("HeldTwo"), pp.class_path(look_path), look)
    # the thing at the right wrist (last frame's pose), its offset turned with the body; a tilting one follows the gaze
    yaw = lambda: pp.out(g.node_of(M + "BreakRotator", InRot=g.pure("SceneComponent:K2_GetComponentRotation", g.get("Figure"))), "Yaw")  # noqa: E731
    wrist = g.pure("SceneComponent:GetSocketLocation", figure, InSocketName="handR")
    at = lambda: g.op("Add_VectorVector", A=wrist,  # noqa: E731
                      B=g.op("GreaterGreater_VectorRotator", A=index("HeldOffset"), B=g.op("MakeRotator", Yaw=yaw())))
    turned = lambda: g.op("MakeRotator", Pitch=g.op("SelectFloat", A=pitch(), B=0.0, bPickA=index("HeldTilt")), Yaw=yaw())  # noqa: E731
    rest = g.fork(g.branch(lamp()), 600)
    for branch, name in ((g, "Torch"), (rest, "HeldItem")):
        branch.run("SceneComponent:K2_SetWorldLocationAndRotation", branch.get(name), NewLocation=at(), NewRotation=turned(),
                   bSweep=False, bTeleport=True)
