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
"""
import math

import unreal as u

from avatar_life import FnExpr, M

BP = u.BlueprintEditorLibrary
# *guess*: the web snaps the arm up and down; Unreal eases the IK in and out over this many seconds (more natural,
# docs/development/unreal.md "Web as source, Unreal may be better")
EASE_SECONDS = 0.15
SOCIAL_FUNCTIONS = ("StartWave", "StartHug", "StartKiss", "StopEmbrace", "EmbraceOffset", "StepHug", "StepCarryCat", "StepGesture")


def social_vars():
    REAL = BP.get_basic_type_by_name("real")
    VECTOR = BP.get_struct_type(u.Vector.static_struct())
    BOOL = BP.get_basic_type_by_name("bool")
    TRANSFORM = BP.get_struct_type(u.Transform.static_struct())
    return {"WaveT": REAL, "WaveAlpha": REAL, "HandRTarget": VECTOR, "HandRPole": VECTOR, "HandRAlpha": REAL,
            "HandLTarget": VECTOR, "HandLPole": VECTOR, "HandLAlpha": REAL,
            "HugT": REAL, "HugAmount": REAL, "HugToward": VECTOR, "HugMoves": BOOL, "HugBase": TRANSFORM,
            "GestureHeadPitch": REAL, "CarryCat": REAL, "CarryCatScale": REAL, "CatAlpha": REAL,
            # #2995: the embrace is a kiss (no arms), its reach 0 … 1, the torso's lean forward (deg), the arms' weight
            "HugKiss": BOOL, "KissReach": REAL, "GestureLeanDeg": REAL, "HugArms": REAL}


def social_defaults():
    """No hug runs until StartHug (HugT < 0: none)."""
    return {"HugT": -1.0, "CarryCatScale": 1.0}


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

    # StartHug(Toward, Moves) / StartKiss(Toward, Moves, Reach): src/ghosts.js startHug / startKiss for one side: the wave
    # stops, the embrace starts towards `Toward` (the partner's feet, world cm). One already running keeps its rest transform.
    for name, kiss in (("StartHug", False), ("StartKiss", True)):
        fn = Fn(bp, name, [("Toward", VECTOR), ("Moves", BOOL)] + ([("Reach", REAL)] if kiss else []))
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
    # the head: the hug bows HUG.head, the kiss tips it up KISS.head x reach (GestureHeadPitch is subtracted: + bows)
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


def web_to_component(x, y, z):
    """A web figure-frame offset (m: x left, y up, z forward) as SK_LundenLook component space (cm: +X left, +Y forward,
    +Z up: the Figure turns -90 degrees of yaw from its actor, whose +X it faces; measured on the rig's bones, #2672)."""
    return (x * 100.0, z * 100.0, y * 100.0)


def build_social_functions(bp, social, helpers):
    Fn, mine = helpers["Fn"], helpers["mine"]
    REAL = helpers["REAL"]
    W = social["wave"]
    up, (sx, sy, sz) = W["up"], W["shoulder"]

    # StartWave(): the greeting's wave (src/ghosts.js Ghost.wave: waveT = GHOSTS.wave); the face smiles meanwhile
    build_hug_functions(bp, social, helpers)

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
    # the arms' IK weights: the hug's envelope on both hands, else the wave on the right, else a carried cat's cradle (#2957)
    # (#2995: HugArms is the hug's envelope; a kiss leaves the arms to the rest)
    hugging = fn.f(M + "Greater_DoubleDouble", A=fn.get("HugArms"), B=0.0)
    waving = fn.f(M + "Greater_DoubleDouble", A=fn.get("WaveAlpha"), B=0.0)
    right = fn.f(M + "SelectFloat", A=fn.get("WaveAlpha"), B=fn.get("CatAlpha"), bPickA=waving)
    fn.set("HandRAlpha", fn.f(M + "SelectFloat", A=fn.get("HugArms"), B=right, bPickA=fn.f(M + "Greater_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    fn.set("HandLAlpha", fn.f(M + "SelectFloat", A=fn.get("HugArms"), B=fn.get("CatAlpha"), bPickA=hugging))
    fn.exec_call(mine("StepCarryCat"))
    done, rest = fn.branch(fn.lget("Ended"))
    fn.cur = done
    fn.set("CueWave", 0.0)
    fn.finish()
    fn.cur = rest
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Greater_DoubleDouble", A=fn.get("WaveAlpha"), B=0.0),
                                 fn.f(M + "LessEqual_DoubleDouble", A=fn.get("HugArms"), B=0.0)))
    fig = fn.get("Figure")
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fig))
    shoulder = fn.f(M + "BreakTransform", pin="Location",
                    InTransform=fn.f("SceneComponent:GetSocketTransform", self_=fig, InSocketName="shoulderR",
                                     TransformSpace="RTS_Component"))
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
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)
