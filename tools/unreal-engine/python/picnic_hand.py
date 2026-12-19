"""#3029: the roof picnic's claim on E in BPC_LundenHand.TryUse (build_picnic.py BP_LundenPicnic).

src/main.js use(): a focused thing comes first and only with nothing in focus does E stand you up. The picnic reads E in
its own tick (take, put, pour, bite, sit), while the controller's UseDoor gives an unused press to BPC_LundenRest.Use, which
stands a seated player up. While the picnic has a use for E it turns on the collision flag of a marker actor tagged
`lunden:use-claim` (build_picnic.py CLAIM_TAG; a TargetPoint with nothing to collide, so only the flag); such a marker ends the hand's press here, so a player on a cushion eats or drinks and stays
seated. Found by tag, not by class: the hand (versioned) holds no reference to the generated picnic Blueprint."""
import player_parts as pp

TAG = "lunden:use-claim"


def present():
    return True


def try_use(g, acted):
    """Chain on `g` (TryUse after Look): a claim marker with its flag on uses the press; otherwise `g` continues."""
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=TAG)
    marker, _, done = g.loop(pp.out(found, "OutActors"))
    g.branch(g.pure("Actor:GetActorEnableCollision", marker))  # (Actor.IsHidden is not a Blueprint node)
    acted(g)
    return g.fork(done, g.y + 250)
