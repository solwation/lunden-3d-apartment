"""#2939: give the river's mallards (river_ducks.py BP_LundenRiverDuck) their turn in BPC_LundenHand.TryUse.

src/main.js use(): a mallard's pick box under the view ray is fed (src/ducks.js feed: `toggle`), whatever the hand holds;
the bread is the sandwich in the hand (BP_LundenSandwich.FeedBite), which the hand itself does not hold. The controller's
Pick box blocks only the view ray, so the hand's Look() hit actor is the mallard's controller: Feed(From = the eye) and
the press is used (a refusal is said by the bird); any other hit goes on to the hand's other uses."""
import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Outdoor/BP_LundenRiverDuck"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def try_use(g, acted):
    built = u.load_class(None, pp.class_path(CONTROL))
    if not built:
        raise RuntimeError("Build the mallards (build_site.py) before rebuilding the hand for this export")
    hit = g.get("HitActor")
    duck = g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=hit), ParentClass=built.get_path_name())
    other = g.branch(g.op("BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=hit), B=duck))
    typed = g.cast(hit, ["CastToActor"], u.Actor.static_class(), built)
    g.run(pp.class_path(CONTROL) + ":Feed", target=typed, From=g.get("Eye"))
    acted(g)
    return g.fork(other, g.y + 250)
