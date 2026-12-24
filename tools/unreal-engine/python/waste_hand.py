"""#2898: the rubbish (build_waste.py BP_LundenWaste) in the hand's TryUse, after the drinks and before the stores and the
put-down: waste into a bin under the sink, a bin's bag tied up or a new one put in, a bag into a drop-off container. Gone
sends the held thing home (the thrown waste; an emptied bag, which the waste actor then hides). Present only when
build_waste.py has built the actor."""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Kitchen/BP_LundenWaste"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_waste"
FUNCTIONS = ("IsSharedWasteBusy",)
REACH_SLACK = 5.0  # cm past the first hit (hand_place.py REACH_SLACK)


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def build_busy(bp):
    """Pure check for BPC_LundenHand.can_stow: true while BP_LundenWaste reserves the hand for a shared bag."""
    g, _ = pp.function(bp, "IsSharedWasteBusy", outputs=[("Busy", pp.BOOL)], pure=True)
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    g.ret(Busy=g.get("SharedHandReserved", pp.class_path(CONTROL), typed))
    g.fork(missing, 300).ret(Busy=False)


def shared_use(h, me, acted_reach):
    """#2898: intercept E early while awaiting a shared bag ack, holding a shared bag, or aiming at a shared world bag."""
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    h.run(pp.class_path(CONTROL) + ":SyncSharedBins", target=typed)
    wants = h.run(pp.class_path(CONTROL) + ":WantsSharedUse", target=typed, Hit=h.get("HitActor"))
    unused = h.branch(pp.out(wants, "Wants"))
    # Compute indoor/outdoor put-down spot and snapped camera yaw (same rules as hand_place.PlaceSpot, without Held >= 0).
    h.run(me + ":FindSpot")
    indoor_valid = h.op("BooleanAND",
                        A=h.op("GreaterEqual_DoubleDouble", A=h.get("SpotDistance"), B=0),
                        B=h.op("LessEqual_DoubleDouble", A=h.get("SpotDistance"),
                               B=h.op("Add_DoubleDouble", A=h.get("HitDistance"), B=REACH_SLACK)))
    h.set("PlaceValid", indoor_valid)
    on_top = h.branch(h.op("Not_PreBool", A=h.op("BooleanAND", A=h.get("PlaceValid"),
                                                 B=h.op("GreaterEqual_IntInt", A=h.get("SpotTop"), B=0))))
    outdoor = h.node_of(me + ":OutdoorSpot")
    out_flag, out_found = pp.out(outdoor, "Outdoor"), pp.out(outdoor, "Found")
    h.set("PlaceValid", h.op("BooleanOR",
                             A=h.op("BooleanAND", A=out_flag, B=out_found),
                             B=h.op("BooleanAND", A=h.op("Not_PreBool", A=out_flag), B=h.get("PlaceValid"))))
    join_spot = h.named("Utilities|FlowControl|Sequence")
    h.step(join_spot, exec_out="then_0")
    pp.link(on_top, pp.inp(join_spot, "execute"))
    cam = h.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    view = h.call("KismetMathLibrary:BreakRotator")
    pp.feed(view, "InRot", h.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    steps = h.op("Subtract_IntInt",
                 A=h.op("Round", A=h.op("Divide_DoubleDouble",
                                        A=h.op("Add_DoubleDouble", A=pp.out(view, "Yaw"), B=90),
                                        B=h.get("Turn"))),
                 B=h.get("PlaceTurn"))
    yaw = h.op("Multiply_DoubleDouble", A=h.op("Conv_IntToDouble", InInt=steps), B=h.get("Turn"))
    h.run(pp.class_path(CONTROL) + ":UseSharedBag", target=typed, Hit=h.get("HitActor"),
          HasHeld=h.op("BooleanOR", A=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), B=h.get("SheetHeld")),  # #2340
          SpotValid=h.get("PlaceValid"), SpotLocation=h.get("Spot"), SpotYaw=yaw)
    acted_reach(h)
    h = h.fork(unused, h.y + 450)
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return h


def use(h, acted_reach, return_home):
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    uses = h.run(pp.class_path(CONTROL) + ":UseWaste", target=typed, Hit=h.get("HitActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
    unused = h.branch(pp.out(uses, "Used"))
    kept = h.branch(pp.out(uses, "Gone"))
    return_home(h)
    acted_reach(h.fork(kept, h.y + 200))
    h = h.fork(unused, h.y + 400)
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return h
