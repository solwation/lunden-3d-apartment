"""#3496: Konfigurera run without Unreal (graph_sim.py): the whole furniture Blueprint is built and one hub, a sofa and a
curtain go through opening the view, choosing, saving, cancelling and moving on.

    python3 tools/unreal-engine/tests/furniture_configure_test.py
"""
import json
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

SOFA, CURTAIN = "f-sofa-0-4.09-11.615-0-0", "curtain-1"
CLOTH, BUTTONS = "original\tOriginal\nlinen\tLin\nwool\tUll", ("cancel", "reset", "done", "move")
LEFT = next(line for line in (Path(__file__).parent / "furniture-shape-rows.txt").read_text(encoding="utf-8").splitlines() if "\tchaise=left\t" in line)


class Home:
    def __init__(self):
        layout = sim.load("furniture_layout")
        self.layout, self.bp = layout, sim.Blueprint("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
        layout.build_graphs(self.bp)
        self.sent, self.shown, self.notes, self.fits, self.aimed = [], [], [], True, None
        for name in ("ShowShapeRow", "ShowLoftRow", "RenderPile", "RefreshPreview", "StoreStep", "StoreKeys", "SyncFabric", "SyncFurnitureLayout", "KeepShape",
                     "ShapeFits", "BeginPiece", "ShowGroup", "Busy", "Aim", "SendEdit", "Notice"):
            self.bp.functions.pop(name)  # (the engine's side here: answered below)
        door = self.actor("sofa cloth")
        hidden = self.actor("spare", hidden=True)
        self.curtain = self.actor("curtain cloth")
        self.sofa = sim.Obj(self.bp, FurnitureId=SOFA, PieceName="soffan", FurnitureParts=[door["owner"], hidden["owner"]], FurnitureActor=door["owner"])
        other = sim.Obj(self.bp, FurnitureId="lamp", PieceName="lampan")
        rows = [("lamp", "tyg"), (SOFA, "klädsel"), (SOFA, "gone"), (SOFA, "variant"), (CURTAIN, "textile")]
        self.hub = sim.Obj(self.bp, IsHub=True, Editing=True, FabricKnown=True, Receivers=[other, self.sofa],
                           FabricIds=[i for i, _ in rows], FabricSurfaces=[s for _, s in rows], FabricChoices=["original"] * 5, FabricShown=["original"] * 5,
                           FabricRevisions=[3, 4, 5, 6, 7], FabricCatalogues=["k", "k", "k", "form", "k"], FabricSets={"k": CLOTH}, ShapeRows=[3],
                           FabricNames={SOFA + "/klädsel": "Klädsel", SOFA + "/gone": "Borta", CURTAIN: "gardinerna", CURTAIN + "/textile": "Gardinernas tyg"},
                           FabricSlotOf=[1, 2, 4], FabricSlotMeshes=[door, hidden, self.curtain], FabricSlotKeys=["k", "k", "k"], FabricSlotElements=[0, 0, 0],
                           FabricMaterials={f"k/{c}": c for c in ("original", "linen", "wool")})
        self.hub["Hub"] = self.sofa["Hub"] = self.hub
        self.view = None
        self.world = sim.World(self.answers())

    @staticmethod
    def actor(name, hidden=False):
        return sim.Obj(name, owner=sim.Obj(name + " actor", bHidden=hidden), worn="original")

    def answers(self):
        def create(**_):
            made = sim.Obj("widget", Step=0, Asked="", Turned=0.0, Open=False)
            self.view = self.view if self.view and self.view["Open"] else made
            return made

        def status(view, /, Words, Ready, Elsewhere):
            view["status"] = (Words, Ready, Elsewhere)

        def send(me, /, Verb, Argument):
            self.sent.append((me, Verb, Argument))
            me["EditToken"] = "t"
        put = lambda name, value: lambda who, /, **_: who.__setitem__(name, value)  # noqa: E731
        return {
            "UserInterface|CreateWidget": create, "GetPlayerController": lambda PlayerIndex: "me", "AddToViewport": lambda who, /, ZOrder: None,
            "Begin": put("Open", True), "End": put("Open", False), "SetTitle": lambda who, /, Words: who.__setitem__("title", Words), "SetStatus": status,
            "ClearRows": lambda who, /: who.__setitem__("rows", []), "AddRow": lambda who, /, Row: who["rows"].append(Row), "FocusRow": lambda who, /, Row: who.__setitem__("focus", Row),
            "Dress": lambda row, /, Words, Choice, Tip: row.__setitem__("says", (Words, Choice, Tip)),
            "ShowShapeRow": lambda me, /, Row, Choice: self.shown.append(Choice) if Row == 3 else None, "ShowLoftRow": lambda **_: None, "RenderPile": lambda **_: None,
            "KeepShape": lambda Line: self.shown.append(Line.split("\t")[0]), "RefreshPreview": lambda: None, "StoreStep": lambda: None, "StoreKeys": lambda: None,
            "SyncFurnitureLayout": lambda: None, "SyncFabric": lambda: self.synced(), "ShapeFits": lambda: {"Fits": self.fits}, "ShowGroup": lambda Show: None,
            "BeginPiece": put("Previewing", True), "Busy": lambda: {"Busy": False}, "SendEdit": send, "Notice": lambda Text: self.notes.append(Text),
            "Aim": lambda IgnoreFurniture: {"Hit": self.aimed is not None, "HitActor": self.aimed, "Point": (0, 0, 0), "Normal": (0, 0, 1)},
            "ActorComponent:GetOwner": lambda who, /: who["owner"], "SetMaterial": lambda who, /, ElementIndex, Material: who.__setitem__("worn", Material),
            "IsLampVisible": lambda Lamp: {"Visible": not Lamp["bHidden"]},
            "ConfigShoot": lambda: None,
        }

    def synced(self): pass
    def call(self, name, **args): return self.world.call(self.hub, name, **args)

    def tick(self, ask="", line=None, steps=1):
        self.view["Asked"] = ask
        if line is not None:
            self.view["rows"][line]["Step"] = steps
        self.call("ConfigTick")

    def answer(self, choice, problem="", shape="", value="Vänster"):
        lines = [choice, problem, shape, f"chaise\tSchäslong\t{value}\t", "width\tBredd\t282 cm\tHela soffan"]
        self.hub["EditToken"] = ""
        self.call("ApplyForm", Packet="\n".join(["t\tform", *lines]))

    def lines(self): return [row["says"][:2] for row in self.view["rows"]]
    def cloth(self): return self.hub["FabricSlotMeshes"][0]["worn"]
    def result(self, who, result):
        who["EditToken"] = ""
        self.world.call(who, "AcceptEdit", Result=result)


def opened():
    home = Home()
    home.aimed = home.sofa["FurnitureParts"][0]
    home.bp.functions.pop("ConfigShoot")
    home.call("ShowConfigure", Id="")
    assert home.view["Open"] and home.view["title"] == "Konfigurera soffan", home.notes
    assert home.lines() == [("Klädsel", "Original")]  # (the hidden part's cloth is not offered)
    assert home.sent == [(home.hub, "form", f"{SOFA}\toriginal\t\t0")]
    home.answer("original")
    assert home.lines() == [("Schäslong", "Vänster"), ("Bredd", "282 cm"), ("Klädsel", "Original")]
    return home


def run():
    home = opened()
    rows = list(home.view["rows"])
    home.tick(line=2, steps=-1)  # round to the last
    assert home.cloth() == "wool" and home.lines()[2] == ("Klädsel", "Ull") and home.view["status"] == ("", True, False)
    # the form: a press asks the launcher, two more meanwhile become one question
    home.tick(line=0)
    home.tick(line=0)
    home.tick(line=0)
    assert home.sent[-1][2] == f"{SOFA}\toriginal\tchaise\t1" and len(home.sent) == 2
    home.answer("chaise=left", shape=LEFT)
    assert home.sent[-1][2] == f"{SOFA}\tchaise=left\tchaise\t2" and home.shown[-2:] == ["shape", "chaise=left"]
    home.answer("chaise=left", shape=LEFT)
    assert all(a is b for a, b in zip(rows, home.view["rows"])) and home.hub["ConfigNow"] == ["wool", "original", "chaise=left"]
    # someone else's choice waits while the view is open
    home.call("ShowAccepted", Index=1, Choice="linen")
    assert home.cloth() == "wool"
    # Klar: both in one write, each with the revision it had
    home.tick("done")
    assert home.sent[-1][1:] == ("material", f"{SOFA}\tklädsel\twool\t4\t{SOFA}\tvariant\tchaise=left\t6"), home.sent[-1]
    assert home.view["status"] == ("Sparar …", False, False)
    home.tick("cancel")  # (too late)
    assert home.view["Open"]
    home.synced = lambda: home.hub["FabricChoices"].__setitem__(slice(None), ["original", "wool", "original", "chaise=left", "original"])
    home.result(home.hub, "applied")
    assert not home.view["Open"] and home.cloth() == "wool" and not home.hub["ConfigRows"]
    assert home.notes[-1] == "Valen för soffan är sparade och delas med alla."

    # Avbryt, and a write that failed: everything as it was
    for how in ("cancel", "retry"):
        home = opened()
        home.tick(line=2)
        home.tick(line=0)
        home.answer("chaise=left", shape=LEFT)
        assert home.cloth() == "linen"
        if how == "cancel":
            home.tick("cancel")
        else:
            home.tick("done")
            home.result(home.hub, how)
        assert home.cloth() == "original" and home.shown[-1] == "original" and not home.view["Open"] and not home.hub["ConfigRows"], how
        home.answer("chaise=none", shape=LEFT)  # an answer after that changes nothing
        assert home.shown[-1] == "original"

    # Återställ original, then Klar with nothing changed
    home = opened()
    home.tick(line=2)
    home.tick("reset")
    assert home.cloth() == "original"
    home.answer("original")
    sent = len(home.sent)
    home.tick("done")
    assert len(home.sent) == sent and home.notes[-1] == "Inget ändrades." and not home.view["Open"]

    # what the launcher refuses is not shown; what does not fit can be moved, and is saved with the move
    home = opened()
    home.tick(line=1)
    home.answer("width=9", problem="För brett.")
    assert home.view["status"] == ("För brett.", False, False) and "width=9" not in home.shown
    home.fits = False
    home.answer("chaise=left", shape=LEFT)
    assert home.view["status"] == ("Soffan får inte plats här. Flytta den dit den får plats.", False, True)
    home.tick("move")
    assert home.sofa["MoveChoices"] == f"1\t{SOFA}\tvariant\tchaise=left\t6" and home.sofa["Previewing"] and not home.view["Open"]
    home.call("ConfigTick")
    assert home.hub["ConfigRows"] and home.shown[-1] == "chaise=left"
    home.world.call(home.sofa, "CancelPreview")  # E avbryter
    home.call("ConfigTick")
    assert not home.hub["ConfigRows"] and home.shown[-1] == "original" and home.sofa["MoveChoices"] == ""

    # a curtain: no form, no question to the launcher
    home = Home()
    home.bp.functions.pop("ConfigShoot")
    home.call("ShowConfigure", Id=CURTAIN)
    assert home.view["title"] == "Konfigurera gardinerna" and home.lines() == [("Gardinernas tyg", "Original")] and not home.sent
    home.tick(line=0, steps=2)
    home.tick("done")
    assert home.curtain["worn"] == "wool" and home.sent[-1][2] == f"{CURTAIN}\ttextile\twool\t7"
    print("OK: Konfigurera opened, chose, saved, cancelled, put back and moved on")


def corner():
    """#3514: FloorSpot puts Olof's desk in its form for a corner with the sides along both walls of one (the walls are x = 0
    and y = 0), where the whole box reaches through them; any other piece is still tried by its box."""
    home = Home()
    desk = json.loads((ENGINE / "furniture-shapes.json").read_text(encoding="utf-8"))["desk"]
    mid = lambda a, b, c, d: ((50 * (b - a), 50 * (d - c), 0), (50 * (a + b), 50 * (c + d), 0))  # noqa: E731
    rects, (half, centre) = [mid(*r) for r in desk["footprint"]], mid(*desk["box"])
    it = sim.Obj(home.bp, FurnitureId="desk", FurnitureParts=[], FurnitureActor="desk", PreviewRoot="ghost", ShapeChoice="corner", OnRugs=False,
                 BlockHalf=[h for h, _ in rects], BlockOffset=[c for _, c in rects], Footprint=(*half[:2], 40), FootprintOffset=(*centre[:2], 41),
                 Grid=10, PlanMax=(900, 1300, 0), FloorZ=0, FloorRest=0, BaseRotation=sim.Turn.make(), Turn=-45, AimActors=[])

    def box(Start, End, HalfSize, Orientation, **_):
        at = [[Start[k] + a * HalfSize[0] * Orientation.axes[0][k] + b * HalfSize[1] * Orientation.axes[1][k] for k in (0, 1)] for a in (1, -1) for b in (1, -1)]
        return {"ReturnValue": min(min(p) for p in at) < 0}
    put = lambda who, /, NewLocation, NewRotation, bSweep, bTeleport: home.spots.append(NewLocation)  # noqa: E731
    answers = {"BoxTraceSingle": box, "K2_SetActorLocationAndRotation": put, "GetPlayerCharacter": lambda PlayerIndex: sim.Obj("pawn", CapsuleComponent="capsule"),
               "K2_GetActorLocation": lambda who, /: (0, 0, 90), "GetScaledCapsuleHalfHeight": lambda who, /: 90}
    home.spots = []

    def fits(x, y):
        world = sim.World({**home.answers(), **answers, "Aim": lambda IgnoreFurniture: {"Hit": True, "HitActor": "floor", "Point": (x, y, 0), "Normal": (0, 0, 1)}})
        return world.call(it, "FloorSpot")["Valid"]
    near = next(k for k in range(20, 200, 10) if fits(k, k))
    assert home.spots[-1][:2] == (near, near)
    it["ShapeChoice"] = "original"
    whole = next(k for k in range(20, 200, 10) if fits(k, k))
    print(f"OK: the desk stands {near} cm from both walls in its form for a corner, {whole} cm by its box")
    assert near == 30 and whole > near + 20, (near, whole)


if __name__ == "__main__":
    run()
    corner()
