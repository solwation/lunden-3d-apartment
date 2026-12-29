"""#2697: the caught fish the hand keeps (src/fishing.js CaughtFish, keep.js `fishing`).

BP_LundenRiverFishing keeps FISHING.keep catches (`river_fishing_kept_<n>`: a mesh with a grab box tagged
`carry:river_fishing_kept_<n>`, river_fishing_keep.py). They are ordinary carry items here: taken, carried in the five
places (CaughtFish is in the web's POCKET), put down and saved with the hand. Two hooks in TryUse:
- UseCatch(Hit, Held, HasHeld) before the hob's: the catch into the pan on the hob (main.js `fryCatch`, "Stekpannan är
  upptagen"), or back into the river where the eye meets the water (#2696); Place says where the hand lets it go.
- EatCatch(Held) when no place is aimed at, before the hob's EatHeld: a bite of a cooked catch (CaughtFish.onUse, four
  bites), "Fisken är rå – grilla eller stek den först" while raw; the last bite eats it (the hand sends it home, hidden).
#2355: the shark fins (river_fishing_fin.py, the web's SharkFin, also in POCKET) are carry items of the same level: taken,
carried, stowed, put down and saved with the hand (shark-contract.json fin: the web's held pose, rest, pick and hand).
#2969: the blue mussels a swimmer takes off the bed of Höje å (river_mussels.py, the web's Mussel, also in POCKET) are carry
items of the same level too (mussel-contract.json carry): taken, carried, stowed, put down and saved with the hand.
Present only when build_river_fishing.py has built the controller.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTROL = "/Game/Lunden/Generated/RiverFishing/BP_LundenRiverFishing"
LEVEL = "/Game/Lunden/Generated/RiverFishing/Level_RiverFishing"
ICON = "\U0001F41F"  # inventoryhud.js isCaughtFish
SHARK = Path(__file__).resolve().parents[1] / "shark-contract.json"
MUSSELS = Path(__file__).resolve().parents[1] / "mussel-contract.json"  # #2969


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def items(m):
    """The kept catches as carry items (interaction.riverFishing.kept)."""
    kept = (m["interaction"].get("riverFishing") or {}).get("kept")
    if not kept:
        return []
    held = kept["held"]
    identity = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
    catches = [{"id": id_, "held": {k: v for k, v in held.items() if k != "hand"}, "pocketable": True,
                "grab": {"half": kept["grabHalfCm"]}, "icon": ICON, "hand": held.get("hand"),
                "rest": {"lift": 0, "axes": identity}} for id_ in kept["ids"]]
    return catches + fin_items() + mussel_items()


def fin_items():
    """#2355: the shark fins (shark-contract.json fin, src/shark.js SharkFin)."""
    c = json.loads(SHARK.read_text(encoding="utf-8")).get("fin")
    if not c:
        return []
    return [{"id": id_, "held": c["held"], "pocketable": c["pocketable"], "grab": {"centre": c["grab"]["centre"], "half": c["grab"]["half"]},
             "icon": c["icon"], "hand": c["hand"], "rest": c["rest"], "name": c["name"]} for id_ in c["ids"]]


def mussel_items():
    """#2969: the pooled blue mussels (mussel-contract.json carry, src/mussels.js Mussel)."""
    c = json.loads(MUSSELS.read_text(encoding="utf-8"))["carry"] if MUSSELS.is_file() else None
    if not c:
        return []
    return [{"id": id_, "held": c["held"], "pocketable": c["pocketable"], "grab": {"centre": c["grab"]["centre"], "half": c["grab"]["half"]},
             "icon": c["icon"], "hand": c["hand"], "rest": c["rest"], "name": c["name"]} for id_ in c["ids"]]


def _controller(h):
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    return typed, missing


def _rejoin(h, *pins):
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    for pin in pins:
        pp.link(pin, pp.inp(onward, "execute"))
    return h


def use(h, me, acted):
    """In TryUse with a thing in the hand: UseCatch; a used answer ends the use, a place releases the catch there."""
    typed, missing = _controller(h)
    uses = h.run(pp.class_path(CONTROL) + ":UseCatch", target=typed, Hit=h.get("HitActor"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
    unused = h.branch(pp.out(uses, "Used"))
    acted(h)
    h = h.fork(unused, h.y + 250)
    placing = h.branch(pp.out(uses, "Place"))
    h.run(me + ":Release", Location=pp.out(uses, "PlaceLocation"), Rotation=pp.out(uses, "PlaceRotation"), Returned=False)
    acted(h)
    h = h.fork(placing, h.y + 200)
    return _rejoin(h, missing)


def eat(n, me, acted, return_home):
    """No place for the held thing: a bite of a kept catch. Returns the chain that goes on for anything else."""
    typed, missing = _controller(n)
    bite = n.run(pp.class_path(CONTROL) + ":EatCatch", target=typed, Held=n.get("HeldActor"))
    none = n.branch(pp.out(bite, "Used"))
    whole = n.branch(pp.out(bite, "Gone"))
    return_home(n)
    acted(n.fork(whole, n.y + 200))
    n = n.fork(none, n.y + 300)
    return _rejoin(n, missing)


def guard_pick(g):
    """#3409: main.js omits the loose holdable targets from E when furniture is off.
    Keep direct TryTake calls from landing a new catch or diving for a mussel.
    """
    gate = g.named("Utilities|FlowControl|Sequence")
    g.step(gate, exec_out="then_1")
    h = g.fork(pp.out(gate, "then_0"), g.y + 400)
    h.branch(h.op("Greater_IntInt", A=h.pure("KismetArrayLibrary:Array_Length", TargetArray=h.get("FurnitureMask")), B=0))
    h.branch(h.pure("KismetSystemLibrary:IsValid", Object=h.get("HitActor")))
    actor = h.pure("Actor:GetAttachParentActor", h.get("HitActor"))
    h.branch(h.pure("KismetSystemLibrary:IsValid", Object=actor))
    for n, tag in enumerate(("river-fishing:kept", "river-fishing:fin", "river-mussel")):
        other = h.branch(h.pure("Actor:ActorHasTag", actor, Tag=tag))
        h.ret(Used=False)
        h = h.fork(other, h.y + 250)


def return_river_items(bp, me, present):
    """#3409: CaughtFish and SharkFin have no home. Land only the held one.
    Mussels have their own return to the bed. The fishing controller already
    handles that transition and a replacement that may have regrown there.
    """
    g, _ = pp.function(bp, "ReturnRiverItems")
    if not present:
        return
    ctl, _ = _controller(g)
    cls = pp.class_path(CONTROL)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    rod = g.fork(pp.out(seq, "then_0"), 500)
    rod.branch(rod.op("Greater_IntInt", A=rod.get("Phase", cls, ctl), B=0))
    rod.run(cls + ":PutRod", ctl)
    # A mussel in a pocket stays in its pocket. For a held or placed one
    # mark the same release path as MusselUse; TickMussels restores its spot.
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    m = g.fork(pp.out(seq, "then_0"), 950)
    shell, i, _ = m.loop(m.get("Mussels", cls, ctl))
    m.branch(m.item(m.get("MusselUsed", cls, ctl), i))
    in_hand = m.op("BooleanAND", A=m.op("GreaterEqual_IntInt", A=m.get("Held"), B=0),
                   B=m.op("EqualEqual_ObjectObject", A=m.get("HeldActor"), B=shell))
    carried = m.pure(cls + ":MusselInHand", ctl, Index=i, result="Yes")
    m.branch(m.op("BooleanOR", A=in_hand, B=m.op("Not_PreBool", A=carried)))
    box = m.item(m.get("MusselBoxes", cls, ctl), i)
    tag = m.item(m.get("Tags", "/Script/Engine.Actor", box), 0)
    name = m.pure("KismetStringLibrary:RightChop", SourceString=m.pure("KismetStringLibrary:Conv_NameToString", InName=tag), Count=6)
    index = m.pure("KismetArrayLibrary:Array_Find", TargetArray=m.get("ItemTags"),
                   ItemToFind=m.pure("KismetStringLibrary:Conv_StringToName", InString=name))
    m.branch(m.op("GreaterEqual_IntInt", A=index, B=0))
    for field in ("MusselBack", "MusselWasHeld"):
        m.run("KismetArrayLibrary:Array_Set", TargetArray=m.get(field, cls, ctl), Index=i, Item=True, bSizeToFit=False)
    placed = m.branch(in_hand)
    m.run(me + ":Release", Location=m.item(m.get("HomeLocation"), index), Rotation=m.item(m.get("HomeRotation"), index), Returned=True)
    b = m.fork(placed, 1450)
    b.run(me + ":RememberHome", Placed=True, Index=index, Thing=shell, Returned=True)

    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0))
    thing = g.get("HeldActor")
    fin = g.pure("Actor:ActorHasTag", thing, Tag="river-fishing:fin")
    g.branch(g.op("BooleanOR", A=fin, B=g.pure("Actor:ActorHasTag", thing, Tag="river-fishing:kept")))
    g.run(cls + ":LandNearPlayer", ctl, Item=thing, Side=50)
    at = g.pure("Actor:K2_GetActorLocation", thing)
    turn = g.pure("Actor:K2_GetActorRotation", thing)
    # river_fishing_fin.AddFin lays the fin on its side, correcting the
    # 4 cm LandNearPlayer lift to its own rest height.
    fish = g.branch(fin)
    lift = g.op("Subtract_DoubleDouble", A=g.get("FinLift", cls, ctl), B=4.)
    g.run(me + ":Release", Location=g.op("Add_VectorVector", A=at, B=g.op("MakeVector", X=0., Y=0., Z=lift)),
          Rotation=g.op("ComposeRotators", A=g.get("FinRest", cls, ctl), B=turn), Returned=False)
    g.fork(fish, 2050).run(me + ":Release", Location=at, Rotation=turn, Returned=False)
