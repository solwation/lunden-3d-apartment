"""#2837: lines written in the chat field that the web runs at home instead of sending (src/cheats.js isCommand / runCheat,
src/main.js's handlers). build_network_shared.py calls it; not run on its own.

RunLine(Line) -> Local: a line that starts with "/" or is one of CODES never reaches the other players. It runs here and its
answer is shown as the chat's notice:
- the clock: the room's clock through the launcher (`shared tm <hour>`, RoomClock.Set), as the web's timeSync.local;
- the home's lamps: every switch and small lamp in L1007 (src/lights.js setAll); the visited flats keep theirs;
- the held thing: a stored one back into its own slot (BPC_LundenHand.SendHome), a loose one, or one whose slot is
  taken, at the feet (#3354).
- the chat's own commands (src/chat.js `command`): `/tysta namn` hides that player's lines, figure talk and "skriver…" here
  until the game restarts (by name, lowercase; "Anonym" hides every nameless one), `/tysta` lists, `/prata namn` / `/prata`
  undoes one / all. Nothing is sent or stored (MuteLine, IsMuted, ShownTyping; ReadRoomEvent asks IsMuted).
- `help` (with or without "/"): the chat's own commands, one per line (src/chat.js `help`, the console's answer in
  src/adminreports.js; the reports and furnishing buttons it mentions for an admin are not in Unreal).
- the two cleaning codes (#2837, src/cheatclean.js): CleanHome(Everything) calls CleanUp(Everything) on each system that
  keeps something to clean (CLEANERS): each system's own builder owns what it cleans. (A shared Blueprint interface was the
  plan, but the editor's Python cannot make a Blueprint implement one and the project has no C++ module; the casts sit
  here, in one list.) The smaller code: crumbs and dust, the dishcloth, the dishes and glasses, the pan, the bins and bags,
  the glasses' drinks and the empty milk carton, and both stop the dishwasher's programme (cleanHome's dishProg.cancel,
  #2892, before the dishes); the larger one also the laundry and the beds, and puts the hall's floor items away. What was just
  washed goes back to its own free slot (#3354: dishes, glasses and the pan; cups keep their place).
- `jetpack` and `spiderman` (src/main.js cheats): the feature's own Cheat() puts it on and gives the answer (WORN;
  #3232, #2837).
A code whose feature is not built says so (NOT_YET), and anything else gets the web's own refusal.
"""
from pathlib import Path
import re

import unreal as u

import build_network as net
import player_parts as pp
from build_network_peers import A, S, STRINGS, local_value, split, string_eq

LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
SWITCH = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
HAND = pp.HAND
FUNCTIONS = ("SetHomeLights", "FreeHands", "IsMuted", "ShownTyping", "MuteLine", "CleanHome", "RunLine")
VARIABLES = {"HomeLamps": pp.array(pp.NAME), "HomeSwitches": pp.array(pp.NAME), "Muted": STRINGS}
MUTE = ("tysta", "prata")  # src/chat.js COMMANDS
HOURS = {"day": (12, "Dagsljus."), "night": (0, "Natt.")}  # src/config.js CHEAT_NOTE.dayHour / nightHour
LIGHTS = {"lights on": (True, "Hemmets lampor tända."), "lights off": (False, "Hemmets lampor släckta.")}
FREE = "handsfree"
# code -> the Blueprint with a Cheat() -> Answer of its own (one controller in the level)
WORN = {"jetpack": "/Game/Lunden/Generated/Jetpack/BP_LundenJetpack",
        "spiderman": "/Game/Lunden/Generated/SpiderSuit/BP_LundenSpiderSuit"}
HELP = "help"
# #2837: src/main.js cheats' two cleaning codes -> (Everything, the answer: src/cheatclean.js)
CLEAN = {"clean": (False, "Hemmet och uteplatsen städade."), "städa": (True, "Allt städat: disk, tvätt, sängar, hallen och golven.")}
# (Blueprint, on the pawn): the systems with a CleanUp(Everything) of their own (the level actors, then the pawn's components)
CLEANERS = (("/Game/Lunden/Kitchen/BP_LundenMess", False), ("/Game/Lunden/Kitchen/BP_LundenHob", False),
            ("/Game/Lunden/Kitchen/BP_LundenWaste", False), ("/Game/Lunden/Kitchen/BP_LundenDrinks", False),
            ("/Game/Lunden/Laundry/BP_LundenLaundry", False), ("/Game/Lunden/Dishwasher/BP_LundenDishwasher", False),
            ("/Game/Lunden/Dishes/BPC_LundenDishes", True),
            ("/Game/Lunden/BedCare/BPC_LundenBedCare", True), (HAND, True))
CODES = (*HOURS, *LIGHTS, FREE, HELP, *CLEAN, *WORN)
UNKNOWN = "Okänt kommando."  # src/cheats.js UNKNOWN
NOT_YET = "Det går inte i den här versionen än."
VISITS = ("-l1004-", "-l1201-")


def chat_help():
    """src/chat.js COMMANDS as its `help` lists them ("usage — text"), with Unreal's word for a restart."""
    source = (Path(__file__).resolve().parents[3] / "src/chat.js").read_text(encoding="utf-8")
    rows = re.findall(r"\{ usage: '([^']+)', text: '([^']+)' \}", source.split("export const COMMANDS = [", 1)[1].split("];", 1)[0])
    if len(rows) < 2:
        raise RuntimeError("src/chat.js COMMANDS changed shape: update shared_commands.py chat_help")
    return "\n".join(f"{usage} — {text}".replace("tills du laddar om", "tills du startar om spelet") for usage, text in rows)


def cleaners():
    """The CLEANERS built so far, each with its CleanUp (a system not built yet is left out; build_network_shared.py's
    stamp lists them, so it is built again once one appears)."""
    found = []
    for path, on_pawn in CLEANERS:
        if not pp.ASSETS.does_asset_exist(path):
            continue
        if not pp.BP.find_graph(pp.ASSETS.load_asset(path), "CleanUp"):
            raise RuntimeError(f"{path} has no CleanUp: build it again from its builder (#2837)")
        found.append((path, on_pawn))
    return found


def worn_built():
    """The WORN codes whose Cheat their builder has made (build_network_shared.py's stamp names this too)."""
    return tuple(code for code, path in WORN.items()
                 if pp.ASSETS.does_asset_exist(path) and bool(pp.BP.find_graph(pp.ASSETS.load_asset(path), "Cheat")))


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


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
        # #3354: a stored thing back into its own slot (life items' putBack); a loose one, or one whose slot is taken, at
        # the feet (placeAt / putBack({feet})), turned as the player
        loose = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("ItemSizes", hc, hand), held), B=0))
        sent = g.node_of(hc + ":SendHome", hand, Item=g.item(g.get("ItemTags", hc, hand), held))
        taken = g.branch(pp.out(sent, "Sent"))
        g.ret(Answer="Föremålet undanlagt. Händerna fria.")
        g = merge(g, [loose, taken], 900)
        who = pp.owner_character(g)
        half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=g.get("CapsuleComponent", "/Script/Engine.Character", target=who))
        feet = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=who),
                    B=g.op("MakeVector", X=0.0, Y=0.0, Z=half))
        g.run(hc + ":Release", hand, Location=feet, Rotation=g.pure("Actor:K2_GetActorRotation", target=who), Returned=False)
        g.ret(Answer="Föremålet undanlagt. Händerna fria.")
    else:
        g.ret(Answer=NOT_YET)

    # IsMuted(Name) -> Muted: the name, trimmed and lowercase, is in Muted (src/chat.js isMuted)
    g, p = pp.function(bp, "IsMuted", [("Name", pp.STRING)], [("Muted", pp.BOOL)], pure=True)
    key = g.pure(S + "ToLower", SourceString=g.pure(S + "Trim", SourceString=p["Name"]))
    g.ret(Muted=g.pure(A + "Array_Contains", TargetArray=g.get("Muted"), ItemToFind=key))

    # ShownTyping(Names) -> Shown: the launcher's "a, b" of who is writing, without the muted ones
    g, p = pp.function(bp, "ShownTyping", [("Names", pp.STRING)], [("Shown", pp.STRING)])
    if not g.g.add_local_variable("Kept", STRINGS, ""):  # (a local starts empty on every call)
        raise RuntimeError("Could not add local Kept")
    kept = lambda h: pp.out(h.at(h.g.add_get_local_variable_node("Kept")), "Kept")
    name, _, done = g.loop(split(g, p["Names"], ", "))
    g.branch(g.op("Not_PreBool", A=g.pure(me + "IsMuted", result="Muted", Name=name)))
    g.branch(g.op("Not_PreBool", A=net.empty(g, name)))
    g.run(A + "Array_Add", TargetArray=kept(g), NewItem=name)
    g = g.fork(done, 500)
    g.ret(Shown=g.pure(S + "JoinStringArray", SourceArray=kept(g), Separator=", "))

    # MuteLine(Line) -> Answer: `/tysta [namn]` and `/prata [namn]` (src/chat.js command), the line as written
    g, p = pp.function(bp, "MuteLine", [("Line", pp.STRING)], [("Answer", pp.STRING)])
    line = g.pure(S + "Trim", SourceString=p["Line"])
    line = g.op("SelectString", A=g.pure(S + "RightChop", SourceString=line, Count=1), B=line,
                bPickA=g.pure(S + "StartsWith", SourceString=line, InPrefix="/"))
    local_value(g, "Said", pp.STRING, line)
    said = lambda h: pp.out(h.at(h.g.add_get_local_variable_node("Said")), "Said")
    gap = g.pure(S + "FindSubstring", SearchIn=said(g), Substring=" ")
    rest = g.pure(S + "TrimTrailing", SourceString=g.pure(S + "Trim", SourceString=g.pure(
        S + "RightChop", SourceString=said(g), Count=g.op("Add_IntInt", A=gap, B=1))))
    local_value(g, "Name", pp.STRING, g.op("SelectString", A="", B=rest, bPickA=g.op("Less_IntInt", A=gap, B=0)))
    name = lambda h: pp.out(h.at(h.g.add_get_local_variable_node("Name")), "Name")
    key = lambda h: h.pure(S + "ToLower", SourceString=name(h))
    verb = g.pure(S + "ToLower", SourceString=g.op("SelectString", A=said(g), B=g.pure(S + "Left", SourceString=said(g), Count=gap),
                                                    bPickA=g.op("Less_IntInt", A=gap, B=0)))
    mute = g.branch(string_eq(g, verb, "prata"))
    named = g.branch(net.empty(g, name(g)))  # (a branch goes on when true: no name clears all)
    g.run(A + "Array_Clear", TargetArray=g.get("Muted"))
    g.ret(Answer="Ingen är tystad längre.")
    g = g.fork(named, 400)
    gone = pp.out(g.run(A + "Array_RemoveItem", TargetArray=g.get("Muted"), Item=key(g)), "ReturnValue")
    g.ret(Answer=g.op("SelectString", A=net.join(g, ["Du ser vad ", name(g), " skriver igen."]),
                      B=net.join(g, [name(g), " var inte tystad."]), bPickA=gone))
    g = g.fork(mute, 800)
    listed = g.branch(net.empty(g, name(g)))
    none = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Muted")), B=0))
    g.ret(Answer=net.join(g, ["Tystade: ", g.pure(S + "JoinStringArray", SourceArray=g.get("Muted"), Separator=", "),
                              ". /prata namn ångrar."]))
    g.fork(none, 1000).ret(Answer="Ingen är tystad. Skriv /tysta och ett namn.")
    g = g.fork(listed, 1200)
    # our own name (BPC_LundenNetwork.LocalFrame row 1, as shared_greet.OwnName, which is built after this)
    transport = net.component(g, g.pure("ActorComponent:GetOwner"), net.COMPONENT)
    rows = split(g, pp.out(g.node_of(pp.class_path(net.COMPONENT) + ":LocalFrame", transport), "Packet"), "\n")
    own = g.pure(S + "ToLower", SourceString=net.replace(g, g.op("SelectString", A=g.item(rows, 1), B="", bPickA=g.op(
        "Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=rows), B=1)), [("%22", '"'), ("%27", "'"), ("%5C", "\\"), ("%25", "%")]))
    self_named = g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=string_eq(g, key(g), own),
                                                    B=g.op("Not_PreBool", A=string_eq(g, key(g), "anonym")))))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Muted"), NewItem=key(g))
    g.ret(Answer=net.join(g, ["Du ser inte längre vad ", name(g), " skriver (tills du startar om spelet). /prata ", name(g),
                              " ångrar."]))
    g.fork(self_named, 1400).ret(Answer="Du kan inte tysta dig själv.")

    # CleanHome(Everything): every built system's own CleanUp (#2837)
    g, p = pp.function(bp, "CleanHome", [("Everything", pp.BOOL)])
    for n, (path, on_pawn) in enumerate(cleaners()):
        cls = u.load_class(None, pp.class_path(path))
        if on_pawn:
            found = g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"), ComponentClass=pp.class_path(path))
        else:
            found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(path))
        skip = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
        if on_pawn:
            typed = pp.cast_component(g, found, path)
        else:
            typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
        g.run(pp.class_path(path) + ":CleanUp", typed, Everything=p["Everything"])
        g = merge(g, [g.exec, skip], 300 * (n + 1))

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
    for upper, lower in (("Å", "å"), ("Ä", "ä"), ("Ö", "ö")):  # (ToLower leaves them; the web's toLowerCase does not)
        bare = g.pure(S + "Replace", SourceString=bare, From=upper, To=lower, SearchCase="CaseSensitive")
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
    other = g.branch(g.op("BooleanOR", A=string_eq(g, first, MUTE[0]), B=string_eq(g, first, MUTE[1])))
    say(g, g.pure(me + "MuteLine", result="Answer", Line=p["Line"]))
    g = g.fork(other, y + 400)
    other = g.branch(string_eq(g, word(g), HELP))
    say(g, chat_help())
    g = g.fork(other, y + 800)
    for n, (code, (everything, answer)) in enumerate(CLEAN.items()):
        other = g.branch(string_eq(g, word(g), code))
        g.run(me + "CleanHome", Everything=everything)
        say(g, answer)
        g = g.fork(other, y + 1200 + 400 * n)
    built = worn_built()
    for n, code in enumerate(built):
        path, at = WORN[code], y + 2400 + 800 * n
        other = g.branch(string_eq(g, word(g), code))
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(path))
        missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(path)))
        cheat = g.node_of(pp.class_path(path) + ":Cheat", typed)
        say(g, pp.out(cheat, "Answer"))
        say(g.fork(missing, at), NOT_YET)
        g = g.fork(other, at + 400)
    first = g.item(split(g, g.pure(S + "Concat_StrStr", A=word(g), B=" "), " "), 0)
    later = None
    for code in (c for c in WORN if c not in built):
        hit = string_eq(g, first, code)
        later = hit if later is None else g.op("BooleanOR", A=later, B=hit)
    say(g, UNKNOWN if later is None else g.op("SelectString", A=NOT_YET, B=UNKNOWN, bPickA=later))
