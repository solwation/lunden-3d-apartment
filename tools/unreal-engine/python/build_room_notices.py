"""#2365: mount a passive room notice on the always-loaded generated Interaction level."""

import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_drawings import ensure_asset, save
from build_network import join, replace

FOLDER = "/Game/Lunden/Generated/RoomNotices"
CONTROL = FOLDER + "/BP_LundenRoomNotices"
WIDGET = FOLDER + "/WBP_LundenRoomNotice"
TABLE = FOLDER + "/ST_LundenRoomNotice"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
ME = pp.class_path(CONTROL) + ":"
VIEW = pp.class_path(WIDGET) + ":"
FLAG = "Lunden.RoomNoticesHash"
TAG = "room-notices"
UI = "/Script/UMG."
S, K, T = "KismetStringLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:"
ASSETS, BP = pp.ASSETS, pp.BP


def widget(fingerprint):
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if ASSETS.get_metadata_tag(bp, FLAG) == fingerprint:
        return bp.generated_class()

    def add(cls, key, parent=""):
        source = u.EditorUtilityLibrary.find_source_widget_by_name(bp, key)
        if not source:
            source = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not source:
            raise RuntimeError(f"Could not create room notice widget {key}")
        return source

    add(u.CanvasPanel, "Root")
    frame = add(u.Border, "Frame", "Root")
    slot = frame.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 0), maximum=u.Vector2D(.5, 0)))
    slot.set_alignment(u.Vector2D(.5, 0))
    slot.set_position(u.Vector2D(0, 62))
    slot.set_auto_size(True)
    frame.set_brush_color(u.LinearColor(.015, .027, .04, .88))
    frame.set_padding(u.Margin(14, 8, 14, 8))
    holder = add(u.InvalidationBox, "Notice", "Frame")
    holder.set_editor_property("can_cache", False)
    label = add(u.TextBlock, "NoticeText", "Notice")
    label.set_editor_property("wrap_text_at", 520.0)
    font = label.get_editor_property("font")
    font.set_editor_property("size", 17)
    label.set_editor_property("font", font)
    if "Display" in {str(name) for name in BP.list_graph_names(bp)}:
        BP.remove_function_graph(bp, "Display")
    pp.compiled(bp)
    g, p = pp.function(bp, "Display", [("Message", pp.STRING)])
    child = g.pure(UI + "ContentWidget:GetContent", g.get("Notice"))
    text = g.cast(child, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UI + "TextBlock:SetText", text, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Message"]))
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, FLAG, fingerprint)
    save(bp)
    return bp.generated_class()


def hide_badge(bp):
    g, _ = pp.function(bp, "HideBadge")
    g.branch(g.pure(K + "IsValid", Object=g.get("Badge")))
    g.run(UI + "Widget:SetVisibility", g.get("Badge"), InVisibility="Collapsed")


def read_notice(bp):
    g, _ = pp.function(bp, "ReadNotice")
    path = g.get("NoticeFile")
    missing = g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    hide = g.fork(missing, 700)
    hide.set("LastPacket", "")
    hide.run(ME + "HideBadge")
    table = g.get("TableId")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=packet)))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    view = g.get("Badge")
    existing = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=view)))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pc))
    create = g.named("UserInterface|CreateWidget")
    pp.feed(create, "Class", pp.class_path(WIDGET))
    pp.feed(create, "OwningPlayer", pc)
    g.step(create)
    new = pp.out(create, "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=new))
    g.run(UI + "Widget:SetVisibility", new, InVisibility="Collapsed")
    g.run(UI + "UserWidget:AddToViewport", new, ZOrder=8)
    g.set("Badge", new)

    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(existing, pp.inp(after, "execute"))
    message = replace(g, packet, [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")])
    badge = g.get("Badge")
    g.run(VIEW + "Display", badge, Message=message)
    g.set("LastPacket", packet)
    g.run(UI + "Widget:SetVisibility", badge, InVisibility="HitTestInvisible")
    g.run(K + "K2_SetTimer", FunctionName="HideBadge", Time=4, bLooping=False)


def control(fingerprint):
    template = u.BlueprintFactory()
    template.set_editor_property("parent_class", u.Actor.static_class())
    bp = ensure_asset(CONTROL, u.Blueprint, template)
    if (ASSETS.get_metadata_tag(bp, FLAG) == fingerprint and ASSETS.does_asset_exist(TABLE)
            and ASSETS.does_asset_exist(WIDGET)):
        return bp.generated_class()
    pp.events(bp)
    names = {str(name) for name in BP.list_graph_names(bp)}
    for name in ("ReadNotice", "HideBadge"):
        if name in names:
            BP.remove_function_graph(bp, name)
    widget_class = widget(fingerprint)
    pp.variables(bp, {"TableAsset": BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                      "Badge": BP.get_object_reference_type(widget_class),
                      "NoticeFile": pp.STRING, "LastPacket": pp.STRING})
    hide_badge(bp)
    read_notice(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    parse = g.node_of(K + "ParseParamValue", InString=g.pure(K + "GetCommandLine"), InParam="-LundenPlayersBridge=")
    g.branch(pp.out(parse, "ReturnValue"))
    path = replace(g, pp.out(parse, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.branch(g.pure("BlueprintPathsLibrary:DirectoryExists", InPath=path))
    g.set("NoticeFile", join(g, [path, "/room-notices.csv"]))
    g.run(K + "K2_SetTimer", FunctionName="ReadNotice", Time=.2, bLooping=True, bMaxOncePerFrame=True)
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 450)
    g.branch(g.pure(K + "IsValid", Object=g.get("Badge")))
    g.run(UI + "Widget:RemoveFromParent", g.get("Badge"))
    pp.compiled(bp)
    table = ensure_asset(TABLE, u.StringTable, u.StringTableFactory())
    save(table)
    u.get_default_object(bp.generated_class()).set_editor_properties(
        {"TableAsset": table, "TableId": u.StringTableLibrary.get_table_id(table)})
    ASSETS.set_metadata_tag(bp, FLAG, fingerprint)
    save(bp)
    return bp.generated_class()


def install(check):
    fingerprint = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if check:
        for path in (CONTROL, WIDGET):
            blueprint = ASSETS.load_asset(path)
            if not blueprint or ASSETS.get_metadata_tag(blueprint, FLAG) != fingerprint:
                raise RuntimeError(f"The room notice needs an up-to-date {path}")
        cls = u.load_class(None, pp.class_path(CONTROL))
    else:
        cls = control(fingerprint)
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not cls or not world:
        raise RuntimeError("The room notice needs the normal courtyard interaction level")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    mounted = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    if not (len(mounted) == 1 and mounted[0].get_class() == cls):
        if check:
            raise RuntimeError("The interaction level must contain one room notice")
        for actor in mounted:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not remove the previous room notice")
        actor = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
        if not actor:
            raise RuntimeError("Could not mount the room notice")
        actor.set_actor_label("Room presence notices")
        actor.tags = [u.Name(TAG)]
        if not levels.save_map(world, LEVEL):
            raise RuntimeError("Could not save the level containing the room notice")
    if check:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER, LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        for package, required in ((LEVEL, {CONTROL}), (CONTROL, {WIDGET, TABLE})):
            dependencies = {str(item) for item in registry.get_dependencies(package, hard) or []}
            if not required <= dependencies:
                raise RuntimeError(f"The room notice cook needs {package} to reference {sorted(required - dependencies)}")
    u.log(f"LUNDEN_ROOM_NOTICE_OK check={check}")


if __name__ == "__main__":
    install("--check" in sys.argv[1:])
