"""#2900: the stick vacuum in the hand (src/vacuum.js use: "Starta" / "Stäng av"; build_mess.py BP_LundenMess).

build_hand.py's TryFlashlightClick asks BP_LundenMess.ToggleHeld(HeldActor) (a click / the pad's RT with the vacuum in the
hand starts or stops its motor, so the click never puts it down); E still puts it down or back in its dock. An unused click
goes on as before. Present only when build_mess.py has built the controller.
"""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Kitchen/BP_LundenMess"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_mess"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def click(n):
    """Chain on `n` (a Graph in TryFlashlightClick): the held vacuum toggles and returns Used; otherwise `n` continues."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    used = n.run(pp.class_path(CONTROL) + ":ToggleHeld", target=typed, Held=n.get("HeldActor"),
                 HasHeld=n.op("GreaterEqual_IntInt", A=n.get("Held"), B=0))
    unused = n.branch(pp.out(used, "Used"))
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest
