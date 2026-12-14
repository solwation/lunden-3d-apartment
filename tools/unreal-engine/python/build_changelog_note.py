"""#2361: build the readable freezer note on the normal generated L1007 interaction level."""

import hashlib
import json
import math
from pathlib import Path
import re
import sys
import textwrap

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import sign_font
from build_drawings import ensure_asset, save
from build_interaction import DOOR, LISTENER, attach, interactable, visibility_pick, yaw
import changelog_note_widget as widget

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
ACTOR = widget.FOLDER + "/BP_LundenChangelogNote"
PAPER = "M_ChangelogPaper"
MAGNET = "M_ChangelogMagnet"
FLAG = "Lunden.ChangelogNoteHash"
TAG = "changelog-note"
USE = "l1007.changelog-note"
CONTROLLER = "/Script/Engine.PlayerController"
LOADER = u.EditorLoadingAndSavingUtils
ASSETS, BP = pp.ASSETS, pp.BP


def paper_material(name, colour):
    path = widget.FOLDER + "/" + name
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    material = ensure_asset(path, u.Material, u.MaterialFactoryNew())
    edit = u.MaterialEditingLibrary
    node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -320, 0)
    node.set_editor_property("constant", u.LinearColor(*colour, 1))
    edit.connect_material_property(node, "", u.MaterialProperty.MP_BASE_COLOR)
    edit.recompile_material(material)
    save(material)
    return material


def receiver(fingerprint, fallback):
    old = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if (old and ASSETS.get_metadata_tag(old, FLAG) == fingerprint and ASSETS.does_asset_exist(widget.WIDGET)
            and ASSETS.does_asset_exist(widget.FOLDER + "/ST_LundenChangelogNote")):
        return old.generated_class()
    widget.build(fallback)
    event = "OnInteractableChanged"
    if old:
        actor = old
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.load_class(None, pp.class_path(LISTENER)))
        actor = ensure_asset(ACTOR, u.Blueprint, factory)
    if event in {str(name) for name in BP.list_graph_names(actor)}:
        graph = pp.GRAPH.get_graph_editor_by_name(actor, event)
    else:
        graph = pp.GRAPH.get_graph_editor(BP.add_function_override(actor, event))
    entry = next(node for node in graph.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    graph.remove_nodes([node for node in graph.list_all_nodes() if node != entry])
    g = pp.Graph(graph, pp.out(entry, "then"), actor)
    source = pp.out(entry, "Source")
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=pp.out(entry, "Id"), B=USE))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG + ":use"))
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=player))
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", CONTROLLER, player)))
    g.branch(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    note = g.named("UserInterface|CreateWidget")
    pp.feed(note, "Class", pp.class_path(widget.WIDGET))
    pp.feed(note, "OwningPlayer", player)
    g.step(note)
    view = pp.out(note, "ReturnValue")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=view))
    g.run(widget.UI + "UserWidget:AddToViewport", view, ZOrder=8)
    pp.compiled(actor)
    ASSETS.set_metadata_tag(actor, FLAG, fingerprint)
    save(actor)
    return actor.generated_class()


def mark(actor, label, role):
    actor.set_actor_label(label)
    actor.tags = [*actor.tags, u.Name(TAG), u.Name(TAG + ":" + role)]
    return actor


def position(spec, front, up=0):
    x, y, z = spec["centreCm"]
    return x, y - front, z + up


def mesh(actors, label, role, asset, material, centre, scale, rotation):
    obj = mark(actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre), rotation), label, role)
    comp = obj.static_mesh_component
    comp.set_static_mesh(u.load_asset(f"/Engine/BasicShapes/{asset}.{asset}"))
    comp.set_material(0, material)
    comp.set_collision_profile_name("NoCollision")
    obj.set_actor_scale3d(u.Vector(*scale))
    return obj


def ride(actors, door_id, pieces):
    """#2814: the note sits on the freezer door, which opens in Unreal too: it swings with the door (main.js attaches it
    to the door on the web)."""
    if not door_id:
        return
    door = [a for a in actors.get_all_level_actors() if a.actor_has_tag("interact:" + door_id)]
    if len(door) != 1:
        raise RuntimeError(f"{len(door)} freezer door pivots tagged interact:{door_id}")
    for piece in pieces:
        for comp in piece.get_components_by_class(u.SceneComponent):
            comp.set_mobility(u.ComponentMobility.MOVABLE)
        attach(piece, door[0])


def paper_rows(rows, labels):
    """#3072: the rows the web's noteTexture writes on the paper (src/changelog.js): a topic with several entries once, under
    its summary, then wrapped lines until the paper is full. 12 lines = the 420 px canvas from y 114 in steps of 26; 30
    characters a line is measured in the pair under docs/verification/3072/, since the web wraps by its own font's width."""
    members, lines, seen = {}, [], set()
    for row in rows:
        members.setdefault(row.get("group"), []).append(row)
    for row in rows:
        group, text = row.get("group"), " ".join(row["text"].split())
        if group in labels and (len(members[group]) > 1 or labels[group][1]):
            if group in seen:
                continue
            seen.add(group)
            issues = sorted({n for entry in members[group] for n in entry.get("issues", [])
                             if type(n) is int and n > 0})
            text = labels[group][0]
            if issues:
                text += " (" + ", ".join(f"#{n}" for n in issues) + ")"
        lines += [("• " if i == 0 else "   ") + part for i, part in enumerate(textwrap.wrap(text, 30))]
        if len(lines) >= 12:
            break
    return "\n".join(lines[:12])


def writing(actors, spec, role, words, px, size):
    """Left-aligned text on the tilted paper from `px` on the web's 300 x 420 canvas (its top left corner)."""
    cm, angle = spec["widthCm"] / 300, math.radians(spec["angleDeg"])
    dx, dz = (150 - px[0]) * cm, (210 - px[1]) * cm  # (the reader looks south: the paper's left edge is +x)
    x, y, z = position(spec, 1.0)
    spot = u.Vector(x + dx * math.cos(angle) - dz * math.sin(angle), y, z + dx * math.sin(angle) + dz * math.cos(angle))
    actor = mark(actors.spawn_actor_from_class(u.TextRenderActor, spot, u.Rotator(roll=-spec["angleDeg"], yaw=-90)), words.split("\n")[0], role)
    text = actor.get_component_by_class(u.TextRenderComponent)
    sign_font.use(text)
    text.set_text(u.Text(words))
    text.set_horizontal_alignment(u.HorizTextAligment.EHTA_LEFT)
    text.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_TOP)
    text.set_world_size(size)
    text.set_text_render_color(u.Color(35, 50, 74, 255))  # (#23324a)
    return actor


def install(actors, spec, cls, fingerprint, words, door_id=None):
    width = spec["widthCm"]
    paper = mesh(actors, "Fryslapp", "paper", "Cube", paper_material(PAPER, (.92, .87, .64)),
         position(spec, .55), (width / 100, .003, width * .014), u.Rotator(pitch=-spec["angleDeg"]))
    magnet = mesh(actors, "Fryslappens magnet", "magnet", "Cylinder", paper_material(MAGNET, (.62, .05, .035)),
         position(spec, 1.4, width * .62), (.032, .032, .012), u.Rotator(roll=90))
    title = writing(actors, spec, "title", "Ändringar", (22, 38), 2.1)
    written = writing(actors, spec, "rows", words, (18, 98), 1.15)
    door = u.load_class(None, pp.class_path(DOOR))
    target = mark(interactable(actors, door, USE, 3, position(spec, 1.8), yaw(0), TargetOpen=False, Seconds=.1),
                  "Läs fryslappen", "use")
    mark(visibility_pick(actors, target, "Läs fryslappen", TAG + ":surface", position(spec, 2.0),
                         (width / 2 + .75, .9, width * .7 + .75), yaw(0)), "Läs fryslappen", "pick")
    ride(actors, door_id, (paper, magnet, title, written, target))
    listener = mark(actors.spawn_actor_from_class(cls, u.Vector(*position(spec, 0))), "Fryslappens läspanel", "listener")
    listener.tags = [*listener.tags, u.Name(fingerprint)]


def main(check):
    interaction = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    spec = interaction["changelogNote"]
    door_id = next((row["id"] for row in interaction.get("storage", []) if row["name"] == "frysen" and row["mode"] == "hinge"), None)
    rows = json.loads((PROJECT.parents[1] / "data/changelog.json").read_text(encoding="utf-8"))[:spec["limit"]]
    if not rows:
        raise RuntimeError("The shipped note needs an installed copy of the changelog")
    fallback = "\n\n".join(row["date"] + "\n" + " ".join(row["text"].split()) for row in rows)
    source = (PROJECT.parents[1] / "src/changelog.js").read_text(encoding="utf-8")
    labels = {group: (label, bool(always)) for group, label, always in
              re.findall(r"\['([a-z-]+)', \{ text: '([^']+)'(, always: true)? \}", source)}
    if len(labels) < 5:
        raise RuntimeError("The topic labels in src/changelog.js have another form")
    words = paper_rows(rows, labels)
    signature = hashlib.sha256(json.dumps(spec, sort_keys=True).encode() + fallback.encode("utf-8") + words.encode("utf-8"))
    for module in (Path(__file__), Path(widget.__file__)):
        signature.update(module.read_bytes().replace(b"\r\n", b"\n"))
    fingerprint = signature.hexdigest()
    if check:
        bp = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
        if not bp or ASSETS.get_metadata_tag(bp, FLAG) != fingerprint or not ASSETS.does_asset_exist(widget.WIDGET):
            raise RuntimeError("The generated freezer note packages need a rebuild")
        cls = bp.generated_class()
    else:
        cls = receiver(fingerprint, fallback)
    if not LOADER.load_map(LEVEL):
        raise RuntimeError("Build the normal L1007 interaction level before adding the freezer note")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    existing = [actor for actor in actors.get_all_level_actors() if actor.actor_has_tag(TAG)]
    roles = ("paper", "magnet", "title", "rows", "use", "pick", "listener")
    exact = len(existing) == len(roles) and all(sum(actor.actor_has_tag(TAG + ":" + role) for actor in existing) == 1 for role in roles)
    exact = exact and any(actor.actor_has_tag(fingerprint) and actor.get_class() == cls for actor in existing)
    if not exact:
        if check:
            raise RuntimeError("The L1007 level does not contain the current freezer note")
        for actor in existing:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not remove the previous note actor")
        install(actors, spec, cls, fingerprint, words, door_id)
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the generated L1007 interaction level")
    if check:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([widget.FOLDER, LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        for package, required in ((LEVEL, {ACTOR, widget.FOLDER + "/" + PAPER, widget.FOLDER + "/" + MAGNET}),
                                  (ACTOR, {widget.WIDGET}), (widget.WIDGET, {widget.TABLE_ASSET})):
            dependencies = {str(item) for item in registry.get_dependencies(package, hard) or []}
            if not required <= dependencies:
                raise RuntimeError(f"The freezer note cook needs {package} to reference {sorted(required - dependencies)}")
    u.log(f"LUNDEN_CHANGELOG_NOTE_OK check={check} installedRows={len(rows)}")


main("--check" in sys.argv[1:])
