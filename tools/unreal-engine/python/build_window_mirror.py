"""#2488: tell the glazing whether the visitor's room is lit, for its evening layer (build_materials.py EVENING).

The web scales the glass' evening mirror by `lights.roomLit` of the visitor's room zone (src/main.js, src/roomprobe.js
windowReflect: `unlit` share when it is dark). The native port has no room zones, so BP_LundenWindowMirror counts the
room as lit when a visible, switched-on BP_LundenLamp stands within `RADIUS` of the camera (*guess*: about half a room;
the living-room pendant is 2.6 m from the sofa view, the kitchen lamp 5.5 m). It writes RoomDark
as custom primitive data 0 (0 lit, 1 dark; a third material parameter collection is not allowed in M_PatioGlass) on the
L1007 glazing of Level_l1007_interaction every 0.2 s; capture_light.settle_furnishing_lights sets Eye and calls ScanLamps.

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_window_mirror.py
"""
import hashlib
import sys
from pathlib import Path

PATH = "/Game/Lunden/Generated/Interaction/BP_LundenWindowMirror"
LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
GLASS = ("MI_LundenWindowGlass", "MI_PatioGlass")  # the glazing instances of M_LundenGlass and its patio copy
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
VISIBILITY = "/Game/Lunden/Generated/Interaction/BFL_LundenCurtainLighting"  # build_curtains.py IsLampVisible
TAG = "lunden:window-mirror"
APPLY = "UpdateWindowMirror"
SCAN = "ScanLamps"
RADIUS = 350.0  # cm, *guess* (see above)


def controller():
    import unreal as u
    import player_parts as pp
    assets, bp_lib = u.EditorAssetLibrary, u.BlueprintEditorLibrary
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    lamp = assets.load_asset(LAMP)
    if not lamp or not assets.does_asset_exist(VISIBILITY):
        raise RuntimeError("Build the lighting and the curtains before the window mirror")
    if assets.does_asset_exist(PATH):
        bp = assets.load_asset(PATH)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == signature:
            return bp.generated_class()
        events = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        for name in (APPLY, SCAN):
            if name in map(str, bp_lib.list_graph_names(bp)):
                bp_lib.remove_function_graph(bp, name)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    pp.variables(bp, {"Eye": pp.VEC, "Radius": pp.REAL, "Dark": pp.REAL,
                      "Panes": pp.array(bp_lib.get_object_reference_type(u.StaticMeshActor.static_class()))})
    for name in ("Eye", "Radius", "Panes"):
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    lamp_class = lamp.generated_class().get_path_name()
    visible = pp.class_path(VISIBILITY) + ":IsLampVisible"

    # ScanLamps: Dark = 1 unless a visible lamp that is on stands within Radius of Eye; then write it to the panes
    g, _ = pp.function(bp, SCAN)
    g.set("Dark", "1.0")
    found = g.run("GameplayStatics:GetAllActorsOfClass", ActorClass=lamp_class)
    actor, _, complete = g.loop(pp.out(found, "OutActors"))
    typed = g.cast(actor, ["CastToActor", "Cast To Actor"], u.Actor.static_class(), lamp.generated_class())
    g.branch(g.get("IsOn", lamp_class, typed))
    g.branch(g.pure(visible, result="Visible", Lamp=typed))
    where = g.pure("Actor:K2_GetActorLocation", target=typed)
    g.branch(g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=where, V2=g.get("Eye")), B=g.get("Radius")))
    g.set("Dark", "0.0")
    g = g.fork(complete, 750)
    pane, _, _ = g.loop(g.get("Panes"))
    mesh = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", pane)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=mesh, DataIndex="0", Value=g.get("Dark"))

    # UpdateWindowMirror: the player's camera when there is one (the game), else the Eye a capture set
    g, _ = pp.function(bp, APPLY)
    manager = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    otherwise = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=manager))
    g.set("Eye", g.pure("PlayerCameraManager:GetCameraLocation", target=manager))
    g.run(me + ":" + SCAN)
    g = g.fork(otherwise, 500)
    g.run(me + ":" + SCAN)

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickInterval", TickInterval=".2")
    g.run(me + ":" + APPLY)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 550)
    g.run(me + ":" + APPLY)
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", signature)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def main():
    import unreal as u
    levels = u.EditorLoadingAndSavingUtils
    cls = controller()
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level before its window mirror")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    mine = [a for a in actors.get_all_level_actors() if TAG in [str(t) for t in a.tags]]
    changed = False
    for extra in mine[1:]:
        actors.destroy_actor(extra)
        changed = True
    a = mine[0] if mine else None
    if a is None:
        a = actors.spawn_actor_from_class(cls, u.Vector(0, 0, 0))
        a.set_actor_label("window mirror")
        a.tags = [u.Name(TAG)]
        changed = True
    if a.get_editor_property("Radius") != RADIUS:
        a.set_editor_property("Radius", RADIUS)
        changed = True
    panes = []
    for actor in actors.get_all_level_actors():
        if isinstance(actor, u.StaticMeshActor):
            names = [m.get_name() for m in actor.static_mesh_component.get_materials() if m]
            if any(n in GLASS for n in names):
                panes.append(actor)
    if not panes:
        raise RuntimeError("No L1007 glazing found in " + LEVEL)
    if list(a.get_editor_property("Panes")) != panes:
        a.set_editor_property("Panes", panes)
        changed = True
    if changed and not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the window mirror in " + LEVEL)
    u.log(f"LUNDEN_WINDOW_MIRROR_OK {len(panes)} panes in {LEVEL}: {sorted(p.get_actor_label() for p in panes)}, changed={changed}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()
