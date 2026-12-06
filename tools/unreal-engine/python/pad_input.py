"""#2818: gamepad keys and prompt words for the features that read their own keys (football, boule, fishing, the
lounge TV and the blocks game).

The pad repeats the keyboard's meaning without touching the bindings of BPC_LundenGamepad (build_gamepad.py: X use,
A/B stand up, Start menu, D-pad up map, D-pad right measuring, RT measuring point) or IMC_LundenPlayer (A jump, B crouch,
LB run): X is E, RT the left mouse button, LT the right mouse button, A the space bar, the left stick the arrow keys
and D-pad down the mouse wheel. X and RT keep their shared meaning, as E and the left mouse button do on the keyboard.

The prompts read PadActive(), the tag BPC_LundenGamepad.Device puts on the pawn's gamepad component while the pad was
used last (#2816), and show the pad's button names.
"""
import player_parts as pp

GAMEPAD = "/Game/Lunden/Player/BPC_LundenGamepad"
PAD_TAG = "Lunden.Pad"                 # build_gamepad.py PAD_TAG
FUNCTION = "PadActive"
PAD = {                                # keyboard key -> the pad key that does the same here
    "E": "Gamepad_FaceButton_Left",           # X
    "LeftMouseButton": "Gamepad_RightTrigger",  # RT
    "RightMouseButton": "Gamepad_LeftTrigger",  # LT
    "SpaceBar": "Gamepad_FaceButton_Bottom",    # A
    "Up": "Gamepad_LeftStick_Up", "Down": "Gamepad_LeftStick_Down",
    "Left": "Gamepad_LeftStick_Left", "Right": "Gamepad_LeftStick_Right",
    "MouseScrollUp": "Gamepad_DPad_Down",     # one step, as a wheel notch
}


def add_pad_active(bp):
    """PadActive() -> Pad: true while the first player's last input came from the gamepad (as power_control.py)."""
    g, _ = pp.function(bp, FUNCTION, [], [("Pad", pp.BOOL)], pure=True)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    misses = [g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))]
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(GAMEPAD))
    misses.append(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found)))
    g.ret(Pad=g.pure("ActorComponent:ComponentHasTag", target=found, Tag=PAD_TAG))
    no = g.at(g.g.add_return_node(), g.x, 500)
    for miss in misses:
        pp.link(miss, pp.inp(no, "execute"))
    pp.feed(no, "Pad", False)


def pad_active(g, me):
    """The PadActive pin of the Blueprint whose method prefix (class path + ':') is `me`."""
    return g.pure(me + FUNCTION, result="Pad")


def key(g, controller, name, method="WasInputKeyJustPressed"):
    """The keyboard key `name` or its pad key (PAD), read with PlayerController.`method`."""
    keyboard = g.pure("PlayerController:" + method, target=controller, Key=name)
    pad = g.pure("PlayerController:" + method, target=controller, Key=PAD[name])
    return g.op("BooleanOR", A=keyboard, B=pad)


def words(g, me, keyboard, pad):
    """`pad` while the pad was used last, else `keyboard` (strings or string pins)."""
    return g.op("SelectString", A=pad, B=keyboard, bPickA=pad_active(g, me))
