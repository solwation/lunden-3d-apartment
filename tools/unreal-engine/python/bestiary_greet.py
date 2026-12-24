"""#3183: a greeted figure in the Djurbok (src/santa.js greet and src/olof.js greet: discoverCreature(id, 'greet')): the
function BookGreet in the figure's Blueprint (build_santa.py, build_olof.py) records on the local player's book
(BPC_LundenBestiary.Record, versioned: build_bestiary.py), so the versioned book never refers to a generated class. Its
card is seen by sight as the animals' (build_bestiary.py watch_rows)."""
import unreal as u

import player_parts as pp

BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary"


def function(bp, card):
    book = pp.class_path(BOOK)
    if not u.load_class(None, book):
        raise RuntimeError("Build the bestiary (build_bestiary.py) first: the figure's greeting is recorded in it")
    g, _ = pp.function(bp, "BookGreet")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=book)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    component = pp.cast_component(g, found, BOOK)
    g.run(book + ":Record", target=component, Id=card, Action="greet", Times=1)
