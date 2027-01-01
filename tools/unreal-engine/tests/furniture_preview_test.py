"""#3521: the piece in hand run without Unreal (graph_sim.py): always shown, white where it can stand and red where it cannot, and a
red one is never sent.

    python3 tools/unreal-engine/tests/furniture_preview_test.py
"""
import math
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

EYE = (300.0, 300.0, 160.0)


def normal(A, Tolerance=1e-4):
    length = math.hypot(*A)
    return tuple(c / length for c in A) if length > Tolerance else (0.0, 0.0, 0.0)


def rot_from_yz(Y, Z):
    y = normal(Y)
    x = normal((y[1] * Z[2] - y[2] * Z[1], y[2] * Z[0] - y[0] * Z[2], y[0] * Z[1] - y[1] * Z[0]))
    return sim.Turn((x, y, (x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0])))


sim.OPS.update({"Normal": normal, "MakeRotFromYZ": rot_from_yz, "Conv_RotatorToQuaternion": lambda InRot: InRot,
                "BreakQuat": lambda InQuat: dict.fromkeys("XYZW", 0.5), "Multiply_VectorFloat": lambda A, B: tuple(a * B for a in A),
                "MakeRelativeTransform": lambda A, RelativeTo: sim.Place(tuple(a - b for a, b in zip(A["Location"], RelativeTo["Location"])), A["Rotation"])})


class Room:
    """A floor at 0 and a wall at x = 0 facing +x; the sofa (or the painting) in hand, a lamp on the sofa."""

    def __init__(self, anchor):
        layout = sim.load("furniture_layout")
        self.preview, self.bp = layout.preview, sim.Blueprint("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
        layout.build_graphs(self.bp)
        for name in ("GatherMembers", "Busy", "Notice", "SendEdit", "AddRugRows", "UpdateLoftBed", "RugLift", "Aim"):
            self.bp.functions.pop(name)
        self.sent, self.tints, self.forward, self.hit, self.blocked, self.feet = [], [], (1.0, 0.0, 0.0), None, False, 0.0
        here = sim.Turn.make()
        self.pawn = sim.Obj("me", CapsuleComponent="capsule")
        self.lamp = self.piece("lamp", 2, sim.Place((200.0, 300.0, 50.0), here))
        self.held = self.piece("held", anchor, sim.Place((200.0, 300.0, 0.0), here))
        self.held["Members"] = [self.lamp] if anchor == 0 else []
        self.world = sim.World(self.answers())
        self.call("BeginPiece")

    def piece(self, name, anchor, place):
        actor, root = sim.Obj(name, at=place, hidden=False), sim.Obj(name + " preview", at=place)
        part = sim.Obj(name + " part", hidden=True)
        part["mesh"] = sim.Obj(name + " mesh", part=part)
        return sim.Obj(self.bp, FurnitureId=name, PieceName=name, Anchor=anchor, FurnitureActor=actor, FurnitureParts=[actor], PreviewRoot=root,
                       PreviewParts=[part], Reach=600.0, Grid=10.0, TurnStep=-45.0, PlanMax=(700.0, 1300.0, 0.0), Floors=[0.0, 290.0], Ceilings=[250.0, 250.0],
                       WallGap=0.8, Footprint=(50.0, 50.0, 5.0), HomeLocation=(200.0, 300.0, 0.0), HomeRotation=sim.Turn.make(), CrossLevels=True)

    def answers(self):
        def pose(actor, /, NewLocation, NewRotation, **_): actor["at"] = sim.Place(NewLocation, NewRotation)
        def transform(actor, /, NewTransform, **_): actor["at"] = NewTransform
        def tint(mesh, /, ParameterName, ParameterValue):
            assert ParameterName == "Colour"
            mesh["part"]["colour"] = ParameterValue
            self.tints.append(mesh)
        return {
            "GetPlayerCharacter": lambda PlayerIndex: self.pawn, "GetPlayerCameraManager": lambda PlayerIndex: sim.Obj("camera"),
            "GetCameraLocation": lambda who, /: EYE, "GetCameraRotation": lambda who, /: sim._look((0, 0, 0), self.forward),
            "Aim": lambda IgnoreFurniture: {"Hit": self.hit is not None, "Point": self.hit[0] if self.hit else (0.0, 0.0, 0.0),
                                            "Normal": self.hit[1] if self.hit else (0.0, 0.0, 0.0), "HitActor": "surface"},
            "ActorHasTag": lambda who, /, Tag: who == "surface" and Tag == "kind:wall", "K2_GetActorLocation": lambda who, /: (0.0, 0.0, self.feet + 90.0) if who is self.pawn else who["at"]["Location"],
            "K2_GetActorRotation": lambda who, /: who["at"]["Rotation"], "GetTransform": lambda who, /: who["at"],  "GetScaledCapsuleHalfHeight": lambda who, /: 90.0, "RugLift": lambda At, Angle: {"Lift": 0.0}, "BoxTraceSingle": lambda **_: {"ReturnValue": self.blocked},
            "K2_SetActorLocationAndRotation": pose, "K2_SetActorTransform": transform, "SetActorHiddenInGame": lambda who, /, bNewHidden: who.__setitem__("hidden", bNewHidden),
            "GetActorArrayBounds": lambda Actors, bOnlyCollidingComponents: {"Center": self.held["PreviewRoot"]["at"]["Location"], "BoxExtent": (20.0, 2.0, 20.0)},
            "GetAttachedActors": lambda who, /, **_: [], "GetComponentByClass": lambda who, /, ComponentClass: who["mesh"], "SetVectorParameterValueOnMaterials": tint,
            "GatherMembers": lambda: None, "AddRugRows": lambda: None, "UpdateLoftBed": lambda: None, "Notice": lambda Text: None,
            "SendEdit": lambda Verb, Argument: self.sent.append(Verb), "GetComponent": lambda *_: None,
        }

    def call(self, name, **args): return self.world.call(self.held, name, **args)

    def aim(self, to, hit=None):
        self.forward, self.hit = normal(tuple(b - a for a, b in zip(EYE, to))), hit and (to, hit)
        self.call("RefreshPreview")
        part = self.held["PreviewParts"][0]
        assert not part["hidden"], "the piece in hand is always seen"
        good, bad = (tuple(self.preview.tint(c)) for c in (self.preview.GOOD, self.preview.BAD))
        assert part["colour"] == (good if self.held["ValidSpot"] else bad)
        return self.held["ValidSpot"], self.held["PreviewRoot"]["at"]

    def placed(self):
        before = len(self.sent)
        self.call("PlacePiece")
        return len(self.sent) > before


def near(a, b, off=0.01): assert all(abs(x - y) <= off for x, y in zip(a, b)), (a, b)


UP, OUT = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)
room = Room(0)
fits, at = room.aim((400.0, 500.0, 0.0), UP)
assert fits
near(at["Location"], (400, 500, 0))
count = len(room.tints)
room.aim((410.0, 500.0, 0.0), UP)
assert len(room.tints) == count, "coloured again only when it changes"
room.blocked = True  # a wall through its foot
fits, at = room.aim((420.0, 500.0, 0.0), UP)
assert not fits and not room.placed()
near(at["Location"], (420, 500, 0))
lamp = room.lamp["PreviewParts"][0]
assert not lamp["hidden"] and lamp["colour"] == room.held["PreviewParts"][0]["colour"], "what stands on it follows"
near(room.lamp["PreviewRoot"]["at"]["Location"], (420, 500, 50))
room.blocked = False
fits, at = room.aim((0.0, 300.0, 120.0), OUT)  # the wall
assert not fits and not room.placed()
near(at["Location"], (0, 300, 0))
yaw = at["Rotation"].yaw
room.call("RotatePreview")
fits, at = room.aim((0.0, 300.0, 120.0), OUT)
assert abs(abs(at["Rotation"].yaw - yaw) - 45) < 0.01
fits, at = room.aim((300.0, 900.0, 160.0))  # nothing there
assert not fits and not room.placed()
near(at["Location"], (300, 900, 0))
room.feet = 290.0  # on the other storey
fits, at = room.aim((400.0, 500.0, 290.0), UP)
assert not fits
near(at["Location"], (400, 500, 290))
room.feet = 0.0
assert room.aim((400.0, 500.0, 0.0), UP)[0] and room.placed()
room.held["EditToken"] = ""
room.call("CancelPreview")
assert room.held["PreviewParts"][0]["hidden"] and lamp["hidden"] and not room.held["FurnitureActor"]["hidden"]

room = Room(1)
fits, at = room.aim((0.0, 300.0, 150.0), OUT)
assert fits
near(at["Location"], (0.8, 300, 150))
fits, at = room.aim((60.0, 300.0, 0.0), UP)  # the floor below: still faces as on the wall, just above the floor
assert not fits and not room.placed()
near(at["Location"], (60.8, 300, 20))
near(at["Rotation"].axes[1], OUT)
fits, at = room.aim((900.0, 300.0, 160.0))  # looking away into the open: 3 m ahead, towards the eye
assert not fits
near(at["Location"], (599.2, 300, 160))
near(at["Rotation"].axes[1], (-1, 0, 0))
print("OK the piece in hand: always shown, white where it can stand, red where it cannot and then never sent")
