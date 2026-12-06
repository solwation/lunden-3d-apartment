"""Build the stock-Blueprint viewer for shared drawings (#2340)."""
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp
from build_network import join, replace
from build_network_peers import local_value, split
import drawing_hand

ROOT = "/Game/Lunden/Drawings"
VIEWER = ROOT + "/BPC_LundenDrawings"
DRAWING = ROOT + "/BP_LundenDrawing"
MATERIAL = ROOT + "/M_LundenDrawing"
ASSETS = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
S = "KismetStringLibrary:"
T = "KismetStringTableLibrary:"
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
M = "BlueprintMapLibrary:"
VIEW = pp.class_path(VIEWER) + ":"
IMAGE = pp.class_path(DRAWING) + ":"
STRINGS = pp.array(pp.STRING)
FUNCTIONS = ("Configure", "Request", "TickBridge", "ApplySnapshot", "ApplyRow", "FindOrSpawn", "RemoveMissing") + drawing_hand.FUNCTIONS


def ensure_asset(path, asset_type, factory):
    existing = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if existing:
        return existing
    folder, name = path.rsplit("/", 1)
    asset = TOOLS.create_asset(name, folder, asset_type, factory)
    if not asset:
        raise RuntimeError(f"Could not create {path}")
    return asset


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_name()}")


def material():
    asset = ensure_asset(MATERIAL, u.Material, u.MaterialFactoryNew())
    edit = u.MaterialEditingLibrary
    edit.delete_all_material_expressions(asset)
    image = edit.create_material_expression(asset, u.MaterialExpressionTextureSampleParameter2D, -270, 0)
    image.set_editor_property("parameter_name", u.Name("DrawingImage"))
    image.set_editor_property("texture", ASSETS.load_asset("/Engine/EngineResources/DefaultTexture"))
    roughness = edit.create_material_expression(asset, u.MaterialExpressionConstant, -270, 180)
    roughness.set_editor_property("r", 0.92)
    if not (edit.connect_material_property(image, "RGB", u.MaterialProperty.MP_BASE_COLOR)
            and edit.connect_material_property(roughness, "", u.MaterialProperty.MP_ROUGHNESS)):
        raise RuntimeError("Could not connect drawing material")
    edit.recompile_material(asset)
    save(asset)
    return asset


def figure(drawing_material):
    if ASSETS.does_asset_exist(DRAWING):
        bp = pp.fresh_component(DRAWING, ("SetDrawing", "ShowTexture"))
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        bp = ensure_asset(DRAWING, u.Blueprint, factory)
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get("Paper")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=u.StaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Paper")):
            raise RuntimeError(f"Could not add Paper: {reason}")
    paper = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    paper.set_editor_property("static_mesh", ASSETS.load_asset("/Engine/BasicShapes/Plane"))
    paper.set_editor_property("relative_scale3d", u.Vector(.42, .297, 1))
    paper.set_editor_property("cast_shadow", False)
    paper.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    paper.set_material(0, drawing_material)
    pp.compiled(bp)
    pp.variables(bp, {"SourceImage": pp.STRING})
    g, p = pp.function(bp, "SetDrawing", [("ImagePath", pp.STRING), ("Location", pp.VEC),
                                            ("Right", pp.VEC), ("Normal", pp.VEC)])
    g.run("Actor:K2_SetActorLocationAndRotation", NewLocation=p["Location"],
          NewRotation=g.op("MakeRotFromXZ", X=p["Right"], Z=p["Normal"]), bSweep=False, bTeleport=True)
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SourceImage"), B=p["ImagePath"]))
    image = pp.out(g.run("KismetRenderingLibrary:ImportFileAsTexture2D", Filename=p["ImagePath"]), "ReturnValue")
    invalid = g.branch(g.pure(K + "IsValid", Object=image))
    g.fork(invalid, 560).run("Actor:SetActorHiddenInGame", bNewHidden=True)
    dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Paper"), ElementIndex=0),
                     "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=dynamic))
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=dynamic, ParameterName="DrawingImage", Value=image)
    g.run("Actor:SetActorHiddenInGame", bNewHidden=False)
    g.set("SourceImage", p["ImagePath"])
    # #2637: a sheet in the view or on the desk shows a render target, not a file.
    g, p = pp.function(bp, "ShowTexture", [("Texture", pp.BP.get_object_reference_type(u.Texture.static_class()))])
    dynamic = pp.out(g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Paper"), ElementIndex=0),
                     "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=dynamic))
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", target=dynamic, ParameterName="DrawingImage", Value=p["Texture"])
    g.run("Actor:SetActorHiddenInGame", bNewHidden=False)
    g.set("SourceImage", "")
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def install_exchange(bp):
    g, p = pp.function(bp, "Configure", [("CommandLine", pp.STRING)])
    parsed = g.node_of(K + "ParseParamValue", InString=p["CommandLine"], InParam="-LundenDrawingsBridge=")
    g.branch(pp.out(parsed, "ReturnValue"))
    path = replace(g, pp.out(parsed, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.set("BridgePath", path)
    g.set("Sequence", g.op("RandomIntegerInRange", Min=1, Max=1000000000))

    g, _ = pp.function(bp, "Request")
    number = g.pure(S + "Conv_IntToString", InInt=g.get("Sequence"))
    request = local_value(g, "RequestPath", pp.STRING, join(g, [g.get("BridgePath"), "/drawing-request-", number, ".csv"]))
    response = local_value(g, "ResponsePath", pp.STRING, join(g, [g.get("BridgePath"), "/drawing-response-", number, ".csv"]))
    g.set("Sequence", g.op("Add_IntInt", A=g.get("Sequence"), B=1))
    exists = g.op("BooleanOR", A=g.pure("BlueprintPathsLibrary:FileExists", InPath=request),
                  B=g.pure("BlueprintPathsLibrary:FileExists", InPath=response))
    g.branch(g.op("Not_PreBool", A=exists))
    table = g.get("RequestTableId")
    csv = 'Key,SourceString\n"Packet","snapshot"\n'
    g.branch(g.pure(T + "ImportTableFromCSVString", TableId=table, CSVString=csv))
    g.branch(g.pure(T + "ExportTableToCSVFile", TableId=table, Filename=request))
    g.set("PendingResponse", response)
    g.set("WaitTicks", 44)

    g, _ = pp.function(bp, "TickBridge")
    pending = g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("PendingResponse"))))
    later = g.fork(pending, 870)
    delay = later.branch(later.op("Greater_IntInt", A=later.get("DelayTicks"), B=0))
    later.set("DelayTicks", later.op("Subtract_IntInt", A=later.get("DelayTicks"), B=1))
    later.fork(delay, 1060).run(VIEW + "Request")

    g.set("WaitTicks", g.op("Subtract_IntInt", A=g.get("WaitTicks"), B=1))
    exists = g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("PendingResponse")))
    timeout = g.fork(exists, 570)
    timeout.branch(timeout.op("LessEqual_IntInt", A=timeout.get("WaitTicks"), B=0))
    timeout.set("PendingResponse", "")
    timeout.set("DelayTicks", 40)
    table = g.get("ResponseTableId")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=g.get("PendingResponse")))
    g.set("PendingResponse", "")
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.run(VIEW + "ApplySnapshot", Packet=packet)


def install_viewer(bp, drawing_class):
    drawing_type = pp.BP.get_object_reference_type(drawing_class)
    g, p = pp.function(bp, "FindOrSpawn", [("Id", pp.STRING)], [("Figure", drawing_type)])
    found = g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=p["Id"])
    existing = pp.out(found, "Value")
    present = g.branch(g.pure(K + "IsValid", Object=existing))
    g.ret(Figure=existing)
    new = g.fork(present, 430)
    action = next(str(node) for node in new.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = new.named(action)
    pp.feed(spawn, "Class", pp.class_path(DRAWING))
    pp.feed(spawn, "SpawnTransform", new.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    new.step(spawn)
    figure = pp.out(spawn, "ReturnValue")
    new.branch(new.pure(K + "IsValid", Object=figure))
    new.run("Actor:SetActorHiddenInGame", figure, bNewHidden=True)
    new.run(M + "Map_Add", TargetMap=new.get("Drawings"), Key=p["Id"], Value=figure)
    new.ret(Figure=figure)

    g, p = pp.function(bp, "ApplyRow", [("Fields", STRINGS)])
    fields = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=13))
    key = g.item(fields, 0)
    image = g.item(fields, 1)
    g.branch(g.pure(S + "StartsWith", SourceString=image, InPrefix="drawing-cache-"))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "Contains", SearchIn=image, Substring="/")))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "Contains", SearchIn=image, Substring="\\")))
    # #2637: the drawing in the player's view, one thrown away here, or an older placement than the one taped up
    # here (local first) is not put back by a snapshot taken before the launcher sent the change.
    held = g.op("BooleanAND", A=g.get("Holding"), B=g.pure(S + "EqualEqual_StrStr", A=key, B=g.get("HeldId")))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=held, B=g.pure(A + "Array_Contains", TargetArray=g.get("Removed"), ItemToFind=key))))
    local = g.node_of(M + "Map_Find", TargetMap=g.get("LocalUpdated"), Key=key)
    known = g.branch(pp.out(local, "ReturnValue"))
    older = g.op("Less_DoubleDouble", A=g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 11)), B=pp.out(local, "Value"))
    confirmed = g.branch(older)
    g.run(A + "Array_AddUnique", TargetArray=g.get("Seen"), NewItem=key)
    g = g.fork(confirmed, 700)
    g.run(M + "Map_Remove", TargetMap=g.get("LocalUpdated"), Key=key)
    joined = g.g.add_branch_node()
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(known, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    figure = pp.out(g.run(VIEW + "FindOrSpawn", Id=key), "Figure")
    g.branch(g.pure(K + "IsValid", Object=figure))

    def vector(start):
        numbers = [g.pure(S + "Conv_StringToDouble", InString=g.item(fields, i)) for i in range(start, start + 3)]
        return g.op("MakeVector", **dict(zip(("X", "Y", "Z"), numbers, strict=True)))

    g.run(IMAGE + "SetDrawing", target=figure, ImagePath=join(g, [g.get("BridgePath"), "/", image]),
          Location=vector(2), Right=vector(5), Normal=vector(8))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Seen"), NewItem=key)

    g, _ = pp.function(bp, "RemoveMissing")
    keys = g.node_of(M + "Map_Keys", TargetMap=g.get("Drawings"))
    old = local_value(g, "OldIds", STRINGS, pp.out(keys, "Keys"))
    key, _, _ = g.loop(old)
    g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("Seen"), ItemToFind=key)))
    g.branch(g.op("Not_PreBool", A=g.pure(M + "Map_Contains", TargetMap=g.get("LocalUpdated"), Key=key)))
    found = g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=key)
    actor = pp.out(found, "Value")
    g.run("Actor:K2_DestroyActor", actor)
    g.run(M + "Map_Remove", TargetMap=g.get("Drawings"), Key=key)

    g, p = pp.function(bp, "ApplySnapshot", [("Packet", pp.STRING)])
    lines = local_value(g, "Lines", STRINGS, split(g, p["Packet"], "\n"))
    header = g.item(lines, 0)
    full = g.pure(S + "EqualEqual_StrStr", A=header, B="ok")
    more = g.pure(S + "EqualEqual_StrStr", A=header, B="more")
    g.set("DelayTicks", g.op("SelectInt", A=4, B=40, bPickA=more))
    g.branch(g.op("BooleanOR", A=full, B=more))
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Packet"], B=g.get("LastSnapshot")))
    g.run(A + "Array_Clear", TargetArray=g.get("Seen"))
    row, index, done = g.loop(lines)
    g.branch(g.op("Greater_IntInt", A=index, B=0))
    g.run(VIEW + "ApplyRow", Fields=split(g, row, "\t"))
    after = g.fork(done, 850)
    after.run(VIEW + "RemoveMissing")
    after.set("LastSnapshot", p["Packet"])


def main():
    drawing_class = figure(material())
    bp = pp.fresh_component(VIEWER, FUNCTIONS)
    drawing_type = pp.BP.get_object_reference_type(drawing_class)
    table_type = pp.BP.get_object_reference_type(u.Object.static_class())
    pp.variables(bp, {"BridgePath": pp.STRING, "PendingResponse": pp.STRING, "LastSnapshot": pp.STRING,
                      "Sequence": pp.INT, "DelayTicks": pp.INT, "WaitTicks": pp.INT, "Seen": STRINGS,
                      "Drawings": pp.BP.get_map_type(pp.STRING, drawing_type),
                      "RequestTableAsset": table_type, "ResponseTableAsset": table_type,
                      "RequestTableId": pp.NAME, "ResponseTableId": pp.NAME, **drawing_hand.variables(drawing_type)})
    install_viewer(bp, drawing_class)
    install_exchange(bp)
    drawing_hand.build(bp, VIEW, DRAWING)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(VIEW + "Configure", CommandLine=g.pure(K + "GetCommandLine"))
    drawing_hand.desk_sheet(g, DRAWING)
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("BridgePath"))))
    g.run(K + "K2_SetTimer", FunctionName="TickBridge", Time=.25, bLooping=True, bMaxOncePerFrame=True)
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 550)
    g.run(A + "Array_Clear", TargetArray=g.get("Seen"))
    g.run(VIEW + "RemoveMissing")
    # #2637: the use key (E, pad X) while playing, not in a menu.
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 1100)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pc))
    pressed = g.op("BooleanOR", A=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="E"),
                   B=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Left"))
    g.branch(drawing_hand.both(g, pressed, g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                               g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
    g.run(VIEW + "TryUse")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name in ("Request", "Response"):
        table = ensure_asset(ROOT + "/ST_LundenDrawing" + name, u.StringTable, u.StringTableFactory())
        save(table)
        defaults.set_editor_property(name + "TableAsset", table)
        defaults.set_editor_property(name + "TableId", u.StringTableLibrary.get_table_id(table))
    save(bp)
    u.log("LUNDEN_DRAWINGS_VIEWER_OK")


if __name__ == "__main__":
    main()
