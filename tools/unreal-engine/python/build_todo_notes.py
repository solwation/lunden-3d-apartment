"""#2717: the fridge's issue post-its on the normal generated L1007 interaction level, read up close with E.

The web (src/todo.js) puts the open issues of its published data/todo.json on the fridge door as at most 3 x 4 post-its.
Here the launcher's TodoBridge (unreal/Launcher/TodoBridge.cs) fetches the same file, keeps the last good copy for an
offline start, projects it exactly as the web (tools/unreal-engine/todo-contract.json) and writes a string table into
the directory given by -LundenTodoBridge=. BP_LundenTodoNotes rides on the fridge door (it swings with it), imports that
table every PollSeconds and redraws its WidgetComponent (WBP_LundenTodoDoor) when the table's Stamp changes, so a
publication during a visit reaches the door. Without a table (an offline start with nothing fetched before, or no
launcher) there are no notes, like the web with an empty list, and the pick box is off so E opens the fridge as before.
E on the notes opens WBP_LundenTodoList (each note a button to its GitHub issue; Stäng or Escape give the game back).

Placement: the web's block is a child of the fridge door, its top TODO_NOTES.top above the door's foot and its hinge-side
edge TODO_NOTES.fromHinge from the hinge, on the door's front (src/todo.js buildTodoNotes). The door comes from the export's
storage row "kylskåpet" (hinge pivot, closed rotation, pick box = the door's size); TODO_NOTES from todo-contract.json.
Run after build_interaction.py and build_changelog_note.py (Windows checkout):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_todo_notes.py [--check]
A changed build takes two runs: the first removes the generated files and logs LUNDEN_TODO_NOTES_RUN_AGAIN (a widget tree
cannot be cleared from Python), the second builds them. Logs LUNDEN_TODO_NOTES_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
from build_drawings import save
from build_interaction import DOOR, LISTENER, attach, interactable, visibility_pick, yaw
from build_network import join, replace
import todo_notes_widget as widget

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
ACTOR = widget.FOLDER + "/BP_LundenTodoNotes"
FLAG = "Lunden.TodoNotesHash"
TAG = "todo-notes"
USE = "l1007.todo-notes"
CONTROLLER = "/Script/Engine.PlayerController"
LOADER = u.EditorLoadingAndSavingUtils
ASSETS, BP = pp.ASSETS, pp.BP
K = "KismetSystemLibrary:"
S = "KismetStringLibrary:"
TABLE = "KismetStringTableLibrary:"
POLL_SECONDS = 1.0  # how often the door looks for a new table (a small local file; the launcher fetches every 5 min)
FUNCTIONS = ("Poll", "Apply", "OpenList")


def components(bp, tree):
    """SCS components {name: (class, parent name or None)}; returns their templates (as build_avatar_rig.components)."""
    subsystem = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {}
    for handle in handles:
        data = subsystem.k2_find_subobject_data_from_handle(handle)
        if data is not None:
            by_name[str(lib.get_variable_name(data))] = handle
    root = by_name.get("DefaultSceneRoot", handles[0])
    templates = {}
    for name, (cls, parent) in tree.items():
        handle = by_name.get(name)
        if handle is None:
            params = u.AddNewSubobjectParams(parent_handle=by_name[parent] if parent else root, new_class=cls, blueprint_context=bp)
            handle, reason = subsystem.add_new_subobject(params)
            if not lib.is_handle_valid(handle):
                raise RuntimeError(f"Could not add {name} to {bp.get_name()}: {reason}")
            if not subsystem.rename_subobject(handle, u.Text(name)):
                raise RuntimeError(f"Could not name the component {name}")
            by_name[name] = handle
        templates[name] = lib.get_object(subsystem.k2_find_subobject_data_from_handle(handle))
    return templates


def actor_blueprint(fingerprint, door_cls, list_cls, table):
    old = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if old and ASSETS.get_metadata_tag(old, FLAG) == fingerprint:
        return old.generated_class()
    if old:
        bp = old
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in FUNCTIONS:
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.load_class(None, pp.class_path(LISTENER)))
        folder, name = ACTOR.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
        if not bp:
            raise RuntimeError("Could not create " + ACTOR)
    notes = components(bp, {"Notes": (u.WidgetComponent, None)})["Notes"]
    notes.set_editor_property("widget_class", door_cls)
    notes.set_editor_property("space", u.WidgetSpace.WORLD)
    notes.set_editor_property("draw_size", u.IntPoint(*widget.BLOCK_PX))
    notes.set_editor_property("pivot", u.Vector2D(.5, .5))
    notes.set_editor_property("blend_mode", u.WidgetBlendMode.MASKED)
    notes.set_editor_property("relative_scale3d", u.Vector(1, 100 / widget.PPM, 100 / widget.PPM))
    notes.set_collision_profile_name("NoCollision")
    notes.set_editor_property("cast_shadow", False)
    list_ref = BP.get_object_reference_type(u.UserWidget.static_class())
    pp.variables(bp, {"TodoFile": pp.STRING, "Stamp": pp.STRING, "Count": pp.INT, "Pick": BP.get_object_reference_type(u.Actor),
                      "TableAsset": BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                      "Panel": list_ref, "PollSeconds": pp.REAL, "Polls": pp.INT})
    me = pp.class_path(ACTOR) + ":"
    door = pp.class_path(widget.DOOR_WIDGET)
    panel = pp.class_path(widget.LIST_WIDGET)

    # Apply(): the door widget shows Count notes; the pick box answers E only when there are notes; an open list follows
    g, _ = pp.function(bp, "Apply")
    shown = g.pure("/Script/UMG.WidgetComponent:GetUserWidgetObject", target=g.get("Notes"))
    view = g.cast(shown, ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, door))
    g.run(door + ":Show", view, Count=g.get("Count"))
    g.branch(g.pure(K + "IsValid", Object=g.get("Pick")))
    # the pick box and its use target answer E only while there are notes (both block the view trace)
    some = g.op("Greater_IntInt", A=g.get("Count"), B=0)
    g.run("Actor:SetActorEnableCollision", g.get("Pick"), bNewActorEnableCollision=some)
    g.run("Actor:SetActorEnableCollision", g.pure("Actor:GetAttachParentActor", g.get("Pick")), bNewActorEnableCollision=some)
    g.branch(g.pure(K + "IsValid", Object=g.get("Panel")))
    typed = g.cast(g.get("Panel"), ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, panel))
    g.set("Count", g.get("Count"), owner=panel, target=typed)
    g.run(panel + ":Refresh", typed)

    # Poll(): import the launcher's table when it is there; redraw when its Stamp changed; no table = no notes
    g, _ = pp.function(bp, "Poll")
    g.set("Polls", g.op("Add_IntInt", A=g.get("Polls"), B=1))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("TodoFile"))))
    gone = g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=g.get("TodoFile")))
    lost = g.fork(gone, 500)
    lost.branch(lost.op("Not_PreBool", A=lost.pure(S + "IsEmpty", InString=lost.get("Stamp"))))
    lost.set("Stamp", "")
    lost.set("Count", 0)
    lost.run(me + "Apply")
    # (a failed import, e.g. while the launcher replaces the file, is retried at the next poll)
    g.branch(g.pure(TABLE + "ImportTableFromCSVFile", TableId=g.get("TableId"), Filename=g.get("TodoFile")))
    stamp = g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Stamp")
    g.branch(g.pure(S + "NotEqual_StrStr", A=stamp, B=g.get("Stamp")))
    g.set("Stamp", stamp)
    count = g.pure(S + "Conv_StringToInt", InString=g.pure(TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Count"))
    g.set("Count", g.op("Clamp", Value=count, Min=0, Max=widget.NOTES))
    g.run(me + "Apply")

    # OpenList(): the notes read up close, in the ordinary game (no cursor, not paused)
    g, _ = pp.function(bp, "OpenList")
    g.branch(g.op("Greater_IntInt", A=g.get("Count"), B=0))
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=player))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", CONTROLLER, player)))
    g.branch(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    made = g.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", panel)
    pp.feed(made, "OwningPlayer", player)
    g.step(made)
    view = pp.out(made, "ReturnValue")
    g.branch(g.pure(K + "IsValid", Object=view))
    typed = g.cast(view, ["CastToUserWidget"], u.UserWidget.static_class(), u.load_class(None, panel))
    g.set("Count", g.get("Count"), owner=panel, target=typed)
    g.set("Panel", typed)
    g.run("/Script/UMG.UserWidget:AddToViewport", typed, ZOrder=8)

    # OnInteractableChanged (the listener's change event): our own use target -> OpenList
    event = "OnInteractableChanged"
    BP.compile_blueprint(bp)  # (OpenList must be compiled before a call to it can be placed)
    graph = (pp.GRAPH.get_graph_editor_by_name(bp, event) if event in {str(n) for n in BP.list_graph_names(bp)}
             else pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event)))
    entry = next(node for node in graph.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    graph.remove_nodes([node for node in graph.list_all_nodes() if node != entry])
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    source = pp.out(entry, "Source")
    g.branch(g.pure(S + "EqualEqual_StrStr", A=pp.out(entry, "Id"), B=USE))
    g.branch(g.pure(K + "IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG + ":use"))
    g.run(me + "OpenList")

    # BeginPlay: the bridge directory from the command line, the pick box, the first poll and the timer
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    # the drawn notes never block a trace: E goes to the pick box, or past it to the fridge door when there are none
    g.run("PrimitiveComponent:SetCollisionEnabled", g.get("Notes"), NewType="NoCollision")
    picks = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=TAG + ":pick")
    found = pp.out(picks, "OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.set("Pick", g.item(found, 0))
    g.run("Actor:SetActorEnableCollision", g.get("Pick"), bNewActorEnableCollision=False)
    g.run("Actor:SetActorEnableCollision", g.pure("Actor:GetAttachParentActor", g.get("Pick")), bNewActorEnableCollision=False)
    parse = g.node_of(K + "ParseParamValue", InString=g.pure(K + "GetCommandLine"), InParam="-LundenTodoBridge=")
    g.branch(pp.out(parse, "ReturnValue"))
    path = replace(g, pp.out(parse, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.set("TodoFile", join(g, [path, "/todo.csv"]))
    g.run(me + "Poll")
    g.run(K + "K2_SetTimer", FunctionName="Poll", Time=g.get("PollSeconds"), bLooping=True, bMaxOncePerFrame=True)
    pp.compiled(bp)
    u.get_default_object(bp.generated_class()).set_editor_properties(
        {"TableAsset": table, "TableId": u.StringTableLibrary.get_table_id(table), "PollSeconds": POLL_SECONDS})
    ASSETS.set_metadata_tag(bp, FLAG, fingerprint)
    save(bp)
    return bp.generated_class()


def mark(actor, label, role):
    actor.set_actor_label(label)
    actor.tags = [*actor.tags, u.Name(TAG), u.Name(TAG + ":" + role)]
    return actor


def placement(interaction, notes):
    """(the block's centre in cm, its size in cm, the fridge door's interaction id)."""
    row = next(r for r in interaction["storage"] if r["name"] == "kylskåpet" and r["mode"] == "hinge")
    if row["pick"]["rotation"] != [0, 0, 0, 1]:
        raise RuntimeError("The fridge door is no longer square to the plan: place the notes from its rotation")
    hinge = row["closed"]["unreal"]
    centre, half = row["pick"]["centre"]["unreal"], row["pick"]["halfCm"]
    if centre[0] < hinge[0]:
        raise RuntimeError("The fridge's hinge moved to its other side (src/fridge.js hinge 'x0'): mirror the block")
    width = notes["cols"] * notes["size"] + (notes["cols"] - 1) * notes["gap"] + 2 * notes["margin"]
    height = notes["rows"] * notes["size"] + (notes["rows"] - 1) * notes["gap"] + 2 * notes["margin"]
    front = centre[1] - half[1] - 0.15  # the door's front face (towards the kitchen, -y) and the web's 1.5 mm in front
    left = hinge[0] + 100 * notes["fromHinge"]  # the hinge side (west) of the block
    if left + 100 * width > centre[0] + half[0] - 10:
        raise RuntimeError("The notes would reach the fridge handle")
    top = hinge[2] + 100 * notes["top"]  # TODO_NOTES.top above the door's foot
    return (left + 50 * width, front, top - 50 * height), (100 * width, 100 * height), row["id"]


def install(actors, cls, fingerprint, centre, size, door_id):
    door = [a for a in actors.get_all_level_actors() if a.actor_has_tag("interact:" + door_id)]
    if len(door) != 1:
        raise RuntimeError(f"{len(door)} fridge door pivots tagged interact:{door_id}")
    holder = mark(actors.spawn_actor_from_class(cls, u.Vector(*centre), yaw(-90)), "Kylskåpets ärendelappar", "notes")
    holder.tags = [*holder.tags, u.Name(fingerprint)]
    target = mark(interactable(actors, u.load_class(None, pp.class_path(DOOR)), USE, 3, (centre[0], centre[1] - 1.2, centre[2]),
                               yaw(0), TargetOpen=False, Seconds=.1), "Läs lapparna på kylen", "use")
    pick = mark(visibility_pick(actors, target, "Läs lapparna på kylen", TAG + ":surface", (centre[0], centre[1] - .9, centre[2]),
                                (size[0] / 2, .9, size[1] / 2), yaw(0)), "Läs lapparna på kylen", "pick")
    for piece in (holder, target):
        for comp in piece.get_components_by_class(u.SceneComponent):
            comp.set_mobility(u.ComponentMobility.MOVABLE)
        attach(piece, door[0])
    return holder, target, pick


def main(check):
    interaction = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    contract = json.loads((REPO / "tools/unreal-engine/todo-contract.json").read_text(encoding="utf-8"))
    centre, size, door_id = placement(interaction, contract["notesConfig"])
    signature = hashlib.sha256(json.dumps([centre, size, door_id, contract["notesConfig"]], sort_keys=True).encode())
    for module in (Path(__file__), Path(widget.__file__)):
        signature.update(module.read_bytes().replace(b"\r\n", b"\n"))
    fingerprint = signature.hexdigest()
    if check:
        bp = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
        if not bp or ASSETS.get_metadata_tag(bp, FLAG) != fingerprint:
            raise RuntimeError("The generated fridge notes need a rebuild")
        cls = bp.generated_class()
    else:
        # A widget tree cannot be cleared from Python and an asset deleted in a session cannot be created again in it, so a
        # changed build first removes the generated files (unloaded) and asks for a second run (as build_ui.py)
        folder = PROJECT / "Content" / widget.FOLDER.removeprefix("/Game/")
        stamp = folder / "build-stamp.json"
        built = json.loads(stamp.read_text(encoding="utf-8")).get("spec") if stamp.exists() else None
        stale = [f for f in folder.glob("*.uasset")] if built != fingerprint else []
        if stale:
            for file in stale:
                file.unlink()
            stamp.unlink(missing_ok=True)
            u.log(f"LUNDEN_TODO_NOTES removed {', '.join(f.stem for f in stale)}; run build_todo_notes.py again")
            u.log("LUNDEN_TODO_NOTES_RUN_AGAIN")
            return
        old = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
        if old and ASSETS.get_metadata_tag(old, FLAG) == fingerprint:
            cls = old.generated_class()
        else:
            door_cls, list_cls, table = widget.build()
            cls = actor_blueprint(fingerprint, door_cls, list_cls, table)
            stamp.write_text(json.dumps({"spec": fingerprint, "by": "tools/unreal-engine/python/build_todo_notes.py"}) + "\n",
                             encoding="utf-8")
    if not LOADER.load_map(LEVEL):
        raise RuntimeError("Build the normal L1007 interaction level before adding the fridge notes")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    existing = [actor for actor in actors.get_all_level_actors() if actor.actor_has_tag(TAG)]
    roles = ("notes", "use", "pick")
    exact = len(existing) == len(roles) and all(sum(actor.actor_has_tag(TAG + ":" + role) for actor in existing) == 1 for role in roles)
    exact = exact and any(actor.actor_has_tag(fingerprint) and actor.get_class() == cls for actor in existing)
    if not exact:
        if check:
            raise RuntimeError("The L1007 level does not contain the current fridge notes")
        for actor in existing:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not remove the previous fridge notes actor")
        install(actors, cls, fingerprint, centre, size, door_id)
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the generated L1007 interaction level")
    u.log(f"LUNDEN_TODO_NOTES centre {[round(c, 2) for c in centre]} cm, size {[round(c, 2) for c in size]} cm, door {door_id}")
    u.log(f"LUNDEN_TODO_NOTES_OK check={check}")


main("--check" in sys.argv[1:])
