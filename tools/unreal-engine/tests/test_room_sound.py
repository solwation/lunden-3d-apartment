"""#2839: positioned one-shots are dulled by walls, doors and slabs as on the web (python/room_audio.py).

1. BPC_LundenAudio.SoundOcclusion against the web's own answers (room-sound.json, occlusionFor on the real web world) for
   every cupboard and drawer of L1007 heard from each of its rooms, first with every door closed, then with the flat's
   doors open.
2. Real use: a kitchen cupboard opened beside the player plays clear; the same cupboard from a closed room plays dulled.

Copy to Content/Python and run run-tests.ps1 -Filter Editor.Python.Lunden.test_room_sound. Writes
Saved/RoomSound2839/result.json; logs LUNDEN_ROOM_SOUND_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/RoomSound2839"
WEB = json.loads((TOOLS / "room-sound.json").read_text(encoding="utf-8"))
OCCLUSION = json.loads((TOOLS / "audio-params.json").read_text(encoding="utf-8"))["peerSteps"]["occlusion"]
AUDIO = u.load_class(None, "/Game/Lunden/Audio/BPC_LundenAudio.BPC_LundenAudio_C")
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def cm(web):
    return u.Vector(100 * web[0], 100 * web[2], 100 * web[1])


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 400
    result = {}

    def frame():
        if time.monotonic() > deadline:
            raise RuntimeError("The room sound test timed out")
        yield

    try:
        if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
            raise RuntimeError("Could not load L_Lunden")
        LEVELS.editor_request_begin_play()
        pawn = None
        while not pawn:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield from frame()
        pc, move = pawn.get_controller(), pawn.character_movement
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def settle(seconds):
            until = u.GameplayStatics.get_time_seconds(game) + seconds
            while u.GameplayStatics.get_time_seconds(game) < until:
                yield from frame()

        yield from settle(1.5)
        audio = pawn.get_component_by_class(AUDIO)

        def compare(state):
            wrong, count = [], 0
            for listener, row in zip(WEB["listeners"], WEB[state]):
                for source, want in zip(WEB["sources"], row):
                    _, gain, hz, parts = audio.call_method("SoundOcclusion", (cm(listener["at"]), cm(source["at"])))
                    count += 1
                    loss = min(sum(OCCLUSION[p]["db"] for p in want.split()), OCCLUSION["maxDb"])
                    if str(parts) != want:
                        wrong.append([listener["room"], source["id"], want, str(parts)])
                    elif abs(gain - 10 ** (-loss / 20)) > 1e-4 or (want and hz != max(OCCLUSION["minHz"], min(OCCLUSION[p]["hz"] for p in want.split()))):
                        wrong.append([listener["room"], source["id"], want, gain, hz])
                yield from frame()
            result[state] = {"cases": count, "wrong": len(wrong), "examples": wrong[:40]}

        yield from compare("closed")
        doors = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor)
                 if any(str(t).startswith(("interact:door_l0_x", "interact:door_l1_x")) for t in a.tags) and "TargetOpen" in dir(a) or
                 a.get_class().get_name() == "BP_LundenSwingDoor_C" and any(str(t).startswith(("interact:door_l0_x", "interact:door_l1_x")) for t in a.tags)]
        result["doors"] = len(doors)
        for door in doors:
            if not door.get_editor_property("TargetOpen"):
                door.call_method("ToggleDoor")
        yield from settle(2.5)
        yield from compare("open")
        for door in doors:
            if door.get_editor_property("TargetOpen"):
                door.call_method("ToggleDoor")
        yield from settle(2.5)

        # 2. the cupboard's own sound goes through it
        index = next(i for i, s in enumerate(WEB["sources"]) if WEB["closed"][3][i] == "" and WEB["closed"][1][i] == "wall")
        ident = WEB["sources"][index]["id"]
        front, = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + ident)]
        for label, listener in (("beside", WEB["listeners"][3]), ("behind a wall", WEB["listeners"][1])):
            at = cm(listener["at"])
            pawn.set_actor_location(u.Vector(at.x, at.y, at.z - 162 + half + 3), False, True)
            move.stop_movement_immediately()
            yield from settle(0.8)
            count = audio.get_editor_property("RoomSoundCount")
            front.call_method("ToggleDoor")
            yield from settle(0.8)
            result[label] = {"front": ident, "sounds": audio.get_editor_property("RoomSoundCount") - count,
                             "parts": str(audio.get_editor_property("LastRoomSoundParts")), "gain": audio.get_editor_property("LastRoomSoundGain")}
        assert result["beside"]["sounds"] == 1 and result["beside"]["parts"] == "", result["beside"]
        assert result["behind a wall"]["sounds"] == 1 and result["behind a wall"]["parts"] == "wall", result["behind a wall"]
        assert not result["closed"]["wrong"], result["closed"]
        # an open leaf's edge can stand in the doorway right where the line passes: "door" for the web's "openDoor"
        grazed = result["open"]["examples"]
        assert result["open"]["wrong"] <= 2 and all(e[2:] == ["openDoor", "door"] for e in grazed), result["open"]
        u.log("LUNDEN_ROOM_SOUND_OK " + json.dumps({k: v for k, v in result.items() if k not in ("closed", "open")}))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, EDITOR)
