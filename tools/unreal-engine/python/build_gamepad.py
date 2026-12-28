"""#2334: gamepad movement, look, use and rest, /Game/Lunden/Player/BPC_LundenGamepad (player-extensions.json row Gamepad).

    run-python.ps1 tools/unreal-engine/python/build_gamepad.py [--check]

The component reads the first player's pad state each frame and drives the pawn it sits on: left stick moves (analogue),
right stick looks (pushed up looks up, #2870), X (left face button) is E: the controller's UseDoor (which also calls
Rest.Use, #2917). A and B stand up from a rest. Jump (A), crouch (B) and run (LB) are rows of IMC_LundenPlayer (build_player.py);
the pause menu (Start), the map (D-pad up) and measuring (D-pad right, pick with RT) are rows of the UI's contexts
(build_ui.py). The web has no gamepad: the dead zone, the response curve and the turn rates are *guess*.

#2816: Device() follows the last input device. A pad button or a stick past the dead zone gives the component the tag
PAD_TAG; a bound keyboard key, a mouse button or the mouse moving takes it away. The on-screen prompts read it with
ComponentHasTag(GetComponentByClass(player pawn, BPC_LundenGamepad), "Lunden.Pad") and show the pad's buttons
(build_ui.py: the use prompt and measuring; power_control.py: the fuse box repair).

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
# #2870: Windows' XInput path gives Gamepad_RightY < 0 for the stick pushed up (the packaged client with a real XInput
# pad looked down, #2815), so the pitch takes the opposite sign; Gamepad_LeftY is positive for up and walks forward as is.
PITCH_SIGN = -1.0
FUNCTIONS = ("Stick", "Move", "Press", "Device")
PAD_TAG = "Lunden.Pad"    # #2816: on the component while the pad was the last input device (read by the prompts)
PAD_KEYS = tuple("Gamepad_" + k for k in (
    "FaceButton_Left", "FaceButton_Bottom", "FaceButton_Right", "FaceButton_Top", "LeftShoulder", "RightShoulder",
    "LeftTrigger", "RightTrigger", "DPad_Up", "DPad_Down", "DPad_Left", "DPad_Right", "Special_Left", "Special_Right",
    "LeftThumbstick", "RightThumbstick"))
# the keyboard and mouse keys the game binds (build_player.py, build_pilot_doors.py, build_ui.py, chat)
KEYBOARD_KEYS = ("W", "A", "S", "D", "E", "Q", "K", "SpaceBar", "LeftShift", "LeftControl", "Escape", "Enter",
                 "Up", "Down", "Left", "Right", "LeftMouseButton", "RightMouseButton",
                 # #2866: the keys features read on their own (hand_place.py R turn, build_outdoor_gym.py F,
                 # dj_dance.py G, build_jetpack.py C / RightControl, poster_panel.py T, shared_social.py BackSpace,
                 # drawing_panel.py and shared_social.py numbers, the wheel for binoculars, TV and choices)
                 "R", "F", "G", "C", "T", "RightControl", "BackSpace",
                 "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
                 "MouseScrollUp", "MouseScrollDown")
MOUSE_SWITCH = 1.0        # summed |mouse delta| in a frame that counts as using the mouse (*guess*: ignores a still mouse)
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
    for key, axis, rate in (("Gamepad_RightX", "Yaw", YAW_RATE), ("Gamepad_RightY", "Pitch", PITCH_SIGN * PITCH_RATE)):
        fine = g.op("Multiply_DoubleDouble", A=stick(key), B=g.op("Abs", A=stick(key)))  # squared: finer aim near the centre
        turn = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=fine, B=rate), B=p["Delta"])
        g.run(f"Pawn:AddController{axis}Input", target=who, Val=turn)

    # Press(): X uses what is aimed at; A and B stand up from a rest
    g, _ = pp.function(bp, "Press")
    pc = g.cast(g.pure("Pawn:GetController", target=pp.owner_character(g)), ["CastToPlayerController"], u.PlayerController.static_class())
    use = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Left")
    other = g.branch(use)
    # #2917: UseDoor is the one use dispatcher (the hand, the door, then the rest), so X does not call Rest.Use itself
    g.run("KismetSystemLibrary:K2_SetTimer", Object=pc, FunctionName="UseDoor", Time=0.001, bLooping=False)
    rest = pp.class_path(REST)

    def resting(h):
        found = h.pure("Actor:GetComponentByClass", target=h.pure("ActorComponent:GetOwner"), ComponentClass=rest)
        return h.cast(found, ["CastToActorComponent"], u.ActorComponent.static_class(), u.load_class(None, rest))
    h = g.fork(other, 700)
    up = h.op("BooleanOR", A=h.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Bottom"),
              B=h.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="Gamepad_FaceButton_Right"))
    h.branch(up)
    seat = resting(h)
    h.branch(h.op("GreaterEqual_IntInt", A=h.get("Spot", rest, seat), B=0))
    h.run(rest + ":StandUp", target=seat)

    # Device(): the last input device, as the tag PAD_TAG (#2816)
    g, _ = pp.function(bp, "Device")
    pc = g.cast(g.pure("Pawn:GetController", target=pp.owner_character(g)), ["CastToPlayerController"], u.PlayerController.static_class())

    def any_of(conditions):
        found = conditions[0]
        for condition in conditions[1:]:
            found = g.op("BooleanOR", A=found, B=condition)
        return found

    def pressed(keys):
        return [g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=k) for k in keys]
    sticks = [g.op("NotEqual_DoubleDouble", A=g.pure(me + ":Stick", result="Value", Pad=k, Player=pc), B=0)
              for k in ("Gamepad_LeftX", "Gamepad_LeftY", "Gamepad_RightX", "Gamepad_RightY")]
    pad = any_of(pressed(PAD_KEYS) + sticks)
    mouse = g.node_of("PlayerController:GetInputMouseDelta", target=pc)
    moved = g.op("Greater_DoubleDouble", A=g.op("Add_DoubleDouble", A=g.op("Abs", A=pp.out(mouse, "DeltaX")),
                                                  B=g.op("Abs", A=pp.out(mouse, "DeltaY"))), B=MOUSE_SWITCH)
    keyboard = any_of(pressed(KEYBOARD_KEYS) + [moved])
    not_pad = g.branch(pad)
    tags = g.get("ComponentTags", "/Script/Engine.ActorComponent")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=tags, NewItem=PAD_TAG)
    h = g.fork(not_pad, 900)
    h.branch(keyboard)
    tags = h.get("ComponentTags", "/Script/Engine.ActorComponent")
    h.run("KismetArrayLibrary:Array_RemoveItem", TargetArray=tags, Item=PAD_TAG)

    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    g.run(me + ":Device")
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
