"""#2672: the greeter's wave on BPC_LundenLook (src/ghosts.js wave / animate, src/avatar.js armTarget.up).

The web holds the right wrist at armTarget.up(-1, (GHOSTS.wave - waveT) * phaseRate) for GHOSTS.wave s: up beside the
head, swinging side to side, the elbow towards `pole`, solved by its two-bone arm IK (src/olof.js ik). Unreal does the
same on the visible web rig: StepGesture puts that target in the figure's component space (relative to the figure's
own right shoulder joint, so a seated or crouched body keeps its hand up beside its head), and ABP_LundenLook's
two-bone IK on handR (elbowR, shoulderR) reaches it with HandRAlpha. The face smiles while it waves (CueWave, #2671).

The hug (src/hug.js, src/ghosts.js startHug / poseHug): StartHug(Toward, Moves) starts the room's accepted hug for
HUG.duration s at the envelope hugAmount (smoothstep in over `contact`, out from `release`). Both hands go to
HUG.hands (L and R, elbows towards HUG.pole), the head bows HUG.head rad, the face shows the hug cue, and with Moves (a
remote player's figure) the figure turns to the partner and steps half the way in, as the web moves only the drawn body
(the feet's network position stays): the avatar actor's transform relative to what carries it, put back afterwards.
Values: tools/unreal-engine/avatar-social.json (node tools/unreal-engine/avatar-social.mjs).

#2995, the kiss (src/kiss.js, src/ghosts.js startKiss / animate, src/avatar.js update kiss / kissReach): StartKiss(Toward,
Moves, Reach) runs the same embrace at kissAmount (KISS.duration, contact, release) without the arms: the face shows the
kiss cue, the torso leans KISS.lean x reach forward (GestureLeanDeg, ABP_LundenLook's TorsoRot), the head tips up KISS.head
x reach against it, and the body turns to the partner and its hips go KISS.forward x reach in (a remote figure's actor, as
the hug's step). StopEmbrace() lets go early (src/ghosts.js updateHugs / updateKisses): the next StepHug ends it.
EmbraceOffset(Feet, Yaw) gives the player's own figures (BP_LundenMirror's mirror image and first-person body, placed by
the mirror every frame) the same turn and step from where they stand (the web poses selfGhost the same way).

#2957, a carried cat (src/ghostcat.js GhostCat.hands, src/ghosts.js animate): while CarryCat is 1 (BP_LundenPeer.ShowHeldCat)
both hands go to the cat's cradle, the palms beneath its sides at +-carryCat.gripWidth x CarryCatScale (the cat's size),
gripY up and gripZ ahead, the elbows towards carryCat.elbow (StepCarryCat), eased in and out as the wave. A hug takes both
hands, a wave the right one (the web assigns the cat's hands first, then the wave's and the hug's over them).

#2348, typing or away (src/avatartype.js): while PhoneOn (peer_phone.py) and no gesture owns the body, PhoneW rises over
TYPING.up, the right hand holds the phone up (StepCarryPhone), the head bows and the torso leans a little.
"""
import json
import math
from pathlib import Path

import unreal as u

from avatar_life import FnExpr, M

BP = u.BlueprintEditorLibrary
PHONE_DATA = Path(__file__).resolve().parents[1] / "avatar-phone.json"  # #2348
REACH_DATA = Path(__file__).resolve().parents[1] / "avatar-reach.json"  # #2348
# *guess*: the web snaps the arm up and down; Unreal eases the IK in and out over this many seconds (more natural,
# docs/development/unreal.md "Web as source, Unreal may be better")
EASE_SECONDS = 0.15
GRIP_EASE, CARRY_EASE = 14.0, 7.0  # 1/s: config.js AVATAR_GRIP.ease and AVATAR_CARRY.ease
SOCIAL_FUNCTIONS = ("FindKissLift", "PushKissDrop", "StartWave", "StartHug", "StartKiss", "StopEmbrace", "EmbraceOffset", "StepHug", "StepCarryCat", "StepCarryHeld", "StepCarryGrip", "StepCarryPhone", "StartReach", "StepReachPose", "StepCarryReach",
                    "StepGesture",
                    "StartReact", "StepReact", "ReactMouthStep", "StartMouth", "StepMouth",
                    "StartDance", "StepDance", "StepIdle", "StepSleep")


def social_vars():
    REAL = BP.get_basic_type_by_name("real")
    VECTOR = BP.get_struct_type(u.Vector.static_struct())
    BOOL = BP.get_basic_type_by_name("bool")
    TRANSFORM = BP.get_struct_type(u.Transform.static_struct())
    return {"WaveT": REAL, "WaveAlpha": REAL, "WaveRotation": BP.get_struct_type(u.Rotator.static_struct()),
            "HandRTarget": VECTOR, "HandRPole": VECTOR, "HandRAlpha": REAL,
            "HandLTarget": VECTOR, "HandLPole": VECTOR, "HandLAlpha": REAL,
            "HugT": REAL, "HugAmount": REAL, "HugToward": VECTOR, "HugMoves": BOOL, "HugBase": TRANSFORM,
            "GestureHeadPitch": REAL, "CarryCat": REAL, "CarryCatScale": REAL, "CatAlpha": REAL,
            # #2348: the carry pose of what another player holds (peer_held.py sets them; component space, the poles from
            # the shoulders), HeldArm 0/1 and its eased weight
            "HeldArm": REAL, "HeldAlpha": REAL, "HeldTwo": BOOL, "HeldRAt": VECTOR, "HeldRPole": VECTOR,
            "HeldLAt": VECTOR, "HeldLPole": VECTOR,
            # #2348: the fingers round it (peer_held.py HeldGrip: 0 free, 1 cylinder, 2 pistol, 3 pinch, 4 flat), each grip
            # morph's eased weight, and the torso's lean under a heavy thing: its aim and the eased angle (degrees)
            "HeldGrip": BP.get_basic_type_by_name("int"), "GripCylinder": REAL, "GripPistol": REAL, "GripPinch": REAL,
            "GripFlat": REAL, "CarryLeanTarget": REAL, "CarryLeanDeg": REAL,
            # #2348: the phone while another player types or is away (peer_phone.py sets PhoneOn): its linear weight (the
            # phone shows from AVATAR_SMARTPHONE.show), the eased one, the head down and the torso's lean (degrees)
            "PhoneOn": BOOL, "PhoneW": REAL, "PhoneS": REAL, "PhoneHeadDeg": REAL, "PhoneLeanDeg": REAL,
            # #2348: the torso's lean while aiming a weapon (peer_held.py)
            "AimLeanDeg": REAL,
            # #2348: a reach for a door handle or a thing since ReachT s (< 0: none) towards ReachAt (world); ReachOk
            # from peer_reach.py; its weight, the used side (+1 left, -1 right, 0 none) with each arm's weight, the
            # squat (0 … 1 of a full one), the head down and the lean (degrees)
            "ReachT": REAL, "ReachAt": VECTOR, "ReachOk": BOOL, "ReachW": REAL, "ReachSide": REAL, "ReachR": REAL,
            "ReachL": REAL, "ReachCrouch": REAL, "ReachHeadDeg": REAL, "ReachLeanDeg": REAL,
            # #2995: the embrace is a kiss (no arms), its reach 0 … 1, the torso's lean forward (deg), the arms' weight
            "HugKiss": BOOL, "KissReach": REAL, "GestureLeanDeg": REAL, "HugArms": REAL,
            # #3207: how far (world cm, >= 0) the kiss lowers this figure's hips at full kiss (the web's kissLift x tall)
            "KissLift": REAL,
            # #3210: the BIO reaction's hips shake (m, + up: src/reactpose.js `dy`), through PushKissDrop
            "ReactDy": REAL,
            # #2996: a BIO reaction (kind 0 cry, 1 laugh, 2 scream) since ReactT s (< 0: none), its blend and mouth
            "ReactT": REAL, "ReactKind": BP.get_basic_type_by_name("int"), "ReactAmt": REAL, "ReactMouth": REAL,
            # #3026: the dance (0 none, 1 floss, 2 Gangnam Style), its clock (s), each one's blend, their sum, and how far
            # the hips sink (m)
            "DanceKind": BP.get_basic_type_by_name("int"), "DanceClock": REAL, "DanceFloss": REAL, "DanceGang": REAL,
            "DanceAmt": REAL, "DanceDrop": REAL,
            # #3224: a sip / bite (kind 0 sip, 1 bite) since MouthT s (< 0: none) and its weight
            "MouthT": REAL, "MouthKind": BP.get_basic_type_by_name("int"), "MouthW": REAL,
            # #2348: a knocked-out figure's arms hang slack (peer_knock.py KnockStep): no arm IK after the gestures
            "ArmsSlack": BOOL}


def social_defaults():
    """No hug runs until StartHug (HugT < 0: none)."""
    return {"HugT": -1.0, "CarryCatScale": 1.0, "ReactT": -1.0, "MouthT": -1.0, "ReachT": -1.0}


def _arm(fn, fig, socket, hand, pole_web):
    """(target, pole) in component space: the web's figure-frame hand position as it is (the component's origin is the
    feet, as the web figure's), and the elbow's pole from the shoulder joint `socket`."""
    joint = fn.f(M + "BreakTransform", pin="Location",
                 InTransform=fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=socket, TransformSpace="RTS_Component"))
    return ("%f,%f,%f" % web_to_component(*hand),
            fn.f(M + "Add_VectorVector", A=joint, B="%f,%f,%f" % web_to_component(*pole_web)))


def _embrace_shift(fn, gap_x, gap_y, H, K):
    """The embrace's step towards the partner (cm, Unreal x/y) for the gap (gap_x, gap_y) from the body's rest place:
    a hug (src/ghosts.js poseHug) half the way in less HUG.gap, a kiss (src/avatar.js: the hips KISS.forward x reach
    forward) that far towards the partner; both at the envelope HugAmount."""
    return FnExpr(fn, {"dx": gap_x, "dy": gap_y, "a": fn.get("HugAmount"), "gap": float(H["gap"]) * 100.0,
                       "kiss": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.get("HugKiss")), "reach": fn.get("KissReach"),
                       "fwd": float(K["forward"]) * 100.0}).run("""
        dist = sqrt(dx * dx + dy * dy)
        step = select(kiss > 0.5, fwd * reach, max(0, dist - gap) / 2)
        shift = step * a / max(dist, 0.001)
        sx = dx * shift
        sy = dy * shift
    """)


def build_hug_functions(bp, social, helpers):
    Fn = helpers["Fn"]
    REAL, BOOL = helpers["REAL"], helpers["BOOL"]
    VECTOR = BP.get_struct_type(u.Vector.static_struct())
    H, K = social["hug"], social["kiss"]
    owner = lambda fn: fn.f("ActorComponent:GetOwner")
    root = lambda fn: fn.f("Actor:K2_GetRootComponent", self_=owner(fn))

    # FindKissLift(Toward): #3207 src/ghosts.js startKiss `lift`: the taller of the pair lowers its hips by the difference
    # of the two mouths (feet + tall x KISS.mouthHeight). The partner is the other BP_LundenAvatar nearest to `Toward` (its
    # feet): a peer's figure, or our first-person body / mirror image when a peer kisses us (both have our height).
    mouth = float(K["mouthHeight"]) * 100.0
    avatar_path = helpers["AVATAR_CLASS"]
    avatar_cls = u.load_class(None, avatar_path)
    fn = Fn(bp, "FindKissLift", [("Toward", VECTOR)])
    fn.local("Best", REAL, "1e12")
    fn.local("BestTall", REAL, "0")
    fn.set("KissLift", 0.0)
    me = helpers["cast"](fn, owner(fn), avatar_cls)
    everyone = fn.exec_call("GameplayStatics:GetAllActorsOfClass", ActorClass=avatar_path)
    loop = fn.macro("ForEachLoop", Array=helpers["out"](everyone, "OutActors"))
    fn.cur = helpers["out"](loop, "LoopBody")
    cand = helpers["out"](loop, "Array Element")
    fn.cur, _ = fn.branch(fn.f(M + "NotEqual_ObjectObject", A=cand, B=owner(fn)))
    typed = helpers["cast"](fn, cand, avatar_cls)
    gap = fn.f(M + "Subtract_VectorVector", A=fn.f("Actor:K2_GetActorLocation", self_=typed), B=fn.params["Toward"])
    d2 = FnExpr(fn, {"dx": fn.f(M + "BreakVector", pin="X", InVec=gap), "dy": fn.f(M + "BreakVector", pin="Y", InVec=gap)}).run(
        "d = dx * dx + dy * dy")["d"]
    fn.cur, _ = fn.branch(fn.f(M + "Less_DoubleDouble", A=d2, B=fn.lget("Best")))
    fn.set("Best", d2, local=True)
    fn.set("BestTall", helpers["other_get"](fn, typed, "HeightScale", avatar_path), local=True)
    fn.cur = helpers["out"](loop, "Completed")
    fn.cur, _ = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.lget("Best"), B=1e11))
    lift = FnExpr(fn, {"az": fn.f(M + "BreakVector", pin="Z", InVec=fn.f("Actor:K2_GetActorLocation", self_=me)),
                       "at": helpers["other_get"](fn, me, "HeightScale", avatar_path),
                       "bz": fn.f(M + "BreakVector", pin="Z", InVec=fn.params["Toward"]), "bt": fn.lget("BestTall"),
                       "m": mouth}).run("l = max(0, (az + at * m) - (bz + bt * m))")["l"]
    fn.set("KissLift", lift)
    fn.finish()
    BP.compile_blueprint(bp)

    # PushKissDrop(): #3207 src/avatar.js update: hipY + kissLift x kiss, on the standard figure's scale (BP_LundenAvatar.
    # KissDrop, which ABP_LundenAvatar adds to the crouch's pelvis offset; the feet stay planted)
    fn = Fn(bp, "PushKissDrop", [])
    me = helpers["cast"](fn, owner(fn), avatar_cls)
    drop = FnExpr(fn, {"l": fn.get("KissLift"), "k": fn.get("CueKiss"),
                       "dy": fn.get("ReactDy"), "dance": fn.get("DanceDrop"),
                       "s": fn.f(M + "BreakVector", pin="Z", InVec=fn.get("FigureScale"))}).run("d = (l * k - dy * 100) / max(s, 0.1) + dance * 100")["d"]
    helpers["other_set"](fn, me, "KissDrop", avatar_path, drop)
    fn.finish()
    BP.compile_blueprint(bp)

    # StartHug(Toward, Moves) / StartKiss(Toward, Moves, Reach): src/ghosts.js startHug / startKiss for one side: the wave
    # stops, the embrace starts towards `Toward` (the partner's feet, world cm). One already running keeps its rest transform.
    for name, kiss in (("StartHug", False), ("StartKiss", True)):
        fn = Fn(bp, name, [("Toward", VECTOR), ("Moves", BOOL)] + ([("Reach", REAL)] if kiss else []))
        fn.exec_call(helpers["mine"]("FindKissLift"), Toward=fn.params["Toward"]) if kiss else fn.set("KissLift", 0.0)
        for fresh in (True, False):
            if fresh:
                fn.cur, running = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get("HugT"), B=0.0))
                fn.set("HugBase", fn.f("SceneComponent:GetRelativeTransform", self_=root(fn)))
                fn.set("HugMoves", fn.params["Moves"])
            else:
                fn.cur = running
            fn.set("HugToward", fn.params["Toward"])
            fn.set("HugKiss", kiss)
            fn.set("KissReach", fn.f(M + "FClamp", Value=fn.params["Reach"], Min=0.0, Max=1.0) if kiss else 0.0)
            fn.set("HugT", 0.0)
            fn.set("WaveT", 0.0)
            fn.finish(fresh=not fresh)
        BP.compile_blueprint(bp)

    # StopEmbrace(): #2995 let go early (src/ghosts.js updateHugs / updateKisses); the next StepHug puts the body back
    fn = Fn(bp, "StopEmbrace", [])
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("HugT"), B=0.0))
    fn.set("HugT", 1000.0)
    fn.finish()
    BP.compile_blueprint(bp)

    # EmbraceOffset(Feet, Yaw) -> Feet, Yaw: #2995 the player's own figures, placed by BP_LundenMirror every frame at
    # (Feet, Yaw): turned to the partner and stepped in as a remote figure's actor is (the web's selfGhost.poseHug / kiss)
    fn = Fn(bp, "EmbraceOffset", [("Feet", VECTOR), ("Yaw", REAL)], [("OutFeet", VECTOR), ("OutYaw", REAL)])
    hold, none = fn.branch(fn.f(M + "Greater_DoubleDouble", A=fn.get("HugAmount"), B=0.0))
    fn.cur = none
    fn.finish(fresh=True, OutFeet=fn.params["Feet"], OutYaw=fn.params["Yaw"])
    fn.cur = hold
    gap = fn.f(M + "Subtract_VectorVector", A=fn.get("HugToward"), B=fn.params["Feet"])
    dx = fn.f(M + "BreakVector", pin="X", InVec=gap)
    dy = fn.f(M + "BreakVector", pin="Y", InVec=gap)
    e = _embrace_shift(fn, dx, dy, H, K)
    turn = fn.f(M + "NormalizeAxis", Angle=fn.f(M + "Subtract_DoubleDouble", A=fn.f(M + "DegAtan2", Y=dy, X=dx), B=fn.params["Yaw"]))
    fn.finish(fresh=True, OutFeet=fn.f(M + "Add_VectorVector", A=fn.params["Feet"], B=fn.f(M + "MakeVector", X=e["sx"], Y=e["sy"], Z=0.0)),
              OutYaw=fn.f(M + "Add_DoubleDouble", A=fn.params["Yaw"], B=fn.f(M + "Multiply_DoubleDouble", A=turn, B=fn.get("HugAmount"))))
    BP.compile_blueprint(bp)

    # StepHug(Delta)
    fn = Fn(bp, "StepHug", [("Delta", REAL)])
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("HugT"), B=0.0))
    fn.set("HugT", fn.f(M + "Add_DoubleDouble", A=fn.get("HugT"), B=fn.params["Delta"]))
    kiss = lambda a, b: fn.f(M + "SelectFloat", A=float(a), B=float(b), bPickA=fn.get("HugKiss"))  # noqa: E731
    over, on = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("HugT"), B=kiss(K["duration"], H["duration"])))
    # over: let go, back on its own feet
    fn.cur = over
    fn.set("HugT", -1.0)
    fn.set("HugAmount", 0.0)
    fn.set("HugArms", 0.0)
    fn.set("CueHug", 0.0)
    fn.set("CueKiss", 0.0)
    fn.exec_call(helpers["mine"]("PushKissDrop"))  # #3207: back on its hips
    fn.set("GestureHeadPitch", 0.0)
    fn.set("GestureLeanDeg", 0.0)
    fn.cur, _ = fn.branch(fn.get("HugMoves"))
    fn.exec_call("Actor:K2_SetActorRelativeTransform", self_=owner(fn), NewRelativeTransform=fn.get("HugBase"))
    fn.finish()
    fn.cur = on
    amount = FnExpr(fn, {"t": fn.get("HugT"), "c": kiss(K["contact"], H["contact"]), "r": kiss(K["release"], H["release"]),
                         "d": kiss(K["duration"], H["duration"])}).run("a = smooth(0, c, t) * (1 - smooth(r, d, t))")["a"]
    fn.set("HugAmount", amount)
    fn.set("HugArms", fn.f(M + "SelectFloat", A=0.0, B=fn.get("HugAmount"), bPickA=fn.get("HugKiss")))
    fn.set("CueHug", fn.get("HugArms"))
    fn.set("CueKiss", fn.f(M + "SelectFloat", A=fn.get("HugAmount"), B=0.0, bPickA=fn.get("HugKiss")))
    fn.exec_call(helpers["mine"]("PushKissDrop"))  # #3207: the taller one's hips sink
    # the head: the hug bows HUG.head, the kiss tips it up KISS.head x reach (GestureHeadPitch: + bows; #3207 measured in
    # PIE, test_player_kiss's head tilt: before #3207 it was applied the other way, so the kiss's head went down)
    deg = 180.0 / math.pi
    head = FnExpr(fn, {"a": fn.get("HugAmount"), "k": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.get("HugKiss")),
                       "reach": fn.get("KissReach")}).run(
        f"h = a * select(k > 0.5, -{float(K['head']) * deg} * reach, {float(H['head']) * deg})\n"
        f"lean = a * k * {float(K['lean']) * deg} * reach")
    fn.set("GestureHeadPitch", head["h"])
    fn.set("GestureLeanDeg", head["lean"])
    fig = fn.get("Figure")
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fig))
    px, py, pz = H["pole"]
    for socket, key, pole in (("shoulderR", "R", (-px, py, pz)), ("shoulderL", "L", (px, py, pz))):
        target, elbow = _arm(fn, fn.get("Figure"), socket, H["hands"][key], pole)
        fn.set(f"Hand{key}Target", target)
        fn.set(f"Hand{key}Pole", elbow)
    fn.cur, _ = fn.branch(fn.get("HugMoves"))
    parent = fn.f("SceneComponent:GetAttachParent", self_=root(fn))
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=parent))
    rest = fn.f(M + "ComposeTransforms", A=fn.get("HugBase"),
                B=fn.f("SceneComponent:K2_GetComponentToWorld", self_=fn.f("SceneComponent:GetAttachParent", self_=root(fn))))
    fn.local("Rest", BP.get_struct_type(u.Transform.static_struct()))
    fn.set("Rest", rest, local=True)
    at = fn.f(M + "BreakTransform", pin="Location", InTransform=fn.lget("Rest"))
    rest_yaw = fn.f(M + "BreakRotator", pin="Yaw", InRot=fn.f(M + "BreakTransform", pin="Rotation", InTransform=fn.lget("Rest")))
    gap = fn.f(M + "Subtract_VectorVector", A=fn.get("HugToward"), B=at)
    dx = fn.f(M + "BreakVector", pin="X", InVec=gap)
    dy = fn.f(M + "BreakVector", pin="Y", InVec=gap)
    e = _embrace_shift(fn, dx, dy, H, K)
    face = fn.f(M + "DegAtan2", Y=dy, X=dx)
    turn = fn.f(M + "NormalizeAxis", Angle=fn.f(M + "Subtract_DoubleDouble", A=face, B=rest_yaw))
    yaw = fn.f(M + "Add_DoubleDouble", A=rest_yaw, B=fn.f(M + "Multiply_DoubleDouble", A=turn, B=fn.get("HugAmount")))
    fn.exec_call("Actor:K2_SetActorLocationAndRotation", self_=owner(fn),
                 NewLocation=fn.f(M + "Add_VectorVector", A=at, B=fn.f(M + "MakeVector", X=e["sx"], Y=e["sy"], Z=0.0)),
                 NewRotation=fn.f(M + "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)


def _join(fn, *pins):
    """Join exec pins into one chain (a Sequence fed from each; the chain goes on from its first output)."""
    seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    for pin in pins:
        if not pin.try_create_connection(BP.find_execute_pin(seq)):
            raise RuntimeError("Could not join an exec pin")
    found = [q for q in BP.list_output_pins(seq) if str(q.get_pin_name()).lower().replace(" ", "_") == "then_0"]
    fn.cur = found[0]


def build_react_functions(bp, social, helpers):
    """#2996: src/reactpose.js reactionPose on BPC_LundenLook. StartReact(Kind) starts kind Kind of REACT.kinds for
    REACT.duration s (src/ghosts.js startReact); StepReact(Delta) (after StepGesture) blends it in and out over REACT.ease:
    the face's cue (CueCry / CueLaugh / CueScream), the torso's lean and the head (GestureLeanDeg / GestureHeadPitch, the
    web's signs turned: there - is forward and + is up), both hands to the web's targets around the hips (hands over the
    face, holding the belly, up beside the head) with their elbows' poles, and the open mouth (ReactMouth, which
    ReactMouthStep lays over the talking mouth). Not while a hug or kiss runs (src/ghosts.js: react only when neither).
    #3210: the hips shake by `dy` (ReactDy through PushKissDrop: BP_LundenAvatar.KissDrop, the crouch's pelvis offset).
    *Approximation*: the small per-phase wobble of the cry's and the scream's hands is left out; the hips are found from the right shoulder joint (the web's standing shoulder offset), so the hands follow
    the torso as it leans."""
    Fn = helpers["Fn"]
    REAL, INT = helpers["REAL"], BP.get_basic_type_by_name("int")
    R, W = social["react"], social["wave"]
    kinds = R["kinds"]
    deg = 180.0 / math.pi

    fn = Fn(bp, "StartReact", [("Kind", INT)])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "GreaterEqual_IntInt", A=fn.params["Kind"], B=0),
                                 fn.f(M + "Less_IntInt", A=fn.params["Kind"], B=len(kinds))))
    fn.set("ReactKind", fn.params["Kind"])
    fn.set("ReactT", 0.0)
    fn.finish()
    BP.compile_blueprint(bp)

    fn = Fn(bp, "StepReact", [("Delta", REAL)])
    fn.local("Hugging", helpers["BOOL"])
    fn.local("Hips", BP.get_struct_type(u.Vector.static_struct()))
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("ReactT"), B=0.0))
    fn.set("ReactT", fn.f(M + "Add_DoubleDouble", A=fn.get("ReactT"), B=fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25)))
    fn.set("Hugging", fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("HugT"), B=0.0), local=True)
    # over, or held off by a hug / kiss: no pose (the hug's own StepHug owns the lean and the head then)
    over, on = fn.branch(fn.any(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("ReactT"), B=float(R["duration"])), fn.lget("Hugging")))
    fn.cur = over
    for cue in ("CueCry", "CueLaugh", "CueScream"):
        fn.set(cue, 0.0)
    fn.set("ReactAmt", 0.0)
    fn.set("ReactMouth", 0.0)
    fn.set("ReactDy", 0.0)
    fn.exec_call(helpers["mine"]("PushKissDrop"))  # #3210: the hips back
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("ReactT"), B=float(R["duration"])))
    fn.set("ReactT", -1.0)
    fn.cur, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.lget("Hugging")))
    fn.set("GestureLeanDeg", 0.0)
    fn.set("GestureHeadPitch", 0.0)
    fn.finish(fresh=True)
    fn.cur = on
    kind_is = lambda i: fn.f(M + "EqualEqual_IntInt", A=fn.get("ReactKind"), B=i)  # noqa: E731
    one = lambda i: fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=kind_is(i))  # noqa: E731
    per = lambda key: f"(cc * {float(kinds[0][key])} + cl * {float(kinds[1][key])} + cs * {float(kinds[2][key])})"  # noqa: E731
    e = FnExpr(fn, {"t": fn.get("ReactT"), "cc": one(0), "cl": one(1), "cs": one(2), "dur": float(R["duration"]),
                    "ease": float(R["ease"]), "tau": 2.0 * math.pi, "deg": deg}).run(f"""
        amt = smooth(0, 1, t / ease) * smooth(0, 1, (dur - t) / ease)
        ph = t * {per("hz")} * tau
        sn = sin(ph)
        half = sin(ph * 0.5)
        lean = amt * ({per("lean")} + cl * 0.05 * sn)
        head = amt * ({per("head")} + cc * 0.05 * half + cl * 0.06 * sn + cs * 0.03 * sn)
        m0 = cc * ({float(kinds[0]["mouth"])} + 0.2 * abs(half)) + cl * {float(kinds[1]["mouth"])} * (0.55 + 0.45 * abs(sn)) + cs * ({float(kinds[2]["mouth"])} - 0.08 * abs(sn))
        mouth = m0 * smooth(0, 1, amt * 3)
        leanDeg = 0 - lean * deg
        headDeg = 0 - head * deg
        dy = amt * (cc * {float(kinds[0]["shake"])} * sn + cl * {float(kinds[1]["shake"])} * abs(sn) + cs * {float(kinds[2]["shake"])} * sn)
    """)
    fn.set("ReactAmt", e["amt"])
    fn.set("ReactMouth", e["mouth"])
    fn.set("ReactDy", e["dy"])  # #3210: the hips shake (src/reactpose.js dy)
    fn.exec_call(helpers["mine"]("PushKissDrop"))
    fn.set("GestureLeanDeg", e["leanDeg"])
    fn.set("GestureHeadPitch", e["headDeg"])
    for i, cue in enumerate(("CueCry", "CueLaugh", "CueScream")):
        fn.set(cue, fn.f(M + "Multiply_DoubleDouble", A=fn.get("ReactAmt"), B=one(i)))
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))
    # the hips (component space, cm) from the right shoulder joint: the web's shoulder sits (sx, sy - HIP, sz) from them,
    # and the reaction's hips HIP - hipDrop
    sx, sy, sz = W["shoulder"]
    socket_at = lambda socket: fn.f(M + "BreakTransform", pin="Location", InTransform=fn.f(  # noqa: E731
        "SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName=socket, TransformSpace="RTS_Component"))
    hx, hy, hz = web_to_component(sx, sy - float(R["hip"]) + float(R["hipDrop"]), sz)
    fn.set("Hips", fn.f(M + "Subtract_VectorVector", A=socket_at("shoulderR"), B="%f,%f,%f" % (hx, hy, hz)), local=True)
    vec = lambda v: "%f,%f,%f" % v  # noqa: E731
    pick = lambda vs: fn.f(M + "SelectVector", A=vec(vs[0]), bPickA=kind_is(0),  # noqa: E731
                           B=fn.f(M + "SelectVector", A=vec(vs[1]), B=vec(vs[2]), bPickA=kind_is(1)))
    for key, socket in (("L", "shoulderL"), ("R", "shoulderR")):
        at = [web_to_component(*kd["hands"][key]["at"]) for kd in kinds]
        pole = [web_to_component(*kd["hands"][key]["pole"]) for kd in kinds]
        # (only a hand no more busy than the reaction: a wave or a carried cat keeps it, src/avatar.js `if (!hands.L)`)
        fn.cur, busy = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get(f"Hand{key}Alpha"), B=fn.get("ReactAmt")))
        fn.set(f"Hand{key}Target", fn.f(M + "Add_VectorVector", A=fn.lget("Hips"), B=pick(at)))
        fn.set(f"Hand{key}Pole", fn.f(M + "Add_VectorVector", A=socket_at(socket), B=pick(pole)))
        fn.set(f"Hand{key}Alpha", fn.get("ReactAmt"))
        _join(fn, fn.cur, busy)
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # ReactMouthStep(): after StepTalking, the reaction's open mouth over the talking one (src/avatar.js: the max)
    fn = Fn(bp, "ReactMouthStep", [])
    fn.cur, _ = fn.branch(fn.f(M + "Greater_DoubleDouble", A=fn.get("ReactMouth"), B=0.0))
    fn.set("MouthValue", fn.f(M + "FMax", A=fn.get("MouthValue"), B=fn.get("ReactMouth")))
    fn.finish()
    BP.compile_blueprint(bp)


def build_mouth_functions(bp, social, helpers):
    """#3224: src/avatarmouth.js mouthPose on BPC_LundenLook (src/ghosts.js startMouth / animate, #2160). StartMouth(Kind)
    starts another player's sip (0) or bite (1) of MOUTH; StepMouth(Delta) (after StepReact) runs it for its `dur` s at
    mouthWeight (smoothstep up over `up`, held, down over `down`): the right wrist to the mouth in the figure's frame with
    its elbow towards `pole` (blended over the hand's other target by the weight: only while no hand is busier, as
    blendHand over the web's hands), the head tipped back by `head` and the torso leaned back by `lean` (GestureHeadPitch
    / GestureLeanDeg, + bows / leans forward there). Not over a hug, a kiss or a BIO reaction, which own the head then."""
    Fn = helpers["Fn"]
    REAL, INT = helpers["REAL"], BP.get_basic_type_by_name("int")
    kinds = social["mouth"]["kinds"]
    deg = 180.0 / math.pi

    fn = Fn(bp, "StartMouth", [("Kind", INT)])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "GreaterEqual_IntInt", A=fn.params["Kind"], B=0),
                                 fn.f(M + "Less_IntInt", A=fn.params["Kind"], B=len(kinds))))
    fn.set("MouthKind", fn.params["Kind"])
    fn.set("MouthT", 0.0)
    fn.finish()
    BP.compile_blueprint(bp)

    fn = Fn(bp, "StepMouth", [("Delta", REAL)])
    fn.local("Owned", helpers["BOOL"])
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("MouthT"), B=0.0))
    fn.set("MouthT", fn.f(M + "Add_DoubleDouble", A=fn.get("MouthT"), B=fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25)))
    fn.set("Owned", fn.any(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("HugT"), B=0.0),
                           fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("ReactT"), B=0.0)), local=True)
    bite = fn.f(M + "EqualEqual_IntInt", A=fn.get("MouthKind"), B=1)
    per = lambda key: fn.f(M + "SelectFloat", A=float(kinds[1][key]), B=float(kinds[0][key]), bPickA=bite)  # noqa: E731
    e = FnExpr(fn, {"t": fn.get("MouthT"), "dur": per("dur"), "up": per("up"), "down": per("down"), "hd": per("head"),
                    "ln": per("lean"), "deg": deg}).run("""
        k = t / dur
        a = clamp(k / up, 0, 1)
        b = clamp((1 - k) / down, 0, 1)
        w = select(k < up, a * a * (3 - 2 * a), select(k > 1 - down, b * b * (3 - 2 * b), 1))
        w = select(k >= 1, 0, w)
        headDeg = 0 - hd * w * deg
        leanDeg = 0 - ln * w * deg
    """)
    fn.set("MouthW", e["w"])
    # over: no pose; the head and the torso back unless a hug, a kiss or a reaction owns them
    over, on = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("MouthT"), B=per("dur")))
    fn.cur = over
    fn.set("MouthT", -1.0)
    fn.set("MouthW", 0.0)
    fn.cur, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.lget("Owned")))
    fn.set("GestureLeanDeg", 0.0)
    fn.set("GestureHeadPitch", 0.0)
    fn.finish(fresh=True)
    fn.cur = on
    fn.cur, held = fn.branch(fn.f(M + "Not_PreBool", A=fn.lget("Owned")))
    fn.set("GestureLeanDeg", e["leanDeg"])
    fn.set("GestureHeadPitch", e["headDeg"])
    _join(fn, fn.cur, held)
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))
    # (only a hand no busier than the move: a hug's or a reaction's own stronger weight keeps it)
    fn.cur, _ = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get("HandRAlpha"), B=fn.get("MouthW")))
    vec = lambda v: "%f,%f,%f" % web_to_component(*v)  # noqa: E731
    target = fn.f(M + "SelectVector", A=vec(kinds[1]["hand"]), B=vec(kinds[0]["hand"]), bPickA=bite)
    joint = fn.f(M + "BreakTransform", pin="Location", InTransform=fn.f(
        "SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName="shoulderR", TransformSpace="RTS_Component"))
    pole = fn.f(M + "Add_VectorVector", A=joint, B=fn.f(M + "SelectVector", A=vec(kinds[1]["pole"]), B=vec(kinds[0]["pole"]), bPickA=bite))
    fn.set("HandRTarget", target)
    fn.set("HandRPole", pole)
    fn.set("HandRAlpha", fn.get("MouthW"))
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)


def build_dance_functions(bp, social, helpers):
    """#3026: the web's dances (src/config.js DANCE, src/avatar.js update) on BPC_LundenLook. StartDance(Kind) says which one
    is danced (0 stops); StepDance(Delta) (after StepMouth) blends each in and out at DANCE.ease and poses:
    - the floss: both straight arms swing across the hips one way while the hips go the other, passing in depth;
    - Gangnam Style: bent knees and one foot up per beat, the wrists crossed at the reins, every other section one hand
      (left, then right) with the lasso overhead.
    The hips' sway and drop and the feet go to BP_LundenAvatar (DanceSway, KissDrop, DanceFootL/R: ABP_LundenAvatar), the
    hands to the look's arm IK from where the hips are (a hand held by a busier gesture keeps it), the lean to
    GestureLeanDeg. A hug or a kiss owns the figure: the dance eases out meanwhile (the web only offers it alone)."""
    Fn, REAL, INT = helpers["Fn"], helpers["REAL"], BP.get_basic_type_by_name("int")
    D = social["dance"]
    F, G = D["floss"], D["gangnam"]
    sx, sy = D["shoulder"]
    avatar_path = helpers["AVATAR_CLASS"]
    avatar_cls = u.load_class(None, avatar_path)

    fn = Fn(bp, "StartDance", [("Kind", INT)])
    fn.set("DanceKind", fn.params["Kind"])
    fn.finish()
    BP.compile_blueprint(bp)

    fn = Fn(bp, "StepDance", [("Delta", REAL)])
    fn.local("Owned", helpers["BOOL"])
    fn.local("Dt", REAL)
    fn.local("Hips", BP.get_struct_type(u.Vector.static_struct()))
    fn.cur, _ = fn.branch(fn.any(fn.f(M + "NotEqual_IntInt", A=fn.get("DanceKind"), B=0),
                                 fn.f(M + "Greater_DoubleDouble", A=fn.get("DanceAmt"), B=0.0)))
    fn.set("Dt", fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25), local=True)
    fn.set("Owned", fn.any(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("HugT"), B=0.0),
                           fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("ReactT"), B=0.0)), local=True)
    fn.set("DanceClock", fn.f(M + "Add_DoubleDouble", A=fn.get("DanceClock"), B=fn.lget("Dt")))
    for name, kind in (("DanceFloss", 1), ("DanceGang", 2)):
        want = fn.all(fn.f(M + "EqualEqual_IntInt", A=fn.get("DanceKind"), B=kind),
                      fn.f(M + "Less_DoubleDouble", A=fn.get("HugT"), B=0.0))
        goal = fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=want)
        fn.set(name, FnExpr(fn, {"a": fn.get(name), "to": goal, "dt": fn.lget("Dt"), "ease": float(D["ease"])}).run("""
            n = a + (to - a) * min(1, dt * ease)
            r = select(to < 0.5 and n < 0.004, 0, n)
        """)["r"])
    fn.set("DanceAmt", fn.f(M + "FMin", A=fn.f(M + "Add_DoubleDouble", A=fn.get("DanceFloss"), B=fn.get("DanceGang")), B=1.0))
    e = FnExpr(fn, {"t": fn.get("DanceClock"), "fa": fn.get("DanceFloss"), "ga": fn.get("DanceGang"), "tau": 2.0 * math.pi,
                    "pi": math.pi, "deg": 180.0 / math.pi, "sx": float(sx), "sy": float(sy)}).run(f"""
        ph = t * {F["hz"]} * tau
        sn = sin(ph)
        cs = cos(ph)
        gph = t * {G["hz"]} * pi
        beat = abs(cos(gph))
        sway = 0 - sn * {F["hipSway"]} * fa
        bob = {F["bob"]} * (1 - cos(2 * ph)) / 2 * fa
        drop = bob + ({G["squat"]} + {G["bounce"]} * beat) * ga
        upL = max(0, sin(gph)) * ga
        upR = max(0, 0 - sin(gph)) * ga
        leanDeg = 0 - ({F["lean"]} * fa + {G["lean"]} * ga) * deg
        dx = sn * {F["armSide"]}
        zL = {F["armFwd"]} + {F["armDepth"]} * cs
        zR = {F["armFwd"]} - {F["armDepth"]} * cs
        yL = sy + bob - sqrt(max(0.01, {F["reach"] ** 2} - dx * dx - zL * zL))
        yR = sy + bob - sqrt(max(0.01, {F["reach"] ** 2} - dx * dx - zR * zR))
        sec = t / {G["section"]}
        part = fmod(sec, 4)
        u = fmod(sec, 1) * {G["section"]}
        env = smooth(0, {G["blend"]}, min(u, {G["section"]} - u))
        wL = select(part >= 1 and part < 2, env, 0)
        wR = select(part >= 3, env, 0)
        lx = {G["lassoR"]} * cos(t * {G["lassoHz"]} * tau)
        lz = 0.02 + {G["lassoR"]} * sin(t * {G["lassoHz"]} * tau)
        ry = sy + {G["reinsY"]} - {G["pump"]} * beat
        ly = sy + {G["lassoY"]}
        g = ga / max(fa + ga, 0.001)
        gLx = 0 - {G["cross"]} + ({G["lassoX"]} + lx + {G["cross"]}) * wL
        gRx = {G["cross"]} + (lx - {G["lassoX"]} - {G["cross"]}) * wR
        gLy = ry + (ly - ry) * wL
        gRy = ry + (ly - ry) * wR
        gLz = {G["reinsZ"]} + (lz - {G["reinsZ"]}) * wL
        gRz = {G["reinsZ"]} + (lz - {G["reinsZ"]}) * wR
        fLx = sx + dx - sway
        fRx = dx - sx - sway
        Lx = (fLx + (gLx - fLx) * g) * 100
        Ly = (yL + (gLy - yL) * g) * 100
        Lz = (zL + (gLz - zL) * g) * 100
        Rx = (fRx + (gRx - fRx) * g) * 100
        Ry = (yR + (gRy - yR) * g) * 100
        Rz = (zR + (gRz - zR) * g) * 100
        pLx = (0.2 + 0.8 * g) * 100
        pRx = 0 - pLx
        pLy = (0 - 0.3 + (0 - 0.1 + 0.7 * wL) * g) * 100
        pRy = (0 - 0.3 + (0 - 0.1 + 0.7 * wR) * g) * 100
        pLz = (0 - 1 + (0.6 + 0.1 * wL) * g) * 100
        pRz = (0 - 1 + (0.6 + 0.1 * wR) * g) * 100
        swayCm = sway * 100
        wide = {G["footX"] - D["stanceX"]} * ga * 100
        thin = 0 - wide
        fwdL = {G["footFwd"]} * upL * 100
        fwdR = {G["footFwd"]} * upR * 100
        liftL = {G["lift"]} * upL * 100
        liftR = {G["lift"]} * upR * 100
    """)
    fn.set("DanceDrop", e["drop"])
    fn.exec_call(helpers["mine"]("PushKissDrop"))
    me = helpers["cast"](fn, fn.f("ActorComponent:GetOwner"), avatar_cls)
    # (the figure's left is +X and its front +Y in the mesh's component space, as KNEE_POLES in build_avatar_rig.py)
    helpers["other_set"](fn, me, "DanceSway", avatar_path, e["swayCm"])
    for key, x in (("L", "wide"), ("R", "thin")):
        helpers["other_set"](fn, me, "DanceFoot" + key, avatar_path, fn.f(M + "MakeVector", X=e[x], Y=e["fwd" + key], Z=e["lift" + key]))
    free, owned = fn.branch(fn.f(M + "Not_PreBool", A=fn.lget("Owned")))
    fn.cur = free
    fn.set("GestureLeanDeg", e["leanDeg"])
    _join(fn, fn.cur, owned)
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("DanceAmt"), B=0.0),
                                 fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure"))))
    W = social["wave"]["shoulder"]
    socket_at = lambda socket: fn.f(M + "BreakTransform", pin="Location", InTransform=fn.f(  # noqa: E731
        "SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName=socket, TransformSpace="RTS_Component"))
    # the hips from the right shoulder joint, as the reactions have them (StepReact)
    fn.set("Hips", fn.f(M + "Subtract_VectorVector", A=socket_at("shoulderR"),
                        B="%f,%f,%f" % web_to_component(W[0], W[1] - float(social["react"]["hip"]), W[2])), local=True)
    for key, socket in (("L", "shoulderL"), ("R", "shoulderR")):
        fn.cur, busy = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get(f"Hand{key}Alpha"), B=fn.get("DanceAmt")))
        fn.set(f"Hand{key}Target", fn.f(M + "Add_VectorVector", A=fn.lget("Hips"),
                                        B=fn.f(M + "MakeVector", X=e[key + "x"], Y=e[key + "z"], Z=e[key + "y"])))
        fn.set(f"Hand{key}Pole", fn.f(M + "Add_VectorVector", A=socket_at(socket),
                                      B=fn.f(M + "MakeVector", X=e[f"p{key}x"], Y=e[f"p{key}z"], Z=e[f"p{key}y"])))
        fn.set(f"Hand{key}Alpha", fn.get("DanceAmt"))
        _join(fn, fn.cur, busy)
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)


def web_to_component(x, y, z):
    """A web figure-frame offset (m: x left, y up, z forward) as SK_LundenLook component space (cm: +X left, +Y forward,
    +Z up: the Figure turns -90 degrees of yaw from its actor, whose +X it faces; measured on the rig's bones, #2672)."""
    return (x * 100.0, z * 100.0, y * 100.0)


def build_reach_functions(bp, social, helpers):
    """#2348 src/avatarreach.js (other players' figures): StartReach(Target) starts it; StepReachPose(Delta) is the web's
    timeline and reachPose's choice of hand (the nearer one, else the other when it holds something) with the bend for a
    low target; StepCarryReach() then aims that hand's IK at the wrist target."""
    Fn, mine, REAL, VECTOR = helpers["Fn"], helpers["mine"], helpers["REAL"], helpers["VECTOR"]
    data = json.loads(REACH_DATA.read_text(encoding="utf-8"))
    R, C = data["reach"], data["crouch"]
    total = R["up"] + R["hold"] + R["down"]

    fn = Fn(bp, "StartReach", [("Target", VECTOR)])
    fn.set("ReachAt", fn.params["Target"])
    fn.set("ReachT", 0.0)
    fn.set("ReachSide", 0.0)
    fn.finish()
    BP.compile_blueprint(bp)

    fn = Fn(bp, "StepReachPose", [("Delta", REAL)])
    for name in ("ReachW", "ReachR", "ReachL", "ReachCrouch", "ReachHeadDeg", "ReachLeanDeg"):
        fn.set(name, 0.0)
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("ReachT"), B=0.0))
    fn.set("ReachT", fn.f(M + "Add_DoubleDouble", A=fn.get("ReachT"), B=fn.params["Delta"]))
    on, over = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get("ReachT"), B=float(total)))
    fn.cur = over
    fn.set("ReachT", -1.0)
    fn.finish()
    fn.cur = on
    fn.cur, _ = fn.branch(fn.all(fn.get("ReachOk"),
                                 fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure"))))
    local, scale = _reach_local(fn)
    wrist = _reach_wrist(fn, local, scale, data)
    weight = FnExpr(fn, {"t": fn.get("ReachT"), "up": float(R["up"]), "hold": float(R["hold"]),
                         "down": float(R["down"]), "x": wrist["x"], "z": wrist["z"]}).run(f"""
        w = select(t < up, smooth(0, 1, t / up), select(t > up + hold, smooth(0, 1, (up + hold + down - t) / down), 1.0))
        inside = select(z < -0.2 or sqrt(x * x + z * z) > {float(R["range"])}, 0.0, 1.0)
        w = w * inside
    """)["w"]
    fn.set("ReachW", weight)
    fn.cur, _ = fn.branch(fn.f(M + "Greater_DoubleDouble", A=fn.get("ReachW"), B=0.0))
    # the hand: the nearer one, the other when that one holds something (src/ghosts.js), none when both do
    busy_r = lambda: fn.any(fn.f(M + "Greater_DoubleDouble", A=fn.get("HeldArm"), B=0.5), fn.get("IdleArmsBusy"),  # noqa: E731
                            fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("MouthT"), B=0.0),
                            fn.f(M + "Greater_DoubleDouble", A=fn.get("CatAlpha"), B=0.0))
    busy_l = lambda: fn.any(fn.f(M + "Greater_DoubleDouble", A=fn.get("CatAlpha"), B=0.0),  # noqa: E731
                            fn.all(fn.get("HeldTwo"), fn.f(M + "Greater_DoubleDouble", A=fn.get("HeldArm"), B=0.5)))
    wrist = _reach_wrist(fn, *_reach_local(fn), data)
    side = FnExpr(fn, {"x": wrist["x"], "br": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=busy_r()),
                       "bl": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=busy_l())}).run(f"""
        near = select(x > {float(R["sideX"])}, 1.0, -1.0)
        nb = select(near > 0, bl, br)
        fb = select(near > 0, br, bl)
        side = select(nb < 0.5, near, select(fb < 0.5, 0 - near, 0.0))
    """)["side"]
    fn.set("ReachSide", side)
    fn.set("ReachR", fn.f(M + "SelectFloat", A=fn.get("ReachW"), B=0.0,
                          bPickA=fn.f(M + "Less_DoubleDouble", A=fn.get("ReachSide"), B=0.0)))
    fn.set("ReachL", fn.f(M + "SelectFloat", A=fn.get("ReachW"), B=0.0,
                          bPickA=fn.f(M + "Greater_DoubleDouble", A=fn.get("ReachSide"), B=0.0)))
    wrist = _reach_wrist(fn, *_reach_local(fn), data)
    bend = FnExpr(fn, {"b": wrist["bend"], "w": fn.get("ReachW"), "s": fn.get("ReachSide"), "deg": 180.0 / math.pi}).run(f"""
        used = select(s > 0.5 or s < -0.5, 1.0, 0.0)
        amt = b * w * used
        crouch = {float(R["crouch"])} * amt
        head = {float(R["head"])} * amt * deg
        lean = {float(R["lean"])} * amt * deg
    """)
    fn.set("ReachCrouch", bend["crouch"])
    fn.set("ReachHeadDeg", bend["head"])
    fn.set("ReachLeanDeg", bend["lean"])
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    fn = Fn(bp, "StepCarryReach", [])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("ReachW"), B=0.0),
                                 fn.f(M + "LessEqual_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))
    right, left = fn.branch(fn.f(M + "Less_DoubleDouble", A=fn.get("ReachSide"), B=0.0))
    for branch, key, socket, sign in ((right, "R", "shoulderR", -1.0), (left, "L", "shoulderL", 1.0)):
        fn.cur = branch
        if key == "L":
            fn.cur, _ = fn.branch(fn.f(M + "Greater_DoubleDouble", A=fn.get("ReachSide"), B=0.0))
        wrist = _reach_wrist(fn, *_reach_local(fn), data)
        # web figure frame -> component cm; the other hand than the nearer one mirrors the target (src/ghosts.js)
        at = FnExpr(fn, {"x": wrist["ax"], "y": wrist["ay"], "z": wrist["az"], "near": wrist["near"], "s": sign}).run("""
            mx = select(near * s > 0, x, 0 - x)
            cx = mx * 100
            cy = z * 100
            cz = y * 100
        """)
        fn.set(f"Hand{key}Target", fn.f(M + "MakeVector", X=at["cx"], Y=at["cy"], Z=at["cz"]))
        joint = fn.f(M + "BreakTransform", pin="Location", InTransform=fn.f(
            "SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName=socket, TransformSpace="RTS_Component"))
        fn.set(f"Hand{key}Pole", fn.f(M + "Add_VectorVector", A=joint,
                                      B="%f,%f,%f" % web_to_component(sign * 0.8, -0.5, -0.2)))
        fn.finish()
    BP.compile_blueprint(bp)


def _reach_local(fn):
    """(ReachAt in the figure's component space, the component's scale); fresh pure nodes."""
    xf = fn.f("SceneComponent:K2_GetComponentToWorld", self_=fn.get("Figure"))
    local = fn.f(M + "InverseTransformLocation", T=xf, Location=fn.get("ReachAt"))
    scale = fn.f(M + "BreakVector", pin="Z", InVec=fn.f("SceneComponent:K2_GetComponentScale", self_=fn.get("Figure")))
    return local, scale


def _reach_wrist(fn, local, scale, data):
    """src/avatarreach.js reachPose at full weight ReachW: the target in the web's figure frame (x left, y up, z
    forward, m from the feet), its bend and nearer side, and the wrist (ax, ay, az) along shoulder -> target."""
    R, C = data["reach"], data["crouch"]
    part = lambda pin: fn.f(M + "BreakVector", pin=pin, InVec=local)  # noqa: E731
    return FnExpr(fn, {"cx": part("X"), "cy": part("Y"), "cz": part("Z"), "s": scale, "w": fn.get("ReachW")}).run(f"""
        x = cx * s / 100
        y = cz * s / 100
        z = cy * s / 100
        bend = clamp(({float(R["bendFrom"])} - y) / {float(R["bendFrom"] - R["bendTo"])}, 0, 1)
        near = select(x > {float(R["sideX"])}, 1.0, -1.0)
        c = {float(R["crouch"])} * bend * w
        tilt = {float(-C["lean"])} * c + {float(R["lean"])} * bend * w
        sy = 0.86 - {float(C["hipDrop"])} * c + {float(R["shoulder"] - 0.86)} * cos(tilt)
        sz = {float(C["hipForward"])} * c + {float(R["shoulder"] - 0.86)} * sin(tilt) + 0.02
        sx = near * 0.2
        dx = x - sx
        dy = y - sy
        dz = z - sz
        d = max(sqrt(dx * dx + dy * dy + dz * dz), 0.001)
        k = min(1, {float(R["arm"])} / d)
        ax = sx + dx * k
        ay = sy + dy * k
        az = sz + dz * k
    """)


def build_social_functions(bp, social, helpers):
    Fn, mine = helpers["Fn"], helpers["mine"]
    REAL = helpers["REAL"]
    W = social["wave"]
    up, (sx, sy, sz) = W["up"], W["shoulder"]

    # StartWave(): the greeting's wave (src/ghosts.js Ghost.wave: waveT = GHOSTS.wave); the face smiles meanwhile
    build_hug_functions(bp, social, helpers)
    build_react_functions(bp, social, helpers)
    build_mouth_functions(bp, social, helpers)  # #3224
    build_dance_functions(bp, social, helpers)  # #3026

    # StepCarryCat(): #2957 the cradle's hand targets and elbow poles while the cat shows and no hug runs
    C = social["carryCat"]
    fn = Fn(bp, "StepCarryCat", [])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("CatAlpha"), B=0.0),
                                 fn.f(M + "LessEqual_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))
    ex, ey, ez = C["elbow"]
    for socket, key, side in (("shoulderL", "L", 1.0), ("shoulderR", "R", -1.0)):
        _, elbow = _arm(fn, fn.get("Figure"), socket, (0.0, 0.0, 0.0), (side * ex, ey, ez))
        x = fn.f(M + "Multiply_DoubleDouble", A=fn.get("CarryCatScale"), B=side * float(C["gripWidth"]) * 100.0)
        fn.set(f"Hand{key}Target", fn.f(M + "MakeVector", X=x, Y=float(C["gripZ"]) * 100.0, Z=float(C["gripY"]) * 100.0))
        fn.set(f"Hand{key}Pole", elbow)
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # StepCarryHeld(): #2348 src/ghosts.js animate's carry pose, under a hug; a wave or a sip after it takes the right hand
    fn = Fn(bp, "StepCarryHeld", [])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("HeldAlpha"), B=0.0),
                                 fn.f(M + "LessEqual_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))

    def held_hand(key, socket):
        joint = fn.f(M + "BreakTransform", pin="Location", InTransform=fn.f(
            "SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName=socket, TransformSpace="RTS_Component"))
        fn.set(f"Hand{key}Target", fn.get(f"Held{key}At"))
        fn.set(f"Hand{key}Pole", fn.f(M + "Add_VectorVector", A=joint, B=fn.get(f"Held{key}Pole")))

    held_hand("R", "shoulderR")
    fn.cur, _ = fn.branch(fn.get("HeldTwo"))
    held_hand("L", "shoulderL")
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # StepCarryPhone(): #2348 src/avatartype.js typePose: the right hand holds the phone up in front of the chest
    typing = json.loads(PHONE_DATA.read_text(encoding="utf-8"))["typing"]
    fn = Fn(bp, "StepCarryPhone", [])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("PhoneS"), B=0.0),
                                 fn.f(M + "LessEqual_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))
    target, pole = _arm(fn, fn.get("Figure"), "shoulderR", typing["at"], typing["pole"])
    fn.set("HandRTarget", target)
    fn.set("HandRPole", pole)
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # StepCarryGrip(Delta): #2348 src/avatargrip.js easeGrip on the right hand's grip morphs (avatar-parts.mjs), and
    # src/ghosts.js carryLean: eased back under a heavy thing, not while waving or dancing
    fn = Fn(bp, "StepCarryGrip", [("Delta", REAL)])
    carried = lambda: fn.f(M + "Greater_DoubleDouble", A=fn.get("HeldArm"), B=0.5)  # noqa: E731
    grip = lambda: fn.f(M + "SelectInt", A=4, B=fn.f(M + "SelectInt", A=fn.get("HeldGrip"), B=0, bPickA=carried()),  # noqa: E731
                        bPickA=fn.f(M + "Greater_DoubleDouble", A=fn.get("PhoneS"), B=0.5))  # the phone lies on the open hand
    free = fn.all(carried(), fn.f(M + "LessEqual_DoubleDouble", A=fn.get("WaveT"), B=0.0),
                  fn.f(M + "LessEqual_DoubleDouble", A=fn.get("DanceAmt"), B=0.0))
    fn.set("CarryLeanDeg", FnExpr(fn, {"a": fn.get("CarryLeanDeg"), "dt": fn.params["Delta"], "rate": CARRY_EASE,
                                       "to": fn.f(M + "SelectFloat", A=fn.get("CarryLeanTarget"), B=0.0, bPickA=free)}).run(
        "n = a + (to - a) * min(1, dt * rate)")["n"])
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))
    for index, name in enumerate(("Cylinder", "Pistol", "Pinch", "Flat"), 1):
        to = fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.f(M + "EqualEqual_IntInt", A=grip(), B=index))
        fn.set("Grip" + name, FnExpr(fn, {"a": fn.get("Grip" + name), "to": to, "dt": fn.params["Delta"], "rate": GRIP_EASE}).run(
            "n = a + (to - a) * min(1, dt * rate)")["n"])
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fn.get("Figure"), MorphTargetName="grip_" + name.lower(),
                     Value=fn.get("Grip" + name), bRemoveZeroWeight=False)
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    build_reach_functions(bp, social, helpers)

    fn = Fn(bp, "StartWave", [])
    fn.set("WaveT", float(W["seconds"]))
    fn.set("CueWave", 1.0)
    fn.finish()
    BP.compile_blueprint(bp)

    # StepGesture(Delta): count the wave down; the right hand's IK target and elbow pole in component space.
    # (Pure nodes are evaluated again where each setter runs, so every value reads the variables as they are then.)
    BOOL = helpers["BOOL"]
    fn = Fn(bp, "StepGesture", [("Delta", REAL)])
    fn.local("Dt", REAL)
    fn.local("Ended", BOOL)
    fn.set("Dt", fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25), local=True)
    fn.exec_call(mine("StepHug"), Delta=fn.lget("Dt"))
    ended = FnExpr(fn, {"w": fn.get("WaveT"), "dt": fn.lget("Dt")}).run("e = w > 0 and w - dt <= 0")["e"]
    fn.set("Ended", ended, local=True)
    fn.set("WaveT", FnExpr(fn, {"w": fn.get("WaveT"), "dt": fn.lget("Dt")}).run("n = max(w - dt, 0)")["n"])
    fn.set("WaveAlpha", FnExpr(fn, {"w": fn.get("WaveT"), "a": fn.get("WaveAlpha"), "dt": fn.lget("Dt"), "ease": EASE_SECONDS}).run(
        "n = select(w > 0, min(1, a + dt / ease), max(0, a - dt / ease))")["n"])
    fn.set("CatAlpha", FnExpr(fn, {"c": fn.get("CarryCat"), "a": fn.get("CatAlpha"), "dt": fn.lget("Dt"), "ease": EASE_SECONDS}).run(
        "n = select(c > 0.5, min(1, a + dt / ease), max(0, a - dt / ease))")["n"])
    fn.set("HeldAlpha", FnExpr(fn, {"c": fn.get("HeldArm"), "a": fn.get("HeldAlpha"), "dt": fn.lget("Dt"), "ease": EASE_SECONDS}).run(
        "n = select(c > 0.5, min(1, a + dt / ease), max(0, a - dt / ease))")["n"])
    fn.exec_call(mine("StepCarryGrip"), Delta=fn.lget("Dt"))  # #2348
    fn.exec_call(mine("StepReachPose"), Delta=fn.lget("Dt"))  # #2348 (before the phone: a reach keeps it away)
    # #2348: the phone (src/avatartype.js typeStep), held back while a gesture owns the body
    free = fn.all(fn.get("PhoneOn"), fn.f(M + "Less_DoubleDouble", A=fn.get("ReachT"), B=0.0), fn.f(M + "LessEqual_DoubleDouble", A=fn.get("WaveT"), B=0.0),
                  fn.f(M + "Less_DoubleDouble", A=fn.get("HugT"), B=0.0), fn.f(M + "Less_DoubleDouble", A=fn.get("MouthT"), B=0.0),
                  fn.f(M + "LessEqual_DoubleDouble", A=fn.get("DanceAmt"), B=0.0))
    typing = json.loads(PHONE_DATA.read_text(encoding="utf-8"))["typing"]
    step = FnExpr(fn, {"w": fn.get("PhoneW"), "dt": fn.lget("Dt"), "up": float(typing["up"]), "down": float(typing["down"]),
                       "on": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=free)}).run(
        "n = select(on > 0.5, min(1, w + dt / up), max(0, w - dt / down))")
    fn.set("PhoneW", step["n"])
    pose = FnExpr(fn, {"w": fn.get("PhoneW")}).run(f"""
        s = smooth(0, 1, w)
        head = s * {math.degrees(typing["head"])}
        lean = s * {math.degrees(typing["lean"])}
    """)
    fn.set("PhoneS", pose["s"])
    fn.set("PhoneHeadDeg", pose["head"])
    fn.set("PhoneLeanDeg", pose["lean"])
    # the arms' IK weights: the hug's envelope on both hands, else the wave on the right, else a carried cat's cradle (#2957)
    # (#2995: HugArms is the hug's envelope; a kiss leaves the arms to the rest)
    hugging = fn.f(M + "Greater_DoubleDouble", A=fn.get("HugArms"), B=0.0)
    waving = fn.f(M + "Greater_DoubleDouble", A=fn.get("WaveAlpha"), B=0.0)
    carried = lambda: fn.f(M + "FMax", A=fn.f(M + "FMax", A=fn.get("CatAlpha"), B=fn.get("HeldAlpha")), B=fn.get("PhoneS"))  # noqa: E731
    reach_r = fn.f(M + "Greater_DoubleDouble", A=fn.get("ReachR"), B=0.0)
    right = fn.f(M + "SelectFloat", A=fn.get("WaveAlpha"), B=fn.f(M + "SelectFloat", A=fn.get("ReachR"), B=carried(), bPickA=reach_r),
                 bPickA=waving)
    fn.set("HandRAlpha", fn.f(M + "SelectFloat", A=fn.get("HugArms"), B=right, bPickA=fn.f(M + "Greater_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    two = fn.f(M + "SelectFloat", A=fn.get("HeldAlpha"), B=0.0, bPickA=fn.get("HeldTwo"))
    fn.set("HandLAlpha", fn.f(M + "SelectFloat", A=fn.get("HugArms"),
                                B=fn.f(M + "FMax", A=fn.f(M + "FMax", A=fn.get("CatAlpha"), B=two), B=fn.get("ReachL")), bPickA=hugging))
    fn.exec_call(mine("StepCarryCat"))
    fn.exec_call(mine("StepCarryHeld"))
    fn.exec_call(mine("StepCarryPhone"))
    fn.exec_call(mine("StepCarryReach"))
    done, rest = fn.branch(fn.lget("Ended"))
    fn.cur = done
    fn.set("CueWave", 0.0)
    fn.finish()
    fn.cur = rest
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("WaveAlpha"), B=0.0),
                                 fn.f(M + "LessEqual_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    fig = fn.get("Figure")
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fig))
    def joint(name):
        return fn.f(M + "BreakTransform", pin="Location",
                    InTransform=fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName=name,
                                     TransformSpace="RTS_Component"))

    shoulder = joint("shoulderR")
    # the web's target for the right hand (side -1), relative to its standing shoulder joint
    ax = FnExpr(fn, {"w": fn.get("WaveT"), "len": float(W["seconds"]), "rate": float(W["phaseRate"]),
                     "x": up["x"], "amp": up["amp"]}).run("ax = -(x + amp * sin((len - w) * rate))")["ax"]
    k = 100.0
    off = fn.f(M + "MakeVector",
               X=fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "Subtract_DoubleDouble", A=ax, B=float(sx)), B=k),
               Y=(float(up["z"]) - sz) * k, Z=(float(up["y"]) - sy) * k)
    fn.set("HandRTarget", fn.f(M + "Add_VectorVector", A=shoulder, B=off))
    px, py, pz = up["pole"]
    pole = web_to_component(-px, py, pz)  # (the pole is mirrored for the right side like the target)
    fn.set("HandRPole", fn.f(M + "Add_VectorVector", A=shoulder, B="%f,%f,%f" % pole))
    # #2993: src/olof.js ik rotates the hanging forearm (-Z here) directly to the
    # solved lower segment. Solve with the same target and pole as the AnimGraph:
    # reading the previous frame's forearm direction lags behind the waving hand.
    arm = fn.call("/Script/AnimGraphRuntime.KismetAnimationLibrary:K2_TwoBoneIK",
                  RootPos=shoulder, JointPos=joint("elbowR"), EndPos=joint("handR"),
                  JointTarget=fn.get("HandRPole"), Effector=fn.get("HandRTarget"))
    lower = fn.f(M + "Subtract_VectorVector", A=helpers["out"](arm, "OutEndPos"), B=helpers["out"](arm, "OutJointPos"))
    rotation = fn.f(M + "Quat_FindBetweenVectors", Start="0,0,-1", End=lower)
    fn.set("WaveRotation", fn.f(M + "Quat_Rotator", Q=rotation))
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)
