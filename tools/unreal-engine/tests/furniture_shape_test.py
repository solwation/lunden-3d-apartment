"""#3496: python/furniture_shape.py run without Unreal (graph_sim.py): the launcher's rows (furniture-shape-rows.txt, checked
by Launcher.Tests/FurnitureShapeTests.cs) put every part, seat and box where the web has it (furniture-shapes.json "samples").
#3525: the daybed made the other way round. #3514: Olof's desk for a corner too, with its computer, and the room it needs (furniture_configure.py RectsFit).

    python3 tools/unreal-engine/tests/furniture_shape_test.py
"""
import json
import math
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

SPEC = json.loads((ENGINE / "furniture-shapes.json").read_text(encoding="utf-8"))
ROWS = [line for line in (Path(__file__).parent / "furniture-shape-rows.txt").read_text(encoding="utf-8").splitlines() if line]
SOFA, DESK, DAYBED = "f-sofa-0-4.09-11.615-0-0", "f-tillydesk-1-2.292-9.43-0-0", "f-daybed-1-0.66-11.078700000000001-0-0"
EYES = [(-23.3, -8, 90), (32, -8, 90), (87.3, -8, 90), (-96, 0, 70)]  # three on the main part and the chaise


def near(a, b, off=1e-6, what=""):
    assert len(a) == len(b) and all(abs(x - y) <= off for x, y in zip(a, b)), (what, a, b)


def part(name):
    return sim.Obj(name, owner=sim.Obj(name + " actor"), place=None, mesh=None)


class Room:
    def __init__(self):
        shape = sim.load("furniture_shape")
        pp, self.shape = shape.pp, shape
        import furniture_loft, furniture_preview, furniture_seats, furniture_store  # noqa: E401
        self.bp = bp = sim.Blueprint(shape.ME.split(".")[0].rstrip(":"))
        for module in (furniture_preview, furniture_seats, furniture_store, furniture_loft, shape):
            pp.variables(bp, module.VARIABLES)
        pp.variables(bp, {"Receivers": pp.array("object"), "FabricIds": pp.array(pp.STRING)})
        self.followed = []
        for name in ("FollowSeats", "FollowCat", "FollowTops", "CancelPreview"):
            pp.function(bp, name)
        shape.build(bp)
        cloth, feet = [[part(f"{kind} {i}") for i in range(n)] for kind, n in (("cloth", 16), ("foot", 8))]
        copies = [[part(f"copy {kind} {i}") for i in range(n)] for kind, n in (("cloth", 16), ("foot", 8))]
        self.loose, loose_copies = [[part(f"{kind}loose {i}") for i in range(5)] for kind in ("", "copy ")]
        spec = [(c["x"] * 100, c["z"] * 100, c["yaw"]) for c in SPEC["cushions"]["sofa"]]
        home = [sim.Place((x, y, 50.0), sim.Turn.make(yaw=-math.degrees(yaw))) for x, y, yaw in spec] + [sim.Place((-98.0, 20.0, 45.0), sim.Turn.make())]
        self.old = [sim.Obj("upholstery"), sim.Obj("legs")]
        self.old_copies = [sim.Obj("copy upholstery"), sim.Obj("copy legs")]
        parts = [*self.old, *(p["owner"] for p in self.loose)]
        self.exit = [(-23.3, 90, 0), (87.3, 90, 0), (-96, 160, 0)]
        away = [(x, y, 0.0) for x, y, _ in EYES]
        first = {"SeatEye": EYES, "SeatAim": EYES, "SeatRoot": away, "ExitAt": self.exit, "SoftAt": [(45, 6.75, 47), (-96, 41, 47)],
                 "SoftHalf": [(90, 32, 0), (39, 66, 0)], "BlockHalf": [(1, 1, 0)], "BlockOffset": [(0, 0, -12.0)],
                 "Footprint": (140, 78, 40), "FootprintOffset": (0, 34.5, 40), "RugFoot": (141, 79, 2), "RugFootOffset": (0, 34.5, 1),
                 "SupportMin": (-141, -44.5, 0), "SupportMax": (141, 113.5, 80), "BoxLow": (-141, -44.5, 0), "BoxHigh": (141, 113.5, 80)}
        assert set(first) == {*shape.VECTORS, *shape.BOXES}
        first |= {name: [] for name in set(shape.LISTS) - set(shape.VECTORS)}
        values = {**{k: list(v) if isinstance(v, list) else v for k, v in first.items()}, **{"Shape" + k: v for k, v in first.items()}}
        self.sofa = sim.Obj(bp, **values, FloorLift=12.0, ShapeCloth=cloth, ShapeClothCopies=copies[0], ShapeFeet=feet, ShapeFeetCopies=copies[1],
                            ShapeModels=list(range(len(SPEC["meshes"]))), ShapeWoods=["oak", "walnut", "black"], ShapeSwapped=self.old,
                            ShapeSwappedCopies=self.old_copies, ShapeLoose=self.loose, ShapeLooseCopies=loose_copies, ShapeLooseHome=home,
                            ShapeParts=parts, FurnitureParts=list(parts), ShapeExitSeat=[0, 2, 3],
                            ShapePreviews=[*self.old_copies, *(p["owner"] for p in loose_copies)], PreviewParts=[], FurnitureId=SOFA)
        self.hub = sim.Obj(bp, ShapeData={}, ShapeRows=[1], ShapePieces=[0], Receivers=[self.sofa], FabricIds=["f-bed", SOFA])
        self.off = False
        put = lambda who, place: who.__setitem__("place", place)  # noqa: E731

        def move(target, /, NewLocation, bSweep, bTeleport):
            put(target, sim.Place(NewLocation, sim.Turn.make()))
        self.world = sim.World({
            "SceneComponent:K2_SetRelativeTransform": lambda target, /, NewTransform, bSweep, bTeleport: put(target, NewTransform),
            "SceneComponent:K2_SetRelativeLocation": move,
            "StaticMeshComponent:SetStaticMesh": lambda target, /, NewMesh: target.__setitem__("mesh", NewMesh),
            "PrimitiveComponent:SetMaterial": lambda target, /, ElementIndex, Material: target.__setitem__("wood", Material),
            "ActorComponent:GetOwner": lambda target, /: target["owner"],
            "Actor:SetActorHiddenInGame": lambda target, /, bNewHidden: target.__setitem__("hidden", bNewHidden),
            "Actor:SetActorEnableCollision": lambda target, /, bNewActorEnableCollision: target.__setitem__("solid", bNewActorEnableCollision),
            "GameplayStatics:GetPlayerController": lambda PlayerIndex: "controller",
            "Actor:ActorHasTag": lambda target, /, Tag: self.off,
            "KismetSystemLibrary:IsValid": lambda Object: Object is not None,
            "Actor:K2_SetActorRelativeLocation": lambda target, /, NewRelativeLocation, bSweep, bTeleport: target.__setitem__("at", NewRelativeLocation),
        })

    def show(self, choice, line=None):
        if line:
            self.world.call(self.hub, "KeepShape", Line=line)
        self.world.call(self.hub, "ShowShapeRow", Row=1, Choice=choice)

    def state(self):
        s = self.sofa
        return {name: s[name] for name in (*self.shape.VECTORS, *self.shape.BOXES, "FurnitureParts", "PreviewParts")} | {
            "loose": [(p["place"]["Location"], round(p["place"]["Rotation"].yaw, 3)) for p in self.loose]}


def run():
    samples = {row["choice"]: row for row in SPEC["samples"] if row["type"] == "sofa"}
    room, seen = Room(), 0
    for line in ROWS:
        _, piece, choice, *lists = line.split("\t")
        if piece != SOFA:
            continue
        seen += 1
        room.show(choice, line)
        web, sofa = samples[choice], room.sofa
        used = [p for p in sofa["ShapeCloth"] if p["owner"] in sofa["FurnitureParts"]]
        assert len(used) == len(web["parts"]), (choice, len(used))
        for want, got in zip(web["parts"], used):
            mesh, at = SPEC["meshes"][got["mesh"]], got["place"]
            assert mesh["kind"] == want["kind"] and got["owner"]["hidden"] is False and got["owner"]["solid"], (choice, want)
            half = [mesh["size"][k] * at["Scale"][k] * 50 for k in (0, 1)]
            x, y = at["Location"][:2]
            slack = 9 if want["kind"] == "rest" else 1.6
            near([x - half[0], x + half[0]], [100 * v for v in want["box"][:2]], 1.2, (choice, want))
            near([y - half[1], y + half[1]], [100 * v for v in want["box"][2:]], slack, (choice, want))
        feet = [p for p in sofa["ShapeFeet"] if p["owner"] in sofa["FurnitureParts"]]
        assert len(feet) == web["legs"] and all(p["owner"]["hidden"] for p in sofa["ShapeFeet"] if p not in feet)
        assert {p["wood"] for p in feet} == {{"legs=walnut": "walnut", "legs=black": "black"}.get(next((w for w in choice.split(";") if w.startswith("legs")), ""), "oak")}
        assert all(o["hidden"] and not o["solid"] and o not in sofa["FurnitureParts"] for o in room.old)
        assert len(sofa["PreviewParts"]) == len(used) + len(feet) + len(room.loose)
        x0, x1, z0, z1 = (100 * v for v in web["box"])
        near(sofa["RugFoot"][:2], ((x1 - x0) / 2, (z1 - z0) / 2), 2.6, choice)
        near(sofa["Footprint"], (sofa["RugFoot"][0] - 1, sofa["RugFoot"][1] - 1, 40), what=choice)
        near(sofa["BoxHigh"], sofa["SupportMax"], what=choice)
        assert len(sofa["BlockHalf"]) == len(web["footprint"])
        for (a, b, c, d), half, at in zip(web["footprint"], sofa["BlockHalf"], sofa["BlockOffset"]):
            near((at[0] - half[0], at[0] + half[0], at[1] - half[1], at[1] + half[1], at[2]), (100 * a, 100 * b, 100 * c, 100 * d, -12), 0.11, choice)
        soft = sum(1 for at in sofa["SoftAt"] if at[2] > -1000)
        assert soft == (1 if "chaise=none" in choice else 2), (choice, soft)
        # from another form or from the original: the same result
        alone = Room()
        alone.show(choice, line)
        assert str(alone.state()) == str(room.state()), choice
    assert seen >= 5
    first, fresh = Room(), Room()
    room.show("original")
    first.show("chaise=left", next(line for line in ROWS if "\tchaise=left\t" in line))
    left = first.sofa
    near(left["SeatEye"][3], (96, 0, 70), 0.01)  # the chaise's place crosses over
    near(left["ExitAt"][2], (96, 160, 0), 0.01)
    first.show("original")
    for name in (*fresh.shape.VECTORS, *fresh.shape.BOXES, "FurnitureParts"):
        got, want = first.sofa[name], fresh.sofa[name]
        assert str(got) == str(want), (name, got, want)
    assert not any(o["hidden"] for o in first.old) and all(p["owner"]["hidden"] for p in first.sofa["ShapeCloth"])
    assert str(room.state()) == str(first.state())
    # an unknown form waits for its row; a hidden home gets it when the furniture is back
    first.show("chaise=none")
    assert first.sofa["ShapeChoice"] == "original"
    first.off = True
    first.show("chaise=none", next(line for line in ROWS if "\tchaise=none\t" in line))
    assert first.sofa["ShapeChoice"] == "original" and first.sofa["DeferredShape"] == "chaise=none"
    first.off = False
    first.world.call(first.sofa, "RetryShape")
    assert first.sofa["ShapeChoice"] == "chaise=none" and not first.sofa["DeferredShape"]
    assert first.sofa["SeatAim"][3][2] > 90000 and first.sofa["SoftAt"][1][2] < -90000
    print(f"OK: {seen} forms of the sofa as the web's, back to the original, and a postponed one")


def desk():
    """The desk's own room: its exported parts give way to the corner's, its computer slides along, and back."""
    room, corner = Room(), json.loads((ENGINE / "desk-corner.json").read_text(encoding="utf-8"))
    line = next(line for line in ROWS if "\t" + DESK + "\t" in line)
    n = len(corner["parts"])
    cloth, copies = [[part(f"{kind} {i}") for i in range(n)] for kind in ("corner", "copy")]
    old, old_copies = [[sim.Obj(f"{kind} {i}") for i in range(3)] for kind in ("straight", "straight copy")]
    root, computer = sim.Obj("desk"), sim.Obj("computer", at=(0, 0, 0))
    first = {name: [] for name in room.shape.LISTS} | {name: (75, 32, 73) for name in room.shape.BOXES} | {
        "BlockHalf": [(75, 32.5, 0)], "BlockOffset": [(0, 0, 0)]}
    it = sim.Obj(room.bp, **{k: list(v) if isinstance(v, list) else v for k, v in first.items()}, **{"Shape" + k: v for k, v in first.items()},
                 FloorLift=0.0, ShapeCloth=cloth, ShapeClothCopies=copies, ShapeFeet=[], ShapeFeetCopies=[], ShapeModels=list(range(n)), ShapeWoods=[],
                 ShapeSwapped=old, ShapeSwappedCopies=old_copies, ShapeLoose=[], ShapeLooseCopies=[], ShapeLooseHome=[], ShapeParts=[root, *old],
                 FurnitureParts=[root, *old], ShapePreviews=old_copies, PreviewParts=list(old_copies), ShapeExitSeat=[], FurnitureId=DESK,
                 ShapeCarrier=computer, ShapeCarrierAt=(*corner["screen"], 0))
    room.hub["ShapeRows"], room.hub["ShapePieces"], room.hub["Receivers"], room.hub["FabricIds"] = [1], [0], [it], ["f-bed", DESK]
    room.show("corner", line)
    assert it["FurnitureParts"] == [root, *(p["owner"] for p in cloth)] and it["PreviewParts"] == [p["owner"] for p in copies]
    for i, p in enumerate(cloth):
        assert p["mesh"] == i and not p["owner"]["hidden"] and p["owner"]["solid"], i
        near(p["place"]["Location"], (0, 0, 0))
        near(p["place"]["Scale"], (1, 1, 1))
    assert all(o["hidden"] and not o["solid"] for o in old)
    near(computer["at"], (6, 34, 0), what="the computer's screen (src/config.js TILLY_DESK.corner.monitors)")
    spec = SPEC["desk"]
    assert len(it["BlockHalf"]) == len(spec["footprint"])
    for (a, b, c, d), half, at in zip(spec["footprint"], it["BlockHalf"], it["BlockOffset"]):
        near((at[0] - half[0], at[0] + half[0], at[1] - half[1], at[1] + half[1]), [100 * v for v in (a, b, c, d)], 0.01)
    near(it["RugFoot"][:2], (70, 30.5), 0.01)
    near(it["SupportMax"][:2], (78, 51.5), 0.01)
    room.show("original")
    assert it["FurnitureParts"] == [root, *old] and it["PreviewParts"] == old_copies and not any(o["hidden"] for o in old)
    assert all(p["owner"]["hidden"] for p in cloth) and it["BlockHalf"] == [(75, 32.5, 0)]
    near(computer["at"], (0, 0, 0))
    print(f"OK: the desk for a corner, {n} parts, and back")


def daybed():
    """The daybed made the other way round: its bedding, the place to lie and the cat's cross the middle, and back."""
    line = next(line for line in ROWS if "\t" + DAYBED + "\t" in line)
    linen = SPEC["daybed"]["linen"]
    room = Room()
    loose, copies = [[part(f"{kind} {i}") for i in range(len(linen))] for kind in ("bedding", "copy")]
    home = [sim.Place((100 * p["x"], 5.0 * i, 50.0), sim.Turn.make(yaw=3.0 * i)) for i, p in enumerate(linen)]
    bed, drawers = sim.Obj("daybed"), sim.Obj("drawers")
    first = {"SeatEye": [(-68.5, 0, 75)], "SeatAim": [(-68.5, 0, 60)], "SeatRoot": [(2, 0, 30)], "ExitAt": [(-68.5, 80, 0), (0, 80, 0)],
             "CatAt": [(-68.5, 0, 48)], "SoftAt": [(0, 1, 48)], "SoftHalf": [(90, 35, 0)], "BlockHalf": [(105, 40, 0)], "BlockOffset": [(0, 0, 0)],
             "SeatYaw": [0.0], "SeatStartYaw": [0.0], **{name: (105, 40, 50) for name in room.shape.BOXES}}
    assert set(first) == {*room.shape.LISTS, *room.shape.BOXES}
    parts, ghosts = [bed, drawers, *(p["owner"] for p in loose)], [p["owner"] for p in copies]
    empty = {name: [] for name in ("ShapeCloth", "ShapeClothCopies", "ShapeFeet", "ShapeFeetCopies", "ShapeModels", "ShapeWoods",
                                   "ShapeSwapped", "ShapeSwappedCopies", "ShapeExitSeat")}
    it = sim.Obj(room.bp, **{k: list(v) if isinstance(v, list) else v for k, v in first.items()}, **{"Shape" + k: v for k, v in first.items()}, **empty,
                 FloorLift=0.0, ShapeLoose=loose, ShapeLooseCopies=copies, ShapeLooseHome=home, ShapeParts=parts, FurnitureParts=list(parts),
                 ShapePreviews=ghosts, PreviewParts=list(ghosts), FurnitureId=DAYBED, ShapeCarrier=None)
    room.hub["ShapeRows"], room.hub["ShapePieces"], room.hub["Receivers"], room.hub["FabricIds"] = [1], [0], [it], ["f-bed", DAYBED]
    for _ in range(2):
        room.show("left", line)
        for group in (loose, copies):
            for p, was in zip(group, home):
                near(p["place"]["Location"], (-was["Location"][0], *was["Location"][1:]), 1e-3)
                assert abs(p["place"]["Rotation"].yaw - was["Rotation"].yaw) < 1e-6
        near(it["SeatEye"][0], (68.5, 0, 75))
        near(it["SeatRoot"][0], (-2, 0, 30))
        near(it["CatAt"][0], (68.5, 0, 48))
        near(it["ExitAt"][0], (68.5, 80, 0))
        assert it["SeatYaw"] == [180] and it["SeatStartYaw"] == [180]
        for name in ("SoftAt", "SoftHalf", "BlockHalf", "BlockOffset", *room.shape.BOXES):
            assert it[name] == first[name], name  # (the bed itself is the same)
        assert it["FurnitureParts"] == parts and it["PreviewParts"] == ghosts
        room.show("original")
        assert all(str(it[name]) == str(value) for name, value in first.items())
        assert [p["place"] for p in loose] == home
    print(f"OK: the daybed made the other way round, {len(loose)} parts, and back")


if __name__ == "__main__":
    run()
    desk()
    daybed()
