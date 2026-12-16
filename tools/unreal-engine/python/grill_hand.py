"""#2873: E on a kettle grill (src/grill.js Grill.toggle; build_grill.py).

build_hand.py's TryUse asks every BP_LundenGrill's UseGrill(HitActor, HasHeld): with an empty hand, E on the courtyard's or
the patio's kettle lights it or puts it out. An unused E goes on as before. Present only when build_grill.py has built the
Blueprint.
"""
import unreal as u

import player_parts as pp

GRILL = "/Game/Lunden/Outdoor/BP_LundenGrill"


def present():
    return pp.ASSETS.does_asset_exist(GRILL)


def try_use(h, acted):
    """Chain on `h` (a Graph in TryUse after Look): a grill that takes the E returns; otherwise `h` continues (returned)."""
    cls = u.load_class(None, pp.class_path(GRILL))
    found = h.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=pp.class_path(GRILL))
    grill, _, done = h.loop(found)
    typed = h.cast(grill, ["CastToActor"], u.Actor.static_class(), cls)
    used = h.run(pp.class_path(GRILL) + ":UseGrill", target=typed, Hit=h.get("HitActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0))
    h.branch(pp.out(used, "Used"))
    acted(h)
    h.exec = done
    return h
