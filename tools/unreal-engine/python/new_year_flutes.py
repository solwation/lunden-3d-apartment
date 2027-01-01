"""#3048: the New Year flutes as real glasses, the toast and the fireworks' sounds in BP_LundenNewYear (build_new_year.py).

The web's flutes (src/newyear.js Flute, a things.js Glass, #1222) are taken, drunk from a sip at a time, toasted with
and put down anywhere. Here BP_LundenNewYear keeps them itself, as BP_LundenPicnic keeps its glasses (#2700, #3029):
  * E (pad X) on a flute with empty hands takes it (sfx.click); it is drawn in front of the camera at things.js
    HELD.glass, turning with the view; E on a flat place in reach (normal z >= 0.7) puts it down there, turned as one
    looks. While E has such a use, a TargetPoint tagged lunden:use-claim has its collision on, so BPC_LundenHand.TryUse
    ends the press (picnic_hand.py) and a seated player stays seated. E on a door or a cabinet still works with a flute in
    the hand. Taking another thing into the hand sends the flute home (the web pockets it; Unreal's pocket holds only
    carry items): at home it is the full flute of the table again (Flute: "sent home ... a fresh full flute").
  * The left button (pad RT) drinks (Glass.onUse): DRINKS.sip of the glass, at most one per the glass's cooldown, never
    from an empty flute; the glass goes to the mouth and tips (Glass.tick: sin(pi sipT), sipT falling 1.6 a second)
    with sfx.gulp (the drinks' baked SW_LundenDrinksGulp), and the stats count a 'champagne' sip (main.js onSip/bump).
    The champagne shows the level of the contract's sips (one lathe per level, newyear-contract.json flutes.levels).
  * The right button (pad LT) toasts (Glass.useAlt, main.js toastHandler): once the last toast's raise is over, a line
    from TOAST.newYear while the flutes are out (glassesOut), else TOAST.lines, the clink (fireworks_audio.py, the web's
    random detune as the pitch) and the glass out and up with its clink-jerk for TOAST.raise s. Our line is the web's own
    speech bubble; Unreal shows it on the badge line (say_hud.py), as the bicycle's sayMine lines.
  * The prompt row (the drinks' WBP_LundenDrinksHint): "Tryck E för att ta champagneglaset", "… ställa ner …", "Klicka
    för att dricka · högerklick: skåla" (the pad's buttons while the pad was used last).
The fireworks' sounds (fireworks.js launch / update: sfx.firework at soundPos): QueueSound(Kind, From) puts the sound
at most FIREWORKS.soundDistance m from the camera in the shell's direction, with gain 25 / (25 + 0.6 d) (at most 1),
x 0.45 indoors (BPC_LundenStepSurface.FeetInfo), after d / 340 s (at most 0.5); PlaySounds plays the due ones.
#3237: the hand's arm holds the flute in the hand (flute_hand.py: FluteShow sets BPC_LundenHand.FluteHeld).
#3491: the flutes at home stand on the coffee table wherever it is (src/newyear.js followTable): TableSpots are their places in
the table's own frame, and FollowTable keeps Places there. In Förrådet the table is parked far below (furniture_store.py), so
they go with it; while the table is being moved (hidden for its preview) they are not shown (NewYear.standing).
Not here: the room's toast (others hear it and toast back, Olof's answer), pouring champagne from a bottle, breaking a
flute, the dishes' "used" glass (the flutes are not washed in Unreal), F (no furniture toggle in Unreal).
"""
import math

import unreal as u

import drinks_motion
import pad_input
import player_parts as pp
import shared_mouth  # #3224
import shared_toast  # #3238
import river_fishing_input as inputs
from build_network_peers import local_value
from build_stats import local, lget, lset

HAND = inputs.HAND
PC = "/Script/Engine.PlayerController"
A, S = "KismetArrayLibrary:", "KismetStringLibrary:"
STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"
OLOF = "/Game/Lunden/Generated/Car/Olof/BP_LundenOlof.BP_LundenOlof_C"
OLOF_AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
OLOF_LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
FLAT = .7                 # a put needs a surface this level (normal z; *guess*, as build_picnic.py)
NEAR = 700.0              # cm from the coffee table within which the flutes are looked for (*guess*: the living room)
SOUND_SLOTS = 16          # pending fireworks sounds (each waits at most 0.5 s; at most ~4 launches and bursts a second)
SEEN = pp.class_path("/Game/Lunden/Generated/Interaction/BFL_LundenCurtainLighting") + ":IsLampVisible"  # (actor shown; build_curtains.py)
DRINKS = pp.class_path("/Game/Lunden/Kitchen/BP_LundenDrinks")  # #2341: the living room glass in the hand
FUNCTIONS = ("FluteEdge", "FluteAim", "FluteAllowed", "FluteSip", "ToastAt", "FluteToast", "GlassToast",
             "ReceivePeerToast", "PollPeerToast",
             "TickOlofReply", "FollowTable", "FluteKeys", "FluteShow", "FluteHint", "QueueSound", "PlaySounds")
OBJ = lambda cls: pp.BP.get_object_reference_type(cls)  # noqa: E731


def variables():
    actor = OBJ(u.Actor)
    return {"Glasses": pp.array(actor), "Picks": pp.array(actor), "WineComps": pp.array(OBJ(u.StaticMeshComponent.static_class())),
            "WineMeshes": pp.array(OBJ(u.StaticMesh.static_class())), "Places": pp.array(pp.VEC),
            "Table": actor, "TableSpots": pp.array(pp.VEC), "TableShown": pp.BOOL,
            "FluteState": pp.array(pp.INT), "FluteFill": pp.array(pp.REAL), "FluteUsed": pp.array(pp.BOOL),
            "FlutePos": pp.array(pp.VEC), "FluteYaw": pp.array(pp.REAL), "Holding": pp.INT, "SipT": pp.REAL, "ToastT": pp.REAL,
            "NextSip": pp.REAL, "FullFill": pp.REAL, "SipAmount": pp.REAL, "Cooldown": pp.REAL, "RaiseSeconds": pp.REAL,
            "Keys": pp.array(pp.BOOL), "Hint": pp.STRING, "Marker": actor,
            "HintWidget": OBJ(u.load_class(None, pp.class_path(drinks_motion.WIDGET))),  # (build_drinks.py makes the widget)
            "Claim": pp.BOOL, "NoFlute": actor, "Takes": pp.INT, "Puts": pp.INT, "Sips": pp.INT, "Toasts": pp.INT, "SentHome": pp.INT,
            "LastToast": pp.STRING, "ToastLines": pp.array(pp.STRING), "PlainLines": pp.INT, "NewYearEnd": pp.INT,
            "LastToastIndex": pp.INT, "LastToastBack": pp.BOOL, "SeenToastSeq": pp.INT,
            "PeerToastsSeen": pp.INT, "PeerToastReplies": pp.INT, "PeerToastClinks": pp.INT,
            "LastPeerToast": pp.STRING, "LastPeerToastReply": pp.BOOL,
            "OlofActor": actor, "OlofReplyDue": pp.REAL, "OlofReplies": pp.INT, "LastOlofReply": pp.STRING,
            "GulpSound": OBJ(u.SoundBase), "ClickSound": OBJ(u.SoundBase), "ClinkSound": OBJ(u.SoundBase),
            "FireSounds": pp.array(OBJ(u.SoundBase)), "Crackles": pp.array(pp.BOOL),
            "SoundDue": pp.array(pp.REAL), "SoundKind": pp.array(pp.INT), "SoundWhere": pp.array(pp.VEC), "SoundGain": pp.array(pp.REAL),
            "SoundsQueued": pp.INT, "SoundsPlayed": pp.INT, "LastSoundGain": pp.REAL, "LastSoundDelay": pp.REAL,
            "LastSoundDistance": pp.REAL, "Indoors": pp.BOOL, "PowerOk": pp.BOOL, "PowerWaits": pp.INT}


EDITABLE = ("Glasses", "Picks", "WineComps", "WineMeshes", "Places", "Table", "TableSpots", "TableShown", "FluteState", "FluteFill", "FlutePos", "Holding", "SipT", "ToastT", "Hint", "Claim",
            "Takes", "Puts", "Sips", "Toasts", "SentHome", "LastToast", "LastToastIndex", "LastToastBack", "SeenToastSeq",
            "PeerToastsSeen", "PeerToastReplies", "PeerToastClinks", "LastPeerToast", "LastPeerToastReply",
            "OlofReplyDue", "OlofReplies", "LastOlofReply",
            "SoundsQueued", "SoundsPlayed", "LastSoundGain",
            "LastSoundDelay", "LastSoundDistance", "Indoors", "PowerOk", "PowerWaits", "Marker", "Crackles")


def defaults(C, sounds):
    fl, F, n = C["flutes"], C["fireworks"], len(C["flutes"]["places"])
    T = C["toast"]
    return {"FluteState": [0] * n, "FluteFill": [float(fl["fill"])] * n, "FluteUsed": [False] * n, "FlutePos": [u.Vector()] * n,
            "FluteYaw": [0.0] * n, "Holding": -1, "FullFill": float(fl["fill"]), "SipAmount": float(fl["sip"]),
            "Cooldown": float(fl["cooldown"]), "RaiseSeconds": float(T["raise"]), "Keys": [False, False, False],
            "ToastLines": list(T["lines"]) + list(T["newYear"]) + list(shared_toast.ANSWER_LINES),
            "PlainLines": len(T["lines"]), "NewYearEnd": len(T["lines"]) + len(T["newYear"]),
            "LastToastIndex": -1, "OlofReplyDue": 1e18,
            "GulpSound": sounds["gulp"], "ClickSound": sounds["click"], "ClinkSound": sounds["GlassClink"],
            "FireSounds": [sounds["FireworkLaunch"], sounds["FireworkBang"], sounds["FireworkCrackle"]],
            "Crackles": [False] * F["shells"], "SoundDue": [1e18] * SOUND_SLOTS, "SoundKind": [0] * SOUND_SLOTS,
            "SoundWhere": [u.Vector()] * SOUND_SLOTS, "SoundGain": [0.0] * SOUND_SLOTS, "PowerOk": True}


def _merge(g, pins, y):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_0")
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g


def _side(g):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


def _set(g, array, index, value):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=value, bSizeToFit=False)


def _vec(g, v):
    return g.op("MakeVector", X=v, Y=v, Z=v)


def _scaled(g, vector, factor):
    """vector x factor (a vector multiply: a number literal on Multiply_VectorFloat's B would be dropped, #3208)."""
    return g.op("Multiply_VectorVector", A=vector, B=_vec(g, factor))


def _add(g, *vectors):
    result = vectors[0]
    for v in vectors[1:]:
        result = g.op("Add_VectorVector", A=result, B=v)
    return result


def _num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def _hand(g):
    """The local player's BPC_LundenHand (the chain goes on only with a pawn that has one)."""
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    return inputs.typed_component(g, who, HAND)


def edge_function(bp, me):
    g, p = pp.function(bp, "FluteEdge", [("Index", pp.INT), ("Down", pp.BOOL)], [("Pulse", pp.BOOL)])
    was = g.item(g.get("Keys"), p["Index"])
    local(g, "Rising", pp.BOOL)
    lset(g, "Rising", g.op("BooleanAND", A=p["Down"], B=g.op("Not_PreBool", A=was)))
    g.run(A + "Array_Set", TargetArray=g.get("Keys"), Index=p["Index"], Item=p["Down"], bSizeToFit=True)
    g.ret(Pulse=lget(g, "Rising"))


def _pressed(g, me, index, key):
    pc = inputs.controller(g)
    down = g.op("BooleanOR", A=g.pure(PC + ":IsInputKeyDown", target=pc, Key=key),
                B=g.pure(PC + ":IsInputKeyDown", target=pc, Key=pad_input.PAD[key]))
    return local_value(g, f"Pulse{index}", pp.BOOL, pp.out(g.node_of(me + "FluteEdge", Index=index, Down=down), "Pulse"))


def aim_function(bp):
    """FluteAim() -> Kind (0 nothing, 1 a flute: Index, 3 a flat place: Point), what the view meets within the hand's reach."""
    g, _ = pp.function(bp, "FluteAim", [], [("Kind", pp.INT), ("Index", pp.INT), ("Point", pp.VEC)])
    hand = _hand(g)
    eye = inputs.eye(g)
    end = _add(g, eye, _scaled(g, inputs.forward(g), g.get("Reach", HAND, hand)))
    local(g, "Skip", pp.array(OBJ(u.Actor)))
    g.run(A + "Array_Add", TargetArray=lget(g, "Skip"), NewItem=inputs.pawn(g))
    keep = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Holding"), B=0)), g.y + 300)
    g.run(A + "Array_Add", TargetArray=lget(g, "Skip"), NewItem=g.item(g.get("Glasses"), g.get("Holding")))
    g.run(A + "Array_Add", TargetArray=lget(g, "Skip"), NewItem=g.item(g.get("Picks"), g.get("Holding")))
    _merge(g, [keep.exec], 0)
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                      ActorsToIgnore=lget(g, "Skip"), DrawDebugType="None", bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    point = local_value(g, "Spot", pp.VEC, pp.out(hit, "ImpactPoint"))
    normal = local_value(g, "Normal", pp.VEC, pp.out(hit, "ImpactNormal"))
    who = local_value(g, "Struck", OBJ(u.Actor), pp.out(hit, "HitActor"))
    g.fork(g.branch(pp.out(trace, "ReturnValue")), g.y + 400).ret(Kind=0, Index=-1, Point=point)
    found = g.pure(A + "Array_Find", TargetArray=g.get("Picks"), ItemToFind=who)
    g.fork(g.branch(g.op("Less_IntInt", A=found, B=0)), g.y + 500).ret(Kind=1, Index=found, Point=point)
    flat = _num(g, pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=normal), "Z"), "GreaterEqual", FLAT)
    g.fork(g.branch(flat), g.y + 700).ret(Kind=0, Index=-1, Point=point)
    g.ret(Kind=3, Index=-1, Point=point)


def allowed_function(bp):
    """FluteAllowed() -> Allowed: a local pawn, no menu cursor, not paused (seated is fine: the web drinks seated)."""
    g, _ = pp.function(bp, "FluteAllowed", [], [("Allowed", pp.BOOL)])

    def require(condition):
        g.fork(g.branch(condition), g.y + 400).ret(Allowed=False)
    pc, who = inputs.controller(g), inputs.pawn(g)
    require(inputs.valid(g, who))
    require(inputs.valid(g, pc))
    require(g.op("Not_PreBool", A=g.get("bShowMouseCursor", PC, pc)))
    require(g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    g.ret(Allowed=True)


def sip_function(bp, me):
    """FluteSip(): Glass.onUse on the held flute."""
    g, _ = pp.function(bp, "FluteSip")
    i = local_value(g, "I", pp.INT, g.get("Holding"))
    g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    fill = local_value(g, "Fill", pp.REAL, g.item(g.get("FluteFill"), i))
    g.branch(_num(g, fill, "Greater", .01))
    now = inputs.game_time(g)
    g.branch(_num(g, now, "GreaterEqual", g.get("NextSip")))
    g.set("NextSip", g.op("Add_DoubleDouble", A=now, B=g.get("Cooldown")))
    _set(g, "FluteFill", i, g.op("FMax", A=0, B=_num(g, fill, "Subtract", g.get("SipAmount"))))
    _set(g, "FluteUsed", i, True)
    g.set("SipT", 1.0)
    g.set("Sips", g.op("Add_IntInt", A=g.get("Sips"), B=1))
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("GulpSound"))
    g = shared_mouth.send(g, "sip")  # #3224: things.js Glass.onUse: sfx.mouth('sip')
    g.run(me + "CountStat", Key="champagne", Amount=1)


def toast_function(bp, me):
    """ToastAt(Where, Back) -> Toasted: main.js toastHandler: shared room send, clink, badge, and Olof's car reply.
    FluteToast(Back): the held flute's (Glass.useAlt: once its raise is over). GlassToast(Back): #2341, the living room
    glass in the hand (BP_LundenDrinks.ToastGlass, which raises it)."""
    g, p = pp.function(bp, "ToastAt", [("Where", pp.VEC), ("Back", pp.BOOL)], [("Toasted", pp.BOOL)])
    plain, ny_end = g.get("PlainLines"), g.get("NewYearEnd")
    total = g.pure(A + "Array_Length", TargetArray=g.get("ToastLines"))
    out = g.get("GlassesOut")
    normal_first = g.op("SelectInt", A=plain, B=0, bPickA=out)
    normal_last = g.op("Subtract_IntInt", A=g.op("SelectInt", A=ny_end, B=plain, bPickA=out), B=1)
    first = g.op("SelectInt", A=ny_end, B=normal_first, bPickA=p["Back"])
    last = g.op("SelectInt", A=g.op("Subtract_IntInt", A=total, B=1), B=normal_last, bPickA=p["Back"])
    k = local_value(g, "K", pp.INT, g.op("RandomIntegerInRange", Min=first, Max=last))  # (one draw, kept)
    # #3238: send to shared room (if joined); online cooldown blocks the toast just like src/main.js
    local(g, "Allowed", pp.BOOL)
    lset(g, "Allowed", True)
    s = _side(g)
    who = inputs.pawn(s)
    s.branch(inputs.valid(s, who))
    found = s.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(shared_toast.SHARED))
    s.branch(inputs.valid(s, found))
    room = pp.cast_component(s, found, shared_toast.SHARED)
    res = s.node_of(pp.class_path(shared_toast.SHARED) + ":SendToast", room, Index=k, Back=p["Back"])
    lset(s, "Allowed", pp.out(res, "Sent"))
    g.fork(g.branch(lget(g, "Allowed")), g.y + 500).ret(Toasted=False)
    line = local_value(g, "Line", pp.STRING, g.item(g.get("ToastLines"), k))
    g.set("Toasts", g.op("Add_IntInt", A=g.get("Toasts"), B=1))
    g.set("LastToast", line)
    g.set("LastToastIndex", k)
    g.set("LastToastBack", p["Back"])
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClinkSound"), Location=p["Where"],
          VolumeMultiplier=1.0, PitchMultiplier=g.op("RandomFloatInRange", Min=.95, Max=1.05))
    g.run(me + "Say", Text=line)
    s = _side(g)
    # #3238: Olof answers from his parked car within TOAST.olof (6 m) after 0.9 s (src/main.js toastHandler)
    s.branch(s.op("Not_PreBool", A=p["Back"]))
    olof_raw = s.pure("GameplayStatics:GetActorOfClass", ActorClass=OLOF)
    s.branch(inputs.valid(s, olof_raw))
    olof = s.cast(olof_raw, ["CastToActor"], u.Actor.static_class(), u.load_class(None, OLOF))
    s.branch(s.get("Shown", OLOF, olof))
    s.branch(s.get("Greetable", OLOF, olof))
    fig = s.get("Figure", OLOF, olof)
    s.branch(inputs.valid(s, fig))
    head = s.pure("SceneComponent:GetSocketLocation", target=fig, InSocketName="head")
    eye = s.pure("PlayerCameraManager:GetCameraLocation", target=inputs.camera(s))
    s.branch(_num(s, s.op("Vector_Distance", V1=head, V2=eye), "Less", shared_toast.TOAST_OLOF_CM))
    s.set("OlofActor", olof)
    s.set("OlofReplyDue", s.op("Add_DoubleDouble", A=inputs.game_time(s), B=shared_toast.OLOF_DELAY))
    g.ret(Toasted=True)

    g, p = pp.function(bp, "FluteToast", [("Back", pp.BOOL)])
    i = local_value(g, "I", pp.INT, g.get("Holding"))
    g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    g.branch(_num(g, g.get("ToastT"), "LessEqual", 0))
    done = g.run(me + "ToastAt", Where=g.pure("Actor:K2_GetActorLocation", g.item(g.get("Glasses"), i)), Back=p["Back"])
    g.branch(pp.out(done, "Toasted"))
    g.set("ToastT", 1.0)

    g, p = pp.function(bp, "GlassToast", [("Back", pp.BOOL)])
    g.branch(pp.out(g.node_of(me + "FluteAllowed"), "Allowed"))
    drinks_cls = u.load_class(None, DRINKS)
    if not drinks_cls:
        raise RuntimeError("Build the drinks first (build_drinks.py): the toast reads its glass in the hand")
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=DRINKS)
    g.branch(inputs.valid(g, found))
    drinks = g.cast(found, ["CastToActor"], u.Actor.static_class(), drinks_cls)
    glass = g.get("ToastGlass", DRINKS, drinks)
    g.branch(inputs.valid(g, glass))
    g.branch(g.op("Not_PreBool", A=g.get("Raising", DRINKS, drinks)))
    done = g.run(me + "ToastAt", Where=g.pure("Actor:K2_GetActorLocation", glass), Back=p["Back"])
    g.branch(pp.out(done, "Toasted"))
    g.run(DRINKS + ":Raise", target=drinks)


def peer_toast_functions(bp, me):
    """ReceivePeerToast / PollPeerToast / TickOlofReply (#3238): incoming room toasts and Olof's delayed car reply."""
    g, p = pp.function(bp, "ReceivePeerToast", [("Where", pp.VEC), ("SenderName", pp.STRING), ("Line", pp.STRING), ("IsReply", pp.BOOL)])
    g.set("PeerToastsSeen", g.op("Add_IntInt", A=g.get("PeerToastsSeen"), B=1))
    g.set("LastPeerToast", p["Line"])
    g.set("LastPeerToastReply", p["IsReply"])
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClinkSound"), Location=p["Where"],
          VolumeMultiplier=1.0, PitchMultiplier=g.op("RandomFloatInRange", Min=.95, Max=1.05))
    g.set("PeerToastClinks", g.op("Add_IntInt", A=g.get("PeerToastClinks"), B=1))
    g.run(me + "Say", Text=g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=p["SenderName"], B=": "), B=p["Line"]))
    # #2341: with a living room glass instead of a flute: answer once, or raise it for an answered toast
    s = _side(g)
    s.branch(s.op("Less_IntInt", A=s.get("Holding"), B=0))
    answered = s.fork(s.branch(s.op("Not_PreBool", A=p["IsReply"])), s.y + 300)
    s.run(me + "GlassToast", Back=True)
    drinks_cls = u.load_class(None, DRINKS)
    found = answered.pure("GameplayStatics:GetActorOfClass", ActorClass=DRINKS)
    answered.branch(inputs.valid(answered, found))
    answered.run(DRINKS + ":Raise", target=answered.cast(found, ["CastToActor"], u.Actor.static_class(), drinks_cls))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Holding"), B=0))
    raise_only = g.fork(g.branch(g.op("Not_PreBool", A=p["IsReply"])), g.y + 400)
    before = local_value(g, "BeforeToasts", pp.INT, g.get("Toasts"))
    g.run(me + "FluteToast", Back=True)
    g.branch(g.op("Greater_IntInt", A=g.get("Toasts"), B=before))
    g.set("PeerToastReplies", g.op("Add_IntInt", A=g.get("PeerToastReplies"), B=1))
    raise_only.branch(_num(raise_only, raise_only.get("ToastT"), "LessEqual", 0))
    raise_only.set("ToastT", 1.0)

    g, _ = pp.function(bp, "PollPeerToast")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    found = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(shared_toast.SHARED))
    g.branch(inputs.valid(g, found))
    room = pp.cast_component(g, found, shared_toast.SHARED)
    rc = pp.class_path(shared_toast.SHARED)
    seq = local_value(g, "Seq", pp.INT, g.get("ToastSeq", rc, room))
    g.branch(g.op("NotEqual_IntInt", A=seq, B=g.get("SeenToastSeq")))
    g.set("SeenToastSeq", seq)
    g.run(me + "ReceivePeerToast", Where=g.get("ToastWhere", rc, room), SenderName=g.get("ToastSenderName", rc, room),
          Line=g.get("ToastLine", rc, room), IsReply=g.get("ToastIsReply", rc, room))

    g, _ = pp.function(bp, "TickOlofReply")
    g.branch(_num(g, inputs.game_time(g), "GreaterEqual", g.get("OlofReplyDue")))
    g.set("OlofReplyDue", 1e18)
    olof_raw = g.get("OlofActor")
    g.branch(inputs.valid(g, olof_raw))
    olof = g.cast(olof_raw, ["CastToActor"], u.Actor.static_class(), u.load_class(None, OLOF))
    g.branch(g.get("Shown", OLOF, olof))
    fig = g.get("Figure", OLOF, olof)
    g.branch(inputs.valid(g, fig))
    local(g, "Who", pp.STRING)
    lset(g, "Who", "Anonym")
    s = _side(g)
    who = inputs.pawn(s)
    s.branch(inputs.valid(s, who))
    found = s.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(shared_toast.SHARED))
    s.branch(inputs.valid(s, found))
    room = pp.cast_component(s, found, shared_toast.SHARED)
    lset(s, "Who", s.pure(pp.class_path(shared_toast.SHARED) + ":OwnName", room, result="Name"))
    line = local_value(g, "Reply", pp.STRING, g.pure(S + "Replace", SourceString=shared_toast.TOAST_BACK, From="{n}", To=lget(g, "Who"), SearchCase="CaseSensitive"))
    g.set("Joking", True, OLOF, olof)
    g.set("Told", True, OLOF, olof)
    g.set("T", shared_toast.OLOF_JOKE_AT, OLOF, olof)
    words = g.get("Words", OLOF, olof)
    g.run("TextRenderComponent:K2_SetText", target=words, Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=line))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Bubble", OLOF, olof), bNewHidden=False)
    g.run("SceneComponent:SetHiddenInGame", target=words, NewHidden=False, bPropagateToChildren=False)
    s2 = _side(g)
    avatar = s2.get("Avatar", OLOF, olof)
    s2.branch(inputs.valid(s2, avatar))
    look = s2.get("Look", OLOF_AVATAR, avatar)
    s2.branch(inputs.valid(s2, look))
    s2.run(OLOF_LOOK + ":SetTalking", target=look, Active=True, Text=line)
    head = g.pure("SceneComponent:GetSocketLocation", target=fig, InSocketName="head")
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClinkSound"), Location=head,
          VolumeMultiplier=1.0, PitchMultiplier=g.op("RandomFloatInRange", Min=.95, Max=1.05))
    g.set("OlofReplies", g.op("Add_IntInt", A=g.get("OlofReplies"), B=1))
    g.set("LastOlofReply", line)


def coffee_table(actors, places):
    """(the coffee table's root, the flutes' places in its own frame) as it stands in the export, for the level's instance."""
    found = [a for a in actors if any(str(t).startswith("webId:f-coffeetable-") for t in a.tags)]
    if len(found) != 1:
        raise RuntimeError(f"Expected one coffee table for the New Year flutes, found {len(found)}")
    at = found[0].get_actor_transform()
    return found[0], [u.MathLibrary.inverse_transform_location(at, u.Vector(*p)) for p in places]


def follow_function(bp):
    """FollowTable(): #3491: each flute's place at home, on the table as it stands now."""
    g, _ = pp.function(bp, "FollowTable")
    table = g.get("Table")
    g.set("TableShown", True)
    g.branch(inputs.valid(g, table))
    # (an Actor graph's own bHidden getter means self: build_curtains.py)
    g.set("TableShown", g.pure(SEEN, Lamp=table, result="Visible"))
    spot, i, _ = g.loop(g.get("TableSpots"))
    _set(g, "Places", i, g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=table), Location=spot))


def keys_function(bp, me, C):
    """FluteKeys(): the prompt, the claim on E, and E / the left / the right button on the flutes."""
    name = C["flutes"]["name"]
    g, _ = pp.function(bp, "FluteKeys")
    e = _pressed(g, me, 0, "E")
    click = _pressed(g, me, 1, "LeftMouseButton")
    alt = _pressed(g, me, 2, "RightMouseButton")
    # #2341: the right button toasts with a living room glass in the hand too (no flute)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=alt, B=s.op("Less_IntInt", A=s.get("Holding"), B=0)))
    s.run(me + "GlassToast", Back=False)
    hand = _hand(g)
    # another thing taken into the hand: the flute goes home, full again (the web pockets it; Flute: sent home)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=s.op("GreaterEqual_IntInt", A=s.get("Holding"), B=0), B=s.op("GreaterEqual_IntInt", A=s.get("Held", HAND, hand), B=0)))
    held = s.get("Holding")
    _set(s, "FluteState", held, 0)
    _set(s, "FluteFill", held, s.get("FullFill"))
    _set(s, "FluteUsed", held, False)
    s.set("Holding", -1)
    s.set("SentHome", s.op("Add_IntInt", A=s.get("SentHome"), B=1))
    # nothing for us unless the hand is empty and the game takes input, near the table or with a flute in the hand
    g.set("Hint", "")
    g.set("Claim", False)
    g.branch(g.op("Not_PreBool", A=g.get("FurnitureOff")))
    g.run("Actor:SetActorEnableCollision", g.get("Marker"), bNewActorEnableCollision=False)
    g.branch(g.op("Less_IntInt", A=g.get("Held", HAND, hand), B=0))
    g.branch(pp.out(g.node_of(me + "FluteAllowed"), "Allowed"))
    holding = local_value(g, "Holding_", pp.BOOL, g.op("GreaterEqual_IntInt", A=g.get("Holding"), B=0))
    near = _num(g, g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", inputs.pawn(g)), V2=g.item(g.get("Places"), 0)), "LessEqual", NEAR)
    g.branch(g.op("BooleanOR", A=near, B=holding))
    aim = g.node_of(me + "FluteAim")
    kind = local_value(g, "Kind", pp.INT, pp.out(aim, "Kind"))
    index = local_value(g, "Index", pp.INT, pp.out(aim, "Index"))
    point = local_value(g, "Point", pp.VEC, pp.out(aim, "Point"))
    pad = g.get("HintPad", HAND, hand)
    press = g.op("SelectString", A="Tryck X för att ", B="Tryck E för att ", bPickA=pad)
    full = _num(g, g.item(g.get("FluteFill"), g.op("Max", A=g.get("Holding"), B=0)), "Greater", .01)
    drink = g.op("SelectString", A=g.op("SelectString", A="Tryck RT för att dricka · LT: skåla", B="Klicka för att dricka · högerklick: skåla", bPickA=pad),
                 B=g.op("SelectString", A="LT: skåla", B="Högerklick: skåla", bPickA=pad), bPickA=full)
    take = g.op("BooleanAND", A=g.op("Not_PreBool", A=holding), B=g.op("EqualEqual_IntInt", A=kind, B=1))
    put = g.op("BooleanAND", A=holding, B=g.op("EqualEqual_IntInt", A=kind, B=3))
    words = g.op("SelectString", A=g.pure(S + "Concat_StrStr", A=press, B="ta " + name), B=g.op("SelectString",
                 A=g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=press, B=f"ställa ner {name} · "), B=drink),
                 B=g.op("SelectString", A=drink, B="", bPickA=holding), bPickA=put), bPickA=take)
    g.set("Hint", words)
    # E is ours where it takes or puts a flute (picnic_hand.py: the hand's press ends on a claim marker with collision on)
    claim = g.op("BooleanOR", A=take, B=put)
    g.set("Claim", claim)
    g.run("Actor:SetActorEnableCollision", g.get("Marker"), bNewActorEnableCollision=claim)
    s = _side(g)
    s.branch(s.op("BooleanAND", A=click, B=holding))
    s.run(me + "FluteSip")
    s = _side(g)
    s.branch(s.op("BooleanAND", A=alt, B=holding))
    s.run(me + "FluteToast", Back=False)
    g.branch(e)
    puts = g.fork(g.branch(take), g.y + 600)
    _set(g, "FluteState", index, 1)
    g.set("Holding", index)
    g.set("Takes", g.op("Add_IntInt", A=g.get("Takes"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ClickSound"), Location=point)
    puts.branch(put)
    i = local_value(puts, "Put", pp.INT, puts.get("Holding"))
    _set(puts, "FluteState", i, 2)
    _set(puts, "FlutePos", i, point)
    yaw = pp.out(puts.node_of("KismetMathLibrary:BreakRotator", InRot=puts.pure("Controller:GetControlRotation", target=inputs.controller(puts))), "Yaw")
    _set(puts, "FluteYaw", i, yaw)
    puts.set("Holding", -1)
    puts.set("Puts", puts.op("Add_IntInt", A=puts.get("Puts"), B=1))
    puts.run("GameplayStatics:PlaySoundAtLocation", Sound=puts.get("ClickSound"), Location=point)


def show_function(bp, C):
    """FluteShow(): each flute at home (shown while out), put down, or in front of the camera (HELD.glass, the sip, the toast)."""
    fl = C["flutes"]
    M = fl["motion"]
    (hx, hy, hz), (rx, _, _) = fl["held"]["pos"], fl["held"]["rot"]
    g, _ = pp.function(bp, "FluteShow")
    cam = inputs.camera(g)
    view = local_value(g, "View", pp.ROT, g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    fwd, right, up = (g.op(f, InRot=view) for f in ("GetForwardVector", "GetRightVector", "GetUpVector"))
    k = local_value(g, "K", pp.REAL, g.op("Sin", A=g.op("Multiply_DoubleDouble", A=g.get("SipT"), B=math.pi)))
    t = g.get("ToastT")
    w = local_value(g, "W", pp.REAL, g.op("Sin", A=g.op("Multiply_DoubleDouble", A=t, B=math.pi)))
    jerk = g.op("SelectFloat", A=M["toastJerk"] * 100, B=0, bPickA=g.op("BooleanAND", A=_num(g, t, "Less", M["toastJerkTo"]),
                                                                       B=_num(g, t, "Greater", M["toastJerkFrom"])))
    # web camera frame (x right, y up, z back) -> Unreal: right, up, -forward; metres -> cm
    side = g.op("Add_DoubleDouble", A=hx * 100, B=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=M["sipOffset"][0] * 100),
                                                         B=g.op("Multiply_DoubleDouble", A=w, B=M["toastOffset"][0] * 100)))
    lift = g.op("Add_DoubleDouble", A=hy * 100, B=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=M["sipOffset"][1] * 100),
                                                         B=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=w, B=M["toastOffset"][1] * 100), B=jerk)))
    ahead = g.op("Add_DoubleDouble", A=-hz * 100, B=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=-M["sipOffset"][2] * 100),
                                                           B=g.op("Multiply_DoubleDouble", A=w, B=-M["toastOffset"][2] * 100)))
    hand = local_value(g, "HandAt", pp.VEC, _add(g, eye, _scaled(g, fwd, ahead), _scaled(g, right, side), _scaled(g, up, lift)))
    looking = g.node_of("KismetMathLibrary:BreakRotator", InRot=view)
    # the held tilt and the sip's tip about the camera's right axis (Unreal +Pitch: the top towards the viewer, as the
    # picnic's glass); the toast's lean (rotation.z) as roll
    pitch = g.op("Add_DoubleDouble", A=pp.out(looking, "Pitch"),
                 B=g.op("Add_DoubleDouble", A=math.degrees(rx), B=g.op("Multiply_DoubleDouble", A=k, B=math.degrees(M["sipTip"]))))
    turned = local_value(g, "Turned", pp.ROT, g.op("MakeRotator", Roll=g.op("Multiply_DoubleDouble", A=w, B=-math.degrees(M["toastRoll"])),
                                                        Pitch=pitch, Yaw=pp.out(looking, "Yaw")))
    glass, i, done = g.loop(g.get("Glasses"))
    state = g.item(g.get("FluteState"), i)
    held = g.op("EqualEqual_IntInt", A=state, B=1)
    placed = g.op("EqualEqual_IntInt", A=state, B=2)
    decor = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=state, B=0), B=g.op("BooleanAND", A=g.get("GlassesOut"), B=g.get("TableShown")))
    visible = g.op("BooleanOR", A=g.op("BooleanOR", A=held, B=placed), B=decor)
    shown = local_value(g, "Shown", pp.BOOL, g.op("BooleanAND", A=visible, B=g.op("Not_PreBool", A=g.get("FurnitureOff"))))
    where = g.op("SelectVector", A=hand, B=g.op("SelectVector", A=g.item(g.get("FlutePos"), i), B=g.item(g.get("Places"), i), bPickA=placed), bPickA=held)
    rest = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("SelectFloat", A=g.item(g.get("FluteYaw"), i), B=0, bPickA=placed))
    turn = g.op("SelectRotator", A=turned, B=rest, bPickA=held)
    g.run("Actor:K2_SetActorLocationAndRotation", glass, NewLocation=where, NewRotation=turn, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", glass, bNewHidden=g.op("Not_PreBool", A=shown))
    g.run("Actor:SetActorEnableCollision", g.item(g.get("Picks"), i), bNewActorEnableCollision=g.op("BooleanAND", A=shown, B=g.op("Not_PreBool", A=held)))
    # the champagne: the level of the sips taken (newyear-contract.json flutes.levels, full first), hidden when empty
    fill = g.item(g.get("FluteFill"), i)
    meshes = g.get("WineMeshes")
    level = g.op("Clamp", Value=g.op("Round", A=g.op("Divide_DoubleDouble", A=_num(g, g.get("FullFill"), "Subtract", fill), B=g.get("SipAmount"))),
                 Min=0, Max=g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=meshes), B=1))
    wine = g.item(g.get("WineComps"), i)
    g.run("StaticMeshComponent:SetStaticMesh", wine, NewMesh=g.item(meshes, level))
    g.run("SceneComponent:SetHiddenInGame", wine, NewHidden=g.op("Not_PreBool", A=g.op("BooleanAND", A=shown, B=_num(g, fill, "Greater", .01))),
          bPropagateToChildren=False)
    # #3237: the hand's arm round the flute in the hand (flute_hand.py: BPC_LundenHand.FluteHeld, none otherwise)
    g = g.fork(done, g.y + 400)
    hand = _hand(g)
    none = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Holding"), B=0)), g.y + 300)
    g.set("FluteHeld", g.item(g.get("Glasses"), g.get("Holding")), owner=HAND, target=hand)
    none.set("FluteHeld", none.get("NoFlute"), owner=HAND, target=hand)  # (NoFlute: never set, none)


def hint_function(bp):
    """FluteHint(): the prompt row (the drinks' WBP_LundenDrinksHint, one of our own)."""
    g, _ = pp.function(bp, "FluteHint")
    make = g.fork(g.branch(inputs.valid(g, g.get("HintWidget"))), 600)
    pc = make.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    no_pc = make.fork(make.branch(inputs.valid(make, pc)), 900)
    w = make.named("UserInterface|CreateWidget")
    pp.feed(w, "Class", pp.class_path(drinks_motion.WIDGET))
    pp.feed(w, "OwningPlayer", pc)
    make.step(w)
    make.set("HintWidget", pp.out(w, "ReturnValue"))
    make.run("/Script/UMG.UserWidget:AddToViewport", make.get("HintWidget"), ZOrder=2)
    g = _merge(g, [g.exec, make.exec, no_pc.exec], 1200)
    g.branch(inputs.valid(g, g.get("HintWidget")))
    g.run(pp.class_path(drinks_motion.WIDGET) + ":SetHint", g.get("HintWidget"),
          Words=g.op("SelectString", A="", B=g.get("Hint"), bPickA=g.pure("GameplayStatics:IsGamePaused")))


def sound_functions(bp, C):
    """QueueSound(Kind, From): fireworks.js soundPos -> a pending sound; PlaySounds(): the due ones (sfx.firework's delay)."""
    snd = C["sound"]
    g, p = pp.function(bp, "QueueSound", [("Kind", pp.INT), ("From", pp.VEC)])
    cam = inputs.camera(g)
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    v = local_value(g, "V", pp.VEC, g.op("Subtract_VectorVector", A=p["From"], B=eye))
    d = local_value(g, "D", pp.REAL, g.op("FMax", A=g.op("Divide_DoubleDouble", A=g.op("VSize", A=v), B=100), B=.01))  # m
    # indoors: the player's feet (BPC_LundenStepSurface.FeetInfo, as hand_place.py)
    who = inputs.pawn(g)
    g.set("Indoors", False)
    g.branch(inputs.valid(g, who))
    step = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(STEP)), STEP)
    info = g.node_of(pp.class_path(STEP) + ":FeetInfo", target=step)
    g.set("Indoors", g.op("Not_PreBool", A=pp.out(info, "Outdoor")))
    gain = g.op("Multiply_DoubleDouble", A=g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=snd["near"], B=g.op("Add_DoubleDouble", A=snd["near"],
                B=g.op("Multiply_DoubleDouble", A=d, B=snd["perMetre"])))), B=g.op("SelectFloat", A=snd["indoors"], B=1, bPickA=g.get("Indoors")))
    at = g.op("Add_VectorVector", A=eye, B=_scaled(g, v, g.op("FMin", A=1, B=g.op("Divide_DoubleDouble", A=snd["distance"], B=d))))
    delay = g.op("FMin", A=g.op("Divide_DoubleDouble", A=d, B=snd["speed"]), B=snd["maxDelay"])
    free = local_value(g, "SoundSlot", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("SoundDue"), ItemToFind=1e18))
    g.branch(g.op("GreaterEqual_IntInt", A=free, B=0))
    _set(g, "SoundDue", free, g.op("Add_DoubleDouble", A=inputs.game_time(g), B=delay))
    _set(g, "SoundKind", free, p["Kind"])
    _set(g, "SoundWhere", free, at)
    _set(g, "SoundGain", free, gain)
    g.set("LastSoundGain", gain)
    g.set("LastSoundDelay", delay)
    g.set("LastSoundDistance", d)
    g.set("SoundsQueued", g.op("Add_IntInt", A=g.get("SoundsQueued"), B=1))

    g, _ = pp.function(bp, "PlaySounds")
    now = inputs.game_time(g)
    due, i, _ = g.loop(g.get("SoundDue"))
    g.branch(_num(g, now, "GreaterEqual", due))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(g.get("FireSounds"), g.item(g.get("SoundKind"), i)),
          Location=g.item(g.get("SoundWhere"), i), VolumeMultiplier=g.item(g.get("SoundGain"), i))
    _set(g, "SoundDue", i, 1e18)
    g.set("SoundsPlayed", g.op("Add_IntInt", A=g.get("SoundsPlayed"), B=1))


def build_functions(bp, me, C):
    edge_function(bp, me)
    aim_function(bp)
    allowed_function(bp)
    sip_function(bp, me)
    toast_function(bp, me)
    peer_toast_functions(bp, me)
    follow_function(bp)
    keys_function(bp, me, C)
    show_function(bp, C)
    hint_function(bp)
    sound_functions(bp, C)


def tick(g, me, dt):
    """The flutes' frame (from TickNewYear): the sip's and the toast's fall, the keys, the places, the prompt, the sounds."""
    g.set("SipT", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("SipT"), B=g.op("Multiply_DoubleDouble", A=dt, B=1.6))))
    g.set("ToastT", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("ToastT"),
                                                 B=g.op("Divide_DoubleDouble", A=dt, B=g.get("RaiseSeconds")))))
    g.run(me + "FollowTable")
    g.run(me + "FluteKeys")
    g.run(me + "PollPeerToast")
    g.run(me + "TickOlofReply")
    g.run(me + "FluteShow")
    g.run(me + "FluteHint")
    g.run(me + "PlaySounds")
