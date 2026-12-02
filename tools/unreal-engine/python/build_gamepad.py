"""#2334: gamepad movement, look, use and rest, /Game/Lunden/Player/BPC_LundenGamepad (player-extensions.json row Gamepad).

    run-python.ps1 tools/unreal-engine/python/build_gamepad.py [--check]

The component reads the first player's pad state each frame and drives the pawn it sits on: left stick moves (analogue),
right stick looks, X (left face button) is E: the controller's UseDoor and the player's Rest.Use. A and B stand up from a
rest. Jump (A), crouch (B) and run (LB) are rows of IMC_LundenPlayer (build_player.py); the pause menu (Start), the map
(D-pad up) and measuring (D-pad right, pick with RT) are rows of the UI's contexts (build_ui.py). The web has no gamepad:
the dead zone, the response curve and the turn rates are *guess*.

Run before build_player.py (its row loads this class). Logs LUNDEN_GAMEPAD_OK.
"""
import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402

PATH = "/Game/Lunden/Player/BPC_LundenGamepad"
REST = "/Game/Lunden/Player/BPC_LundenRest"
SPEC_TAG = "Lunden.SpecHash"
DEADZONE = 0.2            # share of the stick's travel (*guess*; Enhanced Input's default lower threshold)
YAW_RATE, PITCH_RATE = 160.0, 110.0  # degrees a second at full right stick (*guess*)
FUNCTIONS = ("Stick", "Move", "Press")
SPEC = hashlib.sha256((Path(__file__).read_bytes() + Path(pp.__file__).read_bytes()).replace(b"\r\n", b"\n")).hexdigest()


def build():
    bp = pp.fresh_component(PATH, FUNCTIONS)
    me = pp.class_path(PATH)

    # Stick(Key) -> Value: the dead zone taken off, -1..1
    g, p = pp.function(bp, "Stick", [("Pad", pp.BP.get_struct_type(u.Key.static_struct())), ("Player", pp.BP.get_object_reference_type(u.PlayerController.static_class()))],
                       [("Value", pp.REAL)], pure=True)
    raw = g.pure("PlayerController:GetInputAnalogKeyState", target=p["Player"], Key=p["Pad"])
    size = g.op("FMax", A=0, B=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op("Abs", A=raw), B=DEADZONE), B=1 - DEADZONE))
    size = g.op("FMin", A=1, B=size)
    g.ret(Value=g.op("Multiply_DoubleDouble", A=size, B=g.op("SignOfFloat", A=raw)))

    # Move(Delta): walk and look
    g, p = pp.function(bp, "Move", [("Delta", pp.REAL)])
    pc = g.cast(g.pure("Pawn:GetController", target=pp.owner_character(g)), ["CastToPlayerController"], u.PlayerController.static_class())
    who = g.pure("Controller:K2_GetPawn", target=pc)

    def stick(key):
        return g.pure(me + ":Stick", result="Value", Pad=key, Player=pc)
    for key, axis in (("Gamepad_LeftY", "Forward"), ("Gamepad_LeftX", "Right")):
        g.run("Pawn:AddMovementInput", target=who, WorldDirection=g.pure(f"Actor:GetActor{axis}Vector", target=who), ScaleValue=stick(key))
    for key, axis, rate in (("Gamepad_RightX", "Yaw", YAW_RATE), ("Gamepad_RightY", "Pitch", PITCH_RATE)):
        fine = g.op("Multiply_DoubleDouble", A=stick(key), B=g.op("Abs", A=stick(key)))  # squared: finer aim near the centre
        turn = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=fine, B=rate), B=p["Delta"])
        g.run(f"Pawn:AddController{axis}Input", target=who, Val=turn)

    # Press(): X uses what is aimed at; A and B stand up from a rest
    g, _ = pp.function(bp, "Press")
    pc = g.cast(g.pure("Pawn:GetController", target=pp.owner_character(g)), ["CastToPlayerController"], u.PlayerController.static_class())
    use = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Left")
    other = g.branch(use)
    g.run("KismetSystemLibrary:K2_SetTimer", Object=pc, FunctionName="UseDoor", Time=0.001, bLooping=False)
    rest = pp.class_path(REST)

    def resting(h):
        found = h.pure("Actor:GetComponentByClass", target=h.pure("ActorComponent:GetOwner"), ComponentClass=rest)
        return h.cast(found, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, rest))
    g.run(rest + ":Use", target=resting(g))
    h = g.fork(other, 700)
    up = h.op("BooleanOR", A=h.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Bottom"),
              B=h.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Right"))
    h.branch(up)
    seat = resting(h)
    h.branch(h.op("GreaterEqual_IntInt", A=h.get("Spot", rest, seat), B=0))
    h.run(rest + ":StandUp", target=seat)

    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(me + ":Move", Delta=pp.out(tick, "DeltaSeconds"))
    g.run(me + ":Press")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, SPEC)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)


def main(argv):
    exists = pp.ASSETS.does_asset_exist(PATH)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    if "--check" in argv:
        if stored != SPEC:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {SPEC[:16]})")
    elif stored == SPEC and "--force" not in argv:
        u.log(f"LUNDEN_GAMEPAD {PATH}: unchanged, nothing saved")
    else:
        build()
    u.log("LUNDEN_GAMEPAD_OK")


main(sys.argv[1:])
