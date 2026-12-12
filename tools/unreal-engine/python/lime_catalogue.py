"""#2694: the clubhouse computers' game catalogue and the profile's finished rounds, in BP_LundenLime.

tools/unreal-engine/game-catalogue.json (game-catalogue.mjs) is the web's catalogue: the computer's apps (src/computerhub.js)
and NES cartridges (src/nestitles.js) with their rights and what Unreal does with each. The games marked `ported` are the
Lime's choice: Klossar and Meteoriter (lime_meteors.py). Off the room, 2 and 3 choose between them on the computer's start
card (the web's app buttons "Spel · Klossar" and "Spel · Meteoriter"); in a room the room's app decides (lime_shared.py).
Ormstriden, the NES cartridges and YouTube stay out, each for the reason the catalogue gives.

The profile keeps its finished rounds as the web's GameBoards does locally (`lunden.gameBest.<board>`): a round above 0
points joins its top list's rows, highest first, at most GAME_BOARDS.local per list. SG_LundenArcade in the slot
`LundenArcade-<profile>` holds them (RoundBoards / RoundScores), read when the computer is taken and shown on each game's
card under "Topplista", as the web's overlay (drawTopList) draws the local list.
"""

import unreal as u

import bestiary_store
import player_parts as pp

A, S = "KismetArrayLibrary:", "KismetStringLibrary:"
GAME = "GameplayStatics:"
PREFIX = "LundenArcade-"
BOARDS = {"blocks": "klossar", "meteors": "meteoriter"}
FUNCTIONS = ("ReadRounds", "SubmitRound", "RoundCount", "ActiveApp", "ChooseLocal", "DrawRounds", "SubmitRunning", "PickApp",
             "MeteorsInput", "ArcadeFrame")


def variables():
    return {"LocalApp": pp.STRING, "RoundBoards": pp.array(pp.STRING), "RoundScores": pp.array(pp.INT), "RoundsSaved": pp.INT,
            "MSubmitted": pp.BOOL}


EDITABLE = ("LocalApp", "RoundBoards", "RoundScores", "RoundsSaved")
DEFAULTS = {"LocalApp": "blocks"}


def ported(c):
    return [a for a in c["apps"] if a["unreal"] == "ported" and a["kind"] == "game"]


def save_class(path):
    """SG_LundenArcade: the profile's rounds (board, score) in the web's order."""
    bp = u.EditorAssetLibrary.load_asset(path) if u.EditorAssetLibrary.does_asset_exist(path) else \
        pp.BP.create_blueprint_asset_with_parent(path, u.SaveGame.static_class())
    pp.variables(bp, {"Boards": pp.array(pp.STRING), "Scores": pp.array(pp.INT)})
    pp.compiled(bp)
    if not u.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return bp.generated_class()


def install(bp, c, me, record):
    from build_network_peers import local_value, string_eq
    from build_stats import local, lget, lset
    kind = record.get_path_name()
    limit = c["storage"]["local"]

    def slot(g, profile):
        return g.pure(S + "Concat_StrStr", A=PREFIX, B=profile)

    # the profile's rounds when the computer is taken (an unknown profile: none)
    g, _ = pp.function(bp, "ReadRounds")
    g.run(A + "Array_Clear", TargetArray=g.get("RoundBoards"))
    g.run(A + "Array_Clear", TargetArray=g.get("RoundScores"))
    profile, valid = bestiary_store.active_profile(g)
    g.branch(valid)
    ident = local_value(g, "Slot", pp.STRING, slot(g, profile))
    g.branch(g.pure(GAME + "DoesSaveGameExist", SlotName=ident, UserIndex=0))
    loaded = g.pure(GAME + "LoadGameFromSlot", SlotName=ident, UserIndex=0)
    saved = g.cast(loaded, ("CastToSaveGame",), u.SaveGame.static_class(), record)
    g.set("RoundBoards", g.get("Boards", kind, saved))
    g.set("RoundScores", g.get("Scores", kind, saved))

    # how many rounds a top list has
    g, p = pp.function(bp, "RoundCount", [("Board", pp.STRING)], [("Count", pp.INT)])
    local(g, "N", pp.INT, "0")
    board, _, done = g.loop(g.get("RoundBoards"))
    g.branch(string_eq(g, board, p["Board"]))
    lset(g, "N", g.op("Add_IntInt", A=lget(g, "N"), B=1))
    g.fork(done, g.y + 300).ret(Count=lget(g, "N"))

    # GameBoards.submit: the round joins its list highest first, the list keeps `local` rows, then the profile's save
    g, p = pp.function(bp, "SubmitRound", [("Board", pp.STRING), ("Score", pp.INT)])
    g.branch(g.op("Greater_IntInt", A=p["Score"], B=0))
    g.run(me + "ShareRound", Board=p["Board"], Score=p["Score"])  # #2695: the shared list too (lime_screens)
    local(g, "At", pp.INT, "-1")
    board, index, done = g.loop(g.get("RoundBoards"))
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=lget(g, "At"), B=-1),
                  B=g.op("BooleanAND", A=string_eq(g, board, p["Board"]),
                         B=g.op("Greater_IntInt", A=p["Score"], B=g.item(g.get("RoundScores"), index)))))
    lset(g, "At", index)
    h = g.fork(done, g.y + 500)
    append = h.branch(h.op("GreaterEqual_IntInt", A=lget(h, "At"), B=0))
    h.run(A + "Array_Insert", TargetArray=h.get("RoundBoards"), NewItem=p["Board"], Index=lget(h, "At"))
    h.run(A + "Array_Insert", TargetArray=h.get("RoundScores"), NewItem=p["Score"], Index=lget(h, "At"))
    a = h.fork(append, h.y + 300)
    a.run(A + "Array_Add", TargetArray=a.get("RoundBoards"), NewItem=p["Board"])
    a.run(A + "Array_Add", TargetArray=a.get("RoundScores"), NewItem=p["Score"])
    trim = h.named("Utilities|FlowControl|Sequence")
    h.step(trim, exec_out="then_0")
    pp.link(a.exec, pp.inp(trim, "execute"))
    # (more than `local` rows: the list's last one goes)
    over = h.op("Greater_IntInt", A=h.pure(me + "RoundCount", result="Count", Board=p["Board"]), B=limit)
    keep = h.branch(over)
    local(h, "Drop", pp.INT, "-1")
    board2, index2, done2 = h.loop(h.get("RoundBoards"))
    h.branch(string_eq(h, board2, p["Board"]))
    lset(h, "Drop", index2)
    d = h.fork(done2, h.y + 400)
    d.run(A + "Array_Remove", TargetArray=d.get("RoundBoards"), IndexToRemove=lget(d, "Drop"))
    d.run(A + "Array_Remove", TargetArray=d.get("RoundScores"), IndexToRemove=lget(d, "Drop"))
    s = h.fork(pp.out(trim, "then_1"), h.y + 800)
    profile, valid = bestiary_store.active_profile(s)
    s.branch(valid)
    made = s.pure(GAME + "CreateSaveGameObject", SaveGameClass=kind)
    saved = s.cast(made, ("CastToSaveGame",), u.SaveGame.static_class(), record)
    s.set("Boards", s.get("RoundBoards"), kind, saved)
    s.set("Scores", s.get("RoundScores"), kind, saved)
    s.run(GAME + "SaveGameToSlot", SaveGameObject=saved, SlotName=slot(s, profile), UserIndex=0)
    s.set("RoundsSaved", s.op("Add_IntInt", A=s.get("RoundsSaved"), B=1))

    # the app in front: the room's on a shared computer, else the local choice
    g, _ = pp.function(bp, "ActiveApp", [], [("App", pp.STRING)], pure=True)
    g.ret(App=g.op("SelectString", A=g.get("RoomApp"), B=g.get("LocalApp"), bPickA=g.get("Shared")))

    g, p = pp.function(bp, "ChooseLocal", [("App", pp.STRING)])
    g.set("LocalApp", p["App"])


def draw_rounds(bp, c, me, text, rectangle, color):
    """drawTopList's box with the profile's rounds of one list (the web's local list: our own name on every row)."""
    T = c["texts"]
    g, p = pp.function(bp, "DrawRounds", [("Canvas", pp.BP.get_object_reference_type(u.Canvas)), ("Board", pp.STRING),
                                          ("X", pp.REAL), ("Y", pp.REAL), ("W", pp.REAL), ("H", pp.REAL)])
    from build_stats import local, lget, lset
    canvas = p["Canvas"]
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=canvas))  # #2724: no canvas, no drawing
    g.run("Canvas:K2_DrawTexture", canvas, ScreenPosition=g.op("MakeVector2D", X=p["X"], Y=p["Y"]),
          ScreenSize=g.op("MakeVector2D", X=p["W"], Y=p["H"]), RenderColor="(R=0.003,G=0.006,B=0.013,A=0.82)")
    line = g.op("Divide_DoubleDouble", A=p["H"], B=11.6)
    left = g.op("Add_DoubleDouble", A=p["X"], B=g.op("Multiply_DoubleDouble", A=p["W"], B=.06))
    text(g, canvas, T["top"], left, g.op("Add_DoubleDouble", A=p["Y"], B=g.op("Multiply_DoubleDouble", A=line, B=.35)), 1.6)
    local(g, "Row", pp.INT, "0")
    # #2695: the shared list once the Worker has answered (GameBoards.global), our own row as drawTopList's `me`
    shared = g.branch(g.op("Not_PreBool", A=g.pure(A + "Array_Contains", TargetArray=g.get("TopBoards"), ItemToFind=p["Board"])))
    t = g.fork(shared, g.y + 900)
    board, index, _ = t.loop(t.get("TopBoards"))
    t.branch(t.op("BooleanAND", A=t.pure("KismetStringLibrary:EqualEqual_StrStr", A=board, B=p["Board"]),
                  B=t.op("Less_IntInt", A=lget(t, "Row"), B=10)))
    lset(t, "Row", t.op("Add_IntInt", A=lget(t, "Row"), B=1))
    named = t.pure(S + "Concat_StrStr", A=t.pure(S + "Concat_StrStr", A=t.pure(S + "Conv_IntToString", InInt=lget(t, "Row")), B=". "),
                   B=t.pure(S + "Left", SourceString=t.item(t.get("TopNames"), index), Count=12))
    words = t.pure(S + "Concat_StrStr", A=t.pure(S + "Concat_StrStr", A=named, B="   "),
                   B=t.pure(S + "Conv_IntToString", InInt=t.item(t.get("TopScores"), index)))
    y = t.op("Add_DoubleDouble", A=p["Y"], B=t.op("Multiply_DoubleDouble", A=line, B=t.op("Add_DoubleDouble", A=.55, B=t.op("Conv_IntToDouble", InInt=lget(t, "Row")))))
    text(t, canvas, words, left, y, 1.4, t.op("SelectColor", A=color(0xFFE28A), B=color(0xC9D6EA), bPickA=t.item(t.get("TopMe"), index)))
    board, index, done = g.loop(g.get("RoundBoards"))
    g.branch(g.op("BooleanAND", A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=board, B=p["Board"]),
                  B=g.op("Less_IntInt", A=lget(g, "Row"), B=c["storage"]["local"])))
    lset(g, "Row", g.op("Add_IntInt", A=lget(g, "Row"), B=1))
    words = g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=g.pure(S + "Conv_IntToString", InInt=lget(g, "Row")), B=".   "),
                   B=g.pure(S + "Conv_IntToString", InInt=g.item(g.get("RoundScores"), index)))
    y = g.op("Add_DoubleDouble", A=p["Y"], B=g.op("Multiply_DoubleDouble", A=line, B=g.op("Add_DoubleDouble", A=.55, B=g.op("Conv_IntToDouble", InInt=lget(g, "Row")))))
    text(g, canvas, words, left, y, 1.4, 0xC9D6EA)
    e = g.fork(done, g.y + 400)
    e.branch(e.op("EqualEqual_IntInt", A=lget(e, "Row"), B=0))
    text(e, canvas, T["none"], left, e.op("Add_DoubleDouble", A=p["Y"], B=e.op("Multiply_DoubleDouble", A=line, B=1.6)), 1.4, 0x9FB0C8)


def play_graphs(bp, me):
    """The choice and the Meteoriter round's frame (after lime_shared.basic_graphs and lime_meteors.install)."""
    from build_network_peers import string_eq

    # ComputerHub.arcadeEnd: a running round ends and is kept before another app (or leaving the computer)
    g, _ = pp.function(bp, "SubmitRunning")
    h = g.fork(g.branch(g.get("Running")), g.y + 400)
    g.set("Running", False)
    g.set("GameOver", True)
    g.set("Piece", -1)
    g.run(me + "UpdateBest")
    g.run(me + "SubmitRound", Board=BOARDS["blocks"], Score=g.get("Score"))
    merge = g.named("Utilities|FlowControl|Sequence")
    g.step(merge, exec_out="then_0")
    pp.link(h.exec, pp.inp(merge, "execute"))
    g.branch(g.get("MRunning"))
    g.set("MRunning", False)
    g.set("MOver", True)
    g.set("MSubmitted", True)
    g.run(me + "SubmitRound", Board=BOARDS["meteors"], Score=g.get("MScore"))

    # the app buttons: the room's choice on a shared computer, else the local one
    g, p = pp.function(bp, "PickApp", [("App", pp.STRING)])
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["App"], B=g.pure(me + "ActiveApp", result="App")))
    g.run(me + "SubmitRunning")
    alone = g.branch(g.get("Shared"))
    g.run(me + "ChooseApp", App=p["App"])
    l = g.fork(alone, g.y + 300)
    l.run(me + "ChooseLocal", App=p["App"])
    l.run(me + "DrawMonitor")

    # Meteoriter's keys (ARCADE.meteors.keys: ← → turn, ↑ thrust, Space fires, Space starts a round)
    g, p = pp.function(bp, "MeteorsInput", [("Start", pp.BOOL)])
    held = lambda k: g.item(g.get("HeldControls"), k)  # noqa: E731  (0 Space, 2 Up / W, 3 Left / A, 4 Right / D)
    g.set("MLeft", held(3))
    g.set("MRight", held(4))
    g.set("MThrust", held(2))
    g.set("MFireHeld", g.op("BooleanAND", A=held(0), B=g.get("MRunning")))
    g.branch(g.op("BooleanAND", A=p["Start"], B=g.op("Not_PreBool", A=g.get("MRunning"))))
    g.run(me + "MStart")
    g.set("MSubmitted", False)
    g.run(me + "DrawMonitor")

    # every frame of a Meteoriter session: the fixed steps, a finished round kept once, the picture
    g, p = pp.function(bp, "ArcadeFrame", [("DeltaSeconds", pp.REAL)])
    g.branch(g.get("Session"))
    g.branch(string_eq(g, g.pure(me + "ActiveApp", result="App"), "meteors"))
    g.run(me + "MStep", Seconds=p["DeltaSeconds"])
    h = side(g)
    h.branch(h.op("BooleanAND", A=h.get("MOver"), B=h.op("Not_PreBool", A=h.get("MSubmitted"))))
    h.set("MSubmitted", True)
    h.run(me + "SubmitRound", Board=BOARDS["meteors"], Score=h.get("MScore"))
    g.run(me + "DrawMonitor")


def side(g):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)
