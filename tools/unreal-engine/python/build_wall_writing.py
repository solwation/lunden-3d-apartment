"""#2837: the marker writing on the east bike room's back wall in the garage (src/cheatnote.js buildCheatNote) and its reading
panel (src/main.js showCheatNote), on the generated Kv. Lunden interaction level beside the garage it is written on.

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_wall_writing.py [--check]

Logs LUNDEN_WALL_WRITING_OK. What is written comes from the web's own sources, read here as build_changelog_note.py reads
src/changelog.js: the public lines of src/cheats.js CHEATS (`code  →  text`, the secret ones left out, as publicCheats) and
src/config.js CHEAT_NOTE (x, z, width, height, heightAt) with GARAGE.floor. The web draws them on a 1536 x 1024 canvas over
CHEAT_NOTE.width x height on the wall facing east (+x), so each canvas pixel is width / 1536 m: "psst..." at 80 px, the
underline, one line per code from y 205 in steps of 77 at 43 px, and the closing hint at y 950; all from x 55, in a dark
blue-grey marker (#202938 at 0.82). Unreal writes the same lines with TextRender in the project's sign font (sign_font.py:
the web's Kalam marker face is a web font, so this is a deliberate deviation in the letter shapes, not in what is written).
The arrow between a code and its text is written "–>": the sign font has no "→" (see ARROW). The closing hint names only
the keys Unreal has: Enter opens the chat (shared_chat_widget.py), § and the touch >_ button do
not exist here, and the line otherwise reads as the web's.

E on the writing ("läsa klottret", the web's target verb and name) opens WBP_LundenWallWriting with the same lines
(wall_writing_widget.py); Escape, E or "Stäng" closes it and gives the controls back. The use target answers through the
interaction listener's OnInteractableChanged, as the freezer note does.
"""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import sign_font
from build_drawings import ensure_asset, save
from build_interaction import DOOR, LISTENER, interactable, visibility_pick, yaw
import wall_writing_widget as widget

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
ACTOR = widget.FOLDER + "/BP_LundenWallWriting"
FLAG = "Lunden.WallWritingHash"
TAG = "wall-writing"
USE = "garage.wall-writing"
LABEL = "Läs klottret"  # (the web's verb and name: 'läsa' 'klottret')
CANVAS = (1536, 1024)  # the web's canvas, stretched over CHEAT_NOTE.width x height
LEFT = 55  # px: where every line starts
INK = u.Color(32, 41, 56, 209)  # #202938 at globalAlpha 0.82
ARROW = "–>"  # (the web's "→": the sign font's Roboto has no U+2192, which TextRender would leave blank; an en dash and ">")
HINT = f"Enter  {ARROW}  skriv koden (i chatten: /kod)"  # (the web's last line, with Unreal's one chat key: see above)
OFF_WALL = 0.6  # cm in front of the wall (the web's polygonOffset: no gap you can see, no flicker)
ASSETS, BP = pp.ASSETS, pp.BP


def web_spec():
    """CHEAT_NOTE, GARAGE.floor and the public codes, read from the web's sources."""
    config = (REPO / "src/config.js").read_text(encoding="utf-8")
    note = re.search(r"export const CHEAT_NOTE = \{([^}]*)\}", config)
    floor = re.search(r"export const GARAGE = \{\s*floor:\s*(-?[\d.]+)", config)
    if not note or not floor:
        raise RuntimeError("CHEAT_NOTE or GARAGE.floor in src/config.js has another form")
    values = {k: float(v) for k, v in re.findall(r"(\w+):\s*(-?[\d.]+)", note.group(1))}
    cheats = (REPO / "src/cheats.js").read_text(encoding="utf-8")
    block = re.search(r"export const CHEATS = \[(.*?)\n\];", cheats, re.S)
    if not block:
        raise RuntimeError("CHEATS in src/cheats.js has another form")
    rows = [(code, text) for code, text, secret in
            re.findall(r"\{ code: '([^']+)', text: '([^']+)'(, secret: true)? \}", block.group(1)) if not secret]
    if len(rows) < 5:
        raise RuntimeError("The public codes in src/cheats.js have another form")
    return {"x": values["x"], "z": values["z"], "width": values["width"], "height": values["height"],
            "heightAt": values["heightAt"], "floor": float(floor.group(1)), "rows": rows}


def lines(spec):
    return "\n".join(f"{code} — {text}" for code, text in spec["rows"])  # (cheats.js cheatList: the panel's text)


def receiver(fingerprint, words):
    old = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if old and ASSETS.get_metadata_tag(old, FLAG) == fingerprint and ASSETS.does_asset_exist(widget.WIDGET):
        return old.generated_class()
    widget.build(words)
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
    g.branch(g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", player)))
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


def wall_point(spec, px, py, front=OFF_WALL):
    """A canvas pixel (from its top left) on the wall, in Unreal cm. The plane faces +x (rotation.y = pi/2): its left edge
    is the canvas's left, at +z (south, Unreal +Y) as seen from the room."""
    m = spec["width"] / CANVAS[0]
    across = (px - CANVAS[0] / 2) * m  # m to the right as you face the wall (west): towards -z
    up = (CANVAS[1] / 2 - py) * m
    x = spec["x"] * 100 + front
    y = (spec["z"] - across) * 100
    z = (spec["floor"] + spec["heightAt"] + up) * 100
    return u.Vector(x, y, z)


def writing(actors, spec, role, words, px, py, size_px):
    """One line written from (px, py) on the canvas, vertically centred on py (ctx.textBaseline = 'middle')."""
    actor = mark(actors.spawn_actor_from_class(u.TextRenderActor, wall_point(spec, px, py), yaw(0)), words[:40], role)
    text = actor.get_component_by_class(u.TextRenderComponent)
    sign_font.use(text)
    text.set_text(u.Text(words))
    text.set_horizontal_alignment(u.HorizTextAligment.EHTA_LEFT)
    text.set_vertical_alignment(u.VerticalTextAligment.EVRTA_TEXT_CENTER)
    text.set_world_size(size_px * spec["width"] / CANVAS[0] * 100)
    text.set_text_render_color(INK)
    text.set_editor_property("cast_shadow", False)
    return actor


def underline(actors, spec):
    """The stroke under "psst..." (55,130) -> (570,143) -> (790,136), 5 px: two thin dark boxes."""
    pieces = []
    for i, ((ax, ay), (bx, by)) in enumerate((((53, 130), (570, 143)), ((570, 143), (790, 136)))):
        a, b = wall_point(spec, ax, ay, OFF_WALL - .2), wall_point(spec, bx, by, OFF_WALL - .2)
        mid = (a + b) * .5
        length = (b - a).length()
        tilt = math.degrees(math.atan2(b.z - a.z, abs(b.y - a.y)))  # (a positive roll takes +Y towards -Z)
        obj = mark(actors.spawn_actor_from_class(u.StaticMeshActor, mid, u.Rotator(roll=tilt, pitch=0, yaw=0)),
                   f"Klottrets streck {i + 1}", "stroke")
        comp = obj.static_mesh_component
        comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube.Cube"))
        comp.set_material(0, ink())
        comp.set_collision_profile_name("NoCollision")
        comp.set_cast_shadow(False)
        width = 5 * spec["width"] / CANVAS[0] * 100
        obj.set_actor_scale3d(u.Vector(.002, length / 100, width / 100))
        pieces.append(obj)
    return pieces


def ink():
    """The marker's colour for the stroke: unlit, as the web's MeshBasicMaterial (#202938)."""
    path = widget.FOLDER + "/M_LundenWallWritingInk"
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    material = ensure_asset(path, u.Material, u.MaterialFactoryNew())
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    edit = u.MaterialEditingLibrary
    node = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -320, 0)
    node.set_editor_property("constant", u.LinearColor(.0144, .0222, .0396, 1))
    edit.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    edit.recompile_material(material)
    save(material)
    return material


def install(actors, spec, cls, fingerprint):
    writing(actors, spec, "title", "psst...", LEFT, 80, 80)
    underline(actors, spec)
    for i, (code, text) in enumerate(spec["rows"]):
        writing(actors, spec, "row", f"{code}  {ARROW}  {text}", LEFT, 205 + i * 77, 43)
    writing(actors, spec, "hint", HINT, LEFT, 950, 43)
    centre = wall_point(spec, CANVAS[0] / 2, CANVAS[1] / 2, 2.0)
    door = u.load_class(None, pp.class_path(DOOR))
    target = mark(interactable(actors, door, USE, 3, (centre.x, centre.y, centre.z), yaw(0), TargetOpen=False, Seconds=.1),
                  LABEL, "use")
    # the pick box: the writing's whole area, 1.5 cm deep, as the web's plane is the target (`pickable: object`)
    mark(visibility_pick(actors, target, LABEL, TAG + ":surface", (centre.x, centre.y, centre.z),
                         (.75, spec["width"] * 50, spec["height"] * 50), yaw(0)), LABEL, "pick")
    listener = mark(actors.spawn_actor_from_class(cls, centre), "Klottrets läspanel", "listener")
    listener.tags = [*listener.tags, u.Name(fingerprint)]


def main(check):
    spec = web_spec()
    words = lines(spec)
    signature = hashlib.sha256(json.dumps(spec, sort_keys=True).encode("utf-8") + HINT.encode("utf-8"))
    for module in (Path(__file__), Path(widget.__file__)):
        signature.update(module.read_bytes().replace(b"\r\n", b"\n"))
    fingerprint = signature.hexdigest()
    if check:
        bp = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
        if not bp or ASSETS.get_metadata_tag(bp, FLAG) != fingerprint or not ASSETS.does_asset_exist(widget.WIDGET):
            raise RuntimeError("The generated wall writing packages need a rebuild")
        cls = bp.generated_class()
    else:
        cls = receiver(fingerprint, words)
    if not u.EditorLoadingAndSavingUtils.load_map(LEVEL):
        raise RuntimeError("Build the Kv. Lunden interaction level (build_interaction.py) before the wall writing")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    existing = [actor for actor in actors.get_all_level_actors() if actor.actor_has_tag(TAG)]
    roles = {"title": 1, "stroke": 2, "row": len(spec["rows"]), "hint": 1, "use": 1, "pick": 1, "listener": 1}
    exact = len(existing) == sum(roles.values()) and all(
        sum(actor.actor_has_tag(TAG + ":" + role) for actor in existing) == n for role, n in roles.items())
    exact = exact and any(actor.actor_has_tag(fingerprint) and actor.get_class() == cls for actor in existing)
    if not exact:
        if check:
            raise RuntimeError("The Kv. Lunden interaction level does not contain the current wall writing")
        for actor in existing:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not remove the previous wall writing actor")
        install(actors, spec, cls, fingerprint)
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the generated Kv. Lunden interaction level")
    if check:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([widget.FOLDER, LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        for package, required in ((LEVEL, {ACTOR, widget.FOLDER + "/M_LundenWallWritingInk"}), (ACTOR, {widget.WIDGET})):
            dependencies = {str(item) for item in registry.get_dependencies(package, hard) or []}
            if not required <= dependencies:
                raise RuntimeError(f"The wall writing's cook needs {package} to reference {sorted(required - dependencies)}")
    u.log(f"LUNDEN_WALL_WRITING_OK check={check} rows={len(spec['rows'])}")


main("--check" in sys.argv[1:])
