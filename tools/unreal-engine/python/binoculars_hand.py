"""#2897: the binoculars' scope in BPC_LundenHand (src/binoculars.js setZoom/stepZoom/fov/lookScale, src/main.js wheel).

With the binoculars (`interaction.binoculars.id`, a carry item) in the hand, the right mouse button (the pad's LT) raises
and lowers them. Raised, the view's vertical angle is BINOCULARS.baseFov / zoom (zooms 2/4/8, each raising starts at
zoomStart), turned into the camera manager's horizontal DefaultFOV as build_turbo.py does (view_fov.ASPECT), looking turns
slower (the player's LookDegrees × sensitivity / zoom, put back on lowering) and the binoculars themselves are hidden
(their barrels would fill the view). The wheel steps the magnification while they are raised and then is the scope's only:
the hand's tick skips its inventory keys. They always go down when they leave the hand. *Not ported yet:* the black
double-circle mask, the "4×" read-out and the one-line hint on taking them (BINOCULARS.mask, hint).
"""
import unreal as u

import pad_input
import player_parts as pp
import view_fov

PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
CAMERA = "/Script/Engine.PlayerCameraManager"
VARIABLES = {"BinocularsIndex": pp.INT, "BinocularsZoomed": pp.BOOL, "BinocularsApplied": pp.BOOL, "BinocularsStep": pp.INT,
             "BinocularsStart": pp.INT, "BinocularsZooms": pp.array(pp.REAL), "BinocularsBaseFov": pp.REAL,
             "BinocularsSensitivity": pp.REAL, "BinocularsAspect": pp.REAL, "BinocularsLook": pp.REAL,
             "BinocularsActor": pp.BP.get_object_reference_type(u.Actor.static_class()),
             "BinocularsBox": pp.BP.get_object_reference_type(u.Actor.static_class())}
FUNCTIONS = ("ApplyBinoculars", "UpdateBinoculars")


def defaults(d, items, row):
    index = next((i for i, item in enumerate(items) if row and item["id"] == row["id"]), -1)
    for name, v in {"BinocularsIndex": index, "BinocularsZooms": [float(z) for z in (row or {}).get("zooms", [1.0])],
                    "BinocularsStart": int((row or {}).get("zoomStart", 0)), "BinocularsBaseFov": float((row or {}).get("baseFov", 72)),
                    "BinocularsSensitivity": float((row or {}).get("sensitivity", 1)), "BinocularsAspect": float(view_fov.ASPECT),
                    "BinocularsStep": int((row or {}).get("zoomStart", 0))}.items():
        d.set_editor_property(name, v)


def build(bp, me):
    pp.variables(bp, VARIABLES)
    player = u.load_class(None, pp.class_path(PLAYER))

    # ApplyBinoculars(): the view for the current state (zoomed or not)
    g, _ = pp.function(bp, "ApplyBinoculars")
    zoom = g.op("SelectFloat", A=g.item(g.get("BinocularsZooms"), g.get("BinocularsStep")), B=1.0, bPickA=g.get("BinocularsZoomed"))
    vert = g.op("Divide_DoubleDouble", A=g.get("BinocularsBaseFov"), B=zoom)
    half_tan = g.op("DegTan", A=g.op("Multiply_DoubleDouble", A=vert, B=0.5))
    horiz = g.op("Multiply_DoubleDouble", A=g.op("DegAtan", A=g.op("Multiply_DoubleDouble", A=half_tan, B=g.get("BinocularsAspect"))), B=2.0)
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.set("DefaultFOV", horiz, CAMERA, cam)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    who = g.cast(pawn, ["CastToCharacter"], u.Character.static_class(), player)
    pcls = pp.class_path(PLAYER)
    first = g.branch(g.op("BooleanAND", A=g.get("BinocularsZoomed"), B=g.op("Not_PreBool", A=g.get("BinocularsApplied"))))
    g.set("BinocularsLook", g.get("LookDegrees", pcls, who))  # raised now: keep the ordinary look speed
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(first, pp.inp(join, "execute"))
    look = g.op("SelectFloat", A=g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("BinocularsLook"),
                                                                     B=g.get("BinocularsSensitivity")), B=zoom),
                B=g.get("BinocularsLook"), bPickA=g.get("BinocularsZoomed"))
    g.set("LookDegrees", look, pcls, who)
    g.set("BinocularsApplied", g.get("BinocularsZoomed"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("BinocularsActor")))
    g.run(me + ":SetCarryHidden", Thing=g.get("BinocularsActor"), GrabBox=g.get("BinocularsBox"), Hidden=g.get("BinocularsZoomed"))

    # UpdateBinoculars(): every tick, before the inventory keys
    g, _ = pp.function(bp, "UpdateBinoculars")
    holding = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("BinocularsIndex"), B=0),
                   B=g.op("EqualEqual_IntInt", A=g.get("Held"), B=g.get("BinocularsIndex")))
    away = g.branch(holding)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    g.set("BinocularsActor", g.get("HeldActor"))
    g.set("BinocularsBox", g.get("HeldBox"))
    unpressed = g.branch(pad_input.key(g, pc, "RightMouseButton"))
    g.set("BinocularsZoomed", g.op("Not_PreBool", A=g.get("BinocularsZoomed")))
    g.set("BinocularsStep", g.get("BinocularsStart"))  # each raising starts at the middle step
    g.run(me + ":ApplyBinoculars")
    # the wheel while raised: one notch, one step within the zooms
    w = g.fork(unpressed, g.y + 400)
    w.branch(w.get("BinocularsZoomed"))
    last = w.op("Subtract_IntInt", A=w.pure("KismetArrayLibrary:Array_Length", TargetArray=w.get("BinocularsZooms")), B=1)
    up = w.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="MouseScrollUp")
    down = w.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="MouseScrollDown")
    delta = w.op("Subtract_IntInt", A=w.op("Conv_BoolToInt", InBool=up), B=w.op("Conv_BoolToInt", InBool=down))
    w.branch(w.op("NotEqual_IntInt", A=delta, B=0))
    w.set("BinocularsStep", w.op("Clamp", Value=w.op("Add_IntInt", A=w.get("BinocularsStep"), B=delta), Min=0, Max=last))
    w.run(me + ":ApplyBinoculars")
    # out of the hand: always lowered
    a = g.fork(away, g.y + 800)
    a.branch(a.get("BinocularsApplied"))
    a.set("BinocularsZoomed", False)
    a.run(me + ":ApplyBinoculars")


def tick(ev, me):
    """In the hand's tick before the inventory keys; returns the chain that goes on while the scope is not raised."""
    ev.run(me + ":UpdateBinoculars")
    ev.branch(ev.op("Not_PreBool", A=ev.get("BinocularsZoomed")))
    return ev
