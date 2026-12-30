"""#3445 Normal PIE bridge. Pass -LundenPlayersBridge=<private directory> with a peer-overlap-3445-fixture marker."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/PeerOverlap3445"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(170)


@u.AutomationScheduler.add_latent_command
def peer_overlap():
    args = u.SystemLibrary.get_command_line()
    path = u.SystemLibrary.parse_param_value(args, "-LundenPlayersBridge=")
    for encoded, decoded in (("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")):
        path = (path or "").replace(encoded, decoded)
    if not path or not (Path(path) / "peer-overlap-3445-fixture").is_file():
        raise RuntimeError("Use a private bridge directory with the peer-overlap-3445-fixture marker")
    filename = Path(path) / "peers.csv"
    live = (Path(path) / "peer-overlap-3445-fixture").read_text().strip() == "live"
    if not live:
        filename.unlink(missing_ok=True)
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("The normal composed world is required")
    peer_class = u.load_class(None, PEER)
    RESULTS.mkdir(parents=True, exist_ok=True)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 150
    report = {"live": live, "map": MAP, "engine": u.SystemLibrary.get_engine_version(), "shots": {}, "positions": {}}

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {report}")
        yield

    def frames(count):
        for _ in range(count):
            yield from wait("letting the game run")

    def write(packet):
        # PresencePacket.Write: the stock StringTable CSV escapes; tabs and line breaks as \t and \n.
        text = packet.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t").replace('"', '""')
        tmp = filename.with_suffix(".tmp")
        tmp.write_text(f'Key,SourceString\n"Packet","{text}"\n', encoding="utf-8-sig")
        tmp.replace(filename)

    def figures():
        return u.GameplayStatics.get_all_actors_of_class(game, peer_class)

    def settle():
        # Let both interpolation and temporal anti-aliasing settle.
        until_at = time.monotonic() + 2.0
        yield from frames(30)
        while time.monotonic() < until_at:
            yield from wait("letting the camera settle")

    def photo(name):
        if "-nullrhi" in args.lower():
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(game, f'shot showui filename="{target.as_posix()}" -nosuffix', player)
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        report["shots"][name] = viewport_capture.verify(target, None)

    try:
        LEVELS.editor_request_begin_play()
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and pawn.get_controller():
                break
            yield from wait("starting the normal game")
        player = pawn.get_controller()
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026,
                                   "Month": 6, "Day": 15, "Hour": 14.0, "Rain": 0.0, "Snow": 0.0})
        sky.call_method("UpdateSky")
        u.SystemLibrary.execute_console_command(game, "DisableAllScreenMessages", player)
        yield from settle()

        half = pawn.get_component_by_class(u.CapsuleComponent).get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(287.5, -1193.3, pawn.get_actor_location().z), False, True)
        player.set_control_rotation(u.Rotator(yaw=90, pitch=0, roll=0))
        yield from settle()
        feet = pawn.get_actor_location() - u.Vector(0, 0, half)
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)

        def xyz(v):
            return [round(f, 2) for f in (v.x, v.y, v.z)]

        peer = None
        report["feet"] = xyz(feet)
        for stage, y in (("join", -1200), ("apart", -953.3), ("return", -1200), ("above", -1200)):
            z = feet.z + (115 if stage == "above" else 0)
            yaw = 270 if stage == "apart" else 90
            if live:
                # The web peer owns its state. Exchange only phase markers with the browser test.
                (Path(path) / (stage + ".request")).touch()
                while not (Path(path) / (stage + ".ready")).exists():
                    yield from wait("waiting for the browser at " + stage)
            else:
                write("1\tself\n" + "\t".join(map(str, ("bo", "Bo", "", 288, y, z, yaw, 0, 0, 0, 0, 0))))
            while not figures() or abs(figures()[0].get_actor_location().y - y) > 1 or abs(figures()[0].get_actor_location().z - z) > 6:
                yield from wait("receiving Bo at " + stage)
            yield from settle()
            bo, = figures()
            assert bo.get_editor_property("DisplayName") == "Bo"
            assert peer is None or peer == bo
            peer = bo
            child = bo.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
            pick, = [c for c in bo.get_components_by_class(u.BoxComponent) if c.get_name() == "Pick"]
            assert pick.get_collision_enabled() == u.CollisionEnabled.QUERY_ONLY
            assert pick.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY) == u.CollisionResponseType.ECR_BLOCK
            mesh = bo.call_method("FigureMesh")
            row = {"peer": xyz(bo.get_actor_location()), "eye": xyz(camera.get_camera_location()),
                   "head": xyz(mesh.get_socket_location("head")), "pick": True,
                   "hidden": bo.get_editor_property("hidden"), "childHidden": child.get_editor_property("hidden")}
            report["positions"][stage] = row
            u.log("LUNDEN_OVERLAP " + json.dumps(row))
            yield from photo(stage)
        if live:
            (Path(path) / "disconnect.request").touch()
        else:
            write("1\t")
            while figures():
                yield from wait("disconnecting")
        (RESULTS / "overlap.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        for stage, row in report["positions"].items():
            assert row["hidden"] == row["childHidden"] == (stage in ("join", "return")), report
        u.log("LUNDEN_PEER_OVERLAP_OK")
    finally:
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
        if not live:
            filename.unlink(missing_ok=True)
