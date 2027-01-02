"""#3097: the book counts a cat's meals (build_bestiary.py ObserveActs), run without Unreal (graph_sim.py): a caught fish eaten by an outdoor
cat and fried or caught fish eaten by the indoor cat are `feed` on that cat's own card, as discoverCreature(..., 'feed') on the web.

    python3 tools/unreal-engine/tests/bestiary_cat_meals_test.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import graph_sim as sim  # noqa: E402

book = sim.load("build_bestiary")


def test_meals():
    bp, records = sim.Blueprint(book.COMPONENT), []
    book.pp.variables(bp, {"Book": book.ACTOR, "DoerKeys": book.pp.array(book.pp.STRING), "DoerPets": book.pp.array(book.pp.INT), "DoerKey": book.pp.STRING,
                           "DoerAt": book.pp.INT, "NewPets": book.pp.INT})
    book.count_pets(bp)
    book.observe_acts(bp)
    figure = sim.Obj("figure", Tags=["indoor-cat", "cat-breed:sphynx", "cat-coat:naken", "cat-age:kitten"])
    indoor = sim.Obj("indoor", Figure=0, FigureActors=[figure], Pets=0, Hugs=0, FishEaten=0, CatchesEaten=0)
    outdoor = [sim.Obj(f"outdoor {i}", Fed=0, DiscoveryId=f"cat:huskatt:coat{i}:adult") for i in range(2)]
    actors = {book.INDOOR_CAT: [indoor], book.OUTDOOR_CAT: outdoor}
    me = sim.Obj(bp, Book=sim.Obj("save"), DoerKeys=[], DoerPets=[])
    world = sim.World({"GetAllActorsOfClass": lambda ActorClass: {"OutActors": actors.get(str(ActorClass), [])},
                       "GetPathName": lambda Object: Object.name, "Conv_NameToString": lambda InName: InName,
                       "Replace": lambda SourceString, From, To: SourceString.replace(From, To or ""), "Record": lambda Id, Action, Times: records.append((Id, Action, Times))})

    def look():
        records.clear()
        world.call(me, "ObserveActs")
        return list(records)

    assert look() == []
    outdoor[1]["Fed"] = 1
    assert look() == [("cat:huskatt:coat1:adult", "feed", 1)], records
    assert look() == [], "counted once"
    indoor["FishEaten"] = 1
    assert look() == [("cat:sphynx:naken:kitten", "feed", 1)], records
    indoor["CatchesEaten"] = 2
    assert look() == [("cat:sphynx:naken:kitten", "feed", 2)], records


if __name__ == "__main__":
    test_meals()
    print("ok test_meals")
