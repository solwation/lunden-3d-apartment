"""#2672: the greeter's wave on BPC_LundenLook (src/ghosts.js wave / animate, src/avatar.js armTarget.up).

The web holds the right wrist at armTarget.up(-1, (GHOSTS.wave - waveT) * phaseRate) for GHOSTS.wave s: up beside the
head, swinging side to side, the elbow towards `pole`, solved by its two-bone arm IK (src/olof.js ik). Unreal does the
same on the visible web rig: StepGesture puts that target in the figure's component space (relative to the figure's
own right shoulder joint, so a seated or crouched body keeps its hand up beside its head), and ABP_LundenLook's
two-bone IK on handR (elbowR, shoulderR) reaches it with WaveAlpha. The face smiles while it waves (CueWave, #2671).
Values: tools/unreal-engine/avatar-social.json (node tools/unreal-engine/avatar-social.mjs).
"""
import unreal as u

from avatar_life import FnExpr, M

BP = u.BlueprintEditorLibrary
# *guess*: the web snaps the arm up and down; Unreal eases the IK in and out over this many seconds (more natural,
# docs/development/unreal.md "Web as source, Unreal may be better")
EASE_SECONDS = 0.15
SOCIAL_FUNCTIONS = ("StartWave", "StepGesture")


def social_vars():
    REAL = BP.get_basic_type_by_name("real")
    VECTOR = BP.get_struct_type(u.Vector.static_struct())
    return {"WaveT": REAL, "WaveAlpha": REAL, "HandRTarget": VECTOR, "HandRPole": VECTOR}


def web_to_component(x, y, z):
    """A web figure-frame offset (m: x left, y up, z forward) as SK_LundenLook component space (cm: +X left, -Y forward, +Z up)."""
    return (x * 100.0, -z * 100.0, y * 100.0)


def build_social_functions(bp, social, helpers):
    Fn, mine = helpers["Fn"], helpers["mine"]
    REAL = helpers["REAL"]
    W = social["wave"]
    up, (sx, sy, sz) = W["up"], W["shoulder"]

    # StartWave(): the greeting's wave (src/ghosts.js Ghost.wave: waveT = GHOSTS.wave); the face smiles meanwhile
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
    ended = FnExpr(fn, {"w": fn.get("WaveT"), "dt": fn.lget("Dt")}).run("e = w > 0 and w - dt <= 0")["e"]
    fn.set("Ended", ended, local=True)
    fn.set("WaveT", FnExpr(fn, {"w": fn.get("WaveT"), "dt": fn.lget("Dt")}).run("n = max(w - dt, 0)")["n"])
    fn.set("WaveAlpha", FnExpr(fn, {"w": fn.get("WaveT"), "a": fn.get("WaveAlpha"), "dt": fn.lget("Dt"), "ease": EASE_SECONDS}).run(
        "n = select(w > 0, min(1, a + dt / ease), max(0, a - dt / ease))")["n"])
    done, rest = fn.branch(fn.lget("Ended"))
    fn.cur = done
    fn.set("CueWave", 0.0)
    fn.finish()
    fn.cur = rest
    fn.cur, _ = fn.branch(fn.f(M + "Greater_DoubleDouble", A=fn.get("WaveAlpha"), B=0.0))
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
               Y=-(float(up["z"]) - sz) * k, Z=(float(up["y"]) - sy) * k)
    fn.set("HandRTarget", fn.f(M + "Add_VectorVector", A=shoulder, B=off))
    px, py, pz = up["pole"]
    pole = web_to_component(-px, py, pz)  # (the pole is mirrored for the right side like the target)
    fn.set("HandRPole", fn.f(M + "Add_VectorVector", A=shoulder, B="%f,%f,%f" % pole))
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)
