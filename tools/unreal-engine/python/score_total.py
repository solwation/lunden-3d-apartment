"""#3252: the player's score total on BPC_LundenStats (build_stats.py), the web's src/stats.js totalScore / rawScore /
penalize / renderScore from tools/unreal-engine/score-contract.json (score-contract.mjs reads SCORE and the web's own answer
for a fixture).

  RawScore(Stats) -> Raw     rawScore for the counters Unreal keeps: each counter x SCORE.each; for every SCORE.first key
                             the distinct things x first + the later times x again (things: the counter `things.<key>`, which
                             BumpThing keeps for the interactables; a feature that names no thing counts its key as the one
                             thing, as the web's bump(key) with id = key); stats.pvpRangePoints; and the Nerf target's daily
                             capped TargetScore from SG_LundenNerfTarget (targetScoreOf, #3062); and TaskScore.
  TaskScore() -> Points      #2343: rawScore's daily tasks, from the active player's SG_LundenTasks (build_tasks.py, slot
                             LundenTasks-<id>): per task in Counts (the paid completions, taskCounts) SCORE.tasks first +
                             (count - 1) x again, plus BonusPoints (stats.taskBonusPoints, the whole-set day bonus).
  OwnScore() -> Score        floor(max(0, raw - penaltyPoints)), the active player's slot.
  TotalScore() -> Total      the same with AccountScore, the account's other points (#3483).
  BumpThing(Key, Id)         bump(key, 1, id): the counter, and `things.<key>` + 1 the first time `seen.<key>.<Id>` is met.
  Penalize(Key) -> Take      penalize(key): `penalties.<key>` + 1, and SCORE.penalties[key] taken from the score only as far
                             as it reaches (`penaltyPoints`), shown as "−n <words>" for 2.6 s.
  TickScore(Delta)           renderScore: every SCORE_EVERY s the total on WBP_LundenScore ("Poäng N", top left), and a rise
                             as "+n" beside it for 1.8 s (summed while it shows).
"""
import unreal as u

import player_parts as pp

POP_SECONDS, MINUS_SECONDS = 1.8, 2.6  # (src/stats.js renderScore / showMinus timers)
SCORE_EVERY = 0.5  # s between reads of the slot (*guess*: the web renders at every bump; Unreal reads the saved slot)
NERF_SAVE = "/Game/Lunden/Nerf/SG_LundenNerfTarget"
TASKS_SAVE = "/Game/Lunden/Tasks/SG_LundenTasks"  # #2343 (build_tasks.py; its slot is TASKS_PREFIX + the player id)
TASKS_PREFIX = "LundenTasks-"
WIDGET = "/Game/Lunden/Stats/WBP_LundenScore"
METHODS = ("TaskScore", "RawScore", "OwnScore", "TotalScore", "CreditDaily", "BumpThing", "Penalize", "ShowScore", "TickScore")
UMG = "/Script/UMG."
# (top left as the web's #score; under the FPS line and the shared room's chat line, build_ui.py / shared_chat_widget.py)
PLACE = (16, 96)


def build_widget(ensure_asset):
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup, add = u.EditorUtilityLibrary.find_source_widget_by_name, u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Line"):
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.Border, "Panel", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(0, 0)))
        slot.set_alignment(u.Vector2D(0, 0))
        slot.set_position(u.Vector2D(*PLACE))
        slot.set_auto_size(True)
        frame.set_padding(u.Margin(10, 4, 10, 4))
        brush = frame.get_editor_property("background")
        brush.set_editor_property("draw_as", u.SlateBrushDrawType.ROUNDED_BOX)
        outline = brush.get_editor_property("outline_settings")
        outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.FIXED_RADIUS)
        outline.set_editor_property("corner_radii", u.Vector4(10, 10, 10, 10))
        brush.set_editor_property("outline_settings", outline)
        frame.set_editor_property("background", brush)
        frame.set_brush_color(u.LinearColor(18 / 255, 22 / 255, 30 / 255, .6))
        box = add(bp, u.InvalidationBox, "Line", "Panel")
        box.set_editor_property("can_cache", False)
        add(bp, u.TextBlock, "LineText", "Line")
    line = lookup(bp, "LineText")
    font = line.get_editor_property("font")
    font.set_editor_property("size", 14)
    font.set_editor_property("typeface_font_name", "Bold")
    line.set_editor_property("font", font)
    line.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    editor = (pp.GRAPH.get_graph_editor_by_name(bp, "ShowLine")
              if "ShowLine" in [str(name) for name in pp.BP.list_graph_names(bp)] else None)
    if editor:
        entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
        g, p = pp.Graph(editor, pp.out(entry, "then"), bp), {"Text": pp.out(entry, "Text")}
    else:
        g, p = pp.function(bp, "ShowLine", [("Text", pp.STRING)])
    block = g.pure(UMG + "ContentWidget:GetContent", g.get("Line"))
    text = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", text, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Text"]))
    pp.compiled(bp)
    return bp


def variables(bp, widget_class):
    REALS, STRINGS = pp.array(pp.REAL), pp.array(pp.STRING)
    pp.variables(bp, {"ScoreEachKeys": STRINGS, "ScoreEach": REALS, "ScoreFirstKeys": STRINGS, "ScoreFirst": REALS,
                      "ScoreAgain": REALS, "DailyKeys": STRINGS, "DailyMax": pp.array(pp.INT), "PenaltyPoints": pp.BP.get_map_type(pp.STRING, pp.INT),
                      "PenaltyWords": pp.BP.get_map_type(pp.STRING, pp.STRING), "RangeKey": pp.STRING, "TargetSlot": pp.STRING,
                      "ScoreLabel": pp.STRING, "ShownScore": pp.INT,
                      "ScoreTaskIds": STRINGS, "ScoreTaskFirst": pp.array(pp.INT), "ScoreTaskAgain": pp.array(pp.INT), "ScoreT": pp.REAL, "PlusSum": pp.INT, "PlusT": pp.REAL,
                      "PlusText": pp.STRING, "ScoreLine": pp.STRING,
                      "ScoreWidget": pp.BP.get_object_reference_type(widget_class)})


def defaults(cdo, C):
    for key, value in (("ScoreEachKeys", list(C["each"])), ("ScoreEach", [float(v) for v in C["each"].values()]),
                       ("ScoreFirstKeys", list(C["first"])), ("ScoreFirst", [float(v) for v in C["first"].values()]),
                       ("ScoreAgain", [float(C["again"][k]) for k in C["first"]]), ("DailyKeys", list(C["daily"])),
                       ("DailyMax", [int(v) for v in C["daily"].values()]), ("PenaltyPoints", C["penalties"]),
                       ("PenaltyWords", C["penaltyText"]), ("RangeKey", C["range"]), ("TargetSlot", C["target"]["slot"]),
                       ("ScoreLabel", C["label"]), ("ShownScore", -1), ("ScoreTaskIds", list(C["tasks"])),
                       ("ScoreTaskFirst", [int(v["first"]) for v in C["tasks"].values()]),
                       ("ScoreTaskAgain", [int(v["again"]) for v in C["tasks"].values()])):
        cdo.set_editor_property(key, value)


def credit(bp, bs, save_class):
    """After ApplyBump and before Bump, which calls it."""
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)
    me, M = bs.ME, "KismetMathLibrary:"
    local, lset, lget, cat, found = bs.local, bs.lset, bs.lget, bs.cat, bs.found

    # CreditDaily(Key, Amount, Stats): src/gymscore.js creditGym, src/duckscore.js creditDuckFeeds and src/dancescore.js
    # creditDance (#3011): the counter counts everything, the score at most DailyMax counts per local day
    # (`credited.<key>`, scored by ScoreEach; `daily.<key>` of the day `dailyDay.<key>`)
    g, p = pp.function(bp, "CreditDaily", [("Key", pp.STRING), ("Amount", pp.INT), ("Stats", ref)])
    local(g, "At", pp.INT, "0")
    local(g, "Used", pp.INT, "0")
    local(g, "Day", pp.INT, "0")
    lset(g, "At", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("DailyKeys"), ItemToFind=p["Key"]))
    g.branch(g.op("GreaterEqual_IntInt", A=lget(g, "At"), B=0))
    date = g.node_of(M + "BreakDateTime", InDateTime=g.pure(M + "Now"))
    lset(g, "Day", g.op("Add_IntInt", A=pp.out(date, "Day"), B=g.op("Add_IntInt",
                        A=g.op("Multiply_IntInt", A=pp.out(date, "Month"), B=100), B=g.op("Multiply_IntInt", A=pp.out(date, "Year"), B=10000))))
    counters = g.get("Counters", sg, p["Stats"])
    same = g.op("EqualEqual_IntInt", A=found(g, counters, cat(g, "dailyDay.", p["Key"])), B=lget(g, "Day"))
    lset(g, "Used", g.op("SelectInt", A=found(g, counters, cat(g, "daily.", p["Key"])), B=0, bPickA=same))
    gain = g.op("Max", A=0, B=g.op("Min", A=p["Amount"], B=g.op("Subtract_IntInt", A=g.item(g.get("DailyMax"), lget(g, "At")), B=lget(g, "Used"))))
    g.run(me + "ApplyBump", Key=cat(g, "credited.", p["Key"]), Amount=gain, Stats=p["Stats"])
    for name, value in (("daily.", g.op("Add_IntInt", A=lget(g, "Used"), B=gain)), ("dailyDay.", lget(g, "Day"))):
        g.run("BlueprintMapLibrary:Map_Add", TargetMap=g.get("Counters", sg, p["Stats"]), Key=cat(g, name, p["Key"]), Value=value)


def functions(bp, bs, save_class):
    """On BPC_LundenStats, after component_functions (LoadStats, Slot, ApplyBump). `bs` is build_stats."""
    sg = save_class.get_path_name()
    ref = pp.BP.get_object_reference_type(save_class)
    me, M, S, GAME, SYS = bs.ME, "KismetMathLibrary:", bs.S, bs.GAME, bs.SYS
    local, lset, lget, cat, num, found = bs.local, bs.lset, bs.lget, bs.cat, bs.num, bs.found
    nerf_save = u.load_class(None, pp.class_path(NERF_SAVE))
    if not nerf_save:
        raise RuntimeError("Missing " + NERF_SAVE + " (build_nerf.py first)")
    tasks_save = u.load_class(None, pp.class_path(TASKS_SAVE))
    if not tasks_save:
        raise RuntimeError("Missing " + TASKS_SAVE + " (build_tasks.py first)")
    tasks_path = pp.class_path(TASKS_SAVE)

    def real(g, pin):
        return g.op("Conv_IntToDouble", InInt=pin)

    # TaskScore() -> Points: rawScore's taskCounts loop and taskBonusPoints (#2343), from the player's own task record
    g, _ = pp.function(bp, "TaskScore", outputs=[("Points", pp.INT)])
    local(g, "Sum", pp.INT, "0")
    local(g, "Count", pp.INT, "0")
    local(g, "At", pp.INT, "0")
    local(g, "Record", pp.BP.get_object_reference_type(tasks_save))
    profile, valid = bs.store.active_profile(g)
    name = cat(g, TASKS_PREFIX, profile)
    g.branch(g.op("BooleanAND", A=valid, B=g.pure(GAME + "DoesSaveGameExist", SlotName=name, UserIndex=0)))
    lset(g, "Record", g.cast(g.pure(GAME + "LoadGameFromSlot", SlotName=name, UserIndex=0), ["CastToSaveGame"],
                             u.SaveGame.static_class(), tasks_save))
    keys = g.node_of("BlueprintMapLibrary:Map_Keys", TargetMap=g.get("Counts", tasks_path, lget(g, "Record")))
    task, _, done = g.loop(pp.out(keys, "Keys"))
    after = g.fork(done, 700)
    lset(g, "Count", found(g, g.get("Counts", tasks_path, lget(g, "Record")), task))
    lset(g, "At", g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("ScoreTaskIds"), ItemToFind=task))
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=lget(g, "At"), B=0), B=g.op("Greater_IntInt", A=lget(g, "Count"), B=0)))
    lset(g, "Sum", g.op("Add_IntInt", A=lget(g, "Sum"), B=g.op("Add_IntInt", A=g.item(g.get("ScoreTaskFirst"), lget(g, "At")),
                        B=g.op("Multiply_IntInt", A=g.op("Subtract_IntInt", A=lget(g, "Count"), B=1),
                               B=g.item(g.get("ScoreTaskAgain"), lget(g, "At"))))))
    g = after
    g.ret(Points=g.op("Add_IntInt", A=lget(g, "Sum"), B=g.get("BonusPoints", tasks_path, lget(g, "Record"))))

    # RawScore(Stats) -> Raw
    g, p = pp.function(bp, "RawScore", [("Stats", ref)], [("Raw", pp.REAL)])
    local(g, "Sum", pp.REAL, "0")
    local(g, "Times", pp.INT, "0")
    local(g, "Things", pp.INT, "0")
    counters = g.get("Counters", sg, p["Stats"])
    key, i, done = g.loop(g.get("ScoreEachKeys"))
    lset(g, "Sum", g.op("Add_DoubleDouble", A=lget(g, "Sum"),
                        B=g.op("Multiply_DoubleDouble", A=real(g, found(g, counters, key)), B=g.item(g.get("ScoreEach"), i))))
    g = g.fork(done, 500)
    key, i, done = g.loop(g.get("ScoreFirstKeys"))
    lset(g, "Times", found(g, counters, key))
    named = found(g, counters, cat(g, "things.", key))
    lset(g, "Things", g.op("SelectInt", A=g.op("Min", A=named, B=lget(g, "Times")), B=g.op("Min", A=lget(g, "Times"), B=1),
                           bPickA=g.op("Greater_IntInt", A=named, B=0)))
    later = g.op("Max", A=0, B=g.op("Subtract_IntInt", A=lget(g, "Times"), B=lget(g, "Things")))
    lset(g, "Sum", g.op("Add_DoubleDouble", A=lget(g, "Sum"), B=g.op("Add_DoubleDouble",
                        A=g.op("Multiply_DoubleDouble", A=real(g, lget(g, "Things")), B=g.item(g.get("ScoreFirst"), i)),
                        B=g.op("Multiply_DoubleDouble", A=real(g, later), B=g.item(g.get("ScoreAgain"), i)))))
    g = g.fork(done, 1000)
    lset(g, "Sum", g.op("Add_DoubleDouble", A=lget(g, "Sum"), B=real(g, found(g, counters, g.get("RangeKey")))))
    lset(g, "Sum", g.op("Add_DoubleDouble", A=lget(g, "Sum"), B=real(g, g.pure(me + "TaskScore", result="Points"))))  # #2343
    ret = g.fork(g.branch(g.pure(GAME + "DoesSaveGameExist", SlotName=g.get("TargetSlot"), UserIndex=0)), 1300)
    ret.ret(Raw=lget(ret, "Sum"))
    target = g.cast(g.pure(GAME + "LoadGameFromSlot", SlotName=g.get("TargetSlot"), UserIndex=0), ["CastToSaveGame"],
                    u.SaveGame.static_class(), nerf_save)
    g.ret(Raw=g.op("Add_DoubleDouble", A=lget(g, "Sum"), B=g.get("TargetScore", pp.class_path(NERF_SAVE), target)))

    # OwnScore() -> Score: src/stats.js ownScore, what the launcher sends. TotalScore() -> Total: with the points of the
    # account's other browsers and games (#3483, account_sync.py), what is shown
    for name, output in (("OwnScore", "Score"), ("TotalScore", "Total")):
        g, _ = pp.function(bp, name, outputs=[(output, pp.INT)])
        local(g, "Stats", ref)
        lset(g, "Stats", pp.out(g.node_of(me + "LoadStats"), "Stats"))
        score = g.pure(me + "RawScore", result="Raw", Stats=lget(g, "Stats"))
        if name == "TotalScore":
            score = g.op("Add_DoubleDouble", A=score, B=real(g, g.get("AccountScore")))
        taken = real(g, found(g, g.get("Counters", sg, lget(g, "Stats")), "penaltyPoints"))
        g.ret(**{output: g.op("FFloor", A=g.op("Add_DoubleDouble", A=g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=score, B=taken)), B=1e-9))})

    # BumpThing(Key, Id): src/stats.js bump(key, 1, id)'s seen[key][id]
    g, p = pp.function(bp, "BumpThing", [("Key", pp.STRING), ("Id", pp.STRING)])
    slot = g.node_of(me + "Slot")
    g.branch(pp.out(slot, "Valid"))
    local(g, "Stats", ref)
    lset(g, "Stats", pp.out(g.node_of(me + "LoadStats"), "Stats"))
    seen = cat(g, "seen.", p["Key"], ".", p["Id"])
    known = g.fork(g.branch(g.op("Not_PreBool", A=g.op("Greater_IntInt", A=found(g, g.get("Counters", sg, lget(g, "Stats")), seen), B=0))), 600)
    g.run(me + "ApplyBump", Key=seen, Amount=1, Stats=lget(g, "Stats"))
    g.run(me + "ApplyBump", Key=cat(g, "things.", p["Key"]), Amount=1, Stats=lget(g, "Stats"))
    for chain in (g, known):
        chain.run(me + "ApplyBump", Key=p["Key"], Amount=1, Stats=lget(chain, "Stats"))
        chain.run(GAME + "SaveGameToSlot", SaveGameObject=lget(chain, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)

    # Penalize(Key) -> Take: src/stats.js penalize
    g, p = pp.function(bp, "Penalize", [("Key", pp.STRING)], [("Take", pp.INT)])
    slot = g.node_of(me + "Slot")
    g.branch(pp.out(slot, "Valid"))
    local(g, "Stats", ref)
    local(g, "Taken", pp.INT, "0")
    lset(g, "Stats", pp.out(g.node_of(me + "LoadStats"), "Stats"))
    counters = g.get("Counters", sg, lget(g, "Stats"))
    room = g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.op("FFloor", A=g.pure(me + "RawScore", result="Raw", Stats=lget(g, "Stats"))),
                                        B=found(g, counters, "penaltyPoints")))
    lset(g, "Taken", g.op("Min", A=found(g, g.get("PenaltyPoints"), p["Key"]), B=room))
    g.run(me + "ApplyBump", Key=cat(g, "penalties.", p["Key"]), Amount=1, Stats=lget(g, "Stats"))
    g.run(me + "ApplyBump", Key="penaltyPoints", Amount=lget(g, "Taken"), Stats=lget(g, "Stats"))
    g.run(GAME + "SaveGameToSlot", SaveGameObject=lget(g, "Stats"), SlotName=pp.out(slot, "Slot"), UserIndex=0)
    # showMinus: "−n words" for MINUS_SECONDS; the total shown follows without a "+"
    g.set("PlusText", cat(g, "−", num(g, lget(g, "Taken")), " ", found(g, g.get("PenaltyWords"), p["Key"])))
    g.set("PlusT", MINUS_SECONDS)
    g.set("PlusSum", 0)
    g.set("ShownScore", g.op("Subtract_IntInt", A=g.get("ShownScore"), B=lget(g, "Taken")))
    g.set("ScoreT", 0.0)
    g.ret(Take=lget(g, "Taken"))

    # ShowScore(): the total now on the widget, a rise as "+n" (summed while it shows)
    m, _ = pp.function(bp, "ShowScore")
    local(m, "Now", pp.INT, "0")
    lset(m, "Now", m.pure(me + "TotalScore", result="Total"))
    rise = m.op("Subtract_IntInt", A=lget(m, "Now"), B=m.get("ShownScore"))
    up = m.op("BooleanAND", A=m.op("Greater_IntInt", A=rise, B=0), B=m.op("GreaterEqual_IntInt", A=m.get("ShownScore"), B=0))
    flat = m.fork(m.branch(up), 1400)
    m.set("PlusSum", m.op("Add_IntInt", A=m.op("SelectInt", A=m.get("PlusSum"), B=0, bPickA=m.op("Greater_DoubleDouble", A=m.get("PlusT"), B=0)), B=rise))
    m.set("PlusText", cat(m, "+", num(m, m.get("PlusSum"))))
    m.set("PlusT", POP_SECONDS)
    for chain in (m, flat):
        chain.set("ShownScore", lget(chain, "Now"))
        shown = chain.op("SelectString", A=cat(chain, "  ", chain.get("PlusText")), B="",
                         bPickA=chain.op("Greater_DoubleDouble", A=chain.get("PlusT"), B=0))
        chain.set("ScoreLine", cat(chain, chain.get("ScoreLabel"), " ", chain.pure(me + "Grouped", result="Text", Value=lget(chain, "Now")), shown))
        chain.branch(chain.pure(SYS + "IsValid", Object=chain.get("ScoreWidget")))
        chain.run(pp.class_path(WIDGET) + ":ShowLine", chain.get("ScoreWidget"), Text=chain.get("ScoreLine"))

    # TickScore(Delta): renderScore
    g, p = pp.function(bp, "TickScore", [("Delta", pp.REAL)])
    g.set("PlusT", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("PlusT"), B=p["Delta"])))
    g.set("ScoreT", g.op("Subtract_DoubleDouble", A=g.get("ScoreT"), B=p["Delta"]))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("ScoreT"), B=0))
    g.set("ScoreT", SCORE_EVERY)
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    g.branch(g.pure("Controller:IsLocalController", pc))
    made = g.fork(g.branch(g.op("Not_PreBool", A=g.pure(SYS + "IsValid", Object=g.get("ScoreWidget")))), 400)
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", pc)
    g.step(widget)
    g.set("ScoreWidget", pp.out(widget, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("ScoreWidget"), ZOrder=19)
    g.run(UMG + "Widget:SetVisibility", g.get("ScoreWidget"), InVisibility="HitTestInvisible")
    g.run(me + "ShowScore")
    made.run(me + "ShowScore")
