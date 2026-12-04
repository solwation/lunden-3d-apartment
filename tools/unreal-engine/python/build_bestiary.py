"""Build Kanel's world observation, actual in-game photo, and profile collection (#2347)."""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bestiary_store as store
import player_parts as pp
from bestiary_photo import begin, encode_batch
from bestiary_ui import WIDGET, build_widget
from build_drawings import ensure_asset, save

ROOT = "/Game/Lunden/Bestiary"
SAVE = ROOT + "/SG_LundenBestiary"
CAPTURE = ROOT + "/BP_LundenBestiaryCamera"
COMPONENT = ROOT + "/BPC_LundenBestiary"
ME = pp.class_path(COMPONENT) + ":"
PROJECT = Path(__file__).resolve().parents[3] / "unreal/Lunden"
SPEC_TAG = "Lunden.BestiarySpec"
SYS = "KismetSystemLibrary:"
METHODS = ("Restore", "MarkSeen", "VisibleCat", "ClearPhotoWork", "FinishPhoto", "EncodePhoto", "TakePhoto", "Observe")
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"


def new_blueprint(path, parent):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    return ensure_asset(path, u.Blueprint, factory)


def create_save():
    bp = new_blueprint(SAVE, u.SaveGame)
    pp.variables(bp, {"SeenEntry": pp.STRING, "PhotoBytes": store.BYTES})
    pp.BP.set_blueprint_variable_instance_editable(bp, "PhotoBytes", True)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def create_camera():
    bp = new_blueprint(CAPTURE, u.Actor)
    subobjects = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = subobjects.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(subobjects.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get("Lens")
    if handle is None:
        handle, reason = subobjects.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=u.SceneCaptureComponent2D,
            blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not subobjects.rename_subobject(handle, u.Text("Lens")):
            raise RuntimeError(f"Could not add the bestiary camera lens: {reason}")
    lens = lib.get_object(subobjects.k2_find_subobject_data_from_handle(handle))
    for key, value in {"capture_every_frame": False, "capture_on_movement": False,
                       "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                       "use_custom_projection_matrix": True}.items():
        lens.set_editor_property(key, value)
    pp.compiled(bp)
    save(bp)


def controller(g):
    return g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())


def restore(bp, save_class, spec):
    g, _ = pp.function(bp, "Restore")
    pc = controller(g)
    g.branch(g.pure("Controller:IsLocalController", pc))
    profile, valid = store.active_profile(g)
    g.branch(valid)
    g.set("Profile", profile)
    g.run(SYS + "K2_SetTimer", FunctionName="Observe", Time=spec["observeSeconds"], bLooping=True)
    present = g.pure(store.GAME + "DoesSaveGameExist", SlotName=store.slot(g, profile), UserIndex=0)
    g.branch(present)
    saved = store.load(g, profile, save_class)
    entry = g.get("SeenEntry", save_class.get_path_name(), saved)
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=entry, B=spec["entry"]["id"]))
    g.set("Seen", True)
    photo = g.get("PhotoBytes", save_class.get_path_name(), saved)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=photo), B=0))
    g.run(SYS + "K2_ClearTimer", FunctionName="Observe")


def mark_seen(bp, save_class, entry_id):
    g, _ = pp.function(bp, "MarkSeen")
    g.branch(g.op("Not_PreBool", A=g.get("Seen")))
    saved = store.write(g, g.get("Profile"), save_class, entry_id)
    g.set("Seen", saved)


def in_frame(g, pc, point, limit, require):
    project = g.node_of("PlayerController:ProjectWorldLocationToScreen", pc, WorldLocation=point)
    require(pp.out(project, "ReturnValue"))
    size = g.node_of("PlayerController:GetViewportSize", pc)
    screen = g.node_of("KismetMathLibrary:BreakVector2D", InVec=pp.out(project, "ScreenLocation"))
    for axis in ("X", "Y"):
        span = g.op("Conv_IntToDouble", InInt=pp.out(size, "Size" + axis))
        offset = g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=2, B=pp.out(screen, axis)), B=span)
        edge = g.op("Multiply_DoubleDouble", A=limit, B=span)
        require(g.op("Less_DoubleDouble", A=g.op("Abs", A=offset), B=edge))


def visible_cat(bp, spec):
    g, _ = pp.function(bp, "VisibleCat", outputs=[("Visible", pp.BOOL), ("Eye", pp.VEC), ("Point", pp.VEC)])
    failure = g.g.add_return_node()
    pp.BP.set_node_pos(failure, u.IntPoint(4200, 650))
    pp.feed(failure, "Visible", False)

    def require(condition):
        pp.link(g.branch(condition), pp.inp(failure, "execute"))

    pc = controller(g)
    pawn = g.pure("Controller:K2_GetPawn", pc)
    require(g.pure(SYS + "IsValid", Object=pawn))
    actors = pp.out(g.node_of(store.GAME + "GetAllActorsWithTag", Tag=spec["entry"]["actorTag"]), "OutActors")
    require(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=actors), B=1))
    cat = g.item(actors, 0)
    hidden = g.get("bHidden", "/Script/Engine.Actor", cat)
    require(g.op("Not_PreBool", A=hidden))
    manager = g.get("PlayerCameraManager", "/Script/Engine.PlayerController", pc)
    require(g.pure(SYS + "IsValid", Object=manager))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", manager)
    location = g.pure("Actor:K2_GetActorLocation", cat)
    point = g.op("Add_VectorVector", A=location, B=f"0,0,{spec['entry']['aimCm']}")
    distance = g.op("Vector_Distance", V1=eye, V2=point)
    require(g.op("LessEqual_DoubleDouble", A=distance, B=spec["maxDistanceCm"]))
    in_frame(g, pc, point, spec["frameLimit"], require)
    if not g.g.add_local_variable("Ignored", pp.array(ACTOR), ""):
        raise RuntimeError("Could not add the bestiary trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignored")), "Ignored")
    g.run("KismetArrayLibrary:Array_Add", TargetArray=ignored, NewItem=pawn)
    hit = g.pure(SYS + "LineTraceSingle", Start=eye, End=point, TraceChannel="TraceTypeQuery1",
                 bTraceComplex=True, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    require(g.op("Not_PreBool", A=hit))
    g.ret(Visible=True, Eye=eye, Point=point)


def camera_projection(g, eye, point, spec):
    distance = g.op("Vector_Distance", V1=eye, V2=point)
    ratio = g.op("Divide_DoubleDouble", A=spec["radiusCm"], B=g.op("FMax", A=distance, B=1))
    vertical = g.op("FClamp", Value=g.op("DegAtan", A=ratio), Min=spec["minFov"] / 2, Max=spec["maxFov"] / 2)
    y = g.op("Divide_DoubleDouble", A=1, B=g.op("DegTan", A=vertical))
    x = g.op("Multiply_DoubleDouble", A=y, B=spec["height"] / spec["width"])
    # Unreal's reversed-Z perspective uses row vectors. The web uses a 5 cm near plane and vertical FOV.
    base = "(XPlane=(X=1,Y=0,Z=0,W=0),YPlane=(X=0,Y=1,Z=0,W=0),ZPlane=(X=0,Y=0,Z=0,W=1),WPlane=(X=0,Y=0,Z=5,W=0))"
    if not g.g.add_local_variable("Projection", pp.BP.get_struct_type(u.Matrix.static_struct()), base):
        raise RuntimeError("Could not add the bestiary photo projection")
    matrix = pp.out(g.at(g.g.add_get_local_variable_node("Projection")), "Projection")
    g.run("KismetMathLibrary:Matrix_SetColumn", M=matrix, Column="First", Value=g.op("MakeVector", X=x, Y=0, Z=0))
    g.run("KismetMathLibrary:Matrix_SetColumn", M=matrix, Column="Second", Value=g.op("MakeVector", X=0, Y=y, Z=0))
    return matrix


def hide_player(g, pc, lens):
    pawn = g.pure("Controller:K2_GetPawn", pc)
    g.run("SceneCaptureComponent:HideActorComponents", lens, InActor=pawn, bIncludeFromChildActors=True)
    # The mirror's copy of this player is capture-only. Preserve the actual visitors and objects in the scene.
    avatars = g.node_of(store.GAME + "GetAllActorsOfClass", ActorClass=AVATAR)
    actor, _, done = g.loop(pp.out(avatars, "OutActors"))
    avatar = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, AVATAR))
    look = g.get("Look", AVATAR, avatar)
    g.branch(g.pure(SYS + "IsValid", Object=look))
    g.branch(g.get("CaptureOnly", LOOK, look))
    g.run("SceneCaptureComponent:HideActorComponents", lens, InActor=avatar, bIncludeFromChildActors=True)
    return g.fork(done, 400)


def finish_photo(bp, save_class, entry_id, spec):
    g, _ = pp.function(bp, "ClearPhotoWork")
    for array in ("PhotoSamples", "PhotoBytes"):
        g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get(array))
    g.set("PhotoPending", False)

    g, _ = pp.function(bp, "FinishPhoto")
    g.run(SYS + "K2_ClearTimer", FunctionName="EncodePhoto")
    active, valid = store.active_profile(g)
    same = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=active, B=g.get("Profile"))
    g.fork(g.branch(g.op("BooleanAND", A=valid, B=same)), 550).run(ME + "ClearPhotoWork")
    image = g.get("PhotoBytes")
    texture = g.pure(store.RENDER + "ImportBufferAsTexture2D", Buffer=image)
    g.fork(g.branch(g.pure(SYS + "IsValid", Object=texture)), 750).run(ME + "ClearPhotoWork")
    saved = store.write(g, g.get("Profile"), save_class, entry_id, image)
    g.run(ME + "ClearPhotoWork")
    g.branch(saved)
    g.run(SYS + "K2_ClearTimer", FunctionName="Observe")

    g, _ = pp.function(bp, "EncodePhoto")
    g = encode_batch(g, spec["width"], spec["height"])
    g.run(ME + "FinishPhoto")


def take_photo(bp, spec):
    g, p = pp.function(bp, "TakePhoto", [("Eye", pp.VEC), ("Point", pp.VEC)])
    pc = controller(g)
    source = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(source)
    aim = g.op("FindLookAtRotation", Start=p["Eye"], Target=p["Point"])
    pp.feed(spawn, "Class", pp.class_path(CAPTURE))
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Location=p["Eye"], Rotation=aim, Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    camera = pp.out(spawn, "ReturnValue")
    g.branch(g.pure(SYS + "IsValid", Object=camera))
    lens = g.get("Lens", pp.class_path(CAPTURE), camera)
    target = g.pure(store.RENDER + "CreateRenderTarget2D", Width=spec["width"], Height=spec["height"], Format="RTF_RGBA8")
    owner = "/Script/Engine.SceneCaptureComponent2D"
    g.set("TextureTarget", target, owner, lens)
    g.set("CustomProjectionMatrix", camera_projection(g, p["Eye"], p["Point"], spec), owner, lens)
    g = hide_player(g, pc, lens)
    g.run("SceneCaptureComponent2D:CaptureScene", lens)
    read = g.node_of(store.RENDER + "ReadRenderTargetRaw", TextureRenderTarget=target, bNormalize=False)
    g.run("Actor:K2_DestroyActor", camera)
    g.branch(pp.out(read, "ReturnValue"))
    begin(g, pp.out(read, "OutLinearSamples"), spec["width"], spec["height"])
    g.set("PhotoPending", True)
    g.run(SYS + "K2_SetTimer", FunctionName="EncodePhoto", Time=.001, bLooping=True, bMaxOncePerFrame=True)


def observe(bp):
    g, _ = pp.function(bp, "Observe")
    g.branch(g.op("Not_PreBool", A=g.get("PhotoPending")))
    view = g.node_of(ME + "VisibleCat")
    g.branch(pp.out(view, "Visible"))
    g.run(ME + "MarkSeen")
    g.branch(g.get("Seen"))
    clock = g.pure(store.GAME + "GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=clock, B=g.get("NextPhoto")))
    g.set("NextPhoto", g.op("Add_DoubleDouble", A=clock, B=5))
    g.run(ME + "TakePhoto", Eye=pp.out(view, "Eye"), Point=pp.out(view, "Point"))


def build_component(save_class, spec):
    bp = pp.fresh_component(COMPONENT, METHODS)
    pp.variables(bp, {"Profile": pp.STRING, "Seen": pp.BOOL, "NextPhoto": pp.REAL,
                      "PhotoPending": pp.BOOL, "PhotoOffset": pp.INT, "PhotoBytes": store.BYTES,
                      "PhotoSamples": pp.array(pp.BP.get_struct_type(u.LinearColor.static_struct()))})
    restore(bp, save_class, spec)
    mark_seen(bp, save_class, spec["entry"]["id"])
    visible_cat(bp, spec)
    finish_photo(bp, save_class, spec["entry"]["id"], spec["photo"])
    take_photo(bp, spec["photo"])
    observe(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "Restore")
    pp.compiled(bp)
    return bp


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    spec = json.loads(path.read_text(encoding="utf-8"))["interaction"]["bestiary"]
    if spec["version"] != 1 or spec["photo"]["minFov"] > spec["photo"]["maxFov"]:
        raise RuntimeError("Invalid bestiary export contract")
    source = [Path(__file__).with_name(name) for name in
              ("build_bestiary.py", "bestiary_store.py", "bestiary_ui.py", "bestiary_photo.py")]
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    for file in source:
        digest.update(file.read_text(encoding="utf-8").encode())
    stamp = digest.hexdigest()
    present = all(pp.ASSETS.does_asset_exist(path) for path in (SAVE, CAPTURE, COMPONENT, WIDGET))
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
    if stored == stamp and "--force" not in argv:
        for path in (SAVE, CAPTURE, COMPONENT, WIDGET):
            pp.compiled(pp.ASSETS.load_asset(path))
    elif "--check" in argv:
        raise RuntimeError("Rebuild the bestiary from the current measurements")
    else:
        save_class = create_save()
        create_camera()
        bp = build_component(save_class, spec)
        build_widget(save_class, spec["entry"], spec["photo"])
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, stamp)
        save(bp)
    u.log(f"LUNDEN_BESTIARY_OK {spec['entry']['id']} {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
