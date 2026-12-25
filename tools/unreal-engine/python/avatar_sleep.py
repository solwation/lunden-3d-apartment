"""#2348: lying down, getting up and real sleep on BPC_LundenLook (src/avatarsleep.js, src/avatarmotion.js
lieKeyframes / sequenceAt, src/ghosts.js animate).

StepSleep(Delta) runs every tick of every figure but our own first-person body (the web resets the sequence there):

  * The pose turning to or from 2 (not after a jump of more than AVATAR_SLEEP.reset m) starts the sequence: LieOn, LieDir
    (1 down, 2 up) and LieT go to BP_LundenAvatar, whose ABP plays AS_LundenLieDown / AS_LundenLieUp at LieT
    (build_avatar_rig.py). The Body (and the figure on it) stays by the bed while it gets up, then glides to where the
    player stands; going down it glides from there to the bed.
  * Asleep after a while in pose 2: SleepEyes shuts the lids (BlinkValue), SleepDepth slows the breath (StepBreath) and
    SleepRoll turns the sleeper on the side about the hips (the Body's roll; cosmetic, the hit zones stay).

Values: tools/unreal-engine/avatar-sleep.json (node tools/unreal-engine/avatar-sleep.mjs). The random stream is
Unreal's own, as each web viewer's is.
"""
import json
import math
from pathlib import Path

import unreal as u

from avatar_life import FnExpr, M

BP = u.BlueprintEditorLibrary
DATA = Path(__file__).resolve().parents[1] / "avatar-sleep.json"
DOWN, UP = 1, 2


def stamp_bytes():
    return b"".join(p.read_bytes().replace(b"\r\n", b"\n") for p in (Path(__file__), DATA))


def sleep_vars():
    REAL, BOOL = BP.get_basic_type_by_name("real"), BP.get_basic_type_by_name("bool")
    INT = BP.get_basic_type_by_name("int")
    reals = ("SleepT", "SleepAfter", "SleepEyes", "SleepDepth", "SleepRoll", "SleepRollFrom", "SleepRollTo",
             "SleepRollT", "SleepWait", "SleepR1", "SleepR2", "LieClock", "LiePrevYaw", "LieAnchorYaw", "LieGlide")
    vector = BP.get_struct_type(u.Vector.static_struct())
    return {**{n: REAL for n in reals}, "LiePrevPose": INT, "LieSeq": INT, "LieRun": BOOL, "LieShifted": BOOL,
            "SleepOff": BOOL,  # set by BP_LundenPeer SetGym: lying on a gym bench is not going to bed (ghosts.js gx)
            "LiePrevAt": vector, "LieAnchorAt": vector}


def sleep_defaults():
    return {"LiePrevPose": -1, "SleepRollT": 1.0}


def build_sleep_functions(bp, helpers):
    Fn, REAL, BOOL = helpers["Fn"], helpers["REAL"], helpers["BOOL"]
    INT, VECTOR = helpers["INT"], helpers["VECTOR"]
    data = json.loads(DATA.read_text(encoding="utf-8"))
    S = data["sleep"]
    avatar_path = helpers["AVATAR_CLASS"]
    avatar_cls = u.load_class(None, avatar_path)
    down_s, up_s = (c["seconds"] for c in data["clips"])
    handover = data["upHandover"]

    fn = Fn(bp, "StepSleep", [("Delta", REAL)])
    fn.local("Dt", REAL)
    fn.local("Now", INT)
    fn.local("At", VECTOR)
    fn.local("Yaw", REAL)
    fn.local("Far", BOOL)
    fn.local("Changed", BOOL)
    ex = lambda env, text: FnExpr(fn, env).run(text)  # noqa: E731
    lt = lambda a, b: fn.f(M + "Less_DoubleDouble", A=a, B=b)  # noqa: E731
    ge = lambda a, b: fn.f(M + "GreaterEqual_DoubleDouble", A=a, B=b)  # noqa: E731
    no = lambda a: fn.f(M + "Not_PreBool", A=a)  # noqa: E731
    is_int = lambda a, b: fn.f(M + "EqualEqual_IntInt", A=a, B=b)  # noqa: E731
    between = lambda r: fn.f(M + "RandomFloatInRange", Min=float(r[0]), Max=float(r[1]))  # noqa: E731
    dt = lambda: fn.lget("Dt")

    def join(*pins):
        node = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
        for pin in pins:
            helpers["link"](pin, BP.find_execute_pin(node))
        fn.cur = helpers["out"](node, "Then_0")

    def when(cond, body, other=None):
        yes, other_pin = fn.branch(cond)
        fn.cur = yes
        body()
        done = fn.cur
        fn.cur = other_pin
        if other:
            other()
        join(done, fn.cur)

    body_of_us, figure = fn.branch(fn.get("IsOwnBody"))
    fn.cur = body_of_us
    fn.finish()
    fn.cur = figure
    me = helpers["cast"](fn, fn.f("ActorComponent:GetOwner"), avatar_cls)
    mine = lambda name: helpers["other_get"](fn, me, name, avatar_path)  # noqa: E731
    put = lambda name, src: helpers["other_set"](fn, me, name, avatar_path, src)  # noqa: E731
    fn.set("Dt", fn.f(M + "FClamp", Value=fn.params["Delta"], Min=0.0, Max=0.25), local=True)
    fn.set("Now", fn.f(M + "SelectInt", A=0, B=mine("Pose"), bPickA=fn.get("SleepOff")), local=True)
    fn.set("At", fn.f("Actor:K2_GetActorLocation", self_=me), local=True)
    fn.set("Yaw", fn.f(M + "BreakRotator", pin="Yaw", InRot=fn.f("Actor:K2_GetActorRotation", self_=me)), local=True)
    fn.set("Far", fn.f(M + "Greater_DoubleDouble", A=fn.f(M + "Vector_Distance", V1=fn.lget("At"), V2=fn.get("LiePrevAt")),
                       B=S["reset"] * 100.0), local=True)

    # the sequence: started by the pose turning to or from lying
    fn.set("Changed", fn.f(M + "NotEqual_IntInt", A=fn.lget("Now"), B=fn.get("LiePrevPose")), local=True)

    def changed():
        def start():
            fn.set("LieSeq", fn.f(M + "SelectInt", A=DOWN, B=UP, bPickA=is_int(fn.lget("Now"), 2)))
            fn.set("LieRun", True)
            fn.set("LieClock", 0.0)
            fn.set("LieAnchorAt", fn.get("LiePrevAt"))
            fn.set("LieAnchorYaw", fn.get("LiePrevYaw"))

        lies = fn.any(is_int(fn.lget("Now"), 2), is_int(fn.get("LiePrevPose"), 2))
        when(fn.all(lies, fn.f(M + "GreaterEqual_IntInt", A=fn.get("LiePrevPose"), B=0), no(fn.lget("Far"))), start,
             lambda: fn.set("LieRun", False))

    when(fn.lget("Changed"), changed)
    when(fn.lget("Far"), lambda: fn.set("LieRun", False))
    total = lambda: fn.f(M + "SelectFloat", A=float(down_s), B=float(up_s), bPickA=is_int(fn.get("LieSeq"), DOWN))  # noqa: E731

    def running():
        fn.set("LieClock", fn.f(M + "FMin", A=total(), B=fn.f(M + "Add_DoubleDouble", A=fn.get("LieClock"), B=dt())))
        when(ge(fn.get("LieClock"), total()), lambda: fn.set("LieRun", False))

    when(fn.get("LieRun"), running)
    fn.set("LiePrevPose", fn.lget("Now"))
    fn.set("LiePrevAt", fn.lget("At"))
    fn.set("LiePrevYaw", fn.lget("Yaw"))
    put("LieDir", fn.get("LieSeq"))
    put("LieT", fn.get("LieClock"))
    put("LieOn", fn.all(fn.get("LieRun"), no(fn.all(is_int(fn.get("LieSeq"), UP), ge(fn.get("LieClock"), float(handover))))))

    # sleep (stepSleep)
    def first():
        fn.set("SleepAfter", between(S["eyes"]["after"]))
        fn.set("SleepWait", between(S["turn"]["first"]))

    when(fn.f(M + "LessEqual_DoubleDouble", A=fn.get("SleepAfter"), B=0.0), first)
    E, T = S["eyes"], S["turn"]

    def lying():
        fn.set("SleepT", fn.f(M + "Add_DoubleDouble", A=fn.get("SleepT"), B=dt()))
        asleep = lambda: ge(fn.get("SleepT"), fn.get("SleepAfter"))  # noqa: E731
        fn.set("SleepEyes", ex({"v": fn.get("SleepEyes"), "dt": dt(), "a": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=asleep())},
                               f"n = clamp(v + select(a > 0.5, dt / {float(E['close'])}, 0 - dt / {float(E['open'])}), 0, 1)")["n"])
        fn.set("SleepDepth", ex({"v": fn.get("SleepDepth"), "dt": dt(), "a": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=asleep())},
                                f"n = clamp(v + select(a > 0.5, dt / {float(S['ramp'])}, 0 - dt / {float(E['open'])}), 0, 1)")["n"])

        def shut():
            def turning():
                fn.set("SleepRollT", fn.f(M + "FMin", A=1.0, B=fn.f(M + "Add_DoubleDouble", A=fn.get("SleepRollT"),
                                                                       B=fn.f(M + "Divide_DoubleDouble", A=dt(), B=float(T["move"])))))
                fn.set("SleepRoll", ex({"f": fn.get("SleepRollFrom"), "to": fn.get("SleepRollTo"), "t": fn.get("SleepRollT")},
                                       "n = f + (to - f) * smooth(0, 1, t)")["n"])

            def still():
                fn.set("SleepWait", fn.f(M + "Subtract_DoubleDouble", A=fn.get("SleepWait"), B=dt()))

                def over():
                    fn.set("SleepR1", fn.f(M + "RandomFloat"))
                    fn.set("SleepR2", fn.f(M + "SelectFloat", A=-1.0, B=1.0, bPickA=lt(fn.get("SleepR1"), 0.5)))
                    fn.set("SleepRollFrom", fn.get("SleepRoll"))
                    # on a side, or back again (a sleeper on a side sometimes goes over to the other)
                    fn.set("SleepRollTo", ex({"to": fn.get("SleepRollTo"), "r": fn.get("SleepR1"), "s": fn.get("SleepR2")},
                                             f"n = select(to > 0.001 or to < -0.001, select(r < 0.5, 0, 0 - to), s * {float(T['roll'])})")["n"])
                    fn.set("SleepRollT", 0.0)
                    fn.set("SleepWait", between(T["wait"]))

                when(fn.f(M + "LessEqual_DoubleDouble", A=fn.get("SleepWait"), B=0.0), over)

            when(lt(fn.get("SleepRollT"), 1.0), turning, still)

        when(ge(fn.get("SleepEyes"), 1.0), shut)

    def awake():
        fn.set("SleepT", 0.0)
        for name in ("SleepEyes", "SleepDepth"):
            fn.set(name, ex({"v": fn.get(name), "dt": dt()}, f"n = max(0, v - dt / {float(E['open'])})")["n"])
        fn.set("SleepRoll", ex({"r": fn.get("SleepRoll"), "dt": dt()},
                               "n = select(r < 0.001 and r > -0.001, 0, r * exp(0 - dt * 8))")["n"])
        fn.set("SleepRollFrom", fn.get("SleepRoll"))
        fn.set("SleepRollTo", fn.get("SleepRoll"))
        fn.set("SleepRollT", 1.0)

        def rearm():
            first()
            fn.set("SleepRollTo", 0.0)

        when(fn.f(M + "LessEqual_DoubleDouble", A=fn.get("SleepEyes"), B=0.0), rearm)

    when(fn.all(is_int(fn.lget("Now"), 2), fn.f(M + "LessEqual_DoubleDouble", A=fn.get("GymAlpha"), B=0.0)), lying, awake)
    fn.set("BlinkValue", fn.f(M + "FMax", A=fn.get("BlinkValue"), B=fn.get("SleepEyes")))

    # where the Body is meanwhile: by the bed / on the way to it, and rolled about the hips (applySleepRoll)
    a, b = float(S["down"][0]), float(S["up"][-1])
    fn.set("LieGlide", ex({"run": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.get("LieRun")),
                           "d": fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=is_int(fn.get("LieSeq"), DOWN)),
                           "t": fn.get("LieClock")}, f"""
        x = clamp(select(d > 0.5, t / {a}, (t - {float(handover)}) / {b}), 0, 1)
        e = x * x * x * (10 + x * (x * 6 - 15))
        w = run * (1 - e)
    """)["w"])
    moved = lambda: fn.any(fn.f(M + "Greater_DoubleDouble", A=fn.get("LieGlide"), B=0.0),  # noqa: E731
                           fn.f(M + "NotEqual_DoubleDouble", A=fn.get("SleepRoll"), B=0.0))

    def place():
        frame = fn.f(M + "MakeTransform", Location=fn.lget("At"), Rotation=fn.f(M + "MakeRotator", Yaw=fn.lget("Yaw")),
                     Scale="1,1,1")
        local = fn.f(M + "BreakVector", pin="X", InVec=fn.f(M + "InverseTransformLocation", T=frame, Location=fn.get("LieAnchorAt")))
        side = fn.f(M + "BreakVector", pin="Y", InVec=fn.f(M + "InverseTransformLocation", T=frame, Location=fn.get("LieAnchorAt")))
        rise = fn.f(M + "BreakVector", pin="Z", InVec=fn.f(M + "InverseTransformLocation", T=frame, Location=fn.get("LieAnchorAt")))
        hip = fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "BreakVector", pin="Z", InVec=mine("LieHip")), B=mine("HeightScale"))
        e = ex({"x": local, "y": side, "z": rise, "w": fn.get("LieGlide"), "h": hip, "r": fn.get("SleepRoll"),
                "turn": fn.f(M + "NormalizeAxis", Angle=fn.f(M + "Subtract_DoubleDouble", A=fn.get("LieAnchorYaw"), B=fn.lget("Yaw")))},
               f"""
            px = x * w
            py = y * w - h * sin(r)
            pz = z * w + h * (1 - cos(r))
            yaw = turn * w
            roll = r * {180.0 / math.pi}
        """)
        turned = fn.f(M + "ComposeRotators", A=fn.f(M + "MakeRotator", Roll=e["roll"]), B=fn.f(M + "MakeRotator", Yaw=e["yaw"]))
        rotation = fn.f(M + "ComposeRotators", A=fn.f(M + "MakeRotator", Yaw=-90.0), B=turned)
        fn.exec_call("SceneComponent:K2_SetRelativeLocationAndRotation", self_=mine("Body"),
                     NewLocation=fn.f(M + "MakeVector", X=e["px"], Y=e["py"], Z=e["pz"]), NewRotation=rotation,
                     bSweep=False, bTeleport=True)
        fn.set("LieShifted", moved())

    when(fn.any(moved(), fn.get("LieShifted")), place)
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)
