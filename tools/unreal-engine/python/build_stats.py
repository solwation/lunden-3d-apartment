"""#2644 (part of #2343): the player's own statistics and medal levels, as the web's src/stats.js and src/medals.js.

    run-python.ps1 tools/unreal-engine/python/build_stats.py [<measurements.json>] [--force | --check]

Builds under /Game/Lunden/Stats/:
  SG_LundenStats          SaveGame in the per-player slot LundenStats-<player id> (the web's lunden.stats, kept by
                          Återställ hemmet as RESET_KEEP keeps it): Counters (counter -> value), MedalLevels (medal id ->
                          level) and MedalDates (medal id -> the day its current level was reached, "6 dec. 2026").
  BPC_LundenStats         controller component (player-extensions.json row Stats). Bump(Key, Amount) raises a counter
                          in the active player's slot and records each medal level the new value reaches; Describe()
                          gives the menu's rows, medal lines and "N av 40 medaljer". At BeginPlay of the local
                          controller it spawns the listener.
  BP_LundenStatsListener  child of BP_LundenInteractionListener: on a real change to open (#2312's event) it bumps
                          the counter CounterOf[Id] maps the interactable to. A door state applied from the shared room
                          (BPC_LundenSharedRoom.ApplyingDoors) is someone else's use and is not counted, as the web's
                          door sync never calls useDoor.
  WBP_LundenStats         the menu's "Statistik" window (ui-extensions.json row Stats).
The medals, their counters and level thresholds and the rows come from tools/unreal-engine/stats-contract.json
(src/medalcatalog.js, src/stats.js); CounterOf comes from measurements.json with the web's rules in counter_of().
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bestiary_store as store
import player_parts as pp
from build_drawings import ensure_asset, save

ROOT = "/Game/Lunden/Stats"
SAVE = ROOT + "/SG_LundenStats"
COMPONENT = ROOT + "/BPC_LundenStats"
LISTENER = ROOT + "/BP_LundenStatsListener"
WIDGET = ROOT + "/WBP_LundenStats"
INTERACTION = "/Game/Lunden/Interaction/BP_LundenInteractionListener"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
ME = pp.class_path(COMPONENT) + ":"
WME = pp.class_path(WIDGET) + ":"
PREFIX = "LundenStats-"
SPEC_TAG = "Lunden.StatsSpec"
REPO = Path(__file__).resolve().parents[3]
PROJECT = REPO / "unreal/Lunden"
CONTRACT = REPO / "tools/unreal-engine/stats-contract.json"
S, A, MAP, GAME, SYS = ("KismetStringLibrary:", "KismetArrayLibrary:", "BlueprintMapLibrary:", "GameplayStatics:",
                        "KismetSystemLibrary:")
UMG = "/Script/UMG."
STRINGS = pp.array(pp.STRING)
COUNTS = pp.BP.get_map_type(pp.STRING, pp.INT)
WORDS = pp.BP.get_map_type(pp.STRING, pp.STRING)
METHODS = ("Slot", "LoadStats", "Today", "LevelOf", "Bump", "Grouped", "MedalLine", "Describe", "StartListener")
INK = u.LinearColor(.05, .09, .12, 1)
SEP = "  ·  "


def counter_of(m):
    """Export id -> the web counter its opening raises (src/main.js use / useDoor / visitUse)."""
    out = {}
    for d in m["doors"]:
        # useDoor counts a door that opens; a visited flat's doors go through visitUse (nothing counted) and the
        # garage door is opened by its buttons (the web's `garageDoor`, not a door use).
        if "visitFlatParts" in d["source"] or d["kind"] == "overhead":
            continue
        out[d["id"]] = "doors"
    for w in m["windows"]:
        for sash in w.get("sashes", []):
            out[sash["id"]] = "cabinets"  # world.js: a window is an Openable, kind 'cabinet'
    it = m["interaction"]
    for s in it["storage"]:
        out[s["id"]] = "fridge" if s["name"] in ("kylskåpet", "frysen") else "cabinets"  # fridge.js kind 'fridge'
    for s in it["switches"]:
        out[s["id"]] = "lights"
    for t in it["taps"]:
        out[t["id"]] = "taps"
    return out  # visits (L1004, L1201) stay out: visitUse counts nothing


def new_blueprint(path, parent):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    return ensure_asset(path, u.Blueprint, factory)


def local(g, name, kind, default=""):
    if not g.g.add_local_variable(name, kind, default):
        raise RuntimeError("Could not add the local " + name)


def lset(g, name, source):
    node = g.g.add_set_local_variable_node(name)
    g.step(node)
    pp.feed(node, name, source)


def lget(g, name):
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def cat(g, *parts):
    result = parts[0]
    for part in parts[1:]:
        result = g.pure(S + "Concat_StrStr", A=result, B=part)
    return result


def num(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def create_save():
    bp = new_blueprint(SAVE, u.SaveGame)
    pp.variables(bp, {"Counters": COUNTS, "MedalLevels": COUNTS, "MedalDates": WORDS})
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def found(g, map_pin, key):
    node = g.node_of(MAP + "Map_Find", TargetMap=map_pin, Key=key)
    return pp.out(node, "Value")


def component_functions(bp, save_class):
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)

    g, _ = pp.function(bp, "Slot", outputs=[("Slot", pp.STRING), ("Valid", pp.BOOL)])
    profile, valid = store.active_profile(g)
    g.ret(Slot=cat(g, PREFIX, profile), Valid=valid)

    # Always a save: the slot's when it exists, else a fresh one (written by the first Bump).
    g, _ = pp.function(bp, "LoadStats", outputs=[("Stats", ref)])
    slot = g.node_of(ME + "Slot")
    name = pp.out(slot, "Slot")
    fresh = g.fork(g.branch(g.op("BooleanAND", A=pp.out(slot, "Valid"),
                                 B=g.pure(GAME + "DoesSaveGameExist", SlotName=name, UserIndex=0))), 600)
    made = fresh.cast(fresh.pure(GAME + "CreateSaveGameObject", SaveGameClass=sg), ["CastToSaveGame"],
                      u.SaveGame.static_class(), save_class)
    fresh.ret(Stats=made)
    loaded = g.cast(g.pure(GAME + "LoadGameFromSlot", SlotName=name, UserIndex=0), ["CastToSaveGame"],
                    u.SaveGame.static_class(), save_class)
    g.ret(Stats=loaded)

    g, _ = pp.function(bp, "Today", outputs=[("Day", pp.STRING)])
    parts = g.node_of("KismetMathLibrary:BreakDateTime", InDateTime=g.pure("KismetMathLibrary:Now"))
    month = g.item(g.get("Months"), g.op("Subtract_IntInt", A=pp.out(parts, "Month"), B=1))
    g.ret(Day=cat(g, num(g, pp.out(parts, "Day")), " ", month, " ", num(g, pp.out(parts, "Year"))))

    # src/medalcatalog.js levelOf: the highest level whose threshold the value reaches (0 = none, at most maxLevel)
    g, p = pp.function(bp, "LevelOf", [("Index", pp.INT), ("Value", pp.INT)], [("Level", pp.INT)])
    local(g, "Reached", pp.INT, "0")
    level, done = g.count(0, g.op("Subtract_IntInt", A=g.get("MaxLevel"), B=1))
    g.fork(done, 500).ret(Level=lget(g, "Reached"))
    at = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["Index"], B=g.get("MaxLevel")), B=level)
    g.branch(g.op("GreaterEqual_IntInt", A=p["Value"], B=g.item(g.get("MedalThresholds"), at)))
    lset(g, "Reached", g.op("Add_IntInt", A=level, B=1))

    # src/stats.js bump + src/medals.js evaluate: the counter first, then each medal level it reaches, with its day
    g, p = pp.function(bp, "Bump", [("Key", pp.STRING), ("Amount", pp.INT)])
    slot = g.node_of(ME + "Slot")
    g.branch(pp.out(slot, "Valid"))
    g.branch(g.op("Greater_IntInt", A=p["Amount"], B=0))
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    local(g, "Total", pp.INT, "0")
    counters = g.get("Counters", sg, lget(g, "Stats"))
    lset(g, "Total", g.op("Add_IntInt", A=found(g, counters, p["Key"]), B=p["Amount"]))
    g.run(MAP + "Map_Add", TargetMap=g.get("Counters", sg, lget(g, "Stats")), Key=p["Key"], Value=lget(g, "Total"))
    counter, index, done = g.loop(g.get("MedalCounters"))
    after = g.fork(done, 700)
    after.run(GAME + "SaveGameToSlot", SaveGameObject=lget(after, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)
    g.branch(g.pure(S + "EqualEqual_StrStr", A=counter, B=p["Key"]))
    medal = g.item(g.get("MedalIds"), index)
    reached = g.pure(ME + "LevelOf", result="Level", Index=index, Value=lget(g, "Total"))
    have = found(g, g.get("MedalLevels", sg, lget(g, "Stats")), medal)
    g.branch(g.op("Greater_IntInt", A=reached, B=have))
    g.run(MAP + "Map_Add", TargetMap=g.get("MedalLevels", sg, lget(g, "Stats")), Key=medal, Value=reached)
    day = g.pure(ME + "Today", result="Day")
    g.run(MAP + "Map_Add", TargetMap=g.get("MedalDates", sg, lget(g, "Stats")), Key=medal, Value=day)

    # sv-SE toLocaleString: groups of three digits with a no-break space
    g, p = pp.function(bp, "Grouped", [("Value", pp.INT)], [("Text", pp.STRING)])
    text = g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure(
        "KismetTextLibrary:Conv_IntToText", Value=p["Value"], bUseGrouping=True))
    for sep in (",", ".", " ", " "):
        text = g.pure(S + "Replace", SourceString=text, From=sep, To=" ", SearchCase="CaseSensitive")
    g.ret(Text=text)

    # src/medals.js medalView + render: "???" for a locked secret, the level and its day, or "Låst"; then have / next
    g, p = pp.function(bp, "MedalLine", [("Index", pp.INT), ("Stats", ref)], [("Line", pp.STRING), ("Level", pp.INT)])
    i = p["Index"]
    value = found(g, g.get("Counters", sg, p["Stats"]), g.item(g.get("MedalCounters"), i))
    medal = g.item(g.get("MedalIds"), i)
    local(g, "Shown", pp.INT, "0")
    lset(g, "Shown", g.op("Max", A=found(g, g.get("MedalLevels", sg, p["Stats"]), medal),
                          B=g.pure(ME + "LevelOf", result="Level", Index=i, Value=value)))
    locked = g.op("EqualEqual_IntInt", A=lget(g, "Shown"), B=0)
    shown = g.fork(g.branch(g.op("BooleanAND", A=g.item(g.get("MedalSecret"), i), B=locked)), 700)
    g.ret(Line=cat(g, "???", SEP, "Hemlig medalj"), Level=0)
    g = shown
    level = lget(g, "Shown")
    when = found(g, g.get("MedalDates", sg, p["Stats"]), medal)
    dated = g.op("SelectString", A=cat(g, SEP, when), B="", bPickA=g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=when)))
    state = g.op("SelectString", A="Låst", B=cat(g, "Nivå ", num(g, level), dated), bPickA=g.op("EqualEqual_IntInt", A=level, B=0))
    head = cat(g, g.item(g.get("MedalNames"), i), SEP, state)
    done = g.fork(g.branch(g.op("Less_IntInt", A=level, B=g.get("MaxLevel"))), 1000)
    done.ret(Line=head, Level=level)
    nxt = g.item(g.get("MedalThresholds"), g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=i, B=g.get("MaxLevel")), B=level))
    progress = cat(g, g.pure(ME + "Grouped", result="Text", Value=value), " / ",
                   g.pure(ME + "Grouped", result="Text", Value=nxt), " ", g.item(g.get("MedalUnits"), i))
    g.ret(Line=cat(g, head, "\n      ", progress), Level=level)

    # The window: the rows; unlocked medals first, then locked, secrets last (src/medals.js render order)
    g, _ = pp.function(bp, "Describe", outputs=[("Rows", pp.STRING), ("Medals", pp.STRING), ("Count", pp.STRING)])
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(ME + "LoadStats"), "Stats"))
    for key in ("RowText", "MedalText"):
        local(g, key, pp.STRING, "")
    local(g, "Got", pp.INT, "0")
    label, index, done = g.loop(g.get("RowLabels"))
    rows = g.fork(done, 500)
    value = found(g, g.get("Counters", sg, lget(g, "Stats")), g.item(g.get("RowCounters"), index))
    lset(g, "RowText", cat(g, lget(g, "RowText"), label, "   ", g.pure(ME + "Grouped", result="Text", Value=value), "\n"))
    g = rows
    for phase in range(3):
        _, index, done = g.loop(g.get("MedalIds"))
        nxt = g.fork(done, 900 + 400 * phase)
        line = g.node_of(ME + "MedalLine", Index=index, Stats=lget(g, "Stats"))
        got = g.op("Greater_IntInt", A=pp.out(line, "Level"), B=0)
        secret = g.item(g.get("MedalSecret"), index)
        want = (got, g.op("BooleanAND", A=g.op("Not_PreBool", A=got), B=g.op("Not_PreBool", A=secret)),
                g.op("BooleanAND", A=g.op("Not_PreBool", A=got), B=secret))[phase]
        g.branch(want)
        lset(g, "MedalText", cat(g, lget(g, "MedalText"), pp.out(line, "Line"), "\n"))
        if phase == 0:
            lset(g, "Got", g.op("Add_IntInt", A=lget(g, "Got"), B=1))
        g = nxt
    total = g.pure(A + "Array_Length", TargetArray=g.get("MedalIds"))
    g.ret(Rows=lget(g, "RowText"), Medals=lget(g, "MedalText"),
          Count=cat(g, num(g, lget(g, "Got")), " av ", num(g, total), " medaljer"))



def component_lifecycle(bp):
    """After the listener exists: the local controller spawns it at BeginPlay and removes it at EndPlay."""
    g, _ = pp.function(bp, "StartListener")
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    g.branch(g.pure("Controller:IsLocalController", pc))
    g.branch(g.op("Not_PreBool", A=g.pure(SYS + "IsValid", Object=g.get("Listener"))))
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", pp.class_path(LISTENER))
    pp.feed(spawn, "Owner", pc)
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    g.set("Listener", pp.out(spawn, "ReturnValue"))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "StartListener")
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 400)
    actor = g.get("Listener")
    g.branch(g.pure(SYS + "IsValid", Object=actor))
    g.run("Actor:K2_DestroyActor", actor)


def build_component(save_class, contract, ids):
    bp = pp.fresh_component(COMPONENT, METHODS)
    pp.variables(bp, {"MedalIds": STRINGS, "MedalNames": STRINGS, "MedalUnits": STRINGS, "MedalCounters": STRINGS,
                      "MedalSecret": pp.array(pp.BOOL), "MedalThresholds": pp.array(pp.INT), "MaxLevel": pp.INT,
                      "RowLabels": STRINGS, "RowCounters": STRINGS, "Months": STRINGS, "CounterOf": WORDS,
                      "Listener": pp.BP.get_object_reference_type(u.Actor.static_class())})
    component_functions(bp, save_class)
    if pp.ASSETS.does_asset_exist(LISTENER):
        component_lifecycle(bp)
    pp.compiled(bp)
    medals = contract["medals"]
    defaults = u.get_default_object(bp.generated_class())
    for key, value in (("MedalIds", [m["id"] for m in medals]), ("MedalNames", [m["name"] for m in medals]),
                       ("MedalUnits", [m["unit"] for m in medals]), ("MedalCounters", [m["counter"] for m in medals]),
                       ("MedalSecret", [m["secret"] for m in medals]),
                       ("MedalThresholds", [t for m in medals for t in m["thresholds"]]), ("MaxLevel", contract["maxLevel"]),
                       ("RowLabels", [r["label"] for r in contract["rows"]]), ("RowCounters", [r["counter"] for r in contract["rows"]]),
                       ("Months", contract["months"]), ("CounterOf", ids)):
        defaults.set_editor_property(key, value)
    return bp


def build_listener():
    parent = u.load_object(None, INTERACTION)
    bp = pp.ASSETS.load_asset(LISTENER) if pp.ASSETS.does_asset_exist(LISTENER) else \
        pp.BP.create_blueprint_asset_with_parent(LISTENER, parent.generated_class())
    graph = pp.BP.find_graph(bp, "OnInteractableChanged") or pp.BP.add_function_override(bp, "OnInteractableChanged")
    if not graph:
        raise RuntimeError("Could not override OnInteractableChanged")
    editor = pp.GRAPH.get_graph_editor(graph)
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    g.branch(pp.out(entry, "IsOpen"))
    pc = g.cast(g.pure("Actor:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    stats = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)
    look = g.node_of(MAP + "Map_Find", TargetMap=g.get("CounterOf", pp.class_path(COMPONENT), stats), Key=pp.out(entry, "Id"))
    g.branch(pp.out(look, "ReturnValue"))

    def bump(chain):
        chain.run(ME + "Bump", stats, Key=pp.out(look, "Value"), Amount=1)

    pawn = g.pure("Controller:K2_GetPawn", pc)
    bump(g.fork(g.branch(g.pure(SYS + "IsValid", Object=pawn)), 500))
    room = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(SHARED))
    bump(g.fork(g.branch(g.pure(SYS + "IsValid", Object=room)), 800))
    shared = pp.cast_component(g, room, SHARED)
    g.branch(g.op("Not_PreBool", A=g.get("ApplyingDoors", pp.class_path(SHARED), shared)))
    bump(g)
    pp.compiled(bp)
    return bp


def build_widget():
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())

    def add(cls, key, parent=""):
        widget = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not widget:
            raise RuntimeError("Could not create " + key)
        return widget

    def pad(widget, left, top, right, bottom):
        widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))

    def text(key, parent, words, size, bold=False, live=False):
        if live:
            holder = add(u.InvalidationBox, key, parent)
            holder.set_editor_property("can_cache", False)
            parent, key = key, key + "Text"
        block = add(u.TextBlock, key, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", u.SlateColor(specified_color=INK))
        return holder if live else block

    if not u.EditorUtilityLibrary.find_source_widget_by_name(bp, "Root"):
        add(u.CanvasPanel, "Root")
        dim = add(u.Image, "Dim", "Root")
        slot = dim.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
        slot.set_offsets(u.Margin(0, 0, 0, 0))
        dim.set_color_and_opacity(u.LinearColor(.015, .027, .04, .72))
        frame = add(u.Border, "Card", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
        slot.set_alignment(u.Vector2D(.5, .5))
        slot.set_position(u.Vector2D(0, 0))
        slot.set_auto_size(True)
        frame.set_brush_color(u.LinearColor(.96, .975, .983, 1))
        frame.set_padding(u.Margin(26, 22, 26, 22))
        add(u.VerticalBox, "Body", "Card")
        pad(text("Title", "Body", "Statistik", 27, bold=True), 0, 0, 0, 12)
        add(u.HorizontalBox, "Columns", "Body")
        for key, title, width in (("Rows", "Din statistik", 300), ("Medals", "Medaljer", 470)):
            size = add(u.SizeBox, key + "Size", "Columns")
            size.set_width_override(width)
            size.set_height_override(430)
            if key == "Rows":
                pad(size, 0, 0, 24, 0)
            column = key + "Column"
            add(u.VerticalBox, column, key + "Size")
            pad(text(key + "Title", column, title, 18, bold=True), 0, 0, 0, 4)
            if key == "Medals":
                pad(text("Count", column, "", 15, live=True), 0, 0, 0, 6)
                scroll = add(u.ScrollBox, "MedalScroll", column)
                scroll.get_editor_property("slot").set_size(u.SlateChildSize(1, u.SlateSizeRule.FILL))
                text("Medals", "MedalScroll", "", 14, live=True)
            else:
                text("Rows", column, "", 16, live=True)
        add(u.HorizontalBox, "Actions", "Body")
        button = add(u.Button, "CloseButton", "Actions")
        pad(button, 0, 12, 0, 0)
        text("CloseText", "CloseButton", "Stäng", 16, bold=True)

    editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    editor.remove_nodes(list(editor.list_all_nodes()))
    for method in ("OnPreviewKeyDown", "ShowStats"):
        if pp.BP.find_graph(bp, method):
            pp.BP.remove_function_graph(bp, method)
    g, _ = pp.function(bp, "ShowStats")
    pc = g.pure(UMG + "Widget:GetOwningPlayer")
    stats = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)
    view = g.node_of(ME + "Describe", stats)
    for key in ("Rows", "Medals", "Count"):
        block = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(key)), ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", block, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=pp.out(view, key)))

    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventConstruct", "Construct", 0)
    button = events.get("CloseButton")
    action = next(str(c) for c in events.g.list_available_nodes([button]) if str(c).endswith("|AssignOnClicked"))
    before = {n.get_name() for n in events.g.list_all_nodes()}
    node = events.g.create_node_from_name(action, u.Vector2D(events.x, 0), [button])
    events.step(node)
    pp.link(button, pp.inp(node, "self"))
    handler, = [n for n in events.g.list_all_nodes()
                if n.get_name() not in before and n.get_class().get_name() == "K2Node_CustomEvent"]
    events.fork(pp.out(handler, "then"), 400).run(UMG + "Widget:RemoveFromParent")
    events.run(UMG + "Widget:SetKeyboardFocus", button)
    events.run(WME + "ShowStats")

    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent"))
    other = g.fork(g.branch(g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape")), 450)
    g.run(UMG + "Widget:RemoveFromParent")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))
    pp.compiled(bp)
    return bp


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    ids = counter_of(json.loads(path.read_text(encoding="utf-8")))
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if contract["formatVersion"] != 1 or any(len(m["thresholds"]) != contract["maxLevel"] for m in contract["medals"]):
        raise RuntimeError("Invalid stats contract")
    digest = hashlib.sha256(json.dumps({"ids": ids, "contract": contract}, sort_keys=True).encode())
    for name in ("build_stats.py", "bestiary_store.py"):
        digest.update(Path(__file__).with_name(name).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    stamp = digest.hexdigest()
    paths = (SAVE, COMPONENT, LISTENER, WIDGET)
    present = all(pp.ASSETS.does_asset_exist(p) for p in paths)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
    if stored == stamp and "--force" not in argv:
        for p in paths:
            pp.compiled(pp.ASSETS.load_asset(p))
    elif "--check" in argv:
        raise RuntimeError(f"Rebuild the statistics (stored {stored[:16]}, want {stamp[:16]})")
    else:
        for p in (INTERACTION, SHARED):
            if not pp.ASSETS.does_asset_exist(p):
                raise RuntimeError("Missing statistics dependency " + p)
        save_class = create_save()
        bp = build_component(save_class, contract, ids)
        save(bp)
        listener = build_listener()
        widget = build_widget()
        bp = pp.ASSETS.load_asset(COMPONENT)
        if not pp.BP.find_graph(bp, "StartListener"):  # the first build: the listener did not exist yet
            component_lifecycle(bp)
        pp.compiled(bp)
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, stamp)
        for asset in (bp, listener, widget):
            save(asset)
    counts = {}
    for counter in ids.values():
        counts[counter] = counts.get(counter, 0) + 1
    u.log(f"LUNDEN_STATS_OK {len(contract['medals'])} medals {json.dumps(counts, sort_keys=True)} {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
