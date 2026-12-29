"""#2670: the look menu's choices (WBP_LundenLookMenu, BPC_LundenLook.SetChoice) and one look code on every figure.

1. SetChoice on a fresh BPC_LundenLook gives avatar-looks.json `choiceSamples` exactly (each edit checked in Node against
   the web customizer's own setter and encoder, avatar-looks.mjs), and ChoiceValue reads every chosen value back.
2. Play (PIE on L_Lunden, save slot set aside by save_isolation): the Utseende menu opens through the UI's own
   OpenExtension; from the samples' "everything at once" code, every one of the 51 choices is stepped with the menu's
   own face list or PartNext and ValueNext (what the › buttons call) to the sample's value. After each choice the player's figure wears exactly
   the web-checked code of that step, and the save holds it. StepPart wraps round the list. #2348: the final look's jacket
   (worn by the weather) is on the mirror figure while the menu is open, indoors too, and off takeOffDelay s after Klar.
3. The final code on every figure: the own first-person body (BP_LundenMirror.FirstPersonRest), the mirror's figure,
   the presence frame (BPC_LundenNetwork.LocalFrame) and a synthetic peer through the stock receiver (ApplyPeers):
   the same code, the same pieces (also as avatar-parts.json's rules pick them), colours and scale.
4. The beard piece (#2348's "Invalid Lod 0" warning): the beard-and-moustache look on the mirror figure; the piece's
   LODs, vertices and render state are recorded and the warning lines counted.
With an RHI it saves pictures to Saved/AvatarChoices2670 (the hall mirror itself is black in hidden PIE, #2948: the
menu is captured from the game viewport and the beard preview is captured beside the peer).
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation
import viewport_capture
from png_export import export_png

MAP = "/Game/Lunden/Maps/L_Lunden"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
MENU = "/Game/Lunden/Avatar/Looks/WBP_LundenLookMenu.WBP_LundenLookMenu_C"
COMPONENT = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
BEARD = "/Game/Lunden/Avatar/Looks/Pieces/SKM_LundenLookPiece_013"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = PROJECT / "Saved/AvatarChoices2670"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
LOOKS = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))
PARTS = json.loads((TOOLS / "avatar-parts.json").read_text(encoding="utf-8"))
LIFE = json.loads((TOOLS / "avatar-life.json").read_text(encoding="utf-8"))  # #2348: outerwear
REGIONS = ("Skin", "Top", "Pants", "Hair", "Shoes", "Lips", "Iris", "Beard", "Brow", "Leather")


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def wait_for(action, reason, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        outcome = action()
        if outcome:
            return outcome
        yield
    raise RuntimeError(reason)


def wait(game, seconds):
    finish = u.GameplayStatics.get_time_seconds(game) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(game) >= finish, "PIE stopped advancing", timeout=90)


def look_of(avatar):
    return avatar.get_editor_property("Look")


def state(avatar):
    """What a figure shows: its code, the pieces with a mesh, the region colours and the scale."""
    look = look_of(avatar)
    comps = [look.get_editor_property("Figure")] + [c for c in look.get_editor_property("PieceComps")
                                                    if c.get_editor_property("skeletal_mesh_asset")]
    colours = {r: [round(v, 4) for v in (c.r, c.g, c.b)] for r in REGIONS for c in [look.get_editor_property("Colour" + r)]}
    s = look.get_editor_property("FigureScale")
    head = look.get_editor_property("PortraitMesh")
    require(head and head.get_skeletal_mesh_asset().get_name() == PARTS["portrait"]["name"], "Missing player portrait")
    materials = [head.get_material(i) for i in range(2)]
    require([m.get_base_material().get_name() if m else None for m in materials] ==
            ["M_AvatarPortraitSkin", "M_AvatarPortraitEyes"], "Portrait material fallback")
    face = {k: [round(v, 4) for v in (c.r, c.g, c.b, c.a)] for k in ("Tile", "Skin", "Lips", "Iris")
            for c in [materials[int(k == "Iris")].get_vector_parameter_value(k)]}
    face["preset"] = look.get_editor_property("Face")
    return {"code": look.get_editor_property("LookCode"), "portrait": face,
            "pieces": sorted(c.get_editor_property("skeletal_mesh_asset").get_name() for c in comps),
            "colours": colours, "scale": [round(s.x, 4), round(s.z, 4), round(look.get_editor_property("HeadScale"), 4)]}


def rule_pieces(look):
    """avatar-parts.json's rules for the look the component holds (as avatar-looks.mjs / the web builder pick them)."""
    field = lambda n: look.call_method("LookField", (n,))  # noqa: E731
    values = {a: field(a) for a in list(PARTS["axes"]) + list(PARTS["shown"])}
    for a, allowed in list(PARTS["ranges"].items()) + list(PARTS["shown"].items()):
        if values[a] not in allowed:
            values[a] = 0
    cut, facial = values["beardCut"], values["facial"]
    values["beardCut"] = 1 if cut == 1 and facial == 0 else 2 if cut == 2 and facial in (1, 3) else 0
    shown = [PARTS["core"]]
    for p in PARTS["pieces"]:
        if p["name"] != PARTS["core"] and any(all(values[a] in v for a, v in box.items()) for box in p["any"]):
            shown.append(p["name"])
    return sorted(shown)


def floor_beside(game, pawn, around):
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    level = pawn.get_actor_location().z - half
    for r in (110, 140, 160, 90):
        for a in range(0, 360, 30):
            above = around + u.Vector(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0)
            above.z = level + 60
            hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 120),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            hit = hit.to_tuple() if hit else None
            if hit and hit[0] and abs(hit[5].z - level) < 10:
                return hit[5]
    raise RuntimeError("No floor beside the player for the peer")


def peer_row(frame, feet, yaw):
    f = list(frame)
    f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    f[6] = f"{yaw:.2f}"
    return "1\tself\n" + "\t".join(["other", "Olofprov", *f[2:9], "0", *f[9:]])


def menu_picture(game, controller):
    target = OUT / "look-menu.png"
    target.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(game, f'shot showui filename="{target.as_posix()}" -nosuffix', controller)
    yield from wait_for(lambda: target.is_file() and target.stat().st_size > 32, "No look-menu PNG")
    viewport_capture.verify(target, None)


def external_picture(game, view, eye, aim, name, fov=40, size=(960, 600)):
    capture = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(game, size[0], size[1], u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                   "capture_every_frame": False, "capture_on_movement": False,
                                   "always_persist_rendering_state": True, "fov_angle": fov})
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, aim), False, True)
    (OUT / (name + ".png")).unlink(missing_ok=True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        capture.capture_scene()
        yield
    export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, size[0], size[1])


def mesh_info(path):
    mesh = u.load_asset(path)
    sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lods = sub.get_lod_count(mesh)
    return {"mesh": mesh.get_name(), "lods": lods, "verts": [sub.get_num_verts(mesh, i) for i in range(lods)],
            "sections": [sub.get_num_sections(mesh, i) for i in range(lods)] if hasattr(sub, "get_num_sections") else None,
            "minLod": str(mesh.get_editor_property("min_lod")), "bounds": str(mesh.get_bounds().box_extent)}


u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    require(u.EditorLoadingAndSavingUtils.load_map(MAP), "The normal player map could not load")
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.set_editor_property("tags", ["test:2670-camera"])
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "choices": len(LOOKS["choices"])}
    samples = LOOKS["choiceSamples"]
    try:
        # 1. The component's edit against the web-checked samples
        holder = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.Actor, u.Vector())
        scratch = u.new_object(u.load_class(None, COMPONENT), outer=holder)
        wrong = []
        for s in samples:
            got = scratch.call_method("SetChoice", (s["code"], s["choice"], s["value"]))
            back = scratch.call_method("ChoiceValue", (s["choice"],))
            if got != s["result"] or back != s["value"]:
                wrong.append({"choice": s["choice"], "value": s["value"], "got": got, "want": s["result"], "readBack": back})
        bad = scratch.call_method("SetChoice", ("abc", "hat", 1))
        final = samples[-1]["result"]
        beard_code = scratch.call_method("SetChoice", (final, "facial", 3))
        holder.destroy_actor()
        result["setChoice"] = {"samples": len(samples), "wrong": wrong, "invalidCode": bad}
        u.log("LUNDEN_CHOICES_SET " + json.dumps(result["setChoice"]))
        require(not wrong and bad == "", f"SetChoice differs from the web for {len(wrong)} samples: {wrong[:3]}")

        beard_info = mesh_info(BEARD)
        beard_info["reference"] = mesh_info("/Game/Lunden/Avatar/Looks/Pieces/SKM_LundenLookPiece_012")
        # 2. Play: the menu's own buttons over every choice
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        controller = pawn.get_controller()
        network, receiver = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS))
        require(network and receiver, "The authored player lacks the production network components")
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The stock mirror did not stream")
        mirrored = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "Mirror did not create its avatar")
        if RHI:
            sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                       "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky.call_method("UpdateSky")
        v = LOOKS["mirror"]["view"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(0, 0, half + 3), False, True)
        controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=-5))
        yield from wait(game, .8)

        ui = [c for c in controller.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C"]
        require(len(ui) == 1, "No BPC_LundenUI on the player controller")
        ui[0].get_editor_property("Menu").call_method("OpenExtension", (u.load_class(None, MENU),))
        menu = yield from wait_for(lambda: next((w for w in u.ObjectIterator(u.load_class(None, MENU))
                                                 if not w.get_name().startswith("Default__") and w.get_world() == game), None),
                                   "The Utseende button did not open the look menu")
        look = look_of(mirrored)
        store = u.get_default_object(u.load_class(None, SAVE))
        menu.get_editor_property("CodeBox").set_text(samples[0]["code"])
        require(menu.call_method("Apply") and look.get_editor_property("LookCode") == samples[0]["code"], "The start code was not applied")
        keys = menu.get_editor_property("ChoiceKeys")
        require(list(keys) == [c["key"] for c in LOOKS["choices"] if c["key"] != "face"], f"The menu's choices are not avatar-looks.json's: {list(keys)}")
        steps, texts = [], []
        for i, s in enumerate(samples):
            if s["choice"] == "face":
                button = menu.get_editor_property("BtnFace" + str(s["value"]))
                button.get_editor_property("on_clicked").broadcast()
                clicks = 1
                part, value = "Ansikte", str(button.get_content().get_text())
            else:
                index = list(keys).index(s["choice"])
                for _ in range(index - menu.get_editor_property("Choice")):
                    menu.call_method("PartNext")
                require(menu.get_editor_property("Choice") == index, f"PartNext did not reach choice {index}")
                count = len(LOOKS["choices"][i]["values"])
                clicks = 0
                while look.call_method("ChoiceValue", (s["choice"],)) != s["value"] and clicks <= count + 1:
                    menu.call_method("ValueNext")
                    clicks += 1
                part, value = (str(menu.get_editor_property(n).get_content().get_text()) for n in ("BtnPartText", "BtnValueText"))
            code = look.get_editor_property("LookCode")
            texts.append(f"{part}: {value}")
            steps.append({"choice": s["choice"], "value": s["value"], "clicks": clicks, "code": code, "want": s["result"], "label": value})
            require(code == s["result"], f"After {s['choice']} = {s['value']} ({clicks} clicks) the figure wears {code}, the web {s['result']}")
        result["menuSteps"] = steps
        result["menuTexts"] = texts
        u.log("LUNDEN_CHOICES_MENU " + json.dumps({"steps": len(steps), "clicks": sum(x["clicks"] for x in steps), "texts": texts}))
        menu.call_method("PartNext")
        require(menu.get_editor_property("Choice") == 0, "StepPart does not wrap round")
        menu.call_method("ValuePrev")
        menu.call_method("ValueNext")
        require(look.get_editor_property("LookCode") == final, "ValuePrev then ValueNext did not come back")
        saved = store.call_method("GetLookCode", (game,))
        result["saved"] = str(saved)
        require(final in str(saved), f"The save does not hold the chosen code: {saved}")
        if RHI:
            yield from menu_picture(game, controller)
        # #2348: the final look has a jacket worn by the weather (outerMode 0): indoors, the open menu shows it on the mirror
        # figure all the same (src/main.js Ghost.outerPreview); closed, it comes off after takeOffDelay s indoors
        yield from wait(game, .3)
        outer = {"menuOpen": bool(look.get_editor_property("OuterWorn"))}
        menu.call_method("Done")
        yield from wait(game, .3)
        outer["justClosed"] = bool(look.get_editor_property("OuterWorn"))
        yield from wait(game, LIFE["outer"]["takeOffDelay"] + .5)
        outer["afterDelay"] = bool(look.get_editor_property("OuterWorn"))
        result["outerPreview"] = outer
        u.log("LUNDEN_CHOICES_OUTER " + json.dumps(outer))
        require(outer == {"menuOpen": True, "justClosed": True, "afterDelay": False},
                f"The open menu does not show the outer layer on the mirror figure as the web: {outer}")

        # 3. The same code on the own body, the mirror figure, the presence frame and a peer
        yield from wait(game, .6)
        first = yield from wait_for(lambda: mirror.get_editor_property("FirstPersonRest"), "No first-person body")
        bridge = OUT / "bridge"
        bridge.mkdir(exist_ok=True)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        require(len(frame) > 9 and frame[2] == final, f"The presence frame does not carry the chosen code: {frame}")
        origin = floor_beside(game, pawn, pawn.get_nav_agent_location())
        receiver.call_method("ApplyPeers", (peer_row(frame, origin, v["unrealYaw"] + 180),))
        remote = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, PEER))), None),
                                     "The stock peer receiver did not spawn a figure")
        peer = remote.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
        yield from wait(game, .8)
        # #3421: a peer called Olofprov chose an ordinary face. The name alone cannot force a portrait.
        head = look_of(peer).get_editor_property("PortraitMesh").get_skeletal_mesh_asset()
        require("s9" not in final and head.get_name() == "SKM_LundenAvatarPortrait", "Olofprov lost the selected face")
        bodies = {"ownBody": state(first), "mirror": state(mirrored), "peer": state(peer)}
        bodies["rules"] = rule_pieces(look)
        result["final"] = {"code": final, "frameCode": frame[2], **bodies}
        u.log("LUNDEN_CHOICES_BODIES " + json.dumps(result["final"]))
        for name in ("ownBody", "peer"):
            require(bodies[name] == bodies["mirror"], f"The {name} differs from the mirror figure: {bodies[name]} vs {bodies['mirror']}")
        require(bodies["mirror"]["code"] == final and bodies["mirror"]["pieces"] == bodies["rules"],
                f"The mirror figure's pieces are not the rules' {bodies['rules']}")

        # 4. The beard piece: beard and moustache on the mirror figure, the warning counted from the log
        require(look.call_method("ApplyLook", (beard_code,)), "The beard look was not applied")
        yield from wait(game, .5)
        beard = state(mirrored)
        shown = [c for c in look.get_editor_property("PieceComps") if c.get_editor_property("skeletal_mesh_asset")
                 and c.get_editor_property("skeletal_mesh_asset").get_name() == "SKM_LundenLookPiece_013"]
        beard_info["componentVisible"] = bool(shown and shown[0].is_visible())
        result["beard"] = {"code": beard_code, "pieces": beard["pieces"], "mesh": beard_info}
        u.log("LUNDEN_CHOICES_BEARD " + json.dumps(result["beard"], default=str))
        require("SKM_LundenLookPiece_013" in beard["pieces"] and beard_info["componentVisible"],
                "The beard-and-moustache look lacks its visible beard piece")
        if RHI:
            peer_look = look_of(peer)
            require(peer_look.call_method("ApplyLook", (beard_code,)), "No beard preview on the peer")
            yield from wait(game, .5)
            head = peer_look.get_editor_property("Figure").get_socket_location("head")
            facing = peer.get_actor_forward_vector()
            yield from external_picture(game, view, head + facing * 45 + u.Vector(0, 0, 3), head, "beard", fov=40, size=(600, 600))
        u.log("LUNDEN_CHOICES_PIE_OK " + json.dumps({k: result[k] for k in ("choices", "setChoice")}))
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(original, EDITOR)
