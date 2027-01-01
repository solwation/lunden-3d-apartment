"""#3425. The mirror editor's Slate controls and their Blueprint bindings."""
import unreal as u
import menu_look as m

TABS = ("BtnNext", "BtnTab1", "BtnTab2", "BtnTab3", "BtnTab4")
ACTIVE, NORMAL = "#2469b7", "#293746"
INK = m.css("#dce8f3")
WHOLE = ("height", "age")  # #3480: numbers with a unit of their own


def tree(wbp, data, fresh=True):
    class Source:
        def add(self, cls, name, parent):
            if not fresh:
                return u.EditorUtilityLibrary.find_source_widget_by_name(wbp, name)
            return u.EditorUtilityLibrary.add_source_widget(wbp, cls, name, parent)

    ui = m.Look(Source(), {face: m.font_asset(face, m.FACES[face]) for face in ("regular", "bold", "semibold")}, {})
    values = {row["key"]: row["values"] for row in data["choices"]}
    events = []

    def frame(widget, left, right, bottom=1):
        slot = widget.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(left, 0), maximum=u.Vector2D(right, bottom)))
        slot.set_offsets(u.Margin(0, 0, 0, 0))

    def click(parent, name, words, call, args=None, fill=None, colour=NORMAL, px=20, swatch=None):
        radius = 31 if swatch else 8
        style = m.button_style(m.box_brush(m.WHITE, radius), m.box_brush(m.WHITE, radius, m.css("#81c5ff"), 2))
        button = ui.add(u.Button, name, parent, fill=fill, pad=(3, 4, 3, 4))
        button.set_editor_property("widget_style", style)
        button.set_background_color(m.css(colour))
        button.set_cursor(u.MouseCursor.HAND)
        if swatch:
            button.set_tool_tip_text(u.Text(words))
            panel = ui.panel(name, m.box_brush(m.css(swatch), 26, m.css("#ffffff", .22), 1), (0, 0, 0, 0), pad=(4, 4, 4, 4))
            ui.box(panel, 50, 50)
        else:
            ui.text(name, words, px, INK, "semibold", pad=(12, 16, 12, 16), h=m.CENTER_H, v=m.CENTER_V)
        events.append((name, "OnClicked", call, args or {}))
        return button

    def slider(parent, name, low, high, step):
        widget = ui.add(u.Slider, name, parent, fill=1, pad=(6, 11, 6, 11), v=m.CENTER_V)
        for key, value in {"min_value": low, "max_value": high, "step_size": step, "value": (high + low) / 2,
                           "mouse_uses_step": True}.items():
            widget.set_editor_property(key, value)
        style = widget.get_editor_property("widget_style")
        bar = m.box_brush(m.css("#63798b"), 3)
        for state, colour in (("normal", "#429bf1"), ("hovered", "#81c5ff"), ("disabled", NORMAL)):
            thumb = m.box_brush(m.css(colour), 11)
            thumb.set_editor_property("image_size", m.vector(22, 22))
            style.set_editor_property(state + "_bar_image", bar)
            style.set_editor_property(state + "_thumb_image", thumb)
        style.set_editor_property("bar_thickness", 8.0)
        widget.set_editor_property("widget_style", style)
        widget.set_cursor(u.MouseCursor.HAND)

    def number(parent, spec):
        """#3480: the slider's value as a number to type: centimetres and years as they are, the other sliders 0 to 100 (src/numberfield.js)."""
        name, whole = "Number_" + spec["key"], spec["key"] in WHOLE
        widget = ui.add(u.SpinBox, name, parent, pad=(6, 2, 4, 2), v=m.CENTER_V)
        widget.set_min_value(spec["min"] if whole else 0)
        widget.set_max_value(spec["max"] if whole else 100)
        for key, value in {"delta": 1.0, "min_fractional_digits": 0, "max_fractional_digits": 0}.items():  # (Python has these setters only as properties)
            widget.set_editor_property(key, value)
        style = widget.get_editor_property("widget_style")
        plain, over = (m.box_brush(m.css("#263747"), 6, m.css(edge), 1) for edge in ("#7f99b0", "#81c5ff"))
        for key, brush in (("background_brush", plain), ("active_background_brush", over), ("hovered_background_brush", over),
                           ("active_fill_brush", plain), ("hovered_fill_brush", over), ("inactive_fill_brush", plain)):
            style.set_editor_property(key, brush)
        style.set_editor_property("text_padding", u.Margin(8, 8, 8, 8))
        for key, value in {"widget_style": style, "foreground_color": m.slate(m.WHITE), "font": ui.font("semibold", 20), "justification": u.TextJustify.CENTER, "min_desired_width": 72.0,
                           "clear_keyboard_focus_on_commit": False, "select_all_text_on_commit": True}.items():
            widget.set_editor_property(key, value)
        widget.set_tool_tip_text(u.Text(spec["title"] + {"height": ", centimeter", "age": ", år"}.get(spec["key"], ", från 0 till 100")))
        events.append((name, "OnValueCommitted", "TypeNumber", {"Key": spec["key"], "Shown": None, "Now": None, "Scale": 1.0 if whole else spec["max"] / 100}))

    def field(parent, spec):
        key, kind = spec["key"], spec["kind"]
        group = ui.column(ui.holder("Row_" + key, parent, pad=(0, 6, 6, 4)))
        if spec.get("heading"):
            ui.text(group, spec["heading"], 23, INK, "bold", pad=(0, 12, 0, 4))
        header = ui.row(group)
        summary = key in ("height", "bodyBuild", "age", "grey")
        ui.text(header, spec["title"], 21, INK, "semibold", pad=(0, 4, 2, 4), v=m.CENTER_V,
                fill=.60 if kind == "slider" and not summary else 1)
        if summary:
            ui.text(header, "", 20, m.css("#9ecfff"), "semibold", v=m.CENTER_V, box="Summary_" + key)
        opts = values[key]
        if kind == "face":
            click(header, "BtnRandomFace", "Slumpa nytt ansikte", "RandomFace", colour="#244a6b")
            opts = opts + [dict(value=9, name="Olof")]
        if kind == "slider":
            name = "Slide_" + key
            line = ui.row(group) if summary else header
            slider(line, name, spec["min"], spec["max"], spec["step"])
            number(line, spec)
            events.append((name, "OnValueChanged", "Slide", {"Key": key, "Position": None}))
            for device in ("Mouse", "Controller"):
                for action in ("Begin", "End"):
                    events.append((name, "On" + device + "Capture" + action, "Drag", {"Active": action == "Begin"}))
        elif kind == "select":
            name = "Select_" + key
            combo = ui.add(u.ComboBoxString, name, header, fill=2.2, v=m.CENTER_V)
            combo.set_editor_property("default_options", [opt["name"] for opt in opts])
            combo.set_editor_property("font", ui.font("regular", 19))
            combo.set_editor_property("content_padding", u.Margin(12, 12, 12, 12))
            assert [v["value"] for v in opts] == list(range(len(opts)))
            events.append((name, "OnSelectionChanged", "Edit", {"Key": key, "Value": None}))
        elif kind == "next":
            click(header, "Btn_" + key + "_0", "Ny placering", "NextSkin")
        else:
            columns = min(3, len(opts))
            if kind == "colors":
                row = ui.add(u.WrapBox, "Wrap_" + key, group).get_name()
            for i, opt in enumerate(opts):
                if kind != "colors" and i % columns == 0:
                    row = ui.row(group)
                if kind == "face":
                    click(row, "BtnFace" + str(i), opt["name"], "PickFace", {"Number": i}, 1)
                else:
                    swatch = spec["colors"][i] if kind == "colors" else None
                    click(row, f"Btn_{key}_{i}", opt["name"], "Edit", {"Key": key, "Value": opt["value"]},
                          None if kind == "colors" else 1, swatch=swatch, px=19)

    root = ui.add(u.CanvasPanel, "Root", "")
    for way in ("UP", "DOWN", "LEFT", "RIGHT", "NEXT", "PREVIOUS"):
        root.set_navigation_rule_base(getattr(u.UINavigation, way), u.UINavigationRule.STOP)
    frame(ui.image("Root", m.box_brush(m.css("#263747"))), 0, 1)
    frame(ui.add(u.Image, "EditorPreview", "Root"), 0, .62)
    actions = ui.add(u.HorizontalBox, "Tools", "Root")
    slot = actions.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.31, 1), maximum=u.Vector2D(.31, 1)))
    slot.set_alignment(u.Vector2D(.5, 1))
    slot.set_offsets(u.Margin(0, -6, 660, 66))
    click("Tools", "BtnFull", "Hela", "Manual", {"Near": False})
    click("Tools", "BtnNear", "Närbild", "Manual", {"Near": True})
    ui.text("Tools", "Vrid", 20, INK, pad=(10, 0, 6, 0), v=m.CENTER_V)
    slider("Tools", "TurnSlider", 0, 1, .01)
    side = ui.add(u.Border, "Pane", "Root")
    frame(side, .62, 1)
    side.set_editor_property("background", m.box_brush(m.css("#192733")))
    side.set_editor_property("padding", u.Margin(16, 8, 12, 9))
    column = ui.column("Pane")
    header = ui.row(column)
    title = ui.column(header, fill=1, v=m.CENTER_V)
    ui.text(title, "Anpassa avataren", 29, m.WHITE, "bold")
    ui.text(title, "Välj en del och se ändringen direkt", 19, m.css("#a8bcd0"), box="Subtitle")
    click(header, "BtnExit", " × ", "Done", px=30)
    tabs = ui.row(column, pad=(0, 7, 0, 8))
    # One scroll area keeps the tabs and action buttons in place.
    ui.scroll("Fields", column)
    ui.add(u.WidgetSwitcher, "Pages", "Fields")
    for i, category in enumerate(data["editor"]["categories"]):
        click(tabs, TABS[i], category["title"], "SelectTab", {"Number": i}, 1, px=19)
        page = ui.column("Pages")
        for spec in category["fields"]:
            field(page, spec)
    code = ui.row(ui.holder("CodeRow", column))
    box = ui.add(u.EditableTextBox, "CodeBox", code, fill=1)
    m.typing_look(box, ui.font("regular", 18))
    box.set_editor_property("clear_keyboard_focus_on_commit", False)
    click(code, "BtnApply", "Använd", "Apply")
    bottom = ui.row(column, pad=(0, 8, 0, 0))
    for name, title, call in (("Undo", "Ångra", "Undo"), ("Reset", "Återställ", "ResetOlof"),
                              ("Random", "Slumpa", "RandomLook"), ("Code", "Kod", "ToggleCode")):
        click(bottom, "Btn" + name, title, call)
    ui.box(bottom, fill=1)
    click(bottom, "BtnClose", "   Klar   ", "Done", colour=ACTIVE)
    return events


def keys(bp):
    import player_parts as pp
    me = bp.generated_class().get_path_name() + ":"
    graph = pp.BP.add_function_override(bp, "OnPreviewKeyDown")
    editor = pp.GRAPH.get_graph_editor(graph)
    start = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != start])
    g = pp.Graph(editor, pp.out(start, "then"), bp)
    event = pp.out(start, "InKeyEvent")
    pressed = lambda key: g.pure("KismetInputLibrary:EqualEqual_KeyKey", B=key, A=g.pure(  # noqa: E731
        "KismetInputLibrary:GetKey", Input=event))
    for i, (keys, call, args) in enumerate(((("Escape", "Gamepad_FaceButton_Right"), "Done", {}),
                                             (("E",), "Done", {}), (("Q", "Gamepad_LeftShoulder"), "ChangeTab", {"Step": -1}),
                                             (("R", "Gamepad_RightShoulder"), "ChangeTab", {"Step": 1}),
                                             (("Gamepad_FaceButton_Left",), "Undo", {}))):
        test = pressed(keys[0])
        if len(keys) == 2:
            test = g.op("BooleanOR", A=test, B=pressed(keys[1]))
        if call == "Undo":
            ctrl = g.pure("KismetInputLibrary:InputEvent_IsControlDown", Input=event)
            test = g.op("BooleanOR", A=test, B=g.op("BooleanAND", A=ctrl, B=pressed("Z")))
        if i:
            typing = g.pure("/Script/UMG.Widget:HasKeyboardFocus", g.get("CodeBox"))
            typing = g.op("BooleanOR", A=typing, B=g.pure("/Script/UMG.Widget:HasFocusedDescendants", g.get("CodeBox")))
            test = g.op("BooleanAND", A=test, B=g.op("Not_PreBool", A=typing))
        other = g.fork(g.branch(test), (i + 1) * 500)
        g.branch(g.op("Not_PreBool", A=g.pure("KismetInputLibrary:InputEvent_IsRepeat", Input=event)))
        g.run(me + call, **args)
        g.ret(ReturnValue=g.pure("/Script/UMG.WidgetBlueprintLibrary:Handled"))
        g = other
    g.ret(ReturnValue=g.pure("/Script/UMG.WidgetBlueprintLibrary:Unhandled"))


def bind(bp, handlers):
    import build_avatar_looks as b
    import player_parts as pp
    me = b.MENU_CLASS + ":"
    ed = b.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    start = b.BP.add_event_override(bp, "Construct", u.IntPoint(0, 0))
    graph = pp.Graph(ed, b.BP.find_then_pin(start), bp)
    b.BP.compile_blueprint(bp)
    for i, (name, action, call, args) in enumerate(handlers):
        widget = graph.get(name)
        choices = [str(c) for c in ed.list_available_nodes([widget]) if str(c).endswith("|Assign" + action)]
        before = {nd.get_name() for nd in ed.list_all_nodes()}
        node = ed.create_node_from_name(choices[0], u.Vector2D(graph.x, 0), [widget]) if choices else None
        if not node:
            raise RuntimeError(f"No Assign{action} for {name}")
        graph.step(node)
        widget.try_create_connection(b.inp(node, "self"))
        handler, = [nd for nd in ed.list_all_nodes() if nd.get_name() not in before and nd.get_class().get_name() == "K2Node_CustomEvent"]
        y = 500 + i * 300
        b.BP.set_node_pos(handler, u.IntPoint(0, y))
        click = pp.Graph(ed, b.BP.find_then_pin(handler), bp)
        click.x, click.y = 300, y
        params = dict(args)
        if action == "OnSelectionChanged":
            params["Value"] = click.pure("/Script/UMG.ComboBoxString:GetSelectedIndex", click.get(name))
        elif action == "OnValueChanged":
            params["Position"] = b.out(handler, "Value")
        elif action == "OnValueCommitted":  # (a SpinBox's: InValue, CommitMethod)
            params["Shown"] = b.out(handler, "InValue")
            params["Now"] = click.pure("/Script/UMG.Slider:GetValue", click.get("Slide_" + args["Key"]))
        click.run(me + call, **params)
        b.BP.compile_blueprint(bp)  # let the next Assign allocate another event name

    graph.run(me + "BeginEditor")
    graph.run(me + "PreviewOuter", On=True)
    graph.run(me + "InitPreview")
    graph.run(me + "Refresh")
    graph.run("/Script/UMG.Widget:SetKeyboardFocus", graph.get(TABS[0]))
    destruct = b.BP.add_event_override(bp, "Destruct", u.IntPoint(0, -600))
    close = pp.Graph(ed, b.BP.find_then_pin(destruct), bp)
    close.y = -600
    close.run(me + "ClosePreview")
    close.run(me + "PreviewOuter", On=False)
    tick = b.BP.add_event_override(bp, "Tick", u.IntPoint(0, -1200))
    delta, = [p for p in b.BP.list_output_pins(tick) if "delta" in str(p.get_pin_name()).lower()]
    update = pp.Graph(ed, b.BP.find_then_pin(tick), bp)
    update.y = -1200
    update.run(me + "TickPreview", Delta=delta)
