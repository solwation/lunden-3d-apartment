"""#3097: which clip BP_LundenOutdoorCat (build_outdoor_cats.py) plays in the visitor layer's poses, run without Unreal
(graph_sim.py): the nuzzle's head rub in step between the two cats, the chatter, the crouch at prey and the look up after the leap.

    python3 tools/unreal-engine/tests/outdoor_cats_clips_test.py
"""
import math
import re
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

cats = sim.load("build_outdoor_cats")
NAMES = re.findall(r"^  \{ name: '(\w+)'", (ENGINE / "export-outdoor-cats.js").read_text(encoding="utf-8").split("CAT_CLIPS = [")[1].split("\n];")[0], re.M)


class Cats:
    """Two cats on a flat ground that is clear everywhere, each with its figure."""

    def __init__(self):
        self.now, self.played, self.at, self.places, self.clicks = 100.0, {}, {}, {}, []
        bp = sim.Blueprint(cats.CONTROL)
        cats.pp.variables(bp, cats.VARIABLES)
        for build in (cats.set_clip, cats.set_state, cats.settle, cats.nuzzle_functions, cats.chatter_functions):
            build(bp)
        cats.prey_functions(bp, sim.Blueprint("/Game/Bird").generated_class(), sim.Blueprint("/Game/Flock").generated_class())
        for name in ("NzAvailable", "NoseAt"):  # (answered below, as the functions not built here)
            del bp.functions[name]
        self.pair = [sim.Obj(bp, Figure=sim.Obj(f"figure {i}"), Cat=sim.Obj(f"cat {i}"), Clips=list(NAMES), ActiveClip=-1, Dt=0.02,
                             Here=(60.0 * i, 0.0, 0.0), ClearOk=True, NzOk=True, WalkBlocked=-1e6) for i in range(2)]
        figure = {c["Figure"]: k for k, c in enumerate(self.pair)}
        self.world = sim.World({
            "PlayAnimation": lambda target, /, NewAnimToPlay, bLooping: self.played.__setitem__(figure[target], (NewAnimToPlay, bLooping)),
            "SetPlayRate": lambda target, /, Rate: None,
            "SetPosition": lambda target, /, InPos, bFireNotifies: self.at.__setitem__(figure[target], InPos),
            "GetGameTimeInSeconds": lambda: self.now, "GetTimeSeconds": lambda: self.now,
            "K2_SetActorLocationAndRotation": lambda target, /, **_: None, "NoseAt": lambda: {"Cm": (0.0, 0.0, 25.0)},
            "K2_GetActorLocation": lambda target, /: self.places.get(target, (0.0, 0.0, 0.0)), "WasRecentlyRendered": lambda Tolerance: True,
            "FaceTo": lambda P: None, "PlaySoundAtLocation": lambda **_: self.clicks.append(self.pair[0]["StateT"]), "K2_GetActorRotation": lambda: sim.Turn.make(),
            "GroundAt": lambda P: {"Cm": 0.0}, "Clear": lambda A, B: None, "NzAvailable": lambda Active: None,
        })

    def put(self, i, state, **values):
        self.pair[i].values.update(State=cats.STATES[state], StateT=0.0, **values)
        return self.pair[i]


def test_clip_numbers():
    assert [NAMES[i] for i in (cats.WALK_CLIP, cats.CREEP_CLIP, cats.CHASE_CLIP, cats.LOOK_CLIP, cats.SLEEP_CLIP, cats.SNIFF_CLIP, cats.POUNCE_CLIP, cats.EAT_CLIP,
                               cats.NUZZLE_CLIP, cats.CHATTER_CLIP, cats.CROUCH_CLIP, cats.LOOK_UP_CLIP)] \
        == ["Walk", "Creep", "Chase", "Look", "Sleep", "Sniff", "Pounce", "Eat", "Nuzzle", "Chatter", "Crouch", "LookUp"], NAMES


def test_crouch_at_prey():
    w = Cats()
    w.world.call(w.put(0, "prey"), "Settle")
    assert w.played[0] == ("Crouch", True), w.played
    w.world.call(w.put(0, "notice"), "Settle")
    assert w.played[0] == ("Look", True), w.played


def test_looks_up_after_the_leap():
    w = Cats()
    me = w.put(0, "leap", LeapSecs=0.7, LeapAfter=2.6, LeapFrom=(0.0, 0.0, 0.0), LeapTo=(150.0, 0.0, 0.0), ActiveClip=cats.POUNCE_CLIP)
    me["StateT"] = 0.5
    w.world.call(me, "PreyBehave")
    assert not w.played and me["State"] == cats.STATES["leap"], "in the air the Pounce clip goes on"
    me["StateT"] = 0.72
    w.world.call(me, "PreyBehave")
    assert w.played[0] == ("LookUp", True) and me["State"] == cats.STATES["leap"], w.played
    me["StateT"] = 3.4
    w.world.call(me, "PreyBehave")
    assert me["State"] == cats.STATES["home"]


def test_chatters_with_its_own_clip():
    """The clip starts with the state and is a whole number of bursts long, so its jaw moves while the clicks sound."""
    w, bird = Cats(), sim.Obj("bird")
    w.places[bird] = (300.0, 0.0, 250.0)
    me = w.put(0, "chatter", ChatBird=bird, ChatSpot=(300.0, 0.0, 250.0), Dist=700.0, NoticeCm=300.0, ChatSecs=6.0, ChatBurstEvery=1.3, ChatN=-1, ChatLevel=0.5)
    for i in range(0, 350):
        me["StateT"] = 0.02 * i
        w.world.call(me, "ChatBehave")
        if me["State"] != cats.STATES["chatter"]:
            break
        assert w.played[0] == ("Chatter", True), w.played
    assert [round(t / 1.3, 1) for t in w.clicks] == [0, 1, 2, 3, 4] and me["State"] == cats.STATES["home"] and i == 301, (w.clicks, me["State"], i)


def test_nuzzle_is_in_step():
    """Arrived, both stand still in the Nuzzle clip until they have touched for `settle` s (one may come later), then rub in step, the
    lead backwards: their places add up to the whole clip. On the way there they walk, and the clip is left alone. The hearts burst
    as the rub starts."""
    w = Cats()
    for i, (x, yaw) in enumerate(((0.0, 0.0), (60.0, 180.0))):
        w.put(i, "social", Partner=w.pair[1 - i], NzLead=i == 0, NzGoal=(x, 0.0, 0.0), NzAt=(x + (-40.0, 40.0)[i], 0.0, 0.0), NzYaw=yaw, Yaw=yaw, NzDir=(1.0 - 2.0 * i, 0.0, 0.0),
              NzPoint=(30.0, 0.0, 25.0), NzTurn=143.0, NzFace=7.0, NzSpeedCm=32.0, NzArriveCm=0.8, NzTimeout=25.0, NzSettle=0.8, NzDuration=3.0, NzRange=0.0)
    w.world.call(w.pair[0], "NzBehave")
    assert w.played[0] == ("Walk", True) and not w.at, (w.played, w.at)
    bursts, hearts = [], sim.Obj("hearts", Hearts=[f"heart {i}" for i in range(10)])  # (the kiss's ten)
    w.pair[0].values.update(NzHearts=hearts, NzHeartScale=2.5, NzHeartCount=5.0)
    w.world.answers["Array_Resize"] = lambda TargetArray, Size: TargetArray.__delitem__(slice(Size, None))
    w.world.answers["Burst"] = lambda At: bursts.append(w.pair[0]["NzContact"])
    w.pair[0]["NzAt"] = w.pair[0]["NzGoal"]
    for _ in range(50):
        w.world.call(w.pair[0], "NzBehave")
    assert w.played[0] == ("Nuzzle", True) and w.at == {0: 2 * math.pi} and w.pair[0]["NzContact"] == 0, "the first one waits"
    w.pair[1]["NzAt"] = w.pair[1]["NzGoal"]
    for step in range(1, 190):
        for c in w.pair:
            w.world.call(c, "NzBehave")
        assert w.played[0] == w.played[1] == ("Nuzzle", True), w.played
        rubbed = max(0.0, 0.02 * step - 0.8)
        assert abs(w.at[1] - rubbed) < 0.0201 and abs(w.at[0] + w.at[1] - 2 * math.pi) < 0.0201, (step, w.at)
    assert len(bursts) == 1 and abs(bursts[0] - 0.8) < 0.0201, bursts
    assert len(hearts["Hearts"]) == 5 and hearts["HeartScale"] == 2.5, hearts.values


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
