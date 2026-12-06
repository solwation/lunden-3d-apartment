"""#2625: "Återställ hemmet" in the menu, /Game/Lunden/Save/WBP_LundenReset (ui-extensions.json menuButtons row ResetHome).

    run-python.ps1 tools/unreal-engine/python/build_reset.py [--check | --force]

After the web's #reset-confirm dialog (index.html, src/main.js resetHome, src/reset.js): it asks first; Återställ empties
only the active player's home (BFL_LundenSave.ResetHome keeps the name, the id and the look, as RESET_KEEP; the settings,
the bestiary and the other players' saves are not touched) and restarts the map, as the web reloads; Avbryt closes.
Before the reset, what the shared room has as ours (held, or put down by us) is sent home, as the web's reload makes the
room send home what a leaving player held (cloudflare/things.js leave): the restarted map starts with everything at home.
The place is not saved on the way out (BPC_LundenSave's EndPlay and timer), so the new map starts at START.
Build after build_save.py and build_shared_things.py and before build_ui.py. Logs LUNDEN_RESET_OK.
"""
import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402

PATH = "/Game/Lunden/Save/WBP_LundenReset"
LIB = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
SAVER = "/Game/Lunden/Save/BPC_LundenSave"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedThings"
SPEC_TAG = "Lunden.SpecHash"
FUNCTIONS = ("ReleaseShared", "StopPlaceSave", "Confirm", "Cancel")
SPEC = hashlib.sha256((Path(__file__).read_bytes() + Path(pp.__file__).read_bytes()).replace(b"\r\n", b"\n")).hexdigest()
TITLE = "Återställa hemmet?"
# index.html #reset-confirm, without the shared drawings the Windows game does not have yet
BODY = ("Dörrar, lampor, saker och gardiner går tillbaka till hur det var från början. Bara den här spelarens hem "
        "återställs: namnet, figurens utseende, djurboken och de andra spelarna påverkas inte.")
W = u.EditorUtilityLibrary


def tree(wbp):
    def add(cls, n, parent):
        return W.add_source_widget(wbp, cls, n, parent)
    add(u.CanvasPanel, "Root", "")
    shade = add(u.Image, "Shade", "Root")
    slot = shade.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(1, 1)))
    slot.set_offsets(u.Margin(0, 0, 0, 0))
    shade.set_editor_property("color_and_opacity", u.LinearColor(0, 0, 0, 0.55))
    border = add(u.Border, "Card", "Root")
    border.set_editor_property("brush_color", u.LinearColor(1, 1, 1, 0.97))
    border.set_editor_property("padding", u.Margin(24, 20, 24, 20))
    slot = border.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0.5, 0.5), maximum=u.Vector2D(0.5, 0.5)))
    slot.set_alignment(u.Vector2D(0.5, 0.5))
    slot.set_auto_size(True)
    add(u.VerticalBox, "Panel", "Card")

    def text(name, parent, words, size=15, bold=False):
        t = add(u.TextBlock, name, parent)
        t.set_text(u.Text(words))
        font = t.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        t.set_editor_property("font", font)
        t.set_editor_property("color_and_opacity", u.SlateColor(u.LinearColor(0.08, 0.09, 0.11, 1)))
        return t

    text("Title", "Panel", TITLE, 22, True).get_editor_property("slot").set_padding(u.Margin(0, 0, 0, 10))
    size = add(u.SizeBox, "BodySize", "Panel")
    size.set_width_override(440)
    body = text("Body", "BodySize", BODY)
    body.set_editor_property("auto_wrap_text", True)
    row = add(u.HorizontalBox, "Buttons", "Panel")
    row.get_editor_property("slot").set_padding(u.Margin(0, 16, 0, 0))
    for name, words in (("BtnYes", "Återställ"), ("BtnNo", "Avbryt")):
        b = add(u.Button, name, "Buttons")
        b.get_editor_property("slot").set_padding(u.Margin(0, 0, 10, 0))
        text(name + "Label", name, words)


def build():
    fresh = not pp.ASSETS.does_asset_exist(PATH)
    folder, name = PATH.rsplit("/", 1)
    wbp = (u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory())
           if fresh else pp.ASSETS.load_asset(PATH))
    if fresh:
        tree(wbp)
    else:  # Python cannot clear a widget tree: an existing one is kept, its graphs rebuilt
        events = pp.GRAPH.get_graph_editor_by_name(wbp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        for f in FUNCTIONS:
            if pp.BP.find_graph(wbp, f):
                pp.BP.remove_function_graph(wbp, f)
    pp.variables(wbp, {"Going": pp.BOOL})
    pp.BP.compile_blueprint(wbp)
    me = wbp.generated_class().get_path_name() + ":"
    sc, sv = pp.class_path(SHARED), pp.class_path(SAVER)

    # ReleaseShared(): every shared thing the room has as ours and not at home goes home (the web's leave)
    g, _ = pp.function(wbp, "ReleaseShared")
    char = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=char))
    found = g.pure("Actor:GetComponentByClass", target=char, ComponentClass=sc)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    things = pp.cast_component(g, found, SHARED)
    wire, k, _ = g.loop(g.get("WireIds", sc, things))
    mine = g.item(g.get("RoomMine", sc, things), k)
    away = g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.item(g.get("RoomMode", sc, things), k), B="home")
    g.branch(g.op("BooleanAND", A=mine, B=away))
    command = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A="shared\tth\t", B=wire), B="\thome")
    g.run(sc + ":Send", things, Command=command)
    pp.BP.compile_blueprint(wbp)

    # StopPlaceSave(): BPC_LundenSave neither saves the place on its timer nor at EndPlay any more
    g, _ = pp.function(wbp, "StopPlaceSave")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)  # the widget's owner (the menu's player)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=sv)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    saver = pp.cast_component(g, found, SAVER)
    for timer in ("AutoSave", "TryRestore"):
        g.run("KismetSystemLibrary:K2_ClearTimer", Object=saver, FunctionName=timer)
    g.set("Restored", False, sv, saver)
    pp.BP.compile_blueprint(wbp)

    # Confirm(): once; the shared things home, the place save off, the home reset, the map again (the web's reload)
    g, _ = pp.function(wbp, "Confirm")
    g.branch(g.op("Not_PreBool", A=g.get("Going")))
    g.set("Going", True)
    g.run(me + "ReleaseShared")
    g.run(me + "StopPlaceSave")
    g.run(LIB + ":ResetHome")
    g.run("GameplayStatics:SetGamePaused", bPaused=False)
    g.run("GameplayStatics:OpenLevel", LevelName=g.pure("KismetStringLibrary:Conv_StringToName",
                                                         InString=g.pure("GameplayStatics:GetCurrentLevelName", bRemovePrefixString=True)),
          bAbsolute=True, Options="")

    g, _ = pp.function(wbp, "Cancel")
    g.run("/Script/UMG.Widget:RemoveFromParent")
    pp.BP.compile_blueprint(wbp)

    # Construct: the two buttons
    ed = pp.GRAPH.get_graph_editor_by_name(wbp, "EventGraph")
    construct = pp.BP.add_event_override(wbp, "Construct", u.IntPoint(0, 0))
    if not construct:
        raise RuntimeError("WBP_LundenReset: no Construct event")
    cur, y = pp.BP.find_then_pin(construct), 400
    for button, call in (("BtnYes", "Confirm"), ("BtnNo", "Cancel")):
        widget = pp.out(ed.add_get_member_variable_node(button, ""), button)
        choices = [str(c) for c in ed.list_available_nodes([widget]) if str(c).endswith("|AssignOnClicked")]
        before = {nd.get_name() for nd in ed.list_all_nodes()}
        assign = ed.create_node_from_name(choices[0], u.Vector2D(0, 0), [widget]) if choices else None
        if not assign:
            raise RuntimeError("No AssignOnClicked for " + button)
        pp.link(cur, pp.BP.find_execute_pin(assign))
        cur = pp.BP.find_then_pin(assign)
        widget.try_create_connection(pp.inp(assign, "self"))
        handler = [nd for nd in ed.list_all_nodes() if nd.get_name() not in before and nd.get_class().get_name() == "K2Node_CustomEvent"]
        if len(handler) != 1:
            raise RuntimeError(f"AssignOnClicked for {button} made {len(handler)} events")
        pp.BP.set_node_pos(handler[0], u.IntPoint(0, y))
        c = ed.add_call_function_node(me + call)
        pp.BP.set_node_pos(c, u.IntPoint(300, y))
        pp.link(pp.BP.find_then_pin(handler[0]), pp.BP.find_execute_pin(c))
        y += 200
        pp.BP.compile_blueprint(wbp)  # gives the new handler a unique name before the next one (as build_players.py)
    pp.compiled(wbp)
    return wbp


def main(argv):
    exists = pp.ASSETS.does_asset_exist(PATH)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    if "--check" in argv:
        if stored != SPEC:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {SPEC[:16]})")
    elif stored == SPEC and "--force" not in argv:
        u.log(f"LUNDEN_RESET {PATH}: unchanged, nothing saved")
    else:
        for needed in (LIB, pp.class_path(SAVER), pp.class_path(SHARED)):
            if not u.load_class(None, needed):
                raise RuntimeError(f"{needed} is missing: build build_save.py and build_shared_things.py first")
        wbp = build()
        pp.ASSETS.set_metadata_tag(wbp, SPEC_TAG, SPEC)
        if not pp.ASSETS.save_loaded_asset(wbp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + PATH)
    u.log("LUNDEN_RESET_OK")


main(sys.argv[1:])
