"""Local billiards in the clubhouse (#2679): the web's table game (src/billiards.js) with its physics, rules and board.

BP_LundenBilliards (Generated/Billiards, an interaction listener) runs src/billiardphysics.js and src/billiardrules.js
in table metres from billiard-contract.json (billiard_physics.py, billiard_rules.py). Ordinary E on the table charges a
stroke and the next E strikes along the view with the power built up so far (billiards.js shoot/chargePower); walking
or looking away for chargeGrace cancels. E on the cue rack takes or returns a cue (the table needs one, #1661); E on the
wall board's left half switches Fri lek / 8-boll and on its right half racks a new round. The board shows the web's
lines (drawBoard); a refused press or the power being charged shows on its last line, because Unreal has no badge.
The exported static balls of build_clubhouse.py are hidden at play; this controller's own sixteen balls move.
#2682: through the launcher's room the table is the room's (billiard_shared.py, src/billiards.js onNet); without it, local. Builds after build_clubhouse.py and build_clubhouse_use.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import billiard_physics as physics
import billiard_rules as rules
import billiard_shared as share
import player_parts as pp
import sign_font
from build_clubhouse import LEVEL, PROJECT, material
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, visibility_pick, yaw
from build_network_peers import string_eq

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "billiard-contract.json"
FOLDER = "/Game/Lunden/Generated/Billiards"
ACTOR = FOLDER + "/BP_LundenBilliards"
FLAG = "Lunden.Billiards"
TAG = "billiards:2679"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
IDS = {"table": "billiard-table", "mode": "billiard-mode", "rack": "billiard-rack", "cues": "billiard-cue-rack"}
USE_INTERVAL_SECONDS = .18  # one action per press when the controller repeats a dispatch (as the Lime monitor)
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
K, S, A = "KismetSystemLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:"


def objects(cls):
    return BP.get_object_reference_type(cls)


VARIABLES = {
    # physics (table metres)
    "Positions": pp.array(pp.VEC), "Velocities": pp.array(pp.VEC), "Active": pp.array(pp.BOOL), "Rack": pp.array(pp.VEC),
    "RespotSpots": pp.array(pp.VEC), "Pockets": pp.array(pp.VEC), "FirstHit": pp.INT, "Knocks": pp.INT, "Counted": pp.INT,
    # the table in the world
    "Centre": pp.VEC, "AxisX": pp.VEC, "AxisZ": pp.VEC, "BallActors": pp.array(objects(u.Actor)), "Cue": objects(u.Actor),
    "TablePick": objects(u.Actor), "RackCue": objects(u.Actor),
    "BoardText": objects(u.TextRenderComponent), "ModeText": objects(u.TextRenderComponent),
    # play
    "InShot": pp.BOOL, "Acc": pp.REAL, "StrokeT": pp.REAL, "StrokePull": pp.REAL, "StrokeOrigin": pp.VEC, "StrokeDir": pp.VEC,
    "AimDir": pp.VEC, "Charging": pp.BOOL, "ChargeT": pp.REAL, "ChargeOff": pp.REAL, "HasCue": pp.BOOL, "LastPower": pp.REAL,
    "Strokes": pp.INT, "BlockReason": pp.STRING, "Dirty": pp.BOOL, "NextUseAt": pp.REAL, "Steps": pp.INT,
    **rules.VARIABLES, **share.VARIABLES,
}
EDITABLE = ("Rack", "RespotSpots", "Pockets", "Centre", "AxisX", "AxisZ", "BallActors", "Cue", "TablePick", "BoardText",
            "ModeText", "NoGroups", "AllRemaining", "NoScores", "Groups", "Remaining", "PlayerScores", "Winner", "Message")


def join(g, *parts):
    return rules.join(g, *parts)


def world_graph(bp):
    g, p = pp.function(bp, "TableToWorld", [("Spot", pp.VEC), ("Height", pp.REAL)], [("World", pp.VEC)], pure=True)
    x, z = physics.xy(g, p["Spot"])
    at = physics.add(g, g.get("Centre"), physics.add(g, physics.mul(g, g.get("AxisX"), x), physics.mul(g, g.get("AxisZ"), z)))
    g.ret(World=physics.add(g, at, g.op("MakeVector", X=0, Y=0, Z=p["Height"])))


def draw_balls_graph(bp, base, c, table):
    g, _ = pp.function(bp, "DrawBalls")
    actor, i, _ = g.loop(g.get("BallActors"))
    on = g.item(g.get("Active"), i)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=g.op("Not_PreBool", A=on))
    g.branch(on)
    at = g.pure(base + "TableToWorld", result="World", Spot=g.item(g.get("Positions"), i),
                Height=table["heightCm"] + c["ballR"] * 100)
    g.run("Actor:K2_SetActorLocation", actor, NewLocation=at, bSweep=False, bTeleport=True)


def charge_graph(bp, c):
    g, _ = pp.function(bp, "ChargePower", outputs=[("Power", pp.REAL)])
    x = physics.f(g, "Divide", A=g.get("ChargeT"), B=c["chargeSeconds"])
    whole = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=physics.f(g, "Divide", A=x, B=2)))
    u_ = physics.f(g, "Subtract", A=x, B=physics.f(g, "Multiply", A=2, B=whole))  # x % 2 (x >= 0)
    k = g.op("SelectFloat", A=u_, B=physics.f(g, "Subtract", A=2, B=u_), bPickA=g.op("LessEqual_DoubleDouble", A=u_, B=1))
    power = physics.f(g, "Add", A=c["minPower"], B=physics.f(g, "Multiply", A=1 - c["minPower"], B=k))
    g.ret(Power=g.op("SelectFloat", A=power, B=0, bPickA=g.get("Charging")))


def aim_graph(bp, reach_cm):
    g, _ = pp.function(bp, "AimFromCamera")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=camera))
    forward = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    fx, fy = physics.xy(g, forward)
    flat = g.op("MakeVector", X=fx, Y=fy, Z=0)
    tx = g.op("Dot_VectorVector", A=flat, B=physics.div(g, g.get("AxisX"), 100))
    tz = g.op("Dot_VectorVector", A=flat, B=physics.div(g, g.get("AxisZ"), 100))
    d = physics.vec(g, tx, tz)
    g.branch(g.op("Greater_DoubleDouble", A=g.op("VSize", A=d), B=1e-4))
    g.set("AimDir", g.op("Normal", A=d, Tolerance=1e-8))

    g, _ = pp.function(bp, "Aimed", outputs=[("Aimed", pp.BOOL)])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.fork(g.branch(g.pure(K + "IsValid", Object=camera)), 300).ret(Aimed=False)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    trace = g.node_of(K + "LineTraceSingle", Start=eye, End=physics.add(g, eye, physics.mul(g, ahead, reach_cm)),
                      TraceChannel="TraceTypeQuery1", bTraceComplex=False, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    g.ret(Aimed=g.op("BooleanAND", A=pp.out(trace, "ReturnValue"),
                     B=g.op("EqualEqual_ObjectObject", A=pp.out(hit, "HitActor"), B=g.get("TablePick"))))


def cue_graph(bp, base, c, table):
    g, p = pp.function(bp, "DrawCue", [("Aimed", pp.BOOL)])
    stroking = g.op("Greater_DoubleDouble", A=g.get("StrokeT"), B=0)
    moving = g.pure(base + "IsMoving", result="Moving")
    ready = g.op("BooleanAND", A=g.op("Not_PreBool", A=moving),
                 B=g.op("BooleanAND", A=g.get("HasCue"), B=g.op("BooleanOR", A=p["Aimed"], B=g.get("Charging"))))
    show = g.op("BooleanOR", A=stroking, B=ready)
    g.run("Actor:SetActorHiddenInGame", g.get("Cue"), bNewHidden=g.op("Not_PreBool", A=show))
    g.branch(show)
    origin = g.op("SelectVector", A=g.get("StrokeOrigin"), B=g.item(g.get("Positions"), 0), bPickA=stroking)
    d = g.op("SelectVector", A=g.get("StrokeDir"), B=g.get("AimDir"), bPickA=stroking)
    k = g.op("SelectFloat", A=physics.f(g, "Subtract", A=1, B=physics.f(g, "Divide", A=g.get("StrokeT"), B=c["strokeSeconds"])),
             B=0, bPickA=stroking)
    left = physics.f(g, "Subtract", A=1, B=k)
    swing = physics.f(g, "Subtract", A=physics.f(g, "Multiply", A=g.get("StrokePull"), B=physics.f(g, "Multiply", A=left, B=left)),
                      B=physics.f(g, "Multiply", A=g.op("Sin", A=physics.f(g, "Multiply", A=k, B=3.141592653589793)), B=c["cueTravel"]))
    charged = physics.f(g, "Multiply", A=g.pure(base + "ChargePower", result="Power"), B=c["chargePull"])
    back = g.op("SelectFloat", A=swing, B=charged, bPickA=stroking)
    tip = physics.sub(g, origin, physics.mul(g, d, physics.f(g, "Add", A=2 * c["ballR"], B=back)))
    dx, dz = physics.xy(g, d)
    # the cue's axis, tip to butt (billiards.js placeCue: (-dx, .12, -dz)), in the world
    flat = physics.add(g, physics.mul(g, physics.div(g, g.get("AxisX"), 100), g.op("Multiply_DoubleDouble", A=dx, B=-1)),
                       physics.mul(g, physics.div(g, g.get("AxisZ"), 100), g.op("Multiply_DoubleDouble", A=dz, B=-1)))
    axis = g.op("Normal", A=physics.add(g, flat, "0,0,0.12"), Tolerance=1e-8)
    start = g.pure(base + "TableToWorld", result="World", Spot=tip, Height=table["heightCm"] + c["ballR"] * 100)
    centre = physics.add(g, start, physics.mul(g, axis, c["cueLength"] * 50))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cue"), NewLocation=centre,
          NewRotation=g.op("MakeRotFromZ", Z=axis), bSweep=False, bTeleport=True)


def board_graph(bp, base, texts):
    g, _ = pp.function(bp, "DrawBoard")
    g.set("Dirty", False)
    g.run(base + "Score")
    eight = rules.eq(g, g.get("Mode"), 1)
    over = g.get("Over")
    seat = lambda i: rules.player(g, i)
    title = rules.pick(g, rules.pick(g, join(g, seat(g.get("Winner")), " vinner!"), join(g, "Tur: ", seat(g.get("Turn"))), over),
                       "Biljard · Fri lek", eight)
    target = g.pure(base + "Target", result="Text")
    mode_line = rules.pick(g, rules.pick(g, "Omgången är slut", join(g, "8-boll · Mål: ", target), over),
                           "Fri lek · välj 8-boll för turer och vinnare", eight)

    def score(i):
        group = g.item(g.get("Groups"), i)
        label = rules.pick(g, "hela", "halva", rules.eq(g, group, 1))
        points = join(g, "Poäng: ", rules.num(g, g.item(g.get("PlayerScores"), i)), " / 7 ", label)
        return rules.pick(g, "Grupp ej vald", points, rules.eq(g, group, 0))

    players = join(g, "Spelare 1: ", score(0), "    Spelare 2: ", score(1))
    total = join(g, "Sänkta bollar: ", rules.num(g, g.get("Total")), " / 15")
    charge = join(g, "Laddar stöt: ", rules.num(g, g.op("Round", A=physics.f(
        g, "Multiply", A=g.pure(base + "ChargePower", result="Power"), B=100))), " %")
    seat = share.seat_hint(g)
    idle = rules.pick(g, join(g, texts["seat"], rules.num(g, g.op("Add_IntInt", A=seat, B=1))),
                      "Stöt genom att sikta på biljardbordet", g.op("GreaterEqual_IntInt", A=seat, B=0))
    hint = rules.pick(g, charge, rules.pick(g, idle, g.get("BlockReason"),
                                            g.pure(S + "IsEmpty", InString=g.get("BlockReason"))), g.get("Charging"))
    text = join(g, title, "\n", mode_line, "\n", rules.pick(g, players, total, eight), "\n", g.get("Message"), "\n", hint)
    g.run("TextRenderComponent:K2_SetText", g.get("BoardText"), Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=text))
    modes = rules.pick(g, texts["modes"]["eight"], texts["modes"]["free"], eight)
    g.run("TextRenderComponent:K2_SetText", g.get("ModeText"),
          Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=join(g, "Läge: ", modes)))


def play_graphs(bp, base, c, texts):
    g, p = pp.function(bp, "NewRack", [("NewMode", pp.INT)])
    g.run(base + "ResetRack")
    g.run(base + "RulesReset", NewMode=p["NewMode"])
    g.set("InShot", False)
    g.set("StrokeT", 0)
    g.set("Charging", False)
    g.set("BlockReason", "")
    g.set("Dirty", True)

    g, _ = pp.function(bp, "CancelCharge")
    g.set("Charging", False)
    g.set("ChargeOff", 0)

    g, p = pp.function(bp, "Strike", [("Power", pp.REAL)])
    g.run(base + "AimFromCamera")
    # #2682: a shared table: the room runs the stroke and everybody plays it when its 'S' comes (billiards.js strike)
    local = g.branch(g.get("Shared"))
    g.pure(base + "SendPool", result="Sent", Kind="s", Direction=g.get("AimDir"), Power=p["Power"])
    g.set("LastPower", p["Power"])
    g.set("BlockReason", "")
    g.set("Dirty", True)
    g.ret()
    g = g.fork(local, 300)
    shot = g.pure(base + "PhysicsShoot", result="Shot", Direction=g.get("AimDir"), Power=p["Power"])
    refused = g.branch(shot)
    g.run(A + "Array_Clear", TargetArray=g.get("Pocketed"))  # rules.beginShot
    g.set("InShot", True)
    g.set("Acc", 0)
    g.set("StrokePull", physics.f(g, "Multiply", A=p["Power"], B=c["chargePull"]))
    g.set("StrokeOrigin", g.item(g.get("Positions"), 0))
    g.set("StrokeDir", g.get("AimDir"))
    g.set("StrokeT", c["strokeSeconds"])
    g.set("LastPower", p["Power"])
    g.set("Strokes", g.op("Add_IntInt", A=g.get("Strokes"), B=1))
    g.set("BlockReason", "")
    g.set("Dirty", True)
    no = g.fork(refused, 600)
    no.set("BlockReason", texts["busy"])
    no.set("Dirty", True)

    # billiards.js shoot(camera) with main.js's held-item check
    g, _ = pp.function(bp, "Shoot")
    g.set("BlockReason", "")
    g.set("Dirty", True)

    def refuse(condition, text, cancel=True):
        stop = g.fork(g.branch(condition), g.y + 300)
        if cancel:
            stop.run(base + "CancelCharge")
        stop.set("BlockReason", text)
        stop.ret()

    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    hand = pp.cast_component(g, found, HAND)
    refuse(g.op("Less_IntInt", A=g.get("Held", pp.class_path(HAND), hand), B=0), texts["hand"], cancel=False)
    refuse(g.get("HasCue"), texts["noCue"])
    refuse(g.op("Not_PreBool", A=g.get("Over")), texts["over"])
    busy = g.op("BooleanOR", A=g.op("BooleanOR", A=g.pure(base + "IsMoving", result="Moving"), B=g.get("InShot")),
                B=g.op("Greater_DoubleDouble", A=g.get("WaitT"), B=0))  # (waitT: a request to the room is out)
    refuse(g.op("Not_PreBool", A=busy), texts["busy"])
    start = g.fork(g.branch(g.get("Charging")), g.y + 600)
    start.set("Charging", True)
    start.set("ChargeT", 0)
    start.set("ChargeOff", 0)
    power = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=physics.f(
        g, "Multiply", A=g.pure(base + "ChargePower", result="Power"), B=100))), B=100)
    g.set("LastPower", power)
    g.run(base + "CancelCharge")
    g.run(base + "Strike", Power=g.get("LastPower"))

    g, _ = pp.function(bp, "ToggleCue")
    g.set("HasCue", g.op("Not_PreBool", A=g.get("HasCue")))
    g.branch(g.pure(K + "IsValid", Object=g.get("RackCue")))
    g.run("Actor:SetActorHiddenInGame", g.get("RackCue"), bNewHidden=g.get("HasCue"))

    g, p = pp.function(bp, "Advance", [("Delta", pp.REAL)])
    dt = p["Delta"]
    g.set("WaitT", g.op("FMax", A=0, B=physics.f(g, "Subtract", A=g.get("WaitT"), B=dt)))
    g.set("Acc", g.op("FMin", A=physics.f(g, "Add", A=g.get("Acc"), B=dt), B=c["maxFrame"]))
    g.set("Steps", g.op("FFloor", A=physics.f(g, "Divide", A=g.get("Acc"), B=c["step"])))
    _, stepped = g.count(1, g.get("Steps"))
    g.run(base + "PhysicsStep")
    h = g.fork(stepped, 500)
    h.set("Acc", physics.f(h, "Subtract", A=h.get("Acc"), B=physics.f(h, "Multiply", A=h.op("Conv_IntToDouble", InInt=h.get("Steps")), B=c["step"])))
    h.set("StrokeT", h.op("FMax", A=0, B=physics.f(h, "Subtract", A=h.get("StrokeT"), B=dt)))
    h.run(base + "AimFromCamera")
    aimed = h.pure(base + "Aimed", result="Aimed")
    h.branch(h.get("Charging"))
    h.set("ChargeT", physics.f(h, "Add", A=h.get("ChargeT"), B=dt))
    h.set("ChargeOff", h.op("SelectFloat", A=0, B=physics.f(h, "Add", A=h.get("ChargeOff"), B=dt), bPickA=aimed))
    h.set("Dirty", True)
    lost = h.op("BooleanOR", A=h.op("Greater_DoubleDouble", A=h.get("ChargeOff"), B=c["chargeGrace"]),
                B=h.op("BooleanOR", A=h.pure(base + "IsMoving", result="Moving"), B=h.get("InShot")))
    h.branch(lost)
    h.run(base + "CancelCharge")


def advance_tail(bp, base):
    """The second half of a frame: a finished stroke goes to the rules; balls, cue and board are drawn."""
    g, p = pp.function(bp, "FinishFrame", [("Aimed", pp.BOOL)])
    rolling = g.pure(base + "IsMoving", result="Moving")
    done = g.op("BooleanAND", A=g.get("InShot"), B=g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=g.get("StrokeT"), B=0),
                                                         B=g.op("Not_PreBool", A=rolling)))
    skip = g.branch(done)
    g.set("InShot", False)
    local = g.branch(g.get("HasPending"))
    g.run(base + "FinishNow")  # #2682: the room's stroke ends in its own end snapshot
    ended = g.fork(local, g.y + 300)
    ended.run(base + "EndShot", FirstHit=ended.get("FirstHit"))
    ended.set("Dirty", True)
    draw = g.run(base + "DrawBalls")
    pp.link(skip, pp.inp(draw, "execute"))
    pp.link(ended.exec, pp.inp(draw, "execute"))
    g.run(base + "DrawCue", Aimed=p["Aimed"])
    g.branch(g.get("Dirty"))
    g.run(base + "DrawBoard")


def use_graph(bp, base):
    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(name) for name in BP.list_graph_names(bp)]:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, event)
        graph.remove_nodes([n for n in graph.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
    else:
        graph = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    ident, source = pp.out(entry, "Id"), pp.out(entry, "Source")
    g.branch(g.pure(K + "IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextUseAt")))
    g.set("NextUseAt", g.op("Add_DoubleDouble", A=now, B=USE_INTERVAL_SECONDS))
    def ask(kind, local):
        """#2682: the board's buttons ask the room on a shared table (billiards.js toggleMode / requestRack)."""
        def run(c):
            alone = c.branch(c.get("Shared"))
            c.pure(base + "SendPool", result="Sent", Kind=kind, Direction="1,0,0", Power=1)
            c.run(base + "DrawBoard")
            lc = c.fork(alone, c.y + 150)
            local(lc)
            lc.run(base + "DrawBoard")
        return run

    def plain(action):
        def run(c):
            action(c)
            c.run(base + "DrawBoard")
        return run

    chain = g
    for key, action in (("table", plain(lambda c: c.run(base + "Shoot"))),
                        ("mode", ask("m", lambda c: c.run(base + "NewRack", NewMode=c.op("Subtract_IntInt", A=1, B=c.get("Mode"))))),
                        ("rack", ask("r", lambda c: c.run(base + "NewRack", NewMode=c.get("Mode")))),
                        ("cues", plain(lambda c: c.run(base + "ToggleCue")))):
        other = chain.branch(string_eq(chain, ident, IDS[key]))
        action(chain)
        chain = chain.fork(other, chain.y + 450)

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    found = events.node_of("GameplayStatics:GetAllActorsWithTag", Tag="clubhouse:billiardBall")
    statics = pp.out(found, "OutActors")
    events.run(base + "HideAll", Actors=statics)
    cues = events.node_of("GameplayStatics:GetAllActorsWithTag", Tag="clubhouse:billiardCue")
    events.set("RackCue", events.item(pp.out(cues, "OutActors"), 0))
    events.run(base + "NewRack", NewMode=0)
    events.run(base + "DrawBalls")
    events.run(base + "DrawCue", Aimed=False)
    events.run(base + "DrawBoard")
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 900)
    events.run(base + "ReadRoom")  # #2682
    events.run(base + "Advance", Delta=pp.out(tick, "DeltaSeconds"))
    events.run(base + "FinishFrame", Aimed=events.pure(base + "Aimed", result="Aimed"))


def hide_graph(bp):
    g, p = pp.function(bp, "HideAll", [("Actors", pp.array(objects(u.Actor)))])
    actor, _, _ = g.loop(p["Actors"])
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=True)


def make_controller(contract):
    parent = u.load_class(None, pp.class_path(LISTENER))
    if not parent:
        raise RuntimeError("The stock interaction listener is required")
    digest = hashlib.sha256(json.dumps(contract, sort_keys=True).encode())
    for module in (Path(__file__), Path(physics.__file__), Path(rules.__file__), Path(share.__file__)):
        digest.update(module.read_bytes().replace(b"\r\n", b"\n"))
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest.hexdigest():
        return existing.generated_class()
    if existing:
        # Rebuild in place: deleting a Blueprint whose instances the saved Interaction level holds crashes the editor.
        names = [str(name) for name in BP.list_graph_names(existing)]
        for name in ("EventGraph", "OnInteractableChanged"):
            if name in names:
                editor = pp.GRAPH.get_graph_editor_by_name(existing, name)
                editor.remove_nodes([n for n in editor.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(existing, name)
    bp = existing or BP.create_blueprint_asset_with_parent(ACTOR, parent)
    if not bp:
        raise RuntimeError("Could not create " + ACTOR)
    base = pp.class_path(ACTOR) + ":"
    c, table, texts = contract["constants"], contract["table"], contract["texts"]
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:  # (the PIE test lays the table and reads the state through the instance)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    rules.install(bp, base)  # (Boundary calls NotePocket)
    physics.install(bp, base, contract)
    share.install(bp, base, contract)  # (before Strike, which asks the room)
    world_graph(bp)
    hide_graph(bp)
    draw_balls_graph(bp, base, c, table)
    charge_graph(bp, c)
    aim_graph(bp, c["reach"] * 100)
    cue_graph(bp, base, c, table)
    board_graph(bp, base, texts)
    play_graphs(bp, base, c, texts)
    advance_tail(bp, base)
    use_graph(bp, base)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    ASSETS.set_metadata_tag(bp, FLAG, digest.hexdigest())
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + ACTOR)
    return bp.generated_class()


def text(actors, at, rotation, size, label, colour=(243, 240, 229)):
    actor = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*at), rotation)
    actor.set_actor_label(label)
    actor.tags = [u.Name(TAG)]
    component = actor.get_component_by_class(u.TextRenderComponent)
    component.set_editor_properties({"world_size": size, "text_render_color": u.Color(b=colour[2], g=colour[1], r=colour[0], a=255),
                                     "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                     "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER})
    return sign_font.use(component)


def install(world, actors, contract, cls, door):
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace " + actor.get_actor_label())
    c, table, board = contract["constants"], contract["table"], contract["board"]
    centre, ax, az = (u.Vector(*table[k]) for k in ("centre", "axisX", "axisZ"))
    sphere, cylinder, cube = (ASSETS.load_asset(f"/Engine/BasicShapes/{n}") for n in ("Sphere", "Cylinder", "Cube"))
    shared = {}
    balls = []
    height = table["heightCm"] + c["ballR"] * 100
    for i, (tx, tz) in enumerate(contract["rack"]):
        colour = contract["colours"][i if i < 9 else i - 8]
        ball = actors.spawn_actor_from_class(u.StaticMeshActor, centre + ax * tx + az * tz + u.Vector(0, 0, height))
        ball.set_actor_label(f"Billiard ball {i}")
        ball.tags = [u.Name(TAG), u.Name(f"billiards:ball:{i}")]
        mesh = ball.static_mesh_component
        mesh.set_mobility(u.ComponentMobility.MOVABLE)
        mesh.set_static_mesh(sphere)
        if colour not in shared:
            shared[colour] = material(colour)
        mesh.set_material(0, shared[colour])
        mesh.set_collision_profile_name("NoCollision")
        ball.set_actor_scale3d(u.Vector(1, 1, 1) * (c["ballR"] * 2))
        balls.append(ball)
    cue = actors.spawn_actor_from_class(u.StaticMeshActor, centre + u.Vector(0, 0, height))
    cue.set_actor_label("Billiard cue")
    cue.tags = [u.Name(TAG), u.Name("billiards:cue")]
    cue.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    cue.static_mesh_component.set_static_mesh(cylinder)
    cue.static_mesh_component.set_material(0, material(0x976333))
    cue.static_mesh_component.set_collision_profile_name("NoCollision")
    cue.set_actor_scale3d(u.Vector(.016, .016, c["cueLength"]))
    # the board (facing east into BILJARD) and its two buttons
    face = u.Vector(*board["face"])
    east = yaw(0)
    main = text(actors, (face.x, face.y, face.z + 7), east, 3.6, "Billiard board")
    for key, colour in (("mode", 0x375b51), ("rack", 0x375b51)):
        at = u.Vector(*board["buttons"][key])
        plate = actors.spawn_actor_from_class(u.StaticMeshActor, at - u.Vector(0.3, 0, 0))
        plate.set_actor_label(f"Billiard board {key} button")
        plate.tags = [u.Name(TAG)]
        plate.static_mesh_component.set_static_mesh(cube)
        plate.static_mesh_component.set_material(0, material(colour))
        plate.static_mesh_component.set_collision_profile_name("NoCollision")
        plate.set_actor_scale3d(u.Vector(.004, board["buttonSize"][0] / 100, board["buttonSize"][1] / 100))
    mode_text = text(actors, board["buttons"]["mode"], east, 3.4, "Billiard board mode")
    rack_text = text(actors, board["buttons"]["rack"], east, 3.4, "Billiard board rack")
    rack_text.set_text(u.Text("Starta / Ny omgång"))
    # the ordinary E targets: the table top, the board's two halves and the cue rack
    rail = table["railCm"]
    picks = {
        "table": (table["centre"][:2] + [table["heightCm"] + 5],
                  [(c["width"] * 100) / 2 + rail, (c["length"] * 100) / 2 + rail, 7]),
        "mode": (board["buttons"]["mode"], [4, board["buttonSize"][0] / 2, board["buttonSize"][1] / 2]),
        "rack": (board["buttons"]["rack"], [4, board["buttonSize"][0] / 2, board["buttonSize"][1] / 2]),
        "cues": (contract["cueRack"]["center"], [c / 2 for c in contract["cueRack"]["size"]]),
    }
    proxies = {}
    for key, (centre_xyz, extent) in picks.items():
        at = u.Vector(*centre_xyz)
        button = interactable(actors, door, IDS[key], KIND_BUTTON, centre_xyz, yaw(0), TargetOpen=False,
                              OpenLocation=at, ClosedLocation=at, OpenRotation=yaw(0), ClosedRotation=yaw(0))
        button.tags = [*button.tags, u.Name(TAG)]
        proxy = visibility_pick(actors, button, f"Billiards {key} use", f"billiards:pick:{key}", centre_xyz, extent, yaw(0))
        proxy.tags = [*proxy.tags, u.Name(TAG)]
        proxies[key] = proxy
    controller = actors.spawn_actor_from_class(cls, centre)
    controller.set_actor_label("Billiards controller")
    controller.tags = [u.Name(TAG), u.Name("billiards:controller")]
    controller.set_editor_properties({
        "Rack": [u.Vector(x, z, 0) for x, z in contract["rack"]], "RespotSpots": [u.Vector(x, z, 0) for x, z in contract["respot"]],
        "Pockets": [u.Vector(x, z, 0) for x, z in contract["pockets"]], "Centre": centre, "AxisX": ax, "AxisZ": az,
        "BallActors": balls, "Cue": cue, "TablePick": proxies["table"], "BoardText": main, "ModeText": mode_text,
        "NoGroups": [0, 0], "AllRemaining": [False] + [True] * 15, "NoScores": [0, 0], "Groups": [0, 0],
        "Remaining": [False] + [True] * 15, "PlayerScores": [0, 0], "Winner": -1, "Message": "Skjut fritt",
        **share.DEFAULTS,
    })
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the billiards in the Interaction level")


def validate(actors, contract, cls):
    live = actors.get_all_level_actors()
    controllers = [a for a in live if a.actor_has_tag("billiards:controller")]
    balls = [a for a in live if any(str(t).startswith("billiards:ball:") for t in a.tags)]
    picks = [a for a in live if any(str(t).startswith("billiards:pick:") for t in a.tags)]
    if len(controllers) != 1 or controllers[0].get_class() != cls or len(balls) != 16 or len(picks) != 4:
        raise RuntimeError(f"Expected one billiards controller, 16 balls and 4 picks, found {len(controllers)}, {len(balls)}, {len(picks)}")
    if len(controllers[0].get_editor_property("Rack")) != 16 or len(controllers[0].get_editor_property("Pockets")) != 6:
        raise RuntimeError("The billiards controller differs from the contract")
    u.log(f"LUNDEN_BILLIARDS_OK balls=16 picks=4 respot={len(contract['respot'])} fixtures={len(contract['physics'])}")


def build(check):
    contract = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    cls = u.load_class(None, pp.class_path(ACTOR)) if check else make_controller(contract)
    door = u.load_class(None, pp.class_path(DOOR))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world or not cls or not door:
        raise RuntimeError("The clubhouse's Interaction level and the billiards controller are required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        install(world, actors, contract, cls, door)
    validate(actors, contract, cls)


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
