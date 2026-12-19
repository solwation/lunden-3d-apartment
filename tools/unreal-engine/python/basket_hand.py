"""#2685: a click / the pad's RT with Tilly's basketball in the hand shoots it (src/basket.js clickIsUse, onUse).
#3007: a right click / the pad's LT bounces it (useAlt: DribbleHeld), the hand takes it again as it passes (idle's catch:
the ball's CatchNow, taken through TryTake as E would, when the hand is free for it), and E on the free throw line takes it
from wherever it is and shoots a free throw (Hoop.freeThrowTarget, shootFreeThrow).

build_hand.py's TryFlashlightClick asks BP_LundenBasketball.ShootHeld(HeldActor) before the drinks and releases the
ball where it says (the shot's start); an unused click goes on
as before (a held glass drinks, anything else falls through to the ordinary E use). Present only when build_basketball.py
has built the controller.
"""
import unreal as u

import pad_input
import player_parts as pp

CONTROL = "/Game/Lunden/Basketball/BP_LundenBasketball"


def present():
    return pp.ASSETS.does_asset_exist(CONTROL)


def click(n, me):
    """Chain on `n` (a Graph in TryFlashlightClick): a shot returns Used; otherwise `n` continues (returned)."""
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    shot = n.run(pp.class_path(CONTROL) + ":ShootHeld", target=typed, Held=n.get("HeldActor"))
    unused = n.branch(pp.out(shot, "Used"))
    held = n.get("HeldActor")
    n.run(me + ":Release", Location=pp.out(shot, "From"), Rotation=n.pure("Actor:K2_GetActorRotation", target=held), Returned=False)
    n.ret(Used=True)
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest


def _controller(n):
    found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(CONTROL)))
    return typed, missing


def _rejoin(n, unused, missing):
    rest = n.fork(unused, n.y + 250)
    onward = rest.named("Utilities|FlowControl|Sequence")
    rest.step(onward, exec_out="then_0")
    pp.link(missing, pp.inp(onward, "execute"))
    return rest


def _take(n, me, typed):
    """The ball into the hand as E on it would (TryTake on its grab box), or its inventory place selected; nothing while
    another player holds it (its grab box is off)."""
    path = pp.class_path(CONTROL)
    index = n.pure("KismetArrayLibrary:Array_Find", TargetArray=n.get("ItemTags"), ItemToFind=n.get("BallTag", path, typed))
    slot = n.pure("KismetArrayLibrary:Array_Find", TargetArray=n.get("SlotItems"), ItemToFind=index)
    box = n.get("Box", path, typed)
    stowed = n.branch(n.op("Less_IntInt", A=slot, B=0))
    blocked = n.branch(n.op("BooleanAND", A=n.pure("KismetSystemLibrary:IsValid", Object=box), B=n.pure("Actor:GetActorEnableCollision", target=box)))
    n.set("HitActor", box)
    n.run(me + ":TryTake")
    after = n.named("Utilities|FlowControl|Sequence")
    n.step(after, exec_out="then_0")
    pp.link(blocked, pp.inp(after, "execute"))
    s = n.fork(stowed, n.y + 250)
    s.run(me + ":SelectSlot", Slot=slot)
    pp.link(s.exec, pp.inp(after, "execute"))


def try_use(h, me, acted):
    """Chain on `h` (a Graph in TryUse after Look): E on the free throw line; otherwise `h` continues (returned)."""
    path = pp.class_path(CONTROL)
    typed, missing = _controller(h)
    unused = h.branch(h.pure(path + ":IsFreeLine", target=typed, result="Is", Hit=h.get("HitActor")))
    held = lambda g: g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0),
                          B=g.op("EqualEqual_ObjectObject", A=g.get("HeldActor"), B=g.get("Ball", path, typed)))
    have = h.branch(held(h))
    go = h.named("Utilities|FlowControl|Sequence")
    h.step(go, exec_out="then_0")
    t = h.fork(have, h.y + 250)
    cue = t.branch(t.op("Not_PreBool", A=t.get("CueHeld")))
    _take(t, me, typed)
    pp.link(t.exec, pp.inp(go, "execute"))
    pp.link(cue, pp.inp(go, "execute"))
    gone = h.branch(held(h))  # (not taken: the hand is busy; E is used up all the same)
    h.set("FreeThrow", True, path, typed)
    shot = h.run(path + ":ShootHeld", target=typed, Held=h.get("HeldActor"))
    h.branch(pp.out(shot, "Used"))
    h.run(me + ":Release", Location=pp.out(shot, "From"), Rotation=h.pure("Actor:K2_GetActorRotation", target=h.get("HeldActor")), Returned=False)
    end = h.named("Utilities|FlowControl|Sequence")
    h.step(end, exec_out="then_0")
    pp.link(gone, pp.inp(end, "execute"))
    acted(h)
    return _rejoin(h, unused, missing)


def tick(ev, me):
    """In the hand's tick `ev` (a Sequence's own branch, so `ev` goes on): the dribble (right click / LT with the ball in the hand,
    not paused or in a menu) and the catch (the ball's CatchNow, the hand free for it)."""
    path = pp.class_path(CONTROL)
    seq = ev.named("Utilities|FlowControl|Sequence")
    ev.step(seq, exec_out="then_1")
    a = ev.fork(pp.out(seq, "then_0"), ev.y + 1100)
    a.branch(a.get("HomeReady"))
    typed, _ = _controller(a)
    pc = a.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    a.branch(a.pure("KismetSystemLibrary:IsValid", Object=pc))
    a.branch(a.op("BooleanAND", A=a.op("Not_PreBool", A=a.pure("GameplayStatics:IsGamePaused")),
                  B=a.op("Not_PreBool", A=a.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
    split = a.named("Utilities|FlowControl|Sequence")
    a.step(split, exec_out="then_1")
    # the dribble
    d = a.fork(pp.out(split, "then_0"), a.y + 300)
    d.branch(pad_input.key(d, pc, "RightMouseButton"))
    d.branch(d.op("BooleanAND", A=d.op("GreaterEqual_IntInt", A=d.get("Held"), B=0),
                  B=d.op("EqualEqual_ObjectObject", A=d.get("HeldActor"), B=d.get("Ball", path, typed))))
    bounce = d.run(path + ":DribbleHeld", target=typed, Held=d.get("HeldActor"))
    d.branch(pp.out(bounce, "Used"))
    d.run(me + ":Release", Location=pp.out(bounce, "From"), Rotation=d.pure("Actor:K2_GetActorRotation", target=d.get("HeldActor")), Returned=False)
    # the catch: the hand takes it as E would (TryTake also pockets a pocketable thing in the hand, as handBusy allows)
    a.branch(a.get("CatchNow", path, typed))
    a.branch(a.op("Not_PreBool", A=a.get("CueHeld")))
    a.branch(a.op("Not_PreBool", A=a.op("BooleanAND", A=a.op("GreaterEqual_IntInt", A=a.get("Held"), B=0),
                                        B=a.op("EqualEqual_ObjectObject", A=a.get("HeldActor"), B=a.get("Ball", path, typed)))))
    _take(a, me, typed)
    return ev
