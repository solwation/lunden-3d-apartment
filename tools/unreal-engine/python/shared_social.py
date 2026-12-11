"""#2672: another player's choice menu, the fixed-line conversations and the hug, on BPC_LundenSharedRoom.

The web (src/main.js showChoices / runChoice, src/ghosts.js choices, src/conversation.js rows) shows a list under the
crosshair while the view rests on another player within HOLD.reach: E (or a click) runs the marked row, 1-n pick a row,
the wheel moves the mark, Backspace goes back a page. The pages:
- main: "prata med <name>", "krama <name>" (too far: "gå närmare");
- talk: "hälsa på <name>", "konversera" (an old room: why not), "svara" while their line to us may be answered, "tillbaka";
- conversation: "flörta", "kallprata", "skämta", "säg hejdå" (each with Conversation.reason's words when it cannot go), "tillbaka".
The Sarah/Olof kiss row is not offered (#2672 leaves the kiss to the web).

- RefreshPlayerMenu (a 0.1 s timer) finds the player under the view (the hand's own view ray: BP_LundenPeer's Pick
  box), builds the rows and writes them into WBP_LundenPlayerChoices under the crosshair; ReadMenuKeys (called by
  BPC_LundenHand's tick before its inventory keys) takes 1-5, the wheel (and the pad's D-pad down) and Backspace while
  the menu shows; RunChoice(Index) is E (peer_hand.py).
- Conversations (src/conversation.js): SendConversation asks the launcher for `cv to kind` / `cv to reply ref`, at most
  one waiting for the room's receipt (CONVERSATION.pendingMs) and one every everyMs, within CONVERSATION.range of the
  other player. ReadConversation shows each line the room passes (`cv from to id kind ttl ref`) in the chat and the
  speaker's mouth; a line to us may be answered for its ttl. ReadConversationGone: the room's `cvx ref`.
- The hug (src/ghosts.js greet 'hug' / startHug): SendHug asks the room (HUG.phrase, within HUG.range), the effects
  follow only the room's receipt (ReadHug: `hug from to id`, once per id, both players within HUG.serverRange): both
  figures embrace (BPC_LundenNetworkPeers.HugPeer) and the hugger says HUG.line.
Values: tools/unreal-engine/avatar-social.json.
"""
import unreal as u

import player_parts as pp
import build_network as net
from build_network_peers import local_value, string_eq, split, S, A, STRINGS

PEER = "/Game/Lunden/Network/BP_LundenPeer"
WIDGET = "/Game/Lunden/Network/Shared/WBP_LundenPlayerChoices"
HUD = "/Game/Lunden/UI/WBP_LundenHud"
CONTROLS = "/Game/Lunden/UI/BPC_LundenUI"
UI = "/Script/UMG."
K = "KismetSystemLibrary:"
WORDS = pp.BP.get_map_type(pp.STRING, pp.STRING)
FUNCTIONS = ("Word", "OwnFeet", "FocusPeer", "ConvReason", "UpdateConversation", "AddRow", "MenuRows", "FirstOpenRow",
             "RenderMenu", "MountChoices", "HideMenu", "RefreshPlayerMenu", "SendHug", "SendConversation", "ChoiceBack",
             "RunChoice", "MoveChoice", "ReadMenuKeys", "ReadConversation", "ReadConversationGone", "ReadHug")
MENU_KEYS = ("One", "Two", "Three", "Four", "Five")
WHEEL = (("MouseScrollUp", -1), ("MouseScrollDown", 1), ("Gamepad_DPad_Down", 1))  # (pad_input.PAD: a wheel notch)
VARIABLES = {
    "MenuOpen": pp.BOOL, "MenuTarget": pp.STRING, "MenuName": pp.STRING, "MenuPage": pp.INT, "MenuSel": pp.INT,
    "MenuIds": STRINGS, "MenuLabels": STRINGS, "MenuReasons": STRINGS, "MenuShown": pp.STRING,
    "ChoiceWidget": pp.BP.get_object_reference_type(u.UserWidget.static_class()),
    "ChoiceText": pp.BP.get_object_reference_type(u.TextBlock.static_class()),
    "MenuReach": pp.REAL, "HugRange": pp.REAL, "HugServerRange": pp.REAL, "HugLine": pp.STRING, "HugPhrase": pp.INT,
    "ConvVersionWanted": pp.INT, "ConvRange": pp.REAL, "ConvEvery": pp.REAL, "ConvReplyTime": pp.REAL, "ConvPendingTime": pp.REAL,
    "MenuWords": WORDS, "ConvKinds": STRINGS, "ConvLabels": WORDS, "ConvLines": WORDS,
    "ConvVersion": pp.INT, "ConvPending": pp.BOOL, "ConvPendingUntil": pp.REAL, "ConvPendingRef": pp.STRING, "ConvLast": pp.REAL,
    "IncomingFrom": pp.STRING, "IncomingId": pp.STRING, "IncomingKind": pp.STRING, "IncomingUntil": pp.REAL,
    "ConvSeen": STRINGS, "HugSeen": STRINGS,
}
RECEIPTS = 64  # CONVERSATION.receipts (the kiss/hug receipts keep KISS.receipts 256 on the web; 64 is plenty here)


def defaults(social):
    m, c, h = social["menu"], social["conversation"], social["hug"]
    return {"MenuReach": m["reach"] * 100.0, "HugRange": h["range"] * 100.0, "HugServerRange": h["serverRange"] * 100.0,
            "HugLine": h["line"], "HugPhrase": int(h["phrase"]), "ConvVersionWanted": int(c["version"]),
            "ConvRange": c["range"] * 100.0, "ConvEvery": float(c["every"]), "ConvReplyTime": float(c["reply"]),
            "ConvPendingTime": float(c["pending"]),
            "MenuWords": {**m["labels"], **{"reason-" + k: v for k, v in m["reasons"].items()},
                          **{"notice-" + k: v for k, v in m["notices"].items()}},
            "ConvKinds": list(c["kinds"]), "ConvLabels": dict(c["labels"]), "ConvLines": dict(c["lines"]),
            "ConvLast": -1.0e6, "MenuSel": -1}


def side(g, y):
    """A side chain from a Sequence (its first output); `g` goes on from the second."""
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out=None)
    g.exec = pp.out(seq, "then_1")
    return g.fork(pp.out(seq, "then_0"), y)


def now(g):
    return g.pure("GameplayStatics:GetTimeSeconds")


def word(g, me, key):
    return g.pure(me + "Word", Key=key, result="Text")


def peers(g):
    return net.component(g, g.pure("ActorComponent:GetOwner"), net.PEERS)


def build_widget():
    """WBP_LundenPlayerChoices: one text block under the crosshair (the web's #choices list)."""
    if pp.ASSETS.does_asset_exist(WIDGET):
        return pp.ASSETS.load_asset(WIDGET)
    folder, name = WIDGET.rsplit("/", 1)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory())

    def add(cls, key, parent):
        obj = u.EditorUtilityLibrary.add_source_widget(bp, cls, key, parent)
        if not obj:
            raise RuntimeError("Could not create choice widget " + key)
        return obj

    frame = add(u.Border, "Frame", "")
    frame.set_editor_property("brush_color", u.LinearColor(.015, .027, .04, .72))
    frame.set_editor_property("padding", u.Margin(10, 6, 10, 6))
    holder = add(u.InvalidationBox, "RowsBox", "Frame")  # (a text block is no Blueprint variable in stock UMG; its box is)
    holder.set_editor_property("can_cache", False)
    rows = add(u.TextBlock, "Rows", "RowsBox")
    rows.set_text(u.Text(""))
    font = rows.get_editor_property("font")
    font.set_editor_property("size", 15)
    rows.set_editor_property("font", font)
    pp.BP.compile_blueprint(bp)
    return bp


def build(bp, me):
    # Word(Key) -> Text: the web's words (avatar-social.json menu)
    g, p = pp.function(bp, "Word", [("Key", pp.STRING)], [("Text", pp.STRING)], pure=True)
    found = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("MenuWords"), Key=p["Key"])
    g.ret(Text=pp.out(found, "Value"))

    # OwnFeet() -> Feet: where we stand (the pawn's feet, as the presence frame says)
    g, _ = pp.function(bp, "OwnFeet", outputs=[("Feet", pp.VEC)])
    pawn = pp.owner_character(g)
    g.ret(Feet=g.pure("Pawn:GetNavAgentLocation", target=pawn))

    # FocusPeer() -> Id, Name, Feet, Found: the other player under the view within HOLD.reach
    g, _ = pp.function(bp, "FocusPeer", outputs=[("Id", pp.STRING), ("Name", pp.STRING), ("Found", pp.BOOL)])
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    nothing = g.branch(g.pure(K + "IsValid", Object=cam))
    g.fork(nothing, g.y + 300).ret(Id="", Name="", Found=False)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=cam)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    far = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=ahead, B=g.get("MenuReach")))
    trace = g.node_of(K + "LineTraceSingle", Start=eye, End=far, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    actor = pp.out(hit, "HitActor")
    peer_class = u.load_class(None, pp.class_path(PEER))
    is_peer = g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=actor), ParentClass=peer_class.get_path_name())
    other = g.branch(g.op("BooleanAND", A=g.pure(K + "IsValid", Object=actor), B=is_peer))
    g.fork(other, g.y + 500).ret(Id="", Name="", Found=False)
    typed = g.cast(actor, ["CastToActor"], u.Actor.static_class(), peer_class)
    name = g.get("DisplayName", pp.class_path(PEER), typed)
    g.ret(Id=g.get("PeerId", pp.class_path(PEER), typed), Name=g.op("SelectString", A="Anonym", B=name, bPickA=net.empty(g, name)),
          Found=True)

    # ConvReason(Id) -> Reason: src/conversation.js reason (empty: it may go)
    g, p = pp.function(bp, "ConvReason", [("Id", pp.STRING)], [("Reason", pp.STRING)])
    old = g.branch(g.op("EqualEqual_IntInt", A=g.get("ConvVersion"), B=g.get("ConvVersionWanted")))
    (lambda h: h.ret(Reason=word(h, me, "reason-server")))(g.fork(old, g.y + 300))
    feet = g.node_of(pp.class_path(net.PEERS) + ":PeerFeet", peers(g), Id=p["Id"])
    own = g.pure(me + "OwnFeet", result="Feet")
    near = g.op("BooleanAND", A=pp.out(feet, "Found"),
                B=g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=own, V2=pp.out(feet, "Feet")), B=g.get("ConvRange")))
    far_ = g.branch(near)
    (lambda h: h.ret(Reason=word(h, me, "reason-armed")))(g.fork(far_, g.y + 500))
    waiting = g.branch(g.op("Not_PreBool", A=g.get("ConvPending")))
    (lambda h: h.ret(Reason=word(h, me, "reason-pending")))(g.fork(waiting, g.y + 700))
    soon = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now(g), B=g.get("ConvLast")), B=g.get("ConvEvery")))
    (lambda h: h.ret(Reason=word(h, me, "reason-soon")))(g.fork(soon, g.y + 900))
    g.ret(Reason="")

    # UpdateConversation(): the receipt that never came (Conversation.update), the answerable line running out
    g, _ = pp.function(bp, "UpdateConversation")
    r = side(g, 300)
    r.branch(r.op("BooleanAND", A=r.get("ConvPending"), B=r.op("GreaterEqual_DoubleDouble", A=now(r), B=r.get("ConvPendingUntil"))))
    r.set("ConvPending", False)
    r.set("ChatNotice", word(r, me, "notice-unconfirmed"))
    r.set("NoticeAt", r.pure("GameplayStatics:GetRealTimeSeconds"))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("IncomingUntil")))
    g.set("IncomingId", "")
    g.set("IncomingFrom", "")

    # AddRow(Id, Label, Reason)
    g, p = pp.function(bp, "AddRow", [("Id", pp.STRING), ("Label", pp.STRING), ("Reason", pp.STRING)])
    for name, pin in (("MenuIds", "Id"), ("MenuLabels", "Label"), ("MenuReasons", "Reason")):
        g.run(A + "Array_Add", TargetArray=g.get(name), NewItem=p[pin])

    # MenuRows(): the current page's rows for MenuTarget
    g, _ = pp.function(bp, "MenuRows")
    for name in ("MenuIds", "MenuLabels", "MenuReasons"):
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    target, who = g.get("MenuTarget"), g.get("MenuName")
    page = g.get("MenuPage")
    not_main = g.branch(g.op("EqualEqual_IntInt", A=page, B=0))
    g.run(me + "AddRow", Id="talk", Label=net.join(g, [word(g, me, "talk"), " ", who]), Reason="")
    feet = g.node_of(pp.class_path(net.PEERS) + ":PeerFeet", peers(g), Id=target)
    close = g.op("BooleanAND", A=pp.out(feet, "Found"),
                 B=g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure(me + "OwnFeet", result="Feet"), V2=pp.out(feet, "Feet")),
                        B=g.get("HugRange")))
    g.run(me + "AddRow", Id="hug", Label=net.join(g, [word(g, me, "hug"), " ", who]),
          Reason=g.op("SelectString", A="", B=word(g, me, "reason-near"), bPickA=close))
    t = g.fork(not_main, g.y + 600)
    not_talk = t.branch(t.op("EqualEqual_IntInt", A=t.get("MenuPage"), B=1))
    t.run(me + "AddRow", Id="greet", Label=net.join(t, [word(t, me, "greet"), " ", t.get("MenuName")]), Reason="")
    capable = t.op("EqualEqual_IntInt", A=t.get("ConvVersion"), B=t.get("ConvVersionWanted"))
    t.run(me + "AddRow", Id="conversation", Label=word(t, me, "conversation"),
          Reason=t.op("SelectString", A="", B=word(t, me, "reason-server"), bPickA=capable))
    r = side(t, t.y + 300)
    answerable = r.op("BooleanAND", A=string_eq(r, r.get("IncomingFrom"), r.get("MenuTarget")),
                      B=r.op("Less_DoubleDouble", A=now(r), B=r.get("IncomingUntil")))
    r.branch(r.op("BooleanAND", A=answerable, B=r.op("Not_PreBool", A=net.empty(r, r.get("IncomingId")))))
    r.run(me + "AddRow", Id="reply", Label=word(r, me, "reply"), Reason=r.pure(me + "ConvReason", Id=r.get("MenuTarget"), result="Reason"))
    t.run(me + "AddRow", Id="back", Label=word(t, me, "back"), Reason="")
    c = t.fork(not_talk, t.y + 700)
    reason = local_value(c, "Why", pp.STRING, c.pure(me + "ConvReason", Id=c.get("MenuTarget"), result="Reason"))
    kinds = c.get("ConvKinds")
    kind, _i, done = c.loop(kinds)
    label = c.node_of("BlueprintMapLibrary:Map_Find", TargetMap=c.get("ConvLabels"), Key=kind)
    c.run(me + "AddRow", Id=kind, Label=pp.out(label, "Value"), Reason=reason)
    c = c.fork(done, c.y + 300)
    c.run(me + "AddRow", Id="back", Label=word(c, me, "back"), Reason="")

    # FirstOpenRow() -> Index: the first row that can run (src/main.js showChoices), else 0
    g, _ = pp.function(bp, "FirstOpenRow", outputs=[("Index", pp.INT)])
    why, index, done = g.loop(g.get("MenuReasons"))
    g.branch(net.empty(g, why))
    g.ret(Index=index)
    g.fork(done, g.y + 300).ret(Index=0)

    # RenderMenu(): "1  Prata med Klara  ◀ E" rows and the hint (src/main.js renderChoices)
    g, _ = pp.function(bp, "RenderMenu")
    text = local_value(g, "Shown", pp.STRING, "")
    label, index, done = g.loop(g.get("MenuLabels"))
    first = g.pure(S + "ToUpper", SourceString=g.pure(S + "Left", SourceString=label, Count=1))
    rest = g.pure(S + "RightChop", SourceString=label, Count=1)
    why = g.item(g.get("MenuReasons"), index)
    tail = g.op("SelectString", A="", B=net.join(g, [" – ", why]), bPickA=net.empty(g, why))
    mark = g.op("SelectString", A="  ◀ E", B="", bPickA=g.op("EqualEqual_IntInt", A=index, B=g.get("MenuSel")))
    number = g.pure(S + "Conv_IntToString", InInt=g.op("Add_IntInt", A=index, B=1))
    line = net.join(g, [number, "  ", first, rest, tail, mark, "\n"])
    setter = g.at(g.g.add_set_local_variable_node("Shown"))
    g.step(setter)
    pp.feed(setter, "Shown", g.pure(S + "Concat_StrStr", A=pp.out(g.at(g.g.add_get_local_variable_node("Shown")), "Shown"), B=line))
    g = g.fork(done, g.y + 400)
    count = g.pure(S + "Conv_IntToString", InInt=g.pure(A + "Array_Length", TargetArray=g.get("MenuLabels")))
    shown = net.join(g, [pp.out(g.at(g.g.add_get_local_variable_node("Shown")), "Shown"), "Klicka eller 1–", count, " väljer · hjulet flyttar"])
    g.set("MenuShown", shown)
    g.branch(g.pure(K + "IsValid", Object=g.get("ChoiceText")))
    g.run(UI + "TextBlock:SetText", g.get("ChoiceText"), InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=g.get("MenuShown")))

    # MountChoices(): the list under the crosshair in the HUD's canvas (as BPC_LundenSharedRoom.MountChat)
    g, _ = pp.function(bp, "MountChoices")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("ChoiceWidget"))))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    gui = net.component(g, pc, CONTROLS)
    hud = g.get("Hud", pp.class_path(CONTROLS), gui)
    g.branch(g.pure(K + "IsValid", Object=hud))
    root = g.pure(UI + "Widget:GetParent", g.get("Fps", pp.class_path(HUD), hud))
    canvas = g.cast(root, ["CastToCanvasPanel"], u.CanvasPanel.static_class())
    new = g.named("UserInterface|CreateWidget")
    pp.feed(new, "Class", pp.class_path(WIDGET))
    pp.feed(new, "OwningPlayer", pc)
    g.step(new)
    child = pp.out(new, "ReturnValue")
    slot = g.pure(UI + "CanvasPanel:AddChildToCanvas", canvas, Content=child)
    g.run(UI + "CanvasPanelSlot:SetAnchors", slot, InAnchors="(Minimum=(X=0.5,Y=0.5),Maximum=(X=0.5,Y=0.5))")
    g.run(UI + "CanvasPanelSlot:SetAlignment", slot, InAlignment=g.op("MakeVector2D", X=0.5, Y=0.0))
    g.run(UI + "CanvasPanelSlot:SetPosition", slot, InPosition=g.op("MakeVector2D", X=0, Y=34))
    g.run(UI + "CanvasPanelSlot:SetAutoSize", slot, InbAutoSize=True)
    g.run(UI + "Widget:SetVisibility", child, InVisibility="Collapsed")
    g.set("ChoiceWidget", child)
    typed = g.cast(child, ["CastToUserWidget", "CastToObject"], u.UserWidget.static_class(), u.load_class(None, pp.class_path(WIDGET)))
    rows = g.pure(UI + "ContentWidget:GetContent", g.get("RowsBox", pp.class_path(WIDGET), typed))
    g.set("ChoiceText", g.cast(rows, ["CastToTextBlock"], u.TextBlock.static_class()))

    # HideMenu()
    g, _ = pp.function(bp, "HideMenu")
    g.set("MenuOpen", False)
    g.set("MenuTarget", "")
    g.set("MenuPage", 0)
    g.set("MenuSel", -1)
    g.branch(g.pure(K + "IsValid", Object=g.get("ChoiceWidget")))
    g.run(UI + "Widget:SetVisibility", g.get("ChoiceWidget"), InVisibility="Collapsed")

    # RefreshPlayerMenu(): every 0.1 s
    g, _ = pp.function(bp, "RefreshPlayerMenu")
    g.run(me + "MountChoices")
    g.run(me + "UpdateConversation")
    focus = g.node_of(me + "FocusPeer")
    none = g.branch(g.op("BooleanAND", A=pp.out(focus, "Found"), B=g.get("Joined")))
    h = g.fork(none, g.y + 300)
    h.branch(h.get("MenuOpen"))
    h.run(me + "HideMenu")
    r = side(g, g.y + 500)
    r.branch(r.pure(S + "NotEqual_StrStr", A=pp.out(focus, "Id"), B=r.get("MenuTarget")))
    r.set("MenuTarget", pp.out(focus, "Id"))
    r.set("MenuPage", 0)
    r.set("MenuSel", -1)
    g.set("MenuName", pp.out(focus, "Name"))
    before = local_value(g, "Before", pp.INT, g.pure(A + "Array_Length", TargetArray=g.get("MenuIds")))
    g.run(me + "MenuRows")
    r = side(g, g.y + 700)
    stale = r.op("BooleanOR", A=r.op("Less_IntInt", A=r.get("MenuSel"), B=0),
                 B=r.op("NotEqual_IntInt", A=before, B=r.pure(A + "Array_Length", TargetArray=r.get("MenuIds"))))
    r.branch(stale)
    r.set("MenuSel", r.pure(me + "FirstOpenRow", result="Index"))
    g.run(me + "RenderMenu")
    g.set("MenuOpen", True)
    g.branch(g.pure(K + "IsValid", Object=g.get("ChoiceWidget")))
    g.run(UI + "Widget:SetVisibility", g.get("ChoiceWidget"), InVisibility="HitTestInvisible")

    # SendHug(Id) -> Sent: src/ghosts.js greet(g, 'hug'): the greeting pause, a player here within HUG.range
    g, p = pp.function(bp, "SendHug", [("Id", pp.STRING)], [("Sent", pp.BOOL)])
    soon = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now(g), B=g.get("LastGreet")), B=g.get("GreetEvery")))
    g.fork(soon, g.y + 300).ret(Sent=False)
    feet = g.node_of(pp.class_path(net.PEERS) + ":PeerFeet", peers(g), Id=p["Id"])
    close = g.op("BooleanAND", A=pp.out(feet, "Found"),
                 B=g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure(me + "OwnFeet", result="Feet"), V2=pp.out(feet, "Feet")),
                        B=g.get("HugRange")))
    far_ = g.branch(close)
    g.fork(far_, g.y + 500).ret(Sent=False)
    phrase = g.pure(S + "Conv_IntToString", InInt=g.get("HugPhrase"))
    sent = g.node_of(me + "SendShared", Command=net.join(g, ["shared", "g", p["Id"], phrase], "\t"))
    failed = g.branch(pp.out(sent, "Sent"))
    g.fork(failed, g.y + 700).ret(Sent=False)
    g.set("LastGreet", now(g))
    g.ret(Sent=True)

    # SendConversation(Id, Kind, Ref) -> Sent: src/conversation.js send
    g, p = pp.function(bp, "SendConversation", [("Id", pp.STRING), ("Kind", pp.STRING), ("Ref", pp.STRING)], [("Sent", pp.BOOL)])
    blocked = g.branch(net.empty(g, g.pure(me + "ConvReason", Id=p["Id"], result="Reason")))
    g.fork(blocked, g.y + 300).ret(Sent=False)
    reply = string_eq(g, p["Kind"], "reply")
    command = net.join(g, ["shared", "cv", p["Id"], p["Kind"]], "\t")
    command = g.op("SelectString", A=net.join(g, [command, "\t", p["Ref"]]), B=command, bPickA=reply)
    sent = g.node_of(me + "SendShared", Command=command)
    failed = g.branch(pp.out(sent, "Sent"))
    g.fork(failed, g.y + 500).ret(Sent=False)
    g.set("ConvPending", True)
    g.set("ConvPendingUntil", g.op("Add_DoubleDouble", A=now(g), B=g.get("ConvPendingTime")))
    g.set("ConvPendingRef", p["Ref"])
    g.set("ConvLast", now(g))
    g.ret(Sent=True)

    # ChoiceBack() -> Moved: Backspace / "tillbaka" (Conversation.back)
    g, _ = pp.function(bp, "ChoiceBack", outputs=[("Moved", pp.BOOL)])
    main = g.branch(g.op("Greater_IntInt", A=g.get("MenuPage"), B=0))
    g.fork(main, g.y + 300).ret(Moved=False)
    g.set("MenuPage", g.op("SelectInt", A=1, B=0, bPickA=g.op("EqualEqual_IntInt", A=g.get("MenuPage"), B=2)))
    g.set("MenuSel", -1)
    g.run(me + "RefreshPlayerMenu")
    g.ret(Moved=True)

    # RunChoice(Index) -> Used: E on the marked row, or a number key (src/main.js runChoice)
    g, p = pp.function(bp, "RunChoice", [("Index", pp.INT)], [("Used", pp.BOOL)])
    inside = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["Index"], B=0),
                  B=g.op("Less_IntInt", A=p["Index"], B=g.pure(A + "Array_Length", TargetArray=g.get("MenuIds"))))
    outside = g.branch(g.op("BooleanAND", A=g.get("MenuOpen"), B=inside))
    g.fork(outside, g.y + 300).ret(Used=False)
    g.set("MenuSel", p["Index"])
    blocked = g.branch(net.empty(g, g.item(g.get("MenuReasons"), p["Index"])))
    b = g.fork(blocked, g.y + 500)
    b.run(me + "RenderMenu")
    b.ret(Used=True)
    row = local_value(g, "Row", pp.STRING, g.item(g.get("MenuIds"), p["Index"]))
    target = g.get("MenuTarget")
    y = g.y + 700
    for key, action in (("talk", "page1"), ("conversation", "page2"), ("back", "back"), ("greet", "greet"), ("hug", "hug"),
                        ("reply", "reply")):
        skip = g.branch(string_eq(g, row, key))
        if action.startswith("page"):
            g.set("MenuPage", int(action[-1]))
            g.set("MenuSel", -1)
        elif action == "back":
            g.run(me + "ChoiceBack")
        elif action == "greet":
            g.run(me + "SendGreet", Id=target)
        elif action == "hug":
            g.run(me + "SendHug", Id=target)
        else:
            g.run(me + "SendConversation", Id=g.get("MenuTarget"), Kind="reply", Ref=g.get("IncomingId"))
        g.run(me + "RefreshPlayerMenu")
        g.ret(Used=True)
        g = g.fork(skip, y)
        y += 200
    g.run(me + "SendConversation", Id=g.get("MenuTarget"), Kind=row, Ref="")
    g.run(me + "RefreshPlayerMenu")
    g.ret(Used=True)

    # MoveChoice(Direction): the wheel moves the mark round the rows
    g, p = pp.function(bp, "MoveChoice", [("Direction", pp.INT)])
    n = g.pure(A + "Array_Length", TargetArray=g.get("MenuIds"))
    g.branch(g.op("Greater_IntInt", A=n, B=0))
    g.set("MenuSel", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("MenuSel"), B=p["Direction"]), B=n), B=n))
    g.run(me + "RenderMenu")

    # ReadMenuKeys() -> Taken: BPC_LundenHand's tick asks first; while the menu shows, 1-5, the wheel and Backspace are its
    g, _ = pp.function(bp, "ReadMenuKeys", outputs=[("Taken", pp.BOOL)])
    shut = g.branch(g.get("MenuOpen"))
    g.fork(shut, g.y + 300).ret(Taken=False)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    for i, key in enumerate(MENU_KEYS):
        r = side(g, g.y + 400 + 200 * i)
        r.branch(r.pure("PlayerController:WasInputKeyJustPressed", target=r.pure("GameplayStatics:GetPlayerController", PlayerIndex=0), Key=key))
        r.run(me + "RunChoice", Index=i)
    for j, (key, step) in enumerate(WHEEL):
        r = side(g, g.y + 1500 + 200 * j)
        r.branch(r.pure("PlayerController:WasInputKeyJustPressed", target=r.pure("GameplayStatics:GetPlayerController", PlayerIndex=0), Key=key))
        r.run(me + "MoveChoice", Direction=step)
    r = side(g, g.y + 2200)
    r.branch(r.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="BackSpace"))
    r.run(me + "ChoiceBack")
    g.ret(Taken=True)

    # ReadConversation(Fields): seq, cv, from, to, id, kind, ttl, ref (src/conversation.js receive)
    g, p = pp.function(bp, "ReadConversation", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=8))
    sender, heard, said, kind = (local_value(g, n, pp.STRING, g.item(f, i)) for n, i in (("From", 2), ("To", 3), ("Said", 4), ("Kind", 5)))
    ttl = local_value(g, "Ttl", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.item(f, 6)))
    ref = local_value(g, "Ref", pp.STRING, g.item(f, 7))
    g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("ConvSeen"), ItemToFind=said)))
    line_node = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("ConvLines"), Key=kind)
    g.branch(pp.out(line_node, "ReturnValue"))
    line = local_value(g, "Line", pp.STRING, pp.out(line_node, "Value"))
    g.run(A + "Array_Add", TargetArray=g.get("ConvSeen"), NewItem=said)
    r = side(g, g.y + 300)
    r.branch(r.op("Greater_IntInt", A=r.pure(A + "Array_Length", TargetArray=r.get("ConvSeen")), B=RECEIPTS))
    r.run(A + "Array_Remove", TargetArray=r.get("ConvSeen"), IndexToRemove=0)
    mine = string_eq(g, sender, g.get("RoomId"))
    r = side(g, g.y + 500)
    r.branch(r.op("BooleanAND", A=string_eq(r, sender, r.get("RoomId")), B=r.get("ConvPending")))
    r.set("ConvPending", False)
    r.set("ConvLast", now(r))
    r = side(g, g.y + 700)
    gone = r.op("BooleanAND", A=string_eq(r, sender, r.get("RoomId")), B=string_eq(r, ref, r.get("IncomingId")))
    r.branch(r.op("BooleanAND", A=gone, B=r.op("Not_PreBool", A=net.empty(r, ref))))
    r.set("IncomingId", "")
    r.set("IncomingFrom", "")
    r = side(g, g.y + 900)
    to_us = r.op("BooleanAND", A=string_eq(r, heard, r.get("RoomId")),
                 B=r.pure(A + "Array_Contains", TargetArray=r.get("ConvKinds"), ItemToFind=kind))
    r.branch(r.op("BooleanAND", A=to_us, B=r.op("Greater_IntInt", A=ttl, B=0)))
    r.set("IncomingFrom", sender)
    r.set("IncomingId", said)
    r.set("IncomingKind", kind)
    seconds = r.op("FMin", A=r.op("Divide_DoubleDouble", A=r.op("Conv_IntToDouble", InInt=ttl), B=1000.0), B=r.get("ConvReplyTime"))
    r.set("IncomingUntil", r.op("Add_DoubleDouble", A=now(r), B=seconds))
    named = g.node_of(pp.class_path(net.PEERS) + ":PeerName", peers(g), Id=sender)
    other = g.op("SelectString", A=pp.out(named, "Name"), B="Anonym", bPickA=pp.out(named, "Found"))
    who = g.op("SelectString", A=g.pure(me + "OwnName", result="Name"), B=other, bPickA=mine)
    g.run(A + "Array_Add", TargetArray=g.get("ChatLines"), NewItem=net.join(g, [who, ": ", line]))
    r = side(g, g.y + 1100)
    r.branch(r.op("Not_PreBool", A=string_eq(r, sender, r.get("RoomId"))))
    r.run(pp.class_path(net.PEERS) + ":TalkPeer", peers(r), Id=sender, Text=line)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("ChatLines")), B=30))
    g.run(A + "Array_Remove", TargetArray=g.get("ChatLines"), IndexToRemove=0)

    # ReadConversationGone(Fields): seq, cvx, ref (the room: the line we answered is gone)
    g, p = pp.function(bp, "ReadConversationGone", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=3))
    ref = local_value(g, "Ref", pp.STRING, g.item(f, 2))
    r = side(g, g.y + 300)
    r.branch(string_eq(r, ref, r.get("IncomingId")))
    r.set("IncomingId", "")
    r.set("IncomingFrom", "")
    g.branch(g.op("BooleanAND", A=g.get("ConvPending"), B=string_eq(g, ref, g.get("ConvPendingRef"))))
    g.set("ConvPending", False)
    g.set("ChatNotice", word(g, me, "notice-stale"))
    g.set("NoticeAt", g.pure("GameplayStatics:GetRealTimeSeconds"))

    # ReadHug(Fields): seq, hug, from, to, id (src/ghosts.js startHug)
    g, p = pp.function(bp, "ReadHug", [("Fields", STRINGS)])
    f = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=f), B=5))
    sender = local_value(g, "From", pp.STRING, g.item(f, 2))
    hugged = local_value(g, "To", pp.STRING, g.item(f, 3))
    receipt = local_value(g, "Receipt", pp.STRING, g.item(f, 4))
    g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("HugSeen"), ItemToFind=receipt)))
    g.branch(g.pure(S + "NotEqual_StrStr", A=sender, B=hugged))
    own = g.pure(me + "OwnFeet", result="Feet")
    a = g.node_of(pp.class_path(net.PEERS) + ":PeerFeet", peers(g), Id=sender)
    b = g.node_of(pp.class_path(net.PEERS) + ":PeerFeet", peers(g), Id=hugged)
    a_me, b_me = string_eq(g, sender, g.get("RoomId")), string_eq(g, hugged, g.get("RoomId"))
    at_a = local_value(g, "FromFeet", pp.VEC, g.op("SelectVector", A=own, B=pp.out(a, "Feet"), bPickA=a_me))
    at_b = local_value(g, "ToFeet", pp.VEC, g.op("SelectVector", A=own, B=pp.out(b, "Feet"), bPickA=b_me))
    known = g.op("BooleanAND", A=g.op("BooleanOR", A=a_me, B=pp.out(a, "Found")), B=g.op("BooleanOR", A=b_me, B=pp.out(b, "Found")))
    g.branch(g.op("BooleanAND", A=known, B=g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=at_a, V2=at_b), B=g.get("HugServerRange"))))
    g.run(A + "Array_Add", TargetArray=g.get("HugSeen"), NewItem=receipt)
    r = side(g, g.y + 300)
    r.branch(r.op("Greater_IntInt", A=r.pure(A + "Array_Length", TargetArray=r.get("HugSeen")), B=RECEIPTS))
    r.run(A + "Array_Remove", TargetArray=r.get("HugSeen"), IndexToRemove=0)
    g.run(pp.class_path(net.PEERS) + ":HugPeer", peers(g), Id=sender, Toward=at_b)
    g.run(pp.class_path(net.PEERS) + ":HugPeer", peers(g), Id=hugged, Toward=at_a)
    named_b = g.node_of(pp.class_path(net.PEERS) + ":PeerName", peers(g), Id=hugged)
    b_name = g.op("SelectString", A=g.pure(me + "OwnName", result="Name"),
                  B=g.op("SelectString", A=pp.out(named_b, "Name"), B="Anonym", bPickA=pp.out(named_b, "Found")), bPickA=b_me)
    line = local_value(g, "Line", pp.STRING, g.pure(S + "Replace", SourceString=g.get("HugLine"), From="{n}", To=b_name, SearchCase="CaseSensitive"))
    named_a = g.node_of(pp.class_path(net.PEERS) + ":PeerName", peers(g), Id=sender)
    a_name = g.op("SelectString", A=g.pure(me + "OwnName", result="Name"),
                  B=g.op("SelectString", A=pp.out(named_a, "Name"), B="Anonym", bPickA=pp.out(named_a, "Found")), bPickA=a_me)
    g.run(A + "Array_Add", TargetArray=g.get("ChatLines"), NewItem=net.join(g, [a_name, ": ", line]))
    r = side(g, g.y + 500)
    r.branch(r.op("Not_PreBool", A=string_eq(r, sender, r.get("RoomId"))))
    r.run(pp.class_path(net.PEERS) + ":TalkPeer", peers(r), Id=sender, Text=line)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("ChatLines")), B=30))
    g.run(A + "Array_Remove", TargetArray=g.get("ChatLines"), IndexToRemove=0)
