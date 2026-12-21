"""#3026: the clubhouse's dances (floss, Gangnam Style) on the ordinary L_Lunden, seen on other players and from ourselves.

1. Two players arrive through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) with the launcher's `dn` rows 1
   and 2: BPC_LundenLook.StepDance's hand targets, hip sway and drop and foot lifts equal the web's formulas at its clock
   (src/avatar.js, checked against avatar-social.json `dance.samples` first), the hands reach their targets, and the drawn
   figure's hips sway and its feet lift. `dn` 0 eases everything back to nothing.
2. The booth: DANSA does nothing in silence; with a deck playing it dances the floss (DanceCode, the frame's nineteenth
   row `dn`, DANSA lit), a second use stops; G steps none, floss, Gangnam Style, none; walking DANCE.stepAway off stops;
   STOP stops; another dancer lights DANSA; the seconds on the floor reach `danceSeconds` and the day's points.
Run:  copy tools\\unreal-engine\\tests\\test_dance.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_dance
Writes Saved/Dance3026/result.json and pictures; logs LUNDEN_DANCE_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

D = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))["dance"]
DJ = json.loads((REPO / "tools/unreal-engine/dj-contract.json").read_text(encoding="utf-8"))
F, G = D["floss"], D["gangnam"]
MAP = "/Game/Lunden/Maps/L_Lunden"
C = lambda p: u.load_class(None, f"{p}.{p.rsplit('/', 1)[1]}_C")  # noqa: E731
PEER, NETWORK, PEERS = ("/Game/Lunden/Network/" + n for n in ("BP_LundenPeer", "BPC_LundenNetwork", "BPC_LundenNetworkPeers"))
SAVE, STATS = "/Game/Lunden/Save/BFL_LundenSave", "/Game/Lunden/Stats/BPC_LundenStats"
LOOK = "012340100177"
OUT = PROJECT / "Saved/Dance3026"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()

u.AutomationScheduler.set_latent_command_timeout(800)
u.EditorLoadingAndSavingUtils.load_map(MAP)
result, failures = {"checks": {}, "shots": {}}, []


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_DANCE {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def web(kind, t):
    """src/avatar.js: (sway, drop, [lift L, R], [hand L, hand R] from the hips as moved), m."""
    sx, sy = D["shoulder"]
    if kind == 1:
        ph = t * F["hz"] * math.tau
        sn, cs, bob = math.sin(ph), math.cos(ph), F["bob"] * (1 - math.cos(2 * ph)) / 2
        sway, dx = -sn * F["hipSway"], sn * F["armSide"]
        hands = []
        for side in (1, -1):
            dz = F["armFwd"] + side * F["armDepth"] * cs
            hands.append([side * sx + dx - sway, sy + bob - math.sqrt(max(.01, F["reach"] ** 2 - dx * dx - dz * dz)), dz])
        return sway, bob, [0, 0], hands
    ph = t * G["hz"] * math.pi
    beat, sec = abs(math.cos(ph)), t / G["section"]
    part, at = int(sec) % 4, (sec - int(sec)) * G["section"]
    e = min(1, max(0, min(at, G["section"] - at) / G["blend"]))
    w = e * e * (3 - 2 * e) if part % 2 else 0
    lasso, lph = (1 if part == 1 else -1 if part == 3 else 0), t * G["lassoHz"] * math.tau
    hands = []
    for side in (1, -1):
        a = [-side * G["cross"], sy + G["reinsY"] - G["pump"] * beat, G["reinsZ"]]
        if side == lasso:
            b = [side * G["lassoX"] + G["lassoR"] * math.cos(lph), sy + G["lassoY"], .02 + G["lassoR"] * math.sin(lph)]
            a = [p + (q - p) * w for p, q in zip(a, b)]
        hands.append(a)
    return 0, G["squat"] + G["bounce"] * beat, [G["lift"] * max(0, s * math.sin(ph)) for s in (1, -1)], hands


def apart(a, b):
    return max(abs(p - q) for p, q in zip(a, b))


for name, kind in (("floss", 1), ("gangnam", 2)):
    for s in D["samples"][name]:
        sway, drop, lift, hands = web(kind, s["t"])
        off = max(abs(sway - s["sway"]), abs(drop - s["drop"]), apart(lift, s["lift"]), *(apart(a, b) for a, b in zip(hands, s["hands"])))
        check(f"formula_{name}_{s['t']}", off < 2e-5, f"{off:.7f} m")


def wait_for(action, reason, timeout=40.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        for old in OUT.glob("*.png"):
            old.unlink()
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 90.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn", 90.0)
        control = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(C(p)) for p in (NETWORK, PEERS))
        clock = lambda: u.GameplayStatics.get_time_seconds(game)  # noqa: E731

        def seconds(n):
            end = clock() + n
            yield from wait_for(lambda: clock() >= end, "PIE stopped advancing", n * 12 + 60)

        def shot(name):
            if RHI:
                path = OUT / (name + ".png")
                u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', control)
                yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
                result["shots"][name] = path.name

        booth = (yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(game, "dj:booth"), "No DJ booth"))[0]
        store = u.get_default_object(C(SAVE))
        store.call_method("SetLookCode", (LOOK, game))
        origin = booth.get_editor_property("Origin")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        floor_z = 20.0
        stand = u.Vector(origin.x - 90, origin.y + 330, floor_z)  # the disco floor south of the booth
        pawn.set_actor_location(stand + u.Vector(0, 0, half + 4), False, True)
        control.set_control_rotation(u.Rotator(yaw=-90, pitch=-8))
        yield from seconds(2.0)
        feet = pawn.get_nav_agent_location()
        result["feet"] = [round(v, 1) for v in (feet.x, feet.y, feet.z)]

        # 1. two dancing players in front of us, facing us
        network.call_method("RefreshProfile")
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        spots = {"p-floss": (feet + u.Vector(15, -210, 0), 1), "p-gang": (feet + u.Vector(130, -210, 0), 2)}

        def packet(dances):
            rows = ["1\tself"]
            for pid, (at, _) in spots.items():
                f = list(frame)
                f[2:7] = [LOOK, *(f"{v:.2f}" for v in (at.x, at.y, at.z)), "90.00"]
                f[7:11] = ["0", "0", "0", "0"]
                rows.append("\t".join([pid, pid, *f[2:9], "0", *f[9:11]]))
            return "\n".join(rows + [f"dn\t{pid}\t{k}" for pid, k in dances.items()])

        receiver.call_method("ApplyPeers", (packet({p: 0 for p in spots}),))
        figures = yield from wait_for(lambda: (lambda d: d if len(d) == 2 else None)(
            {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, C(PEER))}), "No players")
        avatars = {p: a.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor") for p, a in figures.items()}
        yield from wait_for(lambda: all(a and a.get_editor_property("LookCode") == LOOK for a in avatars.values()), "Looks not applied")
        yield from seconds(1.5)
        look = {p: next(c for c in a.get_components_by_class(u.ActorComponent) if c.get_name() == "Look") for p, a in avatars.items()}
        bone = lambda p, b: look[p].get_editor_property("Figure").get_socket_transform(  # noqa: E731
            b, u.RelativeTransformSpace.RTS_COMPONENT).translation
        rest = {p: {b: bone(p, b) for b in ("hips", "footL", "footR")} for p in spots}
        shoulder_y = D["shoulder"][1] / .98
        receiver.call_method("ApplyPeers", (packet({p: k for p, (_, k) in spots.items()}),))
        yield from seconds(1.6)
        worst = {p: {"target": 0.0, "rig": 0.0} for p in spots}
        seen = {p: {"x": [], "z": [], "footL": [], "footR": []} for p in spots}
        shots = {"p-floss": [], "p-gang": []}
        next_shot, begun = clock(), clock()
        # (the drawn arm follows its target some frames late, as every gesture's; the swing covers 24 cm in a 20 fps frame:
        # the worst distance over the whole dance for each fixed lag, and the best lag of them)
        before, late = {p: {} for p in spots}, {p: [0.0] * 4 for p in spots}
        while clock() < begun + 8.0:
            for p, (_, kind) in spots.items():
                L, av = look[p], avatars[p]
                t = L.get_editor_property("DanceClock")
                amt = L.get_editor_property("DanceFloss" if kind == 1 else "DanceGang")
                sway, drop, lift, hands = web(kind, t)
                off = [av.get_editor_property("DanceSway") - sway * 100 * amt, (L.get_editor_property("DanceDrop") - drop * amt) * 100,
                       *(av.get_editor_property("DanceFoot" + k).z - lift[i] * 100 * amt for i, k in enumerate("LR"))]
                worst[p]["rig"] = max(worst[p]["rig"], *(abs(v) for v in off))
                # the two targets' difference is free of where the hips were read
                a, b = L.get_editor_property("HandLTarget"), L.get_editor_property("HandRTarget")
                gap = [(hands[0][i] - hands[1][i]) * 100 for i in range(3)]
                worst[p]["target"] = max(worst[p]["target"], apart((a.x - b.x, a.z - b.z, a.y - b.y), gap))
                for key, target in (("handL", a), ("handR", b)):
                    drawn = bone(p, key)
                    past = before[p].setdefault(key, [])
                    past.insert(0, u.Vector(target.x, target.y, target.z))
                    if len(past) > 4:
                        past.pop()
                        for lag, goal in enumerate(past):
                            late[p][lag] = max(late[p][lag], (drawn - goal).length())
                hips = bone(p, "hips") - rest[p]["hips"]
                seen[p]["x"].append(hips.x)
                seen[p]["z"].append(hips.z)
                for k in ("footL", "footR"):
                    seen[p][k].append(bone(p, k).z - rest[p][k].z)
            if clock() >= next_shot and len(result["shots"]) < 8:
                result.setdefault("shotClocks", []).append([round(look[p].get_editor_property("DanceClock"), 3) for p in spots])
                yield from shot(f"dance-{len(result['shots'])}")
                next_shot = clock() + .85
                before = {p: {} for p in spots}  # (a picture takes frames of its own: compare within unbroken runs)
            yield
        spread = {p: {k: [round(min(v), 2), round(max(v), 2)] for k, v in s.items()} for p, s in seen.items()}
        result["worstCm"], result["spreadCm"], result["frames"] = worst, spread, len(seen["p-floss"]["x"])
        for p in spots:
            worst[p]["reach"], worst[p]["lag"] = min((v, i) for i, v in enumerate(late[p]))
            worst[p]["byLag"] = [round(v, 1) for v in late[p]]
            check("pose_" + p, worst[p]["rig"] < .3 and worst[p]["target"] < .3, json.dumps(worst[p]))
            check("hands_reach_" + p, worst[p]["lag"] == 1 and worst[p]["reach"] < 9, json.dumps(worst[p]))
        s = spread["p-floss"]
        check("floss_hips_sway", -8.5 < s["x"][0] < -5 and 5 < s["x"][1] < 8.5 and max(s["footL"][1], s["footR"][1]) < 2.5, json.dumps(s))
        s = spread["p-gang"]
        check("gangnam_bounce_and_steps", -13 < s["z"][0] < -8 and s["footL"][1] > 6 and s["footR"][1] > 6 and max(map(abs, s["x"])) < 2.5, json.dumps(s))
        check("dancers_counted", receiver.get_editor_property("Dancers") == 2, str(receiver.get_editor_property("Dancers")))
        lit = lambda: bool(booth.get_editor_property("DanceLit"))  # noqa: E731
        dark = lit()
        receiver.call_method("ApplyPeers", (packet({p: 0 for p in spots}),))
        yield from seconds(2.5)
        ended = {p: [round(v, 4) for v in (look[p].get_editor_property("DanceAmt"), avatars[p].get_editor_property("DanceSway"),
                                            avatars[p].get_editor_property("KissDrop"), look[p].get_editor_property("GestureLeanDeg"),
                                            look[p].get_editor_property("HandLAlpha"), look[p].get_editor_property("HandRAlpha"))] for p in spots}
        check("dance_ends", all(max(map(abs, v)) < 1e-3 for v in ended.values()) and receiver.get_editor_property("Dancers") == 0, json.dumps(ended))

        # 2. the booth and G
        ids = [str(x) for x in booth.get_editor_property("CtlId")]
        use = lambda name: booth.call_method("Use", (ids.index(name), origin))  # noqa: E731
        kind = lambda: int(booth.get_editor_property("DanceKind"))  # noqa: E731
        code = lambda: int(network.get_editor_property("DanceCode"))  # noqa: E731
        use("dance")
        yield from seconds(.3)
        check("silent_no_dance", kind() == 0 and not lit() and not dark, f"{kind()} {lit()} {dark}")
        use("play0")
        yield from seconds(.5)
        receiver.call_method("ApplyPeers", (packet({"p-floss": 1, "p-gang": 0}),))
        yield from seconds(.3)
        check("others_light_dansa", lit() and kind() == 0, f"lit={lit()} kind={kind()}")
        receiver.call_method("ApplyPeers", (packet({p: 0 for p in spots}),))
        yield from seconds(.3)
        check("dansa_dark_again", not lit())
        use("dance")
        yield from seconds(.3)
        sent = network.call_method("LocalFrame").split("\n")
        check("dansa_floss", kind() == 1 and code() == 1 and lit() and len(sent) == 19 and sent[16:] == ["", "", "1"], f"{kind()} {code()} {sent[11:]}")
        use("dance")
        yield from seconds(.3)
        sent = network.call_method("LocalFrame").split("\n")
        check("dansa_stops", kind() == 0 and code() == 0 and not lit() and len(sent) == 16, f"{kind()} {code()} {len(sent)}")
        steps, keys, g_key = [], [], u.Key()
        g_key.set_editor_property("key_name", "G")
        result["keys"] = keys
        for _ in range(3):
            u.SystemLibrary.execute_console_command(game, "Input.+key G 1", control)
            for _ in range(4):
                yield from seconds(.04)
                keys.append([bool(control.was_input_key_just_pressed(g_key)), bool(control.is_input_key_down(g_key)),
                             bool(booth.get_editor_property("DanceOffered")), kind()])
            u.SystemLibrary.execute_console_command(game, "Input.-key G", control)
            yield from seconds(.3)
            steps.append([kind(), code()])
        check("g_steps", steps == [[1, 1], [2, 2], [0, 0]], str(steps))
        counters = lambda: {str(k): int(v) for k, v in control.get_component_by_class(C(STATS)).call_method("LoadStats").get_editor_property("Counters").items()}  # noqa: E731
        before = counters()
        use("dance")
        begun = clock()
        yield from seconds(12.4)
        kept = kind()
        pawn.set_actor_location(pawn.get_actor_location() + u.Vector(60, 0, 0), False, True)
        danced = clock() - begun
        yield from seconds(.4)
        after = counters()
        gained = {k: after.get(k, 0) - before.get(k, 0) for k in ("danceSeconds", "credited.danceSeconds")}
        check("walking_off_stops", kept == 1 and kind() == 0, f"{kept} {kind()}")
        check("seconds_counted", gained["danceSeconds"] == gained["credited.danceSeconds"] and abs(gained["danceSeconds"] - danced) < 1.2,
              json.dumps({"danced": round(danced, 2), **gained}))
        use("dance")
        yield from seconds(.3)
        going = kind()
        use("stop")
        yield from seconds(.4)
        check("stop_ends_dance", going == 1 and kind() == 0, f"{going} {kind()}")
        if failures:
            raise RuntimeError("; ".join(failures)[:1800])
        u.log("LUNDEN_DANCE_TEST_OK " + json.dumps({"worst": worst, "spread": spread}))
    finally:
        (OUT / "result.json").write_text(json.dumps({**result, "failures": failures}, indent=1), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
