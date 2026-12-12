"""#2714: the Nerf blasters in the hand and the Nerf target (src/toys.js Blaster, src/target.js Target; build_nerf.py).

build_hand.py's TryFlashlightClick asks BP_LundenNerf.FireHeld(HeldActor) (a click / the pad's RT with a blaster in the hand
fires a dart, Blaster.onUse; `clickIsUse`, so the click never puts the blaster down), and TryUse asks
BP_LundenNerf.UseTarget(HitActor) (E on the target clears its score, the web's "nollställa poängen på måltavlan"). An unused
click or E goes on as before. Present only when build_nerf.py has built the controller.
"""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Nerf/BP_LundenNerf"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def _controller(n):
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    return typed, missing


def _rejoin(n, unused, missing):
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a shot returns Used; otherwise `n` continues (returned)."""
    typed, missing = _controller(n)
    shot = n.run(pp.class_path(CONTROL) + ":FireHeld", target=typed, Held=n.get("HeldActor"),
                 HasHeld=n.op("GreaterEqual_IntInt", A=n.get("Held"), B=0))
    unused = n.branch(pp.out(shot, "Used"))
    n.ret(Used=True)
    return _rejoin(n, unused, missing)


def try_use(h, acted):
    """Chain on `h` (a Graph in TryUse after Look): E on the target clears it; otherwise `h` continues (returned)."""
    typed, missing = _controller(h)
    used = h.run(pp.class_path(CONTROL) + ":UseTarget", target=typed, Hit=h.get("HitActor"))
    unused = h.branch(pp.out(used, "Used"))
    acted(h)
    return _rejoin(h, unused, missing)
