"""#2837: lines written in the chat field that the web runs at home instead of sending (src/cheats.js isCommand / runCheat,
src/main.js's handlers). build_network_shared.py calls it; not run on its own.

RunLine(Line) -> Local: a line that starts with "/" or is one of CODES never reaches the other players. It runs here and its
answer is shown as the chat's notice:
- the clock: the room's clock through the launcher (`shared tm <hour>`, RoomClock.Set), as the web's timeSync.local;
- the home's lamps: every switch and small lamp in L1007 (src/lights.js setAll); the visited flats keep theirs;
- the held thing: at the spot E would put it down, else back home (a stored thing always to its slot).
A code whose feature Unreal does not have yet says so (LATER), and anything else gets the web's own refusal.
"""
import unreal as u

import player_parts as pp
from build_network_peers import S, local_value, split, string_eq

LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
SWITCH = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
HAND = pp.HAND
FUNCTIONS = ("SetHomeLights", "FreeHands", "RunLine")
VARIABLES = {"HomeLamps": pp.array(pp.NAME), "HomeSwitches": pp.array(pp.NAME)}
HOURS = {"day": (12, "Dagsljus."), "night": (0, "Natt.")}  # src/config.js CHEAT_NOTE.dayHour / nightHour
LIGHTS = {"lights on": (True, "Hemmets lampor tända."), "lights off": (False, "Hemmets lampor släckta.")}
FREE = "handsfree"
LATER = ("städa", "clean", "jetpack", "spiderman", "help", "tysta", "prata")
CODES = (*HOURS, *LIGHTS, FREE, *LATER[:4])
UNKNOWN = "Okänt kommando."  # src/cheats.js UNKNOWN
NOT_YET = "Det går inte i den här versionen än."
VISITS = ("-l1004-", "-l1201-")


def defaults(measurements):
    lamps = [row["id"] for row in measurements["lights"] if not any(v in row["id"] for v in VISITS)]
    switches = [row["id"] for row in measurements["interaction"]["switches"] if not any(v in row["id"] for v in VISITS)]
    if not lamps or not switches:
        raise RuntimeError("The export has no lamps or switches in L1007")
    return {"HomeLamps": [u.Name("lamp:" + i) for i in lamps], "HomeSwitches": [u.Name("interact:" + i) for i in switches]}


def each_actor(g, names):
    """In the chain: the body runs once for every actor tagged with a name in `names`. Returns (actor, completed exec)."""
    name, _, done = g.loop(names)
    actor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=name))
    return actor, done


def build(bp, me, with_hand):
    # SetHomeLights(On): the switches first (their rockers and room lamps), then every lamp, also the small ones
    g, p = pp.function(bp, "SetHomeLights", [("On", pp.BOOL)])
    path = pp.class_path(SWITCH)
    actor, done = each_actor(g, g.get("HomeSwitches"))
    target = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, path))
    g.branch(g.op("NotEqual_BoolBool", A=p["On"], B=g.get("TargetOpen", path, target)))
    off = g.branch(p["On"])
    g.run(path + ":OpenDoor", target)
    g.fork(off, 450).run(path + ":CloseDoor", target)
    g = g.fork(done, 900)
    path = pp.class_path(LAMP)
    actor, _ = each_actor(g, g.get("HomeLamps"))
    target = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, path))
    off = g.branch(p["On"])
    g.run(path + ":TurnOn", target)
    g.fork(off, 1350).run(path + ":TurnOff", target)

    # FreeHands() -> Answer: BPC_LundenHand keeps the spot under the view current while something is held (UpdatePlacement)
    g, _ = pp.function(bp, "FreeHands", [], [("Answer", pp.STRING)])
    if with_hand:
        hc = pp.class_path(HAND)
        hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=hc), HAND)
        held = g.get("Held", hc, hand)
        empty = g.branch(g.op("GreaterEqual_IntInt", A=held, B=0))
        g.fork(empty, 450).ret(Answer="Händerna är redan fria.")
        loose = g.op("Less_IntInt", A=g.item(g.get("ItemSizes", hc, hand), held), B=0)
        home = g.branch(g.op("BooleanAND", A=loose, B=g.get("PlaceValid", hc, hand)))
        g.run(hc + ":Release", hand, Location=g.get("PlaceLocation", hc, hand), Rotation=g.get("PlaceRotation", hc, hand), Returned=False)
        g.ret(Answer="Föremålet undanlagt. Händerna fria.")
        g = g.fork(home, 900)
        g.run(hc + ":Release", hand, Location=g.item(g.get("HomeLocation", hc, hand), held),
              Rotation=g.item(g.get("HomeRotation", hc, hand), held), Returned=True)
        g.ret(Answer="Föremålet undanlagt. Händerna fria.")
    else:
        g.ret(Answer=NOT_YET)

    # RunLine(Line) -> Local
    g, p = pp.function(bp, "RunLine", [("Line", pp.STRING)], [("Local", pp.BOOL)])

    def trimmed(source):
        return g.pure(S + "TrimTrailing", SourceString=g.pure(S + "Trim", SourceString=source))

    def say(h, text):
        h.set("ChatNotice", text)
        h.set("NoticeAt", h.pure("GameplayStatics:GetRealTimeSeconds"))
        h.ret(Local=True)

    text = trimmed(p["Line"])
    slash = g.pure(S + "StartsWith", SourceString=text, InPrefix="/")
    bare = trimmed(g.pure("KismetMathLibrary:SelectString", A=g.pure(S + "RightChop", SourceString=text, Count=1), B=text, bPickA=slash))
    bare = g.pure(S + "Replace", SourceString=g.pure(S + "ToLower", SourceString=bare), From="  ", To=" ")
    local_value(g, "LineSaid", pp.STRING, bare)

    def word(h):
        return pp.out(h.at(h.g.add_get_local_variable_node("LineSaid")), "LineSaid")  # (not "Word": shared_social.py has that function)
    known = slash
    for code in CODES:
        known = g.op("BooleanOR", A=known, B=string_eq(g, word(g), code))
    chat = g.branch(known)
    g.fork(chat, 500).ret(Local=False)
    y = 900
    for code, (hour, answer) in HOURS.items():
        other = g.branch(string_eq(g, word(g), code))
        g.run(me + "SendShared", Command="shared\ttm\t%d" % hour)
        say(g, answer)
        g, y = g.fork(other, y), y + 400
    for code, (on, answer) in LIGHTS.items():
        other = g.branch(string_eq(g, word(g), code))
        g.run(me + "SetHomeLights", On=on)
        say(g, answer)
        g, y = g.fork(other, y), y + 400
    other = g.branch(string_eq(g, word(g), FREE))
    say(g, g.pure(me + "FreeHands", result="Answer"))
    g = g.fork(other, y)
    first = g.item(split(g, g.pure(S + "Concat_StrStr", A=word(g), B=" "), " "), 0)  # (the added space: never an empty array)
    later = None
    for code in LATER:
        hit = string_eq(g, first, code)
        later = hit if later is None else g.op("BooleanOR", A=later, B=hit)
    say(g, g.op("SelectString", A=NOT_YET, B=UNKNOWN, bPickA=later))
