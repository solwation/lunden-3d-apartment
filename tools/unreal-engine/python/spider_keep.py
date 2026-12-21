"""#3233: laying the Spider-Man suit down and its saved place (src/spidersuit.js takeOff / canTakeOff / saveState /
loadState, main.js's E with nothing in focus), on BP_LundenSpiderSuit (build_spider_suit.py builds it).

The folded suit (its two folds and its E button, whose pick rides on the button) hangs on `FoldRoot`, an empty actor on
the drawer's pivot. LayDown(At, Yaw) takes the suit off (the strand and the wall let go, the stock jump back) and moves
FoldRoot there, off the drawer; E on it then puts it on again wherever it lies. TakeOffKey: E with nothing to use (no pick
box in the view ray, empty hands, not seated), standing on something (not on a wall, a strand or in the air) lays it
SPIDER.drop in front of the feet when that spot is level and clear, else at the feet: the frame after, when that E did
not take a thing or a seat. Indoors too, as the web. F sending it home does not apply (the web's empty-flat view, which
Windows leaves out). Save: KitchenValues `l1007.spidersuit.state` (0 in the drawer, 1 worn, 2 laid down) with .x .y .z
.yaw, written when the state changes and read once at the start."""
import unreal as u

import player_parts as pp
import river_fishing_input as inputs
from build_network_peers import local_value

DROP_CM = 50.0  # src/config.js SPIDER.drop
WEB_DROP = "drop: 0.5, // m in front of the feet where"
REACH = 220.0  # cm, HOLD.reach: E's view ray (a pick box there takes E instead of the lay-down)
HAND, REST = inputs.HAND, inputs.REST
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
SAVE_MAP, KEY = "KitchenValues", "l1007.spidersuit."
FUNCTIONS = ("Unwear", "LayDown", "StandDown", "TakeOffKey", "KeepSuit", "LoadSuit")
VARIABLES = {"Down": pp.BOOL, "DownAt": pp.VEC, "DownYaw": pp.REAL, "Pending": pp.REAL, "WornAt": pp.REAL, "TakeOffs": pp.INT,
             "Loaded": pp.BOOL, "SavedState": pp.INT, "State": pp.INT}


def check_web(repo):
    if WEB_DROP not in (repo / "src/config.js").read_text(encoding="utf-8"):
        raise RuntimeError("src/config.js SPIDER.drop changed: update spider_keep.py DROP_CM")
    text = (repo / "src/spidersuit.js").read_text(encoding="utf-8")
    for line in ("return this.worn && !p.climb && !p.flying && !p.fall && p.pos.y <= p.groundAt(p.pos.x, p.pos.z, p.pos.y) + 0.02;",
                 "if (Math.abs(gy - y) < 0.12 && ![...stat, ...dyn].some((s) => crosses(x, z, fx, fz, s))) { x = fx; z = fz; y = gy; }"):
        if line not in text:
            raise RuntimeError("src/spidersuit.js takeOff changed: update spider_keep.py: " + line)


def _no(g, a):
    return g.op("Not_PreBool", A=a)


def _and(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def build(bp, me, step_path, move_path):
    # Unwear(): wearOff (the strand and the wall let go, the stock jump again)
    g, _ = pp.function(bp, "Unwear")
    g.branch(g.get("Worn"))
    g.run(me + "LetGo")
    g.set("Worn", False)
    g.branch(pp.out(g.node_of("KismetSystemLibrary:IsValid", Object=g.get("Movement")), "ReturnValue"))
    g.set("JumpZVelocity", g.get("StandJump"), move_path, g.get("Movement"))

    # LayDown(At, Yaw): folded there (takeOff with a spot; loadState)
    g, p = pp.function(bp, "LayDown", [("At", pp.VEC), ("Yaw", pp.REAL)])
    g.run(me + "Unwear")
    g.set("Down", True)
    g.set("State", 2)
    g.set("DownAt", p["At"])
    g.set("DownYaw", p["Yaw"])
    root = g.get("FoldRoot")
    g.branch(pp.out(g.node_of("KismetSystemLibrary:IsValid", Object=root), "ReturnValue"))
    g.run("Actor:K2_DetachFromActor", g.get("FoldRoot"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("FoldRoot"), NewLocation=p["At"],
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=p["Yaw"]), bSweep=False, bTeleport=True)
    model, _, done = g.loop(g.get("Model"))
    g.run("Actor:SetActorHiddenInGame", model, bNewHidden=False)
    g = g.fork(done, 400)
    g.set("TakeOffs", g.op("Add_IntInt", A=g.get("TakeOffs"), B=1))

    # StandDown(): takeOff: SPIDER.drop in front of the feet when that is level (12 cm) and clear, else at the feet
    g, _ = pp.function(bp, "StandDown")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    feet = local_value(g, "Feet", pp.VEC, pp.out(g.node_of(pp.class_path(step_path) + ":FeetLocation", g.get("Step")), "Location"))
    yaw = local_value(g, "Look", pp.REAL, g.pure("KismetMathLibrary:BreakRotator", result="Yaw",
                                                   InRot=g.pure("Controller:GetControlRotation", inputs.controller(g))))
    ahead = local_value(g, "Ahead", pp.VEC, g.op("Add_VectorVector", A=feet, B=g.op("MakeVector",
        X=g.op("Multiply_DoubleDouble", A=g.op("DegCos", A=yaw), B=DROP_CM),
        Y=g.op("Multiply_DoubleDouble", A=g.op("DegSin", A=yaw), B=DROP_CM), Z=0.0)))
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the lay-down's ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=who)
    down = g.node_of("KismetSystemLibrary:LineTraceSingleByProfile", Start=g.op("Add_VectorVector", A=ahead, B="0,0,20"),
                     End=g.op("Subtract_VectorVector", A=ahead, B="0,0,30"), ProfileName="Pawn", bTraceComplex=False,
                     ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    there = local_value(g, "There", pp.VEC, pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(down, "OutHit")), "ImpactPoint"))
    across = g.node_of("KismetSystemLibrary:LineTraceSingleByProfile", Start=g.op("Add_VectorVector", A=feet, B="0,0,30"),
                       End=g.op("Add_VectorVector", A=ahead, B="0,0,30"), ProfileName="Pawn", bTraceComplex=False,
                       ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    dz = g.op("Abs", A=g.op("Subtract_DoubleDouble", A=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=there),
                            B=g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=feet)))
    ok = _and(g, _and(g, pp.out(down, "ReturnValue"), g.op("Less_DoubleDouble", A=dz, B=12.0)), _no(g, pp.out(across, "ReturnValue")))
    spot = g.op("SelectVector", A=there, B=feet, bPickA=ok)
    g.run(me + "LayDown", At=spot, Yaw=g.op("Add_DoubleDouble", A=yaw, B=90.0))  # (the folded suit lies across the view, as in its drawer)

    # TakeOffKey(): E with nothing to use while it can come off (canTakeOff); the frame after, unless that E took a thing
    g, _ = pp.function(bp, "TakeOffKey")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    hand = inputs.typed_component(g, who, HAND)
    rest = inputs.typed_component(g, who, REST)
    waiting = g.fork(g.branch(g.op("Less_DoubleDouble", A=g.get("Pending"), B=0.0)), 2400)
    pc = inputs.controller(g)
    pressed = g.op("BooleanOR", A=g.pure("PlayerController:WasInputKeyJustPressed", pc, Key="E"),
                   B=g.pure("PlayerController:WasInputKeyJustPressed", pc, Key="Gamepad_FaceButton_Left"))
    g.branch(pressed)
    g.branch(g.get("Worn"))
    g.branch(g.op("Greater_DoubleDouble", A=inputs.game_time(g), B=g.get("WornAt")))  # (not the E that just put it on)
    g.branch(_no(g, g.op("BooleanOR", A=g.get("Climbing"), B=g.get("Swinging"))))
    g.branch(g.pure("NavMovementComponent:IsMovingOnGround", g.get("Movement")))
    g.branch(g.op("Less_IntInt", A=g.get("Held", HAND, hand), B=0))
    g.branch(g.op("Less_IntInt", A=g.get("Spot", REST, rest), B=0))
    eye, ray = inputs.eye(g), inputs.forward(g)
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the E ray's ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=who)
    seen = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye, End=g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorVector", A=ray, B=f"{REACH},{REACH},{REACH}")),
                     TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    actor = pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(seen, "OutHit")), "HitActor")
    pick = g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=actor), ParentClass="/Script/Engine.TriggerBox")
    g.branch(_no(g, _and(g, pp.out(seen, "ReturnValue"), pick)))
    g.set("Pending", inputs.game_time(g))
    w = waiting
    w.branch(w.op("Greater_DoubleDouble", A=inputs.game_time(w), B=w.get("Pending")))
    hand2 = inputs.typed_component(w, inputs.pawn(w), HAND)
    rest2 = inputs.typed_component(w, inputs.pawn(w), REST)
    used = w.op("BooleanOR", A=w.op("GreaterEqual_IntInt", A=w.get("Spot", REST, rest2), B=0), B=w.op("GreaterEqual_IntInt", A=w.get("Held", HAND, hand2), B=0))
    w.set("Pending", -1.0)
    w.branch(_no(w, used))
    w.branch(w.get("Worn"))
    w.run(me + "StandDown")

    # KeepSuit(): saveState, when the state changed
    g, _ = pp.function(bp, "KeepSuit")
    g.set("State", g.op("SelectInt", A=1, B=g.op("SelectInt", A=2, B=0, bPickA=g.get("Down")), bPickA=g.get("Worn")))
    g.branch(_and(g, g.get("Loaded"), g.op("NotEqual_IntInt", A=g.get("State"), B=g.get("SavedState"))))
    g.set("SavedState", g.get("State"))
    keep = local_value(g, "Keep", pp.BP.get_object_reference_type(u.load_class(None, SAVE)), g.pure(LIBRARY + ":LoadSave", result="Save"))
    at = [pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("DownAt")), k) for k in "XYZ"]
    for name, value in (("state", g.op("Conv_IntToDouble", InInt=g.get("State"))), *zip("xyz", at), ("yaw", g.get("DownYaw"))):
        g.run("BlueprintMapLibrary:Map_Add", TargetMap=g.get(SAVE_MAP, SAVE, keep), Key=KEY + name, Value=value)
    g.run(LIBRARY + ":WriteSave", Save=keep)

    # LoadSuit(): loadState, once there is a player (its Wear needs the pawn)
    g, _ = pp.function(bp, "LoadSuit")
    g.branch(_no(g, g.get("Loaded")))
    g.branch(inputs.valid(g, inputs.pawn(g)))
    keep = local_value(g, "Keep", pp.BP.get_object_reference_type(u.load_class(None, SAVE)), g.pure(LIBRARY + ":LoadSave", result="Save"))
    g.set("Loaded", True)
    held = lambda g, name: pp.out(g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get(SAVE_MAP, SAVE, keep), Key=KEY + name), "Value")  # noqa: E731
    kept = local_value(g, "Kept", pp.INT, g.op("Round", A=held(g, "state")))
    g.set("SavedState", kept)
    g.branch(_no(g, _and(g, g.get("Worn"), g.get("Down"))))
    other = g.branch(g.op("EqualEqual_IntInt", A=kept, B=2))
    g.run(me + "LayDown", At=g.op("MakeVector", X=held(g, "x"), Y=held(g, "y"), Z=held(g, "z")), Yaw=held(g, "yaw"))
    h = g.fork(other, 900)
    h.branch(h.op("EqualEqual_IntInt", A=kept, B=1))
    h.run(me + "Wear")
