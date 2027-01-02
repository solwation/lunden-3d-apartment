"""Vardagsuppdrag (WBP_LundenTasks, #2645): the web's paper #task-note, opened by the menu and by the note in the cup cabinet.

Words, sizes and colours are index.html's (#task-note .paper, src/tasks.js renderUI; #3122): the paper a little askew over the page, the
Tips button, the day, the bonus line once it is paid, and a card per task (#3055) with its goals and its tip. The whole paper scrolls when it is
taller than the page. BPC_LundenTasks (build_tasks.py) has the list: `Cards` fills CardTitles ... CardTicks, and ShowCard<n> puts them
in the slots. `List` keeps Describe's plain text, hidden, for the tests.

The web writes ☑ / ☐ / ✓ as text and 🎣 / 💡 / 📋 as emoji, which the fonts lack: they are pictures here (ui-art/marks, drawn by
task-marks.py, and Noto Emoji as the menu's icons). Deviations: the × stays in its corner while the paper scrolls, and the typeface is Comic Neue, the
next free one in the web's list after Segoe Print.

build_tasks.py builds it between the component and the note: `build_tasks.py --fresh` and then `build_tasks.py` after a new LAYOUT, since a
widget tree cannot be changed in place. build_menu_views.py adds the keys after it.
"""
import hashlib
import json
from pathlib import Path

import unreal as u

import fish_quest  # #2699
import menu_dialog
import menu_look as look
import player_parts as pp
from menu_look import css, picture_brush, texture_settings

ROOT = "/Game/Lunden/Tasks"
COMPONENT = ROOT + "/BPC_LundenTasks"
WIDGET = ROOT + "/WBP_LundenTasks"
ME = pp.class_path(COMPONENT) + ":"
WME = pp.class_path(WIDGET) + ":"
UMG = "/Script/UMG."
S = "KismetStringLibrary:"
REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "tools/unreal-engine/tasks-contract.json"
SPEC_TAG = "Lunden.SpecHash"
LAYOUT = "3122"  # a new value makes the widget tree anew
ART = REPO / "tools/unreal-engine/ui-art"
ART_TAG = "Lunden.TaskArtHash"
ART_FOLDER = "/Game/Lunden/Generated/Tasks/Art"  # (generated, like the pling: not versioned)
MARKS = {"BoxOff": "marks/box-off.png", "BoxOn": "marks/box-on.png", "Tick": "marks/tick.png",
         "Fishing": "icons/fishing.png", "Hint": "icons/hint.png",
         "Clipboard": "icons/tasks.png"}  # #3158: the note's 📋 (the menu's tasks icon, Noto Emoji)
STRIKE = "/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"  # the strike-through's brush (tinted by the text)
CARD_FILL, CARD_EDGE = "#fffdf5", "#e2dac2"  # .task-card background and border
DONE_FILL, DONE_EDGE = "#edf7ed", "#c3e6cb"  # .task-card.done
DONE_INK = "#2e7d32"  # .task-badge
HINT_FILL, HINT_INK = "#fff4d1", "#6a5837"  # .task-hint
DONE_OPACITY = 0.65  # .task-goals li.goal-done opacity
# #3122: the paper (#task-note .paper), and the Tips button as the web shows it: src/hudicons.css's glass over the paper, a shade lighter when on
PAPER, INK, WIDTH, VEIL, TILT = "#fffbe9", "#23324a", 480, 0.35, 0.8
TIPS_ON, TIPS_OFF = ("#6b7176", 0.85), ("#626563", 0.32)  # fill, the white edge's opacity
HINT_ROOM = " " * 6  # the tip's first line starts after the 💡, and its other lines under it

def mark_textures():
    """#3055: the cards' pictures as UI textures under ART_FOLDER, imported again only when their file changed."""
    assets, made = u.EditorAssetLibrary, {}
    for key, file in MARKS.items():
        source, name = ART / file, "T_LundenTask" + key
        path = f"{ART_FOLDER}/{name}"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        old = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not old or assets.get_metadata_tag(old, ART_TAG) != digest:
            task = u.AssetImportTask()
            for k, v in {"filename": str(source), "destination_path": ART_FOLDER, "destination_name": name, "automated": True,
                         "replace_existing": True, "save": False}.items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            old = assets.load_asset(path)
            if not isinstance(old, u.Texture2D):
                raise RuntimeError(f"{file} did not import as a texture at {path}")
            texture_settings(old)
            assets.set_metadata_tag(old, ART_TAG, digest)
            if not assets.save_loaded_asset(old, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + path)
        made[key] = old
    return made


def colour_text(hex_colour):
    c = css(hex_colour)
    return f"(R={c.r:.6f},G={c.g:.6f},B={c.b:.6f},A=1.000000)"

def contract():
    """The window's words, and its slots (#3055): a card per task of the day and the hidden quest's, goal rows for the longest card."""
    data, quest = json.loads(CONTRACT.read_text(encoding="utf-8")), fish_quest.contract()
    return data["panel"], data["note"], *card_counts(data, quest)


def card_counts(data, quest):
    return data["active"] + 1, max(len(quest["steps"]), *(len(t["goals"]) for t in data["tasks"]))


def tips_styles():
    """The Tips button, on and off."""
    return [look.button_style(look.box_brush(css(fill), 6, css("#ffffff", edge), 1), text=look.WHITE) for fill, edge in (TIPS_ON, TIPS_OFF)]


def tree(wbp):
    panel, note, max_cards, max_goals = contract()
    marks, ink, middle = mark_textures(), css(INK), look.CENTER_V
    d = menu_dialog.Dialog(wbp, {**look.FACES, **look.HAND})
    sheet = d.sheet(d.layer(), "Dialog", "BtnCross", WIDTH, look.box_brush(css(PAPER), 3), (0, 0, 0, 0), css(menu_dialog.VEIL, VEIL), TILT)
    d.holder("PaperHolder", d.box(sheet, name="PaperSize"))
    scroll = d.add(u.ScrollBox, "Paper", "PaperHolder")
    look.scroll_look(scroll)
    scroll.set_editor_property("allow_overscroll", False)
    body = d.column("Paper", pad=(28, 64, 28, 22))

    def mark(key, parent, size, tint=None, name=None, **slot):
        d.image(parent, picture_brush(marks[key], size, size, tint=css(tint) if tint else None), name, v=middle, **slot)

    line = d.row(d.box(body, height=31, pad=(0, 0, 0, 14)))
    mark("Clipboard", line, 30, pad=(0, 0, 11, 0))
    d.text(line, panel["title"], 26, ink, "handbold", spacing=0.26, v=middle)
    d.text(body, panel["intro"], 14, ink, line=1.4, wrap=True, pad=(0, 0, 0, 14))
    line = d.row(d.box(body, height=44, pad=(0, 0, 0, 16)))  # .hints-toggle
    d.text(line, note["hintsLabel"], 13, ink, v=middle, pad=(0, 0, 8, 0))
    d.button("HintsButton", line, tips_styles()[0], (11, 0, 11, 0), look.CENTER_H, middle)
    d.text("HintsButton", note["hintsOn"], 13, face="semibold", box="HintsState", inherit=True)
    d.fit("HintsState")
    for key in ("Heading", "Bonus"):
        d.text(body, "", 16, ink, "hand", wrap=True, box=key, pad=(0, 0, 0, 16))
    d.text(body, "", 16, ink, box="List")
    d.tree.find("List").set_visibility(look.VIS.COLLAPSED)
    white = css("#ffffff")
    for c in range(max_cards):  # .task-card: the edge around the fill, both tinted by ShowCard<n>
        edge = d.panel(d.holder(f"Card{c}", body, pad=(0, 0, 0, 12)), look.box_brush(white, 6), (1, 1, 1, 1), f"Card{c}In")
        fill = d.panel(edge, look.box_brush(white, 5), (14, 12, 14, 12), f"CardFill{c}")
        d.tree.find(edge).set_brush_color(css(CARD_EDGE))
        d.tree.find(fill).set_brush_color(css(CARD_FILL))
        card = d.column(fill)
        line = d.row(card, pad=(0, 0, 0, 6))  # .task-title
        mark("Fishing", line, 20, name=f"CardFish{c}", pad=(0, 0, 6, 0))
        d.text(line, "", 18, ink, "handbold", wrap=True, box=f"CardTitle{c}", fill=1, v=middle)
        badge = d.row(d.holder(f"CardBadge{c}", line, pad=(8, 0, 0, 0), v=middle))
        mark("Tick", badge, 13, DONE_INK, pad=(0, 0, 3, 0))
        d.text(badge, "Utfört", 13, css(DONE_INK), "semibold", v=middle)
        for j in range(max_goals):  # .task-goals li
            goal = d.row(d.holder(f"Goal{c}_{j}", card, pad=(0, 4 if j else 0, 0, 0)))
            box = d.overlay(d.box(goal, 13.5, 18, pad=(0, 0, 8, 0), v=look.V.V_ALIGN_TOP))
            for key, way in (("BoxOn", "On"), ("BoxOff", "Off")):
                mark(key, box, 13.5, INK, f"Goal{way}{c}_{j}")
            d.text(goal, "", 15, ink, "hand", wrap=True, box=f"GoalText{c}_{j}", fill=1, v=middle)
        d.box(card, height=8)
        tip = d.overlay(d.panel(d.holder(f"CardHint{c}", card), look.box_brush(css(HINT_FILL), 4), (10, 6, 10, 6)))  # .task-hint
        d.image(tip, picture_brush(marks["Hint"], 15, 15), h=look.H.H_ALIGN_LEFT, v=look.V.V_ALIGN_TOP)
        d.text(tip, "", 13, css(HINT_INK), line=16 / 13, wrap=True, box=f"CardHintText{c}")


def merge(g, *others):
    """Continue `g` after its own chain and the exec pins `others` (an always-true branch both run into)."""
    join = g.at(g.g.add_branch_node())
    pp.feed(join, "Condition", True)
    if g.exec is not None:
        pp.link(g.exec, pp.inp(join, "execute"))
    for pin in others:
        pp.link(pin, pp.inp(join, "execute"))
    g.exec = pp.out(join, "then")
    return g


def card_functions_widget(bp, max_cards, max_goals, component_of):
    """#3055: ShowCard<n>() puts BPC_LundenTasks' card n (Cards) into its slot: hidden without a title; the done card green
    with "✓ Utfört"; 🎣 on the quest's; each goal ☑ struck through and faded (.goal-done) or ☐; the hint row."""
    tc = pp.class_path(COMPONENT)

    def named(g, widget, cls=None):
        """The holder `widget` (an InvalidationBox or an image: a variable), or its content cast to `cls`."""
        if cls is None:
            return g.get(widget)
        return g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(widget)), ["CastTo" + cls.__name__], cls.static_class())

    def visibility(g, widget, condition):
        hidden = g.branch(condition)
        g.run(UMG + "Widget:SetVisibility", named(g, widget), InVisibility="SelfHitTestInvisible")
        other = g.fork(hidden, g.y + 160)
        node = other.run(UMG + "Widget:SetVisibility", named(other, widget), InVisibility="Collapsed")
        merge(g, pp.out(node, "then"))

    def say(g, widget, words):
        g.run(UMG + "TextBlock:SetText", named(g, widget, u.TextBlock), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))

    for c in range(max_cards):
        g, _ = pp.function(bp, f"ShowCard{c}")
        t = component_of(g)
        title = g.item(g.get("CardTitles", tc, t), c)
        hidden = g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=title)))
        side = g.fork(hidden, g.y + 200)
        side.run(UMG + "Widget:SetVisibility", named(side, f"Card{c}"), InVisibility="Collapsed")
        g.run(UMG + "Widget:SetVisibility", named(g, f"Card{c}"), InVisibility="SelfHitTestInvisible")
        done = g.item(g.get("CardDone", tc, t), c)
        edge = named(g, f"Card{c}", u.Border)
        g.run(UMG + "Border:SetBrushColor", edge,
              InBrushColor=g.op("SelectColor", A=colour_text(DONE_EDGE), B=colour_text(CARD_EDGE), bPickA=done))
        fill = g.cast(g.pure(UMG + "ContentWidget:GetContent", edge), ["CastToBorder"], u.Border.static_class())
        g.run(UMG + "Border:SetBrushColor", fill,
              InBrushColor=g.op("SelectColor", A=colour_text(DONE_FILL), B=colour_text(CARD_FILL), bPickA=done))
        say(g, f"CardTitle{c}", title)
        visibility(g, f"CardFish{c}", g.item(g.get("CardQuest", tc, t), c))
        visibility(g, f"CardBadge{c}", g.item(g.get("CardDone", tc, t), c))
        hint = g.item(g.get("CardHints", tc, t), c)
        visibility(g, f"CardHint{c}", g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=hint)))
        say(g, f"CardHintText{c}", g.pure(S + "Concat_StrStr", A=HINT_ROOM, B=g.item(g.get("CardHints", tc, t), c)))
        for j in range(max_goals):
            k = c * max_goals + j
            label = g.item(g.get("CardGoals", tc, t), k)
            visibility(g, f"Goal{c}_{j}", g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=label)))
            say(g, f"GoalText{c}_{j}", g.item(g.get("CardGoals", tc, t), k))
            ticked = lambda: g.item(g.get("CardTicks", tc, t), k)
            visibility(g, f"GoalOn{c}_{j}", ticked())
            visibility(g, f"GoalOff{c}_{j}", g.op("Not_PreBool", A=ticked()))
            g.run(UMG + "Widget:SetRenderOpacity", named(g, f"Goal{c}_{j}"),
                  InOpacity=g.op("SelectFloat", A=DONE_OPACITY, B=1.0, bPickA=ticked()))
            # (.goal-done text-decoration: line-through: the text's strike brush, drawn in the text's colour)
            plain = g.branch(ticked())
            g.run(UMG + "TextBlock:SetStrikeBrush", named(g, f"GoalText{c}_{j}", u.TextBlock),
                  InStrikeBrush=g.pure(UMG + "WidgetBlueprintLibrary:MakeBrushFromTexture", Texture=g.get("Strike"), Width=0, Height=0))
            other = g.fork(plain, g.y + 160)
            node = other.run(UMG + "TextBlock:SetStrikeBrush", named(other, f"GoalText{c}_{j}", u.TextBlock),
                             InStrikeBrush=other.pure(UMG + "WidgetBlueprintLibrary:NoResourceBrush"))
            merge(g, pp.out(node, "then"))


def variables():
    style = pp.BP.get_struct_type(u.ButtonStyle.static_struct())
    return {"FromNote": pp.BOOL,  # (#2888: opened by the note in the cup cabinet, not from the menu)
            "Strike": pp.BP.get_object_reference_type(u.Texture2D),  # (#3055: the strike-through's brush)
            "TipsOn": style, "TipsOff": style}


def methods(max_cards):
    return ("OnPreviewKeyDown", "ShowTasks", "CloseTasks", "ToggleHints", "FitStage", *(f"ShowCard{c}" for c in range(max_cards)))


def functions(bp):
    _, note, max_cards, max_goals = contract()

    def component_of(g):
        pc = g.pure(UMG + "Widget:GetOwningPlayer")
        return pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(COMPONENT)), COMPONENT)

    def show(g, key, words):
        g.run(UMG + "TextBlock:SetText", menu_dialog.label(g, key), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))

    card_functions_widget(bp, max_cards, max_goals, component_of)  # #3055

    g, _ = pp.function(bp, "ShowTasks")
    tasks = component_of(g)
    g.run(ME + "Read", tasks)  # (#2888: TasksManager.showUI reads the list: the hidden hall task becomes known)
    view = g.node_of(ME + "Describe", tasks)
    for key, pin in (("Heading", "Heading"), ("Bonus", "Bonus"), ("List", "Body")):
        show(g, key, pp.out(view, pin))
    menu_dialog.show(g, g.get("Bonus"), g.pure(S + "IsEmpty", InString=pp.out(view, "Bonus")), 1, 3)
    g.run(ME + "Cards", tasks)  # #3055
    for c in range(max_cards):
        g.run(WME + f"ShowCard{c}")
    on = g.pure(ME + "HintsOn", tasks, result="On")
    show(g, "HintsState", g.op("SelectString", A=note["hintsOn"], B=note["hintsOff"], bPickA=on))
    off = g.fork(g.branch(on), 500)
    g.run(UMG + "Button:SetStyle", g.get("HintsButton"), InStyle=g.get("TipsOn"))
    off.run(UMG + "Button:SetStyle", off.get("HintsButton"), InStyle=off.get("TipsOff"))

    g, _ = pp.function(bp, "ToggleHints")
    tasks = component_of(g)
    g.run(ME + "SetHints", tasks, On=g.op("Not_PreBool", A=g.pure(ME + "HintsOn", tasks, result="On")))
    g.run(WME + "ShowTasks")

    # × / Escape / E: from the note, the game gets its input back (from the menu, the menu is still open)
    g, _ = pp.function(bp, "CloseTasks")
    menu = g.branch(g.get("FromNote"))
    pc = g.pure(UMG + "Widget:GetOwningPlayer")
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=pc, bFlushInput=True)
    g.set("bShowMouseCursor", False, "/Script/Engine.PlayerController", pc)
    g.run(UMG + "Widget:RemoveFromParent")
    g.fork(menu, 300).run(UMG + "Widget:RemoveFromParent")

    def paper_height(g, high):  # .dialog-card max-height: calc(100dvh - 32px)
        box = g.cast(g.pure(UMG + "Widget:GetParent", target=g.get("PaperHolder")), ["CastToSizeBox"], u.SizeBox.static_class())
        g.run(UMG + "SizeBox:SetMaxDesiredHeight", target=box, InMaxDesiredHeight=g.op("Subtract_DoubleDouble", A=high, B=32))
    menu_dialog.fit_stage(bp, paper_height)


def keys(bp):
    """#2888: E closes as on the web's note, Escape as before; a held E's repeats do not close what it just opened."""
    editor = pp.GRAPH.get_graph_editor(pp.BP.add_function_override(bp, "OnPreviewKeyDown"))
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    key = g.pure("KismetInputLibrary:GetKey", Input=pp.out(start, "InKeyEvent"))
    first = g.op("Not_PreBool", A=g.pure("KismetInputLibrary:InputEvent_IsRepeat", Input=pp.out(start, "InKeyEvent")))
    close = g.op("BooleanOR", A=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="Escape"),
                 B=g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key, B="E"))
    other = g.fork(g.branch(g.op("BooleanAND", A=close, B=first)), 450)
    g.run(WME + "CloseTasks")
    g.ret(ReturnValue=g.pure(UMG + "WidgetBlueprintLibrary:Handled"))
    other.ret(ReturnValue=other.pure(UMG + "WidgetBlueprintLibrary:Unhandled"))


def build():
    bp = menu_dialog.opened(WIDGET, tree, methods(contract()[2]), LAYOUT, "build_tasks.py")
    pp.variables(bp, variables())
    pp.BP.compile_blueprint(bp)
    functions(bp)
    pp.BP.compile_blueprint(bp)
    g = menu_dialog.construct(bp, [("BtnCross", "CloseTasks", {}), ("HintsButton", "ToggleHints", {})])
    g.run(WME + "FitStage")
    # (#2888: opened by the note, the window takes the mouse and the keys, as the web frees the pointer)
    menu = g.branch(g.get("FromNote"))
    pc, cross = g.pure(UMG + "Widget:GetOwningPlayer"), g.get("BtnCross")
    g.run(UMG + "WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=pc, InWidgetToFocus=cross, InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, "/Script/Engine.PlayerController", pc)
    merge(g, menu)
    g.run(UMG + "Widget:SetKeyboardFocus", cross)
    g.run(WME + "ShowTasks")
    keys(bp)
    pp.compiled(bp)
    strike = u.load_asset(STRIKE)
    if not isinstance(strike, u.Texture2D):
        raise RuntimeError("Missing " + STRIKE)
    default = u.get_default_object(bp.generated_class())
    default.set_editor_property("Strike", strike)  # #3055
    for name, style in zip(("TipsOn", "TipsOff"), tips_styles(), strict=True):
        default.set_editor_property(name, style)
    return bp


def spec():
    digest = hashlib.sha256((LAYOUT + menu_dialog.spec(__file__, fish_quest.__file__)).encode())
    digest.update(json.dumps(contract(), sort_keys=True).encode())
    for file in (*(ART / f for f in MARKS.values()), *(ART / "fonts" / (f + ".ttf") for f in look.HAND.values())):
        digest.update(file.read_bytes())
    return digest.hexdigest()


def ensure(argv):
    """Builds the window unless it is made from these inputs; --check only asks."""
    want = spec()
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(WIDGET), SPEC_TAG) if pp.ASSETS.does_asset_exist(WIDGET) else ""
    if stored == want and "--force" not in argv:
        return
    if "--check" in argv:
        raise RuntimeError(f"Rebuild {WIDGET} (stored {stored[:16]}, want {want[:16]})")
    bp = build()
    pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, want)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + WIDGET)
