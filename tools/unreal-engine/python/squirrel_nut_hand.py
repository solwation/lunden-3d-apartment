"""#2947: shared squirrel nuts (build_squirrel_nuts.py BP_LundenSharedNuts) in BPC_LundenHand.

Spawns BP_LundenSharedNuts on BeginPlay for the local player, blocks local slot switches/takes while a shared nut
request is pending or a nut is held (IsSharedNutBusy in hand_inventory.can_stow), and intercepts E early in TryUse
for taking, holding, and placing shared nuts with generation check and room ack.
"""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Network/Shared/BP_LundenSharedNuts"
FUNCTIONS = ("EnsureSharedNuts", "IsSharedNutBusy")
REACH_SLACK = 5.0  # cm past the first hit (hand_place.py REACH_SLACK)


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def build_helpers(bp):
    """EnsureSharedNuts (BeginPlay) and IsSharedNutBusy (pure check for hand_inventory.can_stow)."""
    g, _ = pp.function(bp, "EnsureSharedNuts")
    owner = g.pure("ActorComponent:GetOwner")
    g.branch(g.op("EqualEqual_ObjectObject", A=owner,
                  B=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=found)))
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", pp.class_path(CONTROL))
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)

    g, _ = pp.function(bp, "IsSharedNutBusy", outputs=[("Busy", pp.BOOL)], pure=True)
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    g.ret(Busy=g.get("SharedHandReserved", pp.class_path(CONTROL), typed))
    g.fork(missing, 300).ret(Busy=False)


def shared_use(h, me, acted_reach):
    """#2947: intercept E early while awaiting a shared nut ack, holding a nut, or aiming at a visible shared nut."""
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    h.run(pp.class_path(CONTROL) + ":SyncSharedNuts", target=typed)
    wants = h.run(pp.class_path(CONTROL) + ":WantsSharedNutUse", target=typed, Hit=h.get("HitActor"))
    unused = h.branch(pp.out(wants, "Wants"))
    # Compute indoor/outdoor put-down spot and snapped camera yaw (same rules as waste_hand.shared_use).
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
    h.run(pp.class_path(CONTROL) + ":UseSharedNut", target=typed, Hit=h.get("HitActor"),
          HasHeld=h.op("BooleanOR", A=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), B=h.get("SheetHeld")),  # #2340
          SpotValid=h.get("PlaceValid"), SpotLocation=h.get("Spot"), SpotYaw=yaw)
    acted_reach(h)
    h = h.fork(unused, h.y + 450)
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return h
