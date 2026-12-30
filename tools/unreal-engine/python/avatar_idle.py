"""#2348: a standing figure's living rest on BPC_LundenLook (src/avataridle.js, src/config.js AVATAR_IDLE).

StepIdle(Delta) runs after the gestures. While the figure stands still on its feet its weight moves from leg to leg (the
hips shift over one foot: BP_LundenAvatar.DanceSway, the feet stay planted by the leg IK), another player's figure
glances around while its own player leaves the view alone, and after a while it crosses its arms, puts its hands in
its pockets or stretches (the look's arm IK). Walking, crouching, sitting, a greeting, hug, reaction, dance, a sip, a
carried cat or a held thing (IdleArmsBusy) ends it. The random stream is Unreal's own: the web's is seeded per player
but runs from each viewer's own clock, so nothing is shared over the wire in either.
*Not ported*: the hips' roll with the counter-rolled shoulders (W.roll, W.counter): the ABP's pelvis takes an offset only.
Values: tools/unreal-engine/avatar-social.json `idle` (node tools/unreal-engine/avatar-social.mjs).
"""
import math

import unreal as u

from avatar_life import FnExpr, M
from avatar_social import _join, web_to_component

BP = u.BlueprintEditorLibrary
A = "KismetArrayLibrary:"
CROSS, POCKETS, STRETCH = 1, 2, 3
ACTS = ("cross", "pockets", "stretch")


def idle_vars():
    REAL, BOOL = BP.get_basic_type_by_name("real"), BP.get_basic_type_by_name("bool")
    INT = BP.get_basic_type_by_name("int")
    reals = ("IdleLive", "IdleStill", "IdleAfter", "IdleQuiet", "IdlePrevYaw", "IdlePrevPitch",
             "IdleW", "IdleWFrom", "IdleWTo", "IdleWT", "IdleWDur", "IdleWWait",
             "IdleGlanceT", "IdleGlanceYaw", "IdleGlancePitch", "IdleGlanceHold", "IdleGlanceWait", "IdleSide", "IdleLookOn",
             "IdleActT", "IdleActDur", "IdleActWait", "IdleArmsOn",
             # what the figure shows: the hips' shift (cm, + its left), the head's turn (rad, + left), the head's bow and
             # the torso's lean (degrees, the signs of GestureHeadPitch / GestureLeanDeg), the arms' weight
             "IdleSway", "IdleTurn", "IdleHead", "IdleLean", "IdleAmt")
    return {**{n: REAL for n in reals}, "IdleAct": INT, "IdleLast": INT, "IdleBag": BP.get_array_type(INT),
            "IdleArmsBusy": BOOL}


def idle_defaults():
    return {"IdleGlanceT": -1.0, "IdleWT": 1.0, "IdleWDur": 1.0, "IdleArmsOn": 1.0, "IdleSide": 1.0}


def standing_still(fn, body, look, idle):
    """The web's still, grounded base pose. A hug uses this stance but suspends the idle gestures."""
    return fn.all(
        fn.f(M + "LessEqual_DoubleDouble", A=body("Speed"), B=float(idle["walkSpeed"]) * 100.0),
        fn.f(M + "Less_DoubleDouble", A=body("Crouch"), B=float(idle["groundCrouch"])),
        fn.f(M + "Not_PreBool", A=body("Airborne")), fn.f(M + "EqualEqual_IntInt", A=body("Pose"), B=0),
        fn.f(M + "Not_PreBool", A=body("JumpOn")), fn.f(M + "LessEqual_DoubleDouble", A=body("SwimAmt"), B=0.0),
        fn.f(M + "LessEqual_DoubleDouble", A=look("DanceAmt"), B=0.0),
        fn.f(M + "Less_DoubleDouble", A=look("ReactT"), B=0.0),
        fn.f(M + "LessEqual_DoubleDouble", A=look("GymAlpha"), B=0.0))


def build_idle_functions(bp, social, helpers):
    Fn, REAL, BOOL = helpers["Fn"], helpers["REAL"], helpers["BOOL"]
    VECTOR = BP.get_struct_type(u.Vector.static_struct())
    I = social["idle"]
    W, L, G, ST = I["weight"], I["look"], I["gesture"], I["stretch"]
    avatar_path = helpers["AVATAR_CLASS"]
    avatar_cls = u.load_class(None, avatar_path)

    fn = Fn(bp, "StepIdle", [("Delta", REAL)])
    fn.local("Dt", REAL)
    fn.local("On", BOOL)
    fn.local("Arms", BOOL)
    fn.local("Look", BOOL)
    fn.local("Hips", VECTOR)
    le = lambda a, b: fn.f(M + "LessEqual_DoubleDouble", A=a, B=b)  # noqa: E731
    lt = lambda a, b: fn.f(M + "Less_DoubleDouble", A=a, B=b)  # noqa: E731
    gt = lambda a, b: fn.f(M + "Greater_DoubleDouble", A=a, B=b)  # noqa: E731
    between = lambda r: fn.f(M + "RandomFloatInRange", Min=float(r[0]), Max=float(r[1]))  # noqa: E731
    ex = lambda env, text: FnExpr(fn, env).run(text)  # noqa: E731
    dt = lambda: fn.lget("Dt")

    def when(cond, body, other=None):
        yes, no = fn.branch(cond)
        fn.cur = yes
        body()
        done = fn.cur
        fn.cur = no
        if other:
            other()
        _join(fn, done, fn.cur)

    me = helpers["cast"](fn, fn.f("ActorComponent:GetOwner"), avatar_cls)
    mine = lambda name: helpers["other_get"](fn, me, name, avatar_path)  # noqa: E731
    fn.set("Dt", fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25), local=True)
    fn.set("On", fn.all(standing_still(fn, mine, fn.get, I), lt(fn.get("HugT"), 0.0)), local=True)
    fn.set("Arms", fn.all(le(fn.get("WaveAlpha"), 0.0), le(fn.get("CatAlpha"), 0.0), lt(fn.get("MouthT"), 0.0),
                          fn.f(M + "Not_PreBool", A=fn.get("IdleArmsBusy")), le(fn.get("PhoneS"), 0.0), lt(fn.get("ReachT"), 0.0)), local=True)
    # our own figures keep the head on the player's view; a figure looking at someone does not glance either
    fn.set("Look", fn.f(M + "Not_PreBool", A=fn.any(fn.get("HasGazeTarget"), fn.get("IsSelfMirror"), fn.get("IsOwnBody"))),
           local=True)

    def follow(var, goal, rate):
        fn.set(var, ex({"a": fn.get(var), "to": goal, "dt": dt()}, f"n = a + (to - a) * (1 - exp(0 - {float(rate)} * dt))")["n"])

    follow("IdleLive", fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.lget("On")), I["live"])
    # the player's own view: turning it is not standing idle for the head
    turning = ex({"y": fn.get("BaseHeadYaw"), "p": fn.get("BaseHeadPitch"), "py": fn.get("IdlePrevYaw"),
                  "pp": fn.get("IdlePrevPitch"), "dt": dt(), "lim": float(L["input"]) * 180.0 / math.pi},
                 "t = (abs(y - py) + abs(p - pp)) > lim * dt")["t"]
    fn.set("IdleQuiet", fn.f(M + "SelectFloat", A=0.0, B=fn.f(M + "Add_DoubleDouble", A=fn.get("IdleQuiet"), B=dt()),
                             bPickA=turning))
    fn.set("IdlePrevYaw", fn.get("BaseHeadYaw"))
    fn.set("IdlePrevPitch", fn.get("BaseHeadPitch"))

    def standing():
        def restart():  # standing still starts again: the first shift, glance and gesture after their own waits
            fn.set("IdleAfter", between(G["after"]))
            fn.set("IdleStill", 0.0)
            fn.set("IdleWWait", between(W["first"]))
            fn.set("IdleGlanceWait", between(L["first"]))
            fn.set("IdleActWait", 0.0)

        when(le(fn.get("IdleAfter"), 0.0), restart)
        fn.set("IdleStill", fn.f(M + "Add_DoubleDouble", A=fn.get("IdleStill"), B=dt()))

        def easing():
            fn.set("IdleWT", fn.f(M + "FMin", A=fn.get("IdleWDur"), B=fn.f(M + "Add_DoubleDouble", A=fn.get("IdleWT"), B=dt())))
            fn.set("IdleW", ex({"f": fn.get("IdleWFrom"), "to": fn.get("IdleWTo"), "t": fn.get("IdleWT"),
                                "d": fn.get("IdleWDur")}, "n = f + (to - f) * smooth(0, 1, t / d)")["n"])

        def resting():
            fn.set("IdleWWait", fn.f(M + "Subtract_DoubleDouble", A=fn.get("IdleWWait"), B=dt()))

            def move():
                fn.set("IdleWFrom", fn.get("IdleW"))
                side = fn.f(M + "SelectFloat", A=1.0, B=-1.0, bPickA=fn.f(M + "RandomBool"))
                back = ex({"to": fn.get("IdleWTo"), "s": side}, "r = select(to > 0, 0 - 1, select(to < 0, 1, s))")["r"]
                centre = fn.all(fn.f(M + "NotEqual_DoubleDouble", A=fn.get("IdleWTo"), B=0.0),
                                lt(fn.f(M + "RandomFloat"), float(W["centre"])))
                fn.set("IdleWTo", fn.f(M + "SelectFloat", A=0.0, B=fn.f(M + "Multiply_DoubleDouble", A=back, B=between(W["amount"])),
                                       bPickA=centre))
                fn.set("IdleWT", 0.0)
                fn.set("IdleWDur", between(W["move"]))
                fn.set("IdleWWait", between(W["hold"]))

            when(le(fn.get("IdleWWait"), 0.0), move)

        when(lt(fn.get("IdleWT"), fn.get("IdleWDur")), easing, resting)

    def away():
        fn.set("IdleAfter", 0.0)
        fn.set("IdleStill", 0.0)
        fn.set("IdleW", ex({"w": fn.get("IdleW"), "dt": dt()}, f"n = w * exp(0 - {float(I['live'])} * dt)")["n"])
        for var, v in (("IdleWFrom", 0.0), ("IdleWTo", 0.0), ("IdleWT", 1.0), ("IdleWDur", 1.0)):
            fn.set(var, v)

        def gone():
            fn.set("IdleGlanceT", -1.0)
            fn.set("IdleAct", 0)

        when(lt(fn.get("IdleLive"), 0.01), gone)

    when(fn.lget("On"), standing, away)

    # a glance around, only while the player leaves the view alone and nobody is looked at
    free = lambda: fn.all(fn.lget("Look"), gt(fn.get("IdleQuiet"), float(L["quiet"])))  # noqa: E731
    follow("IdleLookOn", fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=free()), L["fade"])

    def wait_glance():
        fn.set("IdleGlanceWait", fn.f(M + "Subtract_DoubleDouble", A=fn.get("IdleGlanceWait"), B=dt()))

        def start():
            fn.set("IdleSide", fn.f(M + "SelectFloat", A=fn.f(M + "Multiply_DoubleDouble", A=fn.get("IdleSide"), B=-1.0),
                                    B=fn.get("IdleSide"), bPickA=lt(fn.f(M + "RandomFloat"), 0.7)))
            fn.set("IdleGlanceYaw", fn.f(M + "Multiply_DoubleDouble", A=fn.get("IdleSide"), B=between(L["yaw"])))
            fn.set("IdleGlancePitch", between(L["pitch"]))
            fn.set("IdleGlanceHold", between(L["hold"]))
            fn.set("IdleGlanceT", 0.0)

        when(le(fn.get("IdleGlanceWait"), 0.0), start)

    when(fn.all(fn.lget("On"), free(), lt(fn.get("IdleGlanceT"), 0.0)), wait_glance)

    def glancing():
        fn.set("IdleGlanceT", fn.f(M + "Add_DoubleDouble", A=fn.get("IdleGlanceT"), B=dt()))

        def over():
            fn.set("IdleGlanceT", -1.0)
            fn.set("IdleGlanceWait", between(L["wait"]))

        when(fn.any(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("IdleGlanceT"),
                         B=fn.f(M + "Add_DoubleDouble", A=fn.get("IdleGlanceHold"), B=float(L["inT"] + L["outT"]))),
                    fn.all(fn.f(M + "Not_PreBool", A=free()), lt(fn.get("IdleLookOn"), 0.01))), over)

    when(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("IdleGlanceT"), B=0.0), glancing)

    # the arms: crossed, in the pockets or a stretch, after a while of standing still
    follow("IdleArmsOn", fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.lget("Arms")), G["cancel"])

    def drop():
        fn.set("IdleAct", 0)

    when(fn.all(fn.f(M + "Not_PreBool", A=fn.lget("Arms")), lt(fn.get("IdleArmsOn"), 0.01)), drop)

    acting = lambda: fn.f(M + "Greater_IntInt", A=fn.get("IdleAct"), B=0)  # noqa: E731

    def act():
        fn.set("IdleActT", fn.f(M + "Add_DoubleDouble", A=fn.get("IdleActT"), B=dt()))

        def done():
            fn.set("IdleLast", fn.get("IdleAct"))
            fn.set("IdleAct", 0)
            fn.set("IdleActWait", between(G["gap"]))

        when(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("IdleActT"), B=fn.get("IdleActDur")), done)

    def idle_arms():
        def count():
            fn.set("IdleActWait", fn.f(M + "Subtract_DoubleDouble", A=fn.get("IdleActWait"), B=dt()))

            def pick():
                length = lambda: fn.f(A + "Array_Length", TargetArray=fn.get("IdleBag"))  # noqa: E731
                last = lambda: fn.f(M + "Subtract_IntInt", A=length(), B=1)  # noqa: E731
                top = lambda: fn.f(A + "Array_Get", pin="Item", TargetArray=fn.get("IdleBag"), Index=last())  # noqa: E731

                def refill():  # each gesture once in a random order before any repeats, never the same twice in a row
                    for kind in (CROSS, POCKETS, STRETCH):
                        fn.exec_call(A + "Array_Add", TargetArray=fn.get("IdleBag"), NewItem=kind)
                    fn.exec_call(A + "Array_Shuffle", TargetArray=fn.get("IdleBag"))

                    def rotate():
                        fn.exec_call(A + "Array_Insert", TargetArray=fn.get("IdleBag"), NewItem=top(), Index=0)
                        fn.exec_call(A + "Array_Remove", TargetArray=fn.get("IdleBag"), IndexToRemove=last())

                    when(fn.f(M + "EqualEqual_IntInt", A=top(), B=fn.get("IdleLast")), rotate)

                when(fn.f(M + "EqualEqual_IntInt", A=length(), B=0), refill)
                fn.set("IdleAct", top())
                fn.exec_call(A + "Array_Remove", TargetArray=fn.get("IdleBag"), IndexToRemove=last())
                fn.set("IdleActT", 0.0)
                fn.set("IdleActDur", fn.f(M + "SelectFloat", A=float(ST["up"] + ST["top"] + ST["down"]), B=between(G["hold"]),
                                          bPickA=fn.f(M + "EqualEqual_IntInt", A=fn.get("IdleAct"), B=STRETCH)))

            when(le(fn.get("IdleActWait"), 0.0), pick)

        when(fn.all(fn.lget("On"), fn.lget("Arms"), gt(fn.get("IdleStill"), fn.get("IdleAfter"))), count)

    when(acting(), act, idle_arms)

    # what shows
    num = lambda i: fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.f(M + "EqualEqual_IntInt", A=fn.get("IdleAct"), B=i))  # noqa: E731
    e = ex({"k": fn.get("IdleLive"), "w": fn.get("IdleW"), "gt": fn.get("IdleGlanceT"), "hold": fn.get("IdleGlanceHold"),
            "gy": fn.get("IdleGlanceYaw"), "gp": fn.get("IdleGlancePitch"), "lo": fn.get("IdleLookOn"),
            "t": fn.get("IdleActT"), "d": fn.get("IdleActDur"), "on": fn.get("IdleArmsOn"), "st": num(STRETCH),
            "acting": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=acting())}, f"""
        ge0 = select(gt < {float(L["inT"])}, smooth(0, 1, gt / {float(L["inT"])}), select(gt < {float(L["inT"])} + hold, 1, 1 - smooth(0, 1, (gt - {float(L["inT"])} - hold) / {float(L["outT"])})))
        ge = select(gt < 0, 0, ge0) * lo * k
        held = min(smooth(0, 1, t / {float(G["blend"])}), 1 - smooth(0, 1, (t - d + {float(G["blend"])}) / {float(G["blend"])}))
        up = select(t < {float(ST["up"])}, smooth(0, 1, t / {float(ST["up"])}), select(t < {float(ST["up"] + ST["top"])}, 1, 1 - smooth(0, 1, (t - {float(ST["up"] + ST["top"])}) / {float(ST["down"])})))
        amt = select(st > 0.5, up, held) * acting * on * k
        sway = {float(W["shift"]) * 100.0} * w * k
        turn = gy * ge
        head = 0 - (gp * ge + {float(ST["head"])} * amt * st) * {180.0 / math.pi}
        lean = 0 - {float(ST["lean"])} * amt * st * {180.0 / math.pi}
    """)
    for var, key in (("IdleAmt", "amt"), ("IdleSway", "sway"), ("IdleTurn", "turn"), ("IdleHead", "head"), ("IdleLean", "lean")):
        fn.set(var, e[key])

    def hips_shift():  # the dance owns the hips' sway while it runs
        helpers["other_set"](fn, me, "DanceSway", avatar_path, fn.get("IdleSway"))

    when(le(fn.get("DanceAmt"), 0.0), hips_shift)

    def arms():
        sx, sy, sz = social["dance"]["shoulder"][0], social["wave"]["shoulder"][1], social["wave"]["shoulder"][2]
        socket_at = lambda socket: fn.f(M + "BreakTransform", pin="Location", InTransform=fn.f(  # noqa: E731
            "SceneComponent:GetSocketTransform", self_=fn.get("Figure"), InSocketName=socket, TransformSpace="RTS_Component"))
        # the hips from the right shoulder joint, as the dances and reactions have them
        fn.set("Hips", fn.f(M + "Subtract_VectorVector", A=socket_at("shoulderR"),
                            B="%f,%f,%f" % web_to_component(-sx, sy - float(social["react"]["hip"]), sz)), local=True)
        kind_is = lambda i: fn.f(M + "EqualEqual_IntInt", A=fn.get("IdleAct"), B=i)  # noqa: E731
        vec = lambda v: "%f,%f,%f" % web_to_component(*v)  # noqa: E731
        pick = lambda vs: fn.f(M + "SelectVector", A=vec(vs[0]), bPickA=kind_is(CROSS),  # noqa: E731
                               B=fn.f(M + "SelectVector", A=vec(vs[1]), B=vec(vs[2]), bPickA=kind_is(POCKETS)))
        for i, (key, socket) in enumerate((("L", "shoulderL"), ("R", "shoulderR"))):
            def hand(i=i, key=key, socket=socket):
                fn.set(f"Hand{key}Target", fn.f(M + "Add_VectorVector", A=fn.lget("Hips"),
                                                B=pick([I["hands"][a][i]["at"] for a in ACTS])))
                fn.set(f"Hand{key}Pole", fn.f(M + "Add_VectorVector", A=socket_at(socket),
                                              B=pick([I["hands"][a][i]["pole"] for a in ACTS])))
                fn.set(f"Hand{key}Alpha", fn.get("IdleAmt"))

            when(lt(fn.get(f"Hand{key}Alpha"), fn.get("IdleAmt")), hand)

    when(fn.all(gt(fn.get("IdleAmt"), 0.0), fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure"))), arms)
    fn.finish()
    BP.compile_blueprint(bp)
