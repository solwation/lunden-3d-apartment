"""The fishing prompt can sit alongside the normal HUD without consuming input."""

import unreal as u

import pad_input
import player_parts as pp
from build_drawings import ensure_asset, save
from river_fishing_input import FOLDER, ME, controller, game_time, valid
from river_fishing_play import BITE, FISH, FLIGHT, ROD, WAIT, at

WIDGET = FOLDER + "/WBP_LundenRiverFishing"
UMG = "/Script/UMG."
TEXT = "KismetStringLibrary:"


def make_panel():
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Wrapping"):
        add(bp, u.CanvasPanel, "Root", "")
        border = add(bp, u.Border, "Panel", "Root")
        slot = border.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 0), maximum=u.Vector2D(.5, 0)))
        slot.set_alignment(u.Vector2D(.5, 0))
        slot.set_position(u.Vector2D(0, 62))
        slot.set_auto_size(True)
        border.set_padding(u.Margin(15, 8, 15, 8))
        border.set_brush_color(u.LinearColor(.018, .035, .043, .91))
        wrapper = add(bp, u.InvalidationBox, "Wrapping", "Panel")
        wrapper.set_editor_property("can_cache", False)
        text = add(bp, u.TextBlock, "PromptText", "Wrapping")
        font = text.get_editor_property("font")
        font.set_editor_property("size", 20)
        text.set_editor_property("font", font)
        text.set_editor_property("justification", u.TextJustify.CENTER)
        text.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(.92, .97, .98, 1)))
    if "ShowFishing" in map(str, pp.BP.list_graph_names(bp)):
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "ShowFishing")
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        label = pp.out(entry, "Label")
    else:
        g, p = pp.function(bp, "ShowFishing", [("Label", pp.STRING)])
        label = p["Label"]
    text = g.pure(UMG + "ContentWidget:GetContent", g.get("Wrapping"))
    text = g.cast(text, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", text, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=label))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def build(bp):
    g, p = pp.function(bp, "SetFishingPrompt", [("Show", pp.BOOL)])
    board = g.get("Board")
    hidden = g.fork(g.branch(p["Show"]), 420)
    hidden.branch(valid(hidden, board))
    hidden.run(UMG + "Widget:SetVisibility", board, InVisibility="Collapsed")
    # Create once per world, when the player first reaches the actual fishing spot.
    once = g.fork(g.branch(valid(g, board)), 690)
    widget = once.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", controller(once))
    once.step(widget)
    once.set("Board", pp.out(widget, "ReturnValue"))
    once.branch(valid(once, once.get("Board")))
    once.run(UMG + "UserWidget:AddToViewport", once.get("Board"), ZOrder=1)
    once.run(ME + "RefreshFishingPrompt")
    g.run(ME + "RefreshFishingPrompt")


def refresh(bp, spec):
    g, _ = pp.function(bp, "RefreshFishingPrompt")
    board = g.get("Board")
    g.branch(valid(g, board))
    g.run(UMG + "Widget:SetVisibility", board, InVisibility="HitTestInvisible")
    # #2696: the catch's own species and length ("Abborre · 23 cm", the web's "en abborre, 23 cm")
    caught = g.pure(TEXT + "Concat_StrStr", A=g.item(g.get("SpeciesLabel"), g.get("CatchSpecies")),
                    B=g.pure(TEXT + "Concat_StrStr", A=" · ", B=g.pure(TEXT + "Conv_IntToString", InInt=g.get("CatchCm"))))
    caught = g.pure(TEXT + "Concat_StrStr", A=caught, B=" cm")

    def say(line):  # #2818: X for E while the pad was used last
        return pad_input.words(g, ME, line, line.replace("E ", "X ").replace(" med E", " med X"))

    def with_catch(line):
        return g.pure(TEXT + "Concat_StrStr", A=caught, B=line)
    has_catch = g.get("HasCatch")
    label = g.op("SelectString", A=with_catch(say(" · E Ta fångsten")), B=say("Fiske · E Ta spöet"), bPickA=has_catch)
    wait = say("Fiske · Väntar på napp · E Veva in")
    water = g.node_of(ME + "CastTarget")
    holding = g.op("SelectString", A=with_catch(say(" · E Släpp tillbaka i ån")), B=with_catch(say(" · E Lägg ned")),
                   bPickA=pp.out(water, "Valid"))
    for phase, line in ((ROD, say("Fiske · Sikta mot vattnet och kasta med E")), (FLIGHT, "Fiske · Kast"),
                        (WAIT, wait), (BITE, say("Napp! · E Haka")), (FISH, holding)):
        label = g.op("SelectString", A=line, B=label, bPickA=at(g, phase))
    notice = g.op("Greater_DoubleDouble", A=g.get("NoticeUntil"), B=game_time(g))
    label = g.op("SelectString", A=g.pure(TEXT + "Concat_StrStr", A=g.pure(TEXT + "Concat_StrStr", A=g.get("Notice"), B="\n"), B=label),
                 B=label, bPickA=notice)
    changed = g.pure("KismetStringLibrary:NotEqual_StrStr", A=label, B=g.get("LastPrompt"))
    g.branch(changed)
    g.set("LastPrompt", label)
    g.run(pp.class_path(WIDGET) + ":ShowFishing", board, Label=label)
