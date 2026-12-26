"""#2916: the sandwich's E and click (src/cooking.js; build_sandwich.py BP_LundenSandwich).

#2341: build_hand.py's TryUse asks BP_LundenSandwich.Use(HeldActor, HasHeld, HitActor) after the toaster: a slice out of the
bread bag into the empty hand, the butter knife, the cheese slicer and the kitchen knife at the food or the board, a slice of
bread or a cheese / cucumber slice taken, laid on the board, a plate or a worktop, the cheese or the cucumber put down on the
board (Place: the hand releases it there), and the hand's lock while it holds a slice (a carry thing is not taken). Its
TryFlashlightClick asks Click(HeldActor, HasHeld, HitActor) before the empty-hand check: the slice in the hand is bitten
(the web's click). An unused E or click goes on as before. Present only when build_sandwich.py has built the actor.
"""
import unreal as u

import hand_bite
import player_parts as pp

CONTROL = "/Game/Lunden/Kitchen/BP_LundenSandwich"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a sandwich click returns Used; otherwise `n` continues."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    used = n.run(pp.class_path(CONTROL) + ":Click", target=typed, Held=n.get("HeldActor"),
                 HasHeld=n.op("GreaterEqual_IntInt", A=n.get("Held"), B=0), Hit=n.get("HitActor"))
    unused = n.branch(pp.out(used, "Used"))
    # #2341: a bite: the sandwich (its own actor, held by its own Blueprint) goes to the mouth
    hand_bite.after(n, me, pp.out(used, "Bit"), typed, hand_bite.MEAL)
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest


VARIABLES = {"SandwichCarry": pp.BOOL}  # (#2341: BPC_LundenHand: the aim is a carry thing, for the sandwich's E)


def use(h, me, acted):
    """Chain on `h` in TryUse (after Look): the sandwich's E returns Used (or puts the held block down where it says);
    otherwise `h` continues (returned)."""
    cls = u.load_class(None, pp.class_path(CONTROL))
    found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), cls)
    # (the hand's aim is a carry thing: its first tag is carry:<id>; the sandwich's Actor graph cannot read another actor's Tags)
    hit = h.get("HitActor")
    h.set("SandwichCarry", False)
    none = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=hit))
    tags = h.get("Tags", "/Script/Engine.Actor", hit)
    untagged = h.branch(h.op("Greater_IntInt", A=h.pure("KismetArrayLibrary:Array_Length", TargetArray=tags), B=0))
    h.set("SandwichCarry", h.pure("KismetStringLibrary:StartsWith", SourceString=h.pure(
        "KismetStringLibrary:Conv_NameToString", InName=h.item(tags, 0)), InPrefix="carry:", SearchCase="IgnoreCase"))
    joined = h.named("Utilities|FlowControl|Sequence")
    h.step(joined, exec_out="then_0")
    for pin in (none, untagged):
        pp.link(pin, pp.inp(joined, "execute"))
    uses = h.run(pp.class_path(CONTROL) + ":Use", target=typed, Hit=h.get("HitActor"), Carry=h.get("SandwichCarry"),
                 HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
    unused = h.branch(pp.out(uses, "Used"))
    placing = h.branch(h.op("Not_PreBool", A=pp.out(uses, "Place")))
    acted(h)
    p = h.fork(placing, h.y + 200)
    p.run(me + ":Release", Location=pp.out(uses, "PlaceLocation"), Rotation=pp.out(uses, "PlaceRotation"), Returned=False)
    acted(p)
    h = h.fork(unused, h.y + 400)
    # the hand's lock (life.js take: "Lägg ifrån dig brödskivan först"): while the sandwich holds a slice, a carry thing
    # aimed at is not taken; a door or a light still answers
    free = h.branch(pp.out(h.node_of(pp.class_path(CONTROL) + ":Busy", target=typed), "Yes"))
    other = h.branch(h.get("SandwichCarry"))
    name = h.pure(pp.class_path(CONTROL) + ":Name", result="Text", target=typed)
    h.run(pp.class_path(CONTROL) + ":Refuse", target=typed, Text=h.pure("KismetStringLibrary:Concat_StrStr", A=h.pure(
        "KismetStringLibrary:Concat_StrStr", A="Lägg ifrån dig ", B=name), B=" först"))
    acted(h)
    h = h.fork(free, h.y + 250)
    onward = h.named("Utilities|FlowControl|Sequence")
    h.step(onward, exec_out="then_0")
    for pin in (missing, other):
        pp.link(pin, pp.inp(onward, "execute"))
    return h
