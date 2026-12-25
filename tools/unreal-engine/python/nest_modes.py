"""#2354: the smart speakers' choice menu, light modes and disco on BP_LundenNest (src/lightmodes.js, src/main.js
renderChoices / runChoice / moveChoice, src/lights.js preset / restore / updateAuto / tint), built by build_nest.py.

The web has one LightModes for the three speakers; here the smart display's actor is the `Keeper` that every speaker
asks: it holds the mode, the snapshot from before it, the menu's page, rows and mark.

- Menu. While a speaker is aimed (and the mains are on) its aim line is the web's desktop choice list: "1  Prata  ◀ E",
  "2  Ljuslägen …", "3  Myslägen …" (and "4  Avsluta ljusläget" while a mode is on), then the hint. E runs the marked row,
  1-4 run a row and the wheel (the pad's D-pad down) moves the mark while the inventory is empty (the hand owns those keys
  otherwise, as the TV's wheel, build_lounge_tv.py). The pages: the modes of `light` or `cozy` (" (på nu)" on the active
  one) and "Tillbaka". Looking away from every speaker puts the menu back on its first page.
- Modes (LightModes.start / Lights.preset). The first mode snapshots every room switch (BP_LundenSwingDoor of kind
  switch: TargetOpen) and every small lamp (BP_LundenLamp: IsOn, Dusk, Auto). A mode sets the rooms at once (the switch,
  its lamps and rocker, as BP_LundenHomeKeep.RestoreThing) and the small lamps by IsOn (they fade as at dusk), and
  holds them against the dusk (`Lights.held`: Auto off, the lamp still records Dusk).
- Ending (LightModes.end / Lights.restore). What still is as the mode set it goes back to the snapshot; a small lamp
  that followed the dusk takes the dusk's state when dusk or dawn came in between; what the player switched stays.
  A power cut releases the mode (LightModes.release): the lamps stay as they are and follow the dusk again.
- Disco (#1177). The small lamps change colour every `beat` s through the palette, each `spread` colours ahead of the
  one before (LampColour and the point light); a lamp whose colour changed meanwhile is left alone. Whatever ends it puts
  the colours back. The music: `MusicAsk` 1 asks BP_LundenSonos (build_sonos.py DiscoMusic) to play the disco channel
  if it is quiet, 2 to pause it and put the channel back while it is still the disco's (no play or channel change since:
  its `Songs` count unchanged, the web's `Sonos.rev`).
"""
import unreal as u

import player_parts as pp
import pad_input
import river_fishing_input as inputs
from build_stats import cat, local, lget, lset

LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
ARR, STR = "KismetArrayLibrary:", "KismetStringLibrary:"
KIND_SWITCH = 1  # BP_LundenSwingDoor Kind (home_keep.py)
MENU_KEYS = ("One", "Two", "Three", "Four")
KEYS = len(MENU_KEYS) + 2  # the number keys, the wheel's two directions
FUNCTIONS = ("Resolve", "Snapshot", "SetRoom", "StartMode", "EndMode", "ReleaseMode", "StartDisco", "TintAll",
             "StopDisco", "DiscoTick", "ModesTick", "Rows", "MenuText", "RunRow", "MoveMark", "KeyEdge", "HasItems",
             "Reply", "MenuInput", "MenuReset", "MenuLine", "HubFlag")


def cap(text):
    return text[:1].upper() + text[1:]


def resolve_modes(contract, measurements):
    """The modes against the export: (small lamp tags, room switch ids, per mode its rooms flag and on/off mask)."""
    lm = contract["lightModes"]
    small = [l for l in measurements["lights"] if l["kind"] == "lamp" and not l.get("unit") and not l.get("patioDusk")]
    switches = [s["id"] for s in measurements["interaction"]["switches"]]
    if not small or not switches:
        raise RuntimeError("The export has no small lamps or room switches for the light modes")

    def name(l):
        return l["name"] or lm["defaultName"]

    def window(l):
        z = l["position"]["web"][2]
        return any(abs(z - f) < lm["windowReach"] for f in lm["facade"])
    masks = []
    for m in lm["modes"]:
        if m["lamps"] is True:
            on = [name(l) not in m["skip"] for l in small]
        elif m["lamps"] == "window":
            on = [window(l) for l in small]
        else:
            missing = set(m["lamps"]) - {name(l) for l in small}
            if missing:
                raise RuntimeError(f"Light mode {m['id']}: no exported lamps {sorted(missing)}")
            on = [name(l) in m["lamps"] for l in small]
        masks.append("".join("1" if x else "0" for x in on))
    return ["lamp:" + l["id"] for l in small], switches, masks


def variables(bp, cls):
    me = pp.BP.get_object_reference_type(cls)
    lamp = pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(LAMP)))
    door = pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(DOOR)))
    A = pp.array
    pp.variables(bp, {
        "Keeper": me, "Lamps": A(lamp), "Switches": A(door), "ModesReady": pp.BOOL,
        "SmallTags": A(pp.NAME), "SwitchIds": A(pp.STRING), "ModeRooms": A(pp.BOOL), "ModeMasks": A(pp.STRING),
        "ModeDisco": A(pp.BOOL), "ModeLabels": A(pp.STRING), "ModePages": A(pp.INT), "ModeSays": A(pp.STRING),
        "ModeKeys": A(pp.STRING), "DiscoColours": A(pp.VEC), "DiscoBeat": pp.REAL, "DiscoSpread": pp.INT,
        "DiscoChannel": pp.INT, "Active": pp.INT, "Page": pp.INT, "Sel": pp.INT, "RowIds": A(pp.STRING),
        "RowLabels": A(pp.STRING), "MenuKey": pp.STRING, "MenuCount": pp.INT, "MenuWords": pp.STRING,
        "BeforeRooms": A(pp.BOOL), "AppliedRooms": A(pp.BOOL), "BeforeLamps": A(pp.BOOL), "AppliedLamps": A(pp.BOOL),
        "AutoWas": A(pp.BOOL), "BeforeDusk": A(pp.REAL), "Disco": pp.BOOL, "DiscoT": pp.REAL, "DiscoStep": pp.INT,
        "ColoursBefore": A(pp.VEC), "ColoursSet": A(pp.VEC), "MusicAsk": pp.INT, "MusicOurs": pp.BOOL,
        "MusicWas": pp.INT, "MusicSongs": pp.INT, "KeyHeld": A(pp.BOOL), "WasAimed": pp.BOOL})
    for name in ("Keeper", "Lamps", "Switches", "ModesReady", "Active", "Page", "Sel", "RowIds", "RowLabels", "MenuWords",
                 "Disco", "DiscoStep", "ColoursBefore", "MusicAsk", "MusicOurs", "MusicWas", "MusicSongs", "DiscoChannel",
                 "AutoWas", "SmallTags", "ModeMasks"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # (the PIE test reads them)


def defaults(default, contract, tags, switches, masks, srgb_vec):
    lm = contract["lightModes"]
    modes = lm["modes"]
    pages = {"light": 1, "cozy": 2}
    values = {"SmallTags": [u.Name(t) for t in tags], "SwitchIds": switches, "ModeRooms": [m["rooms"] for m in modes],
              "ModeMasks": masks, "ModeDisco": [m["disco"] for m in modes], "ModeLabels": [cap(m["label"]) for m in modes],
              "ModePages": [pages[m["page"]] for m in modes], "ModeSays": [m["say"] for m in modes],
              "ModeKeys": ["mode-" + m["id"] for m in modes],
              "DiscoColours": [srgb_vec(c) for c in lm["disco"]["colors"]], "DiscoBeat": float(lm["disco"]["beat"]),
              "DiscoSpread": int(lm["disco"]["spread"]), "DiscoChannel": int(lm["disco"]["channelIndex"]),
              "Active": -1, "KeyHeld": [False] * KEYS}
    for name, value in values.items():
        default.set_editor_property(name, value)


def merge(g, *execs):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


def array_set(g, name, index, item):
    g.run(ARR + "Array_Set", TargetArray=g.get(name), Index=index, Item=item, bSizeToFit=True)


def lamp_colour(g, L, lamp, colour):
    """The lamp's LampColour and its point light's colour now (the lamp reapplies LampColour on its own updates)."""
    g.set("LampColour", colour, L, lamp)
    g.run("LightComponent:SetLightColor", target=g.get("Light", L, lamp),
          NewLightColor=g.op("Conv_VectorToLinearColor", InVec=colour), bSRGB=True)


def build(bp, me, c):
    """The graphs (after build_nest.py's own: Press, Hush and the timers exist)."""
    L, D = pp.class_path(LAMP), pp.class_path(DOOR)
    lamp_cls, door_cls = u.load_class(None, L), u.load_class(None, D)
    lm = c["lightModes"]
    words = lm["menu"]

    # Resolve(): the small lamps by their tags and the room switches by their ids, once all are there
    g, _ = pp.function(bp, "Resolve")
    g.run(ARR + "Array_Clear", TargetArray=g.get("Lamps"))
    g.run(ARR + "Array_Clear", TargetArray=g.get("Switches"))
    tag, _, done = g.loop(g.get("SmallTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", Tag=tag, result="OutActors")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARR + "Array_Length", TargetArray=found), B=0))
    lamp = g.cast(g.item(found, 0), ["CastToActor"], u.Actor.static_class(), lamp_cls)
    g.run(ARR + "Array_Add", TargetArray=g.get("Lamps"), NewItem=lamp)
    g = g.fork(done, 600)
    doors = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=D, result="OutActors")
    thing, _, done = g.loop(doors)
    typed = g.cast(thing, ["CastToActor"], u.Actor.static_class(), door_cls)
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("Kind", D, typed), B=KIND_SWITCH),
                  B=g.pure(ARR + "Array_Contains", TargetArray=g.get("SwitchIds"), ItemToFind=g.get("Id", D, typed))))
    g.run(ARR + "Array_Add", TargetArray=g.get("Switches"), NewItem=typed)
    g = g.fork(done, 1200)
    same = lambda a, b: g.op("EqualEqual_IntInt", A=g.pure(ARR + "Array_Length", TargetArray=g.get(a)),  # noqa: E731
                             B=g.pure(ARR + "Array_Length", TargetArray=g.get(b)))
    g.set("ModesReady", g.op("BooleanAND", A=same("Lamps", "SmallTags"), B=same("Switches", "SwitchIds")))

    # Snapshot(): Lights.snapshot (rooms, small lamps, the dusk) and each lamp's Auto (held from now on)
    g, _ = pp.function(bp, "Snapshot")
    for name in ("BeforeRooms", "BeforeLamps", "BeforeDusk", "AutoWas"):
        g.run(ARR + "Array_Clear", TargetArray=g.get(name))
    thing, _, done = g.loop(g.get("Switches"))
    g.run(ARR + "Array_Add", TargetArray=g.get("BeforeRooms"), NewItem=g.get("TargetOpen", D, thing))
    g = g.fork(done, 500)
    lamp, _, done = g.loop(g.get("Lamps"))
    for name, var in (("BeforeLamps", "IsOn"), ("BeforeDusk", "Dusk"), ("AutoWas", "Auto")):
        g.run(ARR + "Array_Add", TargetArray=g.get(name), NewItem=g.get(var, L, lamp))

    # SetRoom(Index, On): a room switch, its lamps and its rocker at once (BP_LundenHomeKeep.RestoreThing)
    g, p = pp.function(bp, "SetRoom", [("Index", pp.INT), ("On", pp.BOOL)])
    thing = g.item(g.get("Switches"), p["Index"])
    g.branch(g.op("NotEqual_BoolBool", A=p["On"], B=g.get("TargetOpen", D, thing)))
    g.set("TargetOpen", p["On"], D, thing)
    g.set("Wanted", p["On"], D, thing)
    tag, _, done = g.loop(g.get("LampTags", D, thing))
    each, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", Tag=tag, result="OutActors"))
    lamp = g.cast(each, ["CastToActor"], u.Actor.static_class(), lamp_cls)
    off = g.fork(g.branch(p["On"]), g.y + 300)
    g.run(L + ":TurnOn", target=lamp)
    off.run(L + ":TurnOff", target=lamp)
    r = g.fork(done, g.y + 700)
    rocker = r.get("SwitchRocker", D, thing)
    r.branch(inputs.valid(r, rocker))
    r.run("Actor:K2_SetActorRotation", target=rocker, bTeleportPhysics=True,
          NewRotation=r.op("SelectRotator", A=r.get("RockerOn", D, thing), B=r.get("RockerOff", D, thing), bPickA=p["On"]))

    # StopDisco(Music): the colours back (not on a lamp recoloured meanwhile); Music: ask the music back as it was
    g, p = pp.function(bp, "StopDisco", [("Music", pp.BOOL)])
    g.branch(g.get("Disco"))
    g.set("Disco", False)
    lamp, j, done = g.loop(g.get("Lamps"))
    g.branch(g.op("EqualEqual_VectorVector", A=g.get("LampColour", L, lamp), B=g.item(g.get("ColoursSet"), j),
                  ErrorTolerance=0.0001))
    lamp_colour(g, L, lamp, g.item(g.get("ColoursBefore"), j))
    g = g.fork(done, 600)
    keep = g.fork(g.branch(p["Music"]), 900)
    g.set("MusicAsk", 2)
    keep.branch(keep.op("NotEqual_IntInt", A=keep.get("MusicAsk"), B=1))
    keep.set("MusicOurs", False)  # (a power cut: the music is left alone and no longer ours)

    # TintAll(): every small lamp its colour of this beat (LightModes.tintAll)
    g, _ = pp.function(bp, "TintAll")
    lamp, j, _ = g.loop(g.get("Lamps"))
    g.branch(g.op("EqualEqual_VectorVector", A=g.get("LampColour", L, lamp), B=g.item(g.get("ColoursSet"), j),
                  ErrorTolerance=0.0001))
    n = g.pure(ARR + "Array_Length", TargetArray=g.get("DiscoColours"))
    pick = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("DiscoStep"), B=g.op("Multiply_IntInt", A=j, B=g.get("DiscoSpread"))),
                B=n)
    local(g, "Colour", pp.VEC)
    lset(g, "Colour", g.item(g.get("DiscoColours"), pick))
    lamp_colour(g, L, lamp, lget(g, "Colour"))
    array_set(g, "ColoursSet", j, lget(g, "Colour"))

    # StartDisco(): the colours now and the music asked for (LightModes.startDisco)
    g, _ = pp.function(bp, "StartDisco")
    for name in ("ColoursBefore", "ColoursSet"):
        g.run(ARR + "Array_Clear", TargetArray=g.get(name))
    lamp, _, done = g.loop(g.get("Lamps"))
    for name in ("ColoursBefore", "ColoursSet"):
        g.run(ARR + "Array_Add", TargetArray=g.get(name), NewItem=g.get("LampColour", L, lamp))
    g = g.fork(done, 500)
    g.set("Disco", True)
    g.set("DiscoT", 0.0)
    g.set("DiscoStep", 0)
    g.set("MusicAsk", 1)
    g.run(me + "TintAll")

    # DiscoTick(Dt): the next colours on the beat (LightModes.update)
    g, p = pp.function(bp, "DiscoTick", [("Dt", pp.REAL)])
    g.branch(g.get("Disco"))
    g.set("DiscoT", g.op("Add_DoubleDouble", A=g.get("DiscoT"), B=p["Dt"]))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("DiscoT"), B=g.get("DiscoBeat")))
    g.set("DiscoT", g.op("Percent_FloatFloat", A=g.get("DiscoT"), B=g.get("DiscoBeat")))
    g.set("DiscoStep", g.op("Add_IntInt", A=g.get("DiscoStep"), B=1))
    g.run(me + "TintAll")

    # ReleaseMode(): let go without putting anything back but the disco's colours (LightModes.release)
    g, _ = pp.function(bp, "ReleaseMode")
    g.run(me + "StopDisco", Music=False)
    none = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Active"), B=0))
    lamp, j, done = g.loop(g.get("Lamps"))
    g.branch(g.op("Less_IntInt", A=j, B=g.pure(ARR + "Array_Length", TargetArray=g.get("AutoWas"))))
    g.set("Auto", g.item(g.get("AutoWas"), j), L, lamp)
    t = g.fork(done, 600)
    merge(t, none)
    t.set("Active", -1)
    t.set("Page", 0)

    # StartMode(Index): LightModes.start
    g, p = pp.function(bp, "StartMode", [("Index", pp.INT)])
    g.branch(g.get("ModesReady"))
    g.run(me + "StopDisco", Music=True)
    first = g.fork(g.branch(g.op("Less_IntInt", A=g.get("Active"), B=0)), g.y + 300)
    g.run(me + "Snapshot")
    merge(g, first.exec)
    rooms = g.item(g.get("ModeRooms"), p["Index"])
    _, i, done = g.loop(g.get("Switches"))
    g.run(me + "SetRoom", Index=i, On=rooms)
    array_set(g, "AppliedRooms", i, g.item(g.get("ModeRooms"), p["Index"]))
    g = g.fork(done, 600)
    lamp, j, done = g.loop(g.get("Lamps"))
    on = g.pure(STR + "EqualEqual_StrStr", A=g.pure(STR + "GetSubstring", SourceString=g.item(g.get("ModeMasks"), p["Index"]),
                                                     StartIndex=j, Length=1), B="1")
    local(g, "On", pp.BOOL)
    lset(g, "On", on)
    g.set("IsOn", lget(g, "On"), L, lamp)
    g.set("Auto", False, L, lamp)
    array_set(g, "AppliedLamps", j, lget(g, "On"))
    g = g.fork(done, 1200)
    g.set("Active", p["Index"])
    g.branch(g.item(g.get("ModeDisco"), p["Index"]))
    g.run(me + "StartDisco")

    # EndMode() -> Ended: LightModes.end / Lights.restore
    g, _ = pp.function(bp, "EndMode", [], [("Ended", pp.BOOL)])
    idle = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Active"), B=0))
    g.fork(idle, 300).ret(Ended=False)
    g.run(me + "StopDisco", Music=True)
    thing, i, done = g.loop(g.get("Switches"))
    now = g.get("TargetOpen", D, thing)
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_BoolBool", A=now, B=g.item(g.get("AppliedRooms"), i)),
                  B=g.op("NotEqual_BoolBool", A=g.get("TargetOpen", D, thing), B=g.item(g.get("BeforeRooms"), i))))
    g.run(me + "SetRoom", Index=i, On=g.item(g.get("BeforeRooms"), i))
    g = g.fork(done, 700)
    lamp, j, done = g.loop(g.get("Lamps"))
    g.branch(g.op("EqualEqual_BoolBool", A=g.get("IsOn", L, lamp), B=g.item(g.get("AppliedLamps"), j)))
    dusk = g.get("Dusk", L, lamp)
    moved = g.op("Greater_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=dusk, B=g.item(g.get("BeforeDusk"), j))),
                 B=0.25)
    flip = g.op("BooleanAND", A=g.item(g.get("AutoWas"), j), B=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble",
                                                                                           A=g.get("Dusk", L, lamp), B=0.0), B=moved))
    dark = g.op("Greater_DoubleDouble", A=g.get("Dusk", L, lamp), B=0.5)
    want = g.op("BooleanOR", A=g.op("BooleanAND", A=flip, B=dark),
                B=g.op("BooleanAND", A=g.op("Not_PreBool", A=flip), B=g.item(g.get("BeforeLamps"), j)))
    g.set("IsOn", want, L, lamp)
    g = g.fork(done, 1300)
    g.run(me + "ReleaseMode")
    g.ret(Ended=True)

    # ModesTick(Dt, Powered): the keeper's frame: find the lamps, a power cut lets go, the disco's beat
    g, p = pp.function(bp, "ModesTick", [("Dt", pp.REAL), ("Powered", pp.BOOL)])
    ready = g.fork(g.branch(g.op("Not_PreBool", A=g.get("ModesReady"))), g.y + 300)
    g.run(me + "Resolve")
    merge(g, ready.exec)
    cut = g.fork(g.branch(g.op("BooleanAND", A=g.op("Not_PreBool", A=p["Powered"]),
                                B=g.op("GreaterEqual_IntInt", A=g.get("Active"), B=0))), g.y + 300)
    g.run(me + "ReleaseMode")
    merge(g, cut.exec)
    g.run(me + "DiscoTick", Dt=p["Dt"])

    # Rows(): the menu's rows for the page shown (LightModes.rows)
    g, _ = pp.function(bp, "Rows")
    g.run(ARR + "Array_Clear", TargetArray=g.get("RowIds"))
    g.run(ARR + "Array_Clear", TargetArray=g.get("RowLabels"))

    def add(chain, ident, label):
        chain.run(ARR + "Array_Add", TargetArray=chain.get("RowIds"), NewItem=ident)
        chain.run(ARR + "Array_Add", TargetArray=chain.get("RowLabels"), NewItem=label)
    page = g.fork(g.branch(g.op("EqualEqual_IntInt", A=g.get("Page"), B=0)), g.y + 900)
    for ident, key in (("talk", "talk"), ("light", "light"), ("cozy", "cozy")):
        add(g, ident, cap(words[key]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Active"), B=0))
    add(g, "end", cap(words["end"]))
    mode_page, i, done = page.loop(page.get("ModePages"))
    page.branch(page.op("EqualEqual_IntInt", A=mode_page, B=page.get("Page")))
    label = cat(page, page.item(page.get("ModeLabels"), i),
                page.op("SelectString", A=words["on"], B="", bPickA=page.op("EqualEqual_IntInt", A=i, B=page.get("Active"))))
    add(page, page.pure(STR + "Conv_IntToString", InInt=i), label)
    back = page.fork(done, page.y + 300)
    add(back, "back", cap(words["back"]))

    # MenuText(): main.js showChoices / renderChoices: the mark kept while the rows' count stays, the desktop lines
    g, _ = pp.function(bp, "MenuText")
    g.run(me + "Rows")
    n = g.pure(ARR + "Array_Length", TargetArray=g.get("RowIds"))
    key = g.pure(STR + "JoinStringArray", SourceArray=g.get("RowLabels"), Separator="|")
    kept = g.fork(g.branch(g.pure(STR + "NotEqual_StrStr", A=key, B=g.get("MenuKey"))), g.y + 300)
    g.set("Sel", g.op("SelectInt", A=g.get("Sel"), B=0, bPickA=g.op("EqualEqual_IntInt", A=g.get("MenuCount"), B=n)))
    g.set("MenuKey", g.pure(STR + "JoinStringArray", SourceArray=g.get("RowLabels"), Separator="|"))
    g.set("MenuCount", g.pure(ARR + "Array_Length", TargetArray=g.get("RowIds")))
    merge(g, kept.exec)
    g.set("MenuWords", "")
    label, i, done = g.loop(g.get("RowLabels"))
    marked = g.op("SelectString", A=cat(g, lm["mark"], pad_input.words(g, me, "E", "X")), B="",
                  bPickA=g.op("EqualEqual_IntInt", A=i, B=g.get("Sel")))
    g.set("MenuWords", cat(g, g.get("MenuWords"), g.pure(STR + "Conv_IntToString", InInt=g.op("Add_IntInt", A=i, B=1)),
                           "  ", label, marked, "\n"))
    t = g.fork(done, 700)
    t.set("MenuWords", cat(t, t.get("MenuWords"), pad_input.words(t, me, "E", "X"), " ", lm["hint"][0],
                           t.pure(STR + "Conv_IntToString", InInt=t.get("MenuCount")), lm["hint"][1]))

    # (another actor of this class is read through these: a variable get with an own-class owner has no target pin)
    g, _ = pp.function(bp, "MenuReset")
    g.set("Page", 0)
    g, _ = pp.function(bp, "MenuLine", [], [("Words", pp.STRING)])
    g.ret(Words=g.get("MenuWords"))
    g, _ = pp.function(bp, "HubFlag", [], [("Hub", pp.BOOL)])
    g.ret(Hub=g.get("IsHub"))

    # RunRow(Index; -1: the marked row) -> Action (0 nothing, 1 talk: Press, 2 say Text with Key: Reply), main.js runChoice on the keeper
    g, p = pp.function(bp, "RunRow", [("Index", pp.INT)], [("Action", pp.INT), ("Text", pp.STRING), ("Key", pp.STRING)])
    g.branch(g.op("Less_IntInt", A=p["Index"], B=g.pure(ARR + "Array_Length", TargetArray=g.get("RowIds"))))
    local(g, "Id", pp.STRING)
    lset(g, "Id", g.item(g.get("RowIds"), g.op("SelectInt", A=g.get("Sel"), B=p["Index"],
                                                bPickA=g.op("Less_IntInt", A=p["Index"], B=0))))
    g.set("MenuKey", "")
    is_ = lambda chain, s: chain.pure(STR + "EqualEqual_StrStr", A=lget(chain, "Id"), B=s)  # noqa: E731
    rest = g.fork(g.branch(is_(g, "talk")), g.y + 300)
    g.ret(Action=1, Text="", Key="")
    g = rest
    for ident, value in (("light", 1), ("cozy", 2), ("back", 0)):
        nxt = g.fork(g.branch(is_(g, ident)), g.y + 300)
        g.set("Page", value)
        g.ret(Action=0, Text="", Key="")
        g = nxt
    nxt = g.fork(g.branch(is_(g, "end")), g.y + 300)
    g.pure(me + "EndMode", result="Ended")
    g.ret(Action=2, Text=lm["ended"], Key="mode-end")
    g = nxt
    local(g, "Mode", pp.INT)
    lset(g, "Mode", g.pure(STR + "Conv_StringToInt", InString=lget(g, "Id")))
    g.run(me + "StartMode", Index=lget(g, "Mode"))
    g.set("Page", 0)
    g.ret(Action=2, Text=g.item(g.get("ModeSays"), lget(g, "Mode")), Key=g.item(g.get("ModeKeys"), lget(g, "Mode")))

    # MoveMark(Step): main.js moveChoice
    g, p = pp.function(bp, "MoveMark", [("Step", pp.INT)])
    n = g.pure(ARR + "Array_Length", TargetArray=g.get("RowIds"))
    g.branch(g.op("Greater_IntInt", A=n, B=0))
    g.set("Sel", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("Sel"), B=p["Step"]), B=n), B=n))

    # Reply(Text, Key): Nests.reply on this speaker: the others fall silent, the chime, then the words
    g, p = pp.function(bp, "Reply", [("Text", pp.STRING), ("Key", pp.STRING)])
    others = g.pure("GameplayStatics:GetAllActorsOfClass", ActorClass=me[:-1], result="OutActors")
    other, _, done = g.loop(others)
    typed = g.cast(other, ["CastToActor"], u.Actor.static_class(), bp.generated_class())
    g.run(me + "Hush", target=typed)
    g = g.fork(done, 700)
    g.set("Last", p["Key"])
    g.set("Answer", p["Text"])
    g.set("Kind", 0)
    g.set("Force", "")
    g.set("ChimeT", float(c["chime"]))
    g.set("TalkT", 0.0)
    import room_audio
    g.run(room_audio.PLAY, Sound=g.item(g.get("Waves"), 0), Location=g.get("FaceAt"))

    # KeyEdge(Index, Down) -> Pulse: one row key or wheel notch, once until it is let go
    g, p = pp.function(bp, "KeyEdge", [("Index", pp.INT), ("Down", pp.BOOL)], [("Pulse", pp.BOOL)])
    local(g, "Rising", pp.BOOL)
    lset(g, "Rising", g.op("BooleanAND", A=p["Down"], B=g.op("Not_PreBool", A=g.item(g.get("KeyHeld"), p["Index"]))))
    array_set(g, "KeyHeld", p["Index"], p["Down"])
    g.ret(Pulse=lget(g, "Rising"))

    # HasItems() -> Items: something in the inventory (the hand keeps the number keys and the wheel then)
    g, _ = pp.function(bp, "HasItems", [], [("Items", pp.BOOL)])
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    none = g.branch(inputs.valid(g, found))
    hand = pp.cast_component(g, found, HAND)
    item, _, done = g.loop(g.get("SlotItems", pp.class_path(HAND), hand))
    g.branch(g.op("GreaterEqual_IntInt", A=item, B=0))
    g.ret(Items=True)
    tail = g.fork(done, 500)
    merge(tail, none)
    tail.ret(Items=False)


COUNTER = [0]


def run_action(g, me, keeper, index):
    """RunRow on the keeper, then this speaker talks (Press) or replies."""
    row = g.node_of(me + "RunRow", target=keeper, Index=index)
    COUNTER[0] += 1
    name = f"Act{COUNTER[0]}"
    local(g, name, pp.INT)
    lset(g, name, pp.out(row, "Action"))
    local(g, name + "Text", pp.STRING)
    lset(g, name + "Text", pp.out(row, "Text"))
    local(g, name + "Key", pp.STRING)
    lset(g, name + "Key", pp.out(row, "Key"))
    other = g.fork(g.branch(g.op("EqualEqual_IntInt", A=lget(g, name), B=1)), g.y + 250)
    g.run(me + "Press")
    other.branch(other.op("EqualEqual_IntInt", A=lget(other, name), B=2))
    other.run(me + "Reply", Text=lget(other, name + "Text"), Key=lget(other, name + "Key"))


def picture_menu(bp, me):
    """MenuInput(Pressed): the aimed speaker's rows, E and the keys (called from Picture while Aimed)."""
    g, p = pp.function(bp, "MenuInput", [("Pressed", pp.BOOL)])
    keeper = g.get("Keeper")
    g.branch(inputs.valid(g, keeper))
    g.set("WasAimed", True)
    g.run(me + "MenuText", target=keeper)
    # E: the marked row
    e = g.fork(g.branch(p["Pressed"]), g.y + 1400)
    run_action(g, me, g.get("Keeper"), -1)
    g = e  # (no E: the keys, while the hand is empty)
    g.branch(g.op("Not_PreBool", A=g.pure(me + "HasItems", result="Items")))
    pc = inputs.controller(g)
    for i, key in enumerate(MENU_KEYS):
        down = g.pure("PlayerController:IsInputKeyDown", target=pc, Key=key)
        pulse = pp.out(g.node_of(me + "KeyEdge", Index=i, Down=down), "Pulse")
        name = f"Pulse{i}"
        local(g, name, pp.BOOL)
        lset(g, name, pulse)
        skip = g.branch(lget(g, name))
        run_action(g, me, g.get("Keeper"), i)
        g = g.fork(skip, g.y + 900)
    for k, (step, keys) in enumerate(((-1, ("MouseScrollUp",)), (1, ("MouseScrollDown", pad_input.PAD["MouseScrollUp"])))):
        down = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=keys[0])
        for extra in keys[1:]:
            down = g.op("BooleanOR", A=down, B=g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=extra))
        pulse = pp.out(g.node_of(me + "KeyEdge", Index=len(MENU_KEYS) + k, Down=down), "Pulse")
        name = f"Wheel{k}"
        local(g, name, pp.BOOL)
        lset(g, name, pulse)
        skip = g.branch(lget(g, name))
        g.run(me + "MoveMark", target=g.get("Keeper"), Step=step)
        g = g.fork(skip, g.y + 600)
