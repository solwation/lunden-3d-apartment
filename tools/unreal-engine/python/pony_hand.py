"""#2659: give the paddock's ponies (paddock_ponies.py BP_LundenPaddockPony) their turn in BPC_LundenHand.TryUse.

src/main.js use(): a pony's pick box under the view ray is patted (`thing.pet()`), whatever the hand holds. The patrol's
Pick box blocks only the view ray, so the hand's Look() hit actor is the pony's patrol: Pet(From = the eye) and the press
is used; any other hit goes on to the hand's other uses."""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Paddock/BP_LundenPaddockPony"


def try_use(g, acted):
    built = u.load_class(None, pp.class_path(CONTROL))
    if not built:
        raise RuntimeError("Build the paddock ponies (build_site.py) before rebuilding the hand for this export")
    hit = g.get("HitActor")
    pony = g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=hit), ParentClass=built.get_path_name())
    other = g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=hit), B=pony))
    typed = g.cast(hit, ["CastToActor"], u.Actor.static_class(), built)
    g.run(pp.class_path(CONTROL) + ":Pet", target=typed, From=g.get("Eye"))
    acted(g)
    return g.fork(other, g.y + 250)
