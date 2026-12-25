"""#2348: in the shooter's own client, the figure we hit flinches away from us, a head hit's flinch when the room says
so (src/combat.js `hit` -> src/avatarhit.js flinchGhost).

BP_LundenNerf.OnHit (nerf_shared.py) finds the hit figure and calls BP_LundenPeer.ShowShotHit with the room's head hit,
our camera's place (Unreal x, y cm), the lives the room left it and whether it was its last. The kick is peer_knock.py's
(kick_amps / push_kick on the figure's "Kick" springs), the head hit's when `Head` (the head turns first, the torso a
little and `lag` s late) and otherwise the body hit's.

The room publishes the target's lowered lives before it tells us of the hit (cloudflare/players.js publishState, then
`hit`), so the onlookers' path (peer_knock.py ShowLives, the launcher's `lv` row) has usually kicked the figure a moment
before. The web then drops the hit's flinch (AVATAR_KNOCK.dedupe); here the hit's own kick replaces that newest kick
instead when it came within `dedupe` s and was not this function's own, so the shooter sees one flinch, from where we
stand and the head hit's when it was one. A lethal hit (`Last`) notes ShotLastAt, so the knockout that follows (the
teleport, a round trip later) gives no second kick (peer_knock.py ShowLives). When the hit comes first, the lives it carries are written to the figure's
`Lives`, so the `lv` drop that follows is no second flinch (a last life is left to the `lv` rows: the room resets it to
the maximum and the knockout reads that rise). ShowShotHit always grimaces (combat.js `hit`: avatarface.js flinch, even
when flinchGhost drops the kick); the onlookers' lv drop does not.
"""
import json
from pathlib import Path

import player_parts as pp
import peer_knock

FUNCTIONS = ("ShowShotHit",)
VARIABLES = {"ShotKickAt": pp.REAL}
A = "KismetArrayLibrary:"


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(peer_knock.spec(), sort_keys=True).encode()


def install(bp, rig, rig_path, look_path, child_actor):
    """ShowShotHit(Head, FromX, FromY, Lives, Last). After peer_knock.install (its Kick arrays, HitAt..HitS)."""
    pp.variables(bp, VARIABLES)
    data = peer_knock.spec()
    H, dedupe = data["hit"], data["knock"]["dedupe"]
    g, p = pp.function(bp, "ShowShotHit", [("Head", pp.BOOL), ("FromX", pp.REAL), ("FromY", pp.REAL), ("Lives", pp.INT),
                                           ("Last", pp.BOOL)])
    m = peer_knock.Maths(g)
    # a lethal hit: the knockout after it kicks no more (peer_knock.py KnockShot)
    g.set("ShotLastAt", m.pick(p["Last"], g.pure("KismetSystemLibrary:GetGameTimeInSeconds"), g.get("ShotLastAt")))
    # the hit's lives, so the lv drop that follows is no second flinch (not a last life: the knockout reads the reset)
    g.set("Lives", g.op("SelectInt", A=g.get("Lives"), B=p["Lives"], bPickA=p["Last"]))
    if rig and look_path:  # the one hit grimaces (#2031), replaced kick or new
        g.run(pp.class_path(look_path) + ":TriggerFlinch", g.get("Look", pp.class_path(rig_path), child_actor(g, rig)))
    # hitDir from us to where it stands now, in its frame (f > 0: from the front, s > 0: pushes it to its left)
    g.set("HitAt", g.pure("Actor:K2_GetActorLocation"))
    g.set("HitTurn", g.pure("Actor:K2_GetActorRotation"))
    at = g.get("HitAt")
    away = g.op("MakeVector", X=m.sub(m.part(at, "X"), p["FromX"]), Y=m.sub(m.part(at, "Y"), p["FromY"]), Z=0.0)
    forward = lambda: g.op("GetForwardVector", InRot=g.get("HitTurn"))  # noqa: E731
    right = lambda: g.op("GetRightVector", InRot=g.get("HitTurn"))  # noqa: E731
    g.set("HitDir", g.op("Normal", A=away, Tolerance=0.0001))
    g.set("HitF", m.mul(g.op("Dot_VectorVector", A=g.get("HitDir"), B=forward()), -1.0))
    g.set("HitS", m.mul(g.op("Dot_VectorVector", A=g.get("HitDir"), B=right()), -1.0))
    # the newest kick, when the lives' drop gave it within `dedupe` s (not this function's own): replace it
    count = lambda: g.pure(A + "Array_Length", TargetArray=g.get("KickAt"))  # noqa: E731
    newest = lambda: g.item(g.get("KickAt"), g.op("Subtract_IntInt", A=count(), B=1))  # noqa: E731
    recent = m.both(g.op("Greater_IntInt", A=count(), B=0),
                    m.both(m.lt(m.sub(g.pure("GameplayStatics:GetTimeSeconds"), newest()), dedupe),
                           g.op("NotEqual_DoubleDouble", A=newest(), B=g.get("ShotKickAt"))))
    fresh = g.branch(recent)
    last = g.op("Subtract_IntInt", A=count(), B=1)
    torso, head = peer_knock.kick_amps(g, m, lambda: g.get("HitF"), lambda: g.get("HitS"), p["Head"], H)
    g.run(A + "Array_Set", TargetArray=g.get("KickTorso"), Index=last, Item=torso, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("KickHead"), Index=last, Item=head, bSizeToFit=False)
    g.run(A + "Array_Set", TargetArray=g.get("KickHeadHit"), Index=last, Item=p["Head"], bSizeToFit=False)
    # otherwise a new kick of its own
    k = g.fork(fresh, g.y + 600)
    k.set("ShotKickAt", k.pure("GameplayStatics:GetTimeSeconds"))
    km = peer_knock.Maths(k)
    torso, head = peer_knock.kick_amps(k, km, lambda: k.get("HitF"), lambda: k.get("HitS"), p["Head"], H)
    peer_knock.push_kick(k, "Kick", torso, head, p["Head"], H)


def defaults(cdo):
    cdo.set_editor_property("ShotKickAt", -100.0)
