"""Private #2543 acceptance readers; no entrypoint, saves, setters or state-changing calls.

Caller writes each returned report and fails its Automation case unless metadataPassed
is true. Native metadata, after-exit log/PNG integrity and whole-image review remain
separate gates. The caller must allocate a fresh output directory before capture.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

RELEASE_SOURCE = "ea071ffcc6458f2d77b6500f7547918eb6075144"
CAPTURE_SOURCE = "ea071ffcc6458f2d77b6500f7547918eb6075144"
MEASUREMENTS_SHA = "5c8da1947e943a3337b47900ffe78ea04877b11c87b51c5f033444ef4b4d4871"
SCENE_SHA = "8abc0d37f0b9b29d5278167cae5cd4b959ec0cc9e1b0c43d5c5202112bedcd53"
SOURCE_HASHES = {
    "tools/unreal-engine/tests/capture_parasol.py": "6f4df36146f4fa52b03ca8812d796ddf911cf5a5f6ee64a2745a846b5d5be6e3",
    "tools/unreal-engine/tests/capture_lighting.py": "810e3f84878865fdb20efed90adee0d89bbafec49eecdeeadfe7f79eabe9f60a",
    "tools/unreal-engine/python/parasol_control.py": "76e87a22bf6356bbaba8d65026e4aafdb83abcd9253a11aca22910a52db7171a",
    "docs/verification/2403/parasol-contract.json": "0807e7f92ce15eadee1e3f2d8c1086599f40ac19268d701e94c1858b21fcac6d",
}
MAP = "/Game/Lunden/Maps/L_Lunden"
EXPECTED = (("patio-winter", [2026, 12, 24], 0.0), ("patio-summer", [2026, 6, 21], 1.0),
            ("patio-winter-return", [2026, 12, 24], 0.0))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def bind_file(path, expected=None):
    path = Path(path).resolve()
    data = path.read_bytes()
    receipt = {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    require(expected is None or receipt["sha256"] == expected, "Input hash differs: " + str(path))
    return data, receipt


def near(actual, expected, tolerance, label):
    require(len(actual) == len(expected), label + " shape differs")
    require(all(math.isfinite(a) and abs(a-b) <= tolerance for a, b in zip(actual, expected)), label + " differs")


def accept_capture(source, export_measurements, scene_path, output_dir, current_world):
    """After native script returns: read actual engine world and capture metadata only.

    No logger-flush assumption: discardedWorldMarkerVerified remains false until the
    distinct verify_after_exit() sees the actual bound editor.log after process exit.
    """
    result = {"metadataPassed": False, "error": None, "releaseSource": RELEASE_SOURCE,
              "captureToolSource": CAPTURE_SOURCE, "inputs": [], "poses": [],
              "discardedWorldMarkerVerified": False, "pngIntegrity": "pending existing offline checker",
              "wholeOriginalReview": "pending", "sourceRevisionBinding": "Root outer manifest; file hashes checked here"}
    try:
        import unreal as u
        source, output_dir = Path(source).resolve(), Path(output_dir).resolve()
        files = {}
        for relative, expected in SOURCE_HASHES.items():
            files[relative], receipt = bind_file(source / relative, expected)
            result["inputs"].append(receipt)
        result["runtimeImports"] = {}
        for name, relative in (("capture_parasol", "tools/unreal-engine/tests/capture_parasol.py"),
                               ("parasol_control", "tools/unreal-engine/python/parasol_control.py")):
            module = sys.modules.get(name)
            require(module is not None and Path(module.__file__).resolve() == source / relative,
                    "Actual loaded helper is outside pinned SOURCE: " + name)
            result["runtimeImports"][name] = str(Path(module.__file__).resolve())
        measurements, receipt = bind_file(export_measurements, MEASUREMENTS_SHA)
        result["inputs"].append(receipt)
        project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
        imported, receipt = bind_file(project / "Import/measurements.json", MEASUREMENTS_SHA)
        result["inputs"].append(receipt)
        require(imported == measurements, "Native Import differs from the selected source export")
        rows = json.loads(measurements)["furnishing"]["parasols"]
        contract = json.loads(files["docs/verification/2403/parasol-contract.json"])["parasols"]
        require(len(rows) == 1 and rows == contract, "Selected source row differs from the source #2403 contract")
        row = rows[0]
        # Execute only the hash-verified production module definitions (math import + functions).
        # source_pose/validate are pure readers; no build/import/native mutation function is called.
        pure = {"__file__": str(source / "tools/unreal-engine/python/parasol_control.py"), "__name__": "parasol_acceptance_source"}
        exec(compile(files["tools/unreal-engine/python/parasol_control.py"], pure["__file__"], "exec"), pure)
        pure["validate"](rows)
        scene_data, receipt = bind_file(scene_path, SCENE_SHA)
        result["inputs"].append(receipt)
        scene = json.loads(scene_data)
        capture_data, receipt = bind_file(output_dir / "capture.json")
        result["captureMetadata"] = receipt
        capture = json.loads(capture_data)
        require(capture["map"] == MAP and capture["exposure"] == "game" and capture["trial"] is None
                and capture["biasOffset"] == 0, "Capture map/exposure/trial differs")
        require(len(capture["shots"]) == len(scene["shots"]) == 3, "Expected exactly three snapshots")
        initial = capture["parasolInitial"]
        require(initial["controller"]["ParasolManual"] is False, "Initial manual override differs")
        preserved = ("driver", "canopy", "component", "componentOwner", "parent", "mesh")
        require(all(initial[key] for key in preserved) and initial["componentOwner"] == initial["canopy"], "Initial binding missing")
        expected_location = [100*row["position"][0], 100*row["position"][2], 100*row["position"][1]]
        for shot, planned, (name, date, fraction) in zip(capture["shots"], scene["shots"], EXPECTED):
            require(shot["name"] == planned["name"] == name and shot["date"] == planned["date"] == date,
                    "Snapshot name/date/order differs")
            require(shot["camera"] == planned["camera"] == "patio-parasol-proof" and shot["hour"] == 14
                    and shot["weather"] == "clear" and shot["lamps"] == "none", "Snapshot preset differs")
            require((shot["width"], shot["height"]) == (scene["width"], scene["height"]) == (640, 360), "Metadata dimensions differ")
            near(shot["xyz"], [230, 1610, 162], .01, "Camera position")
            near([shot["yaw"], shot["pitch"], shot["roll"], shot["horizontalFov"]],
                 [-25, 12, 0, scene["horizontalFov"]], .001, "Camera/FOV")
            require(shot["parasol"]["call"] == {"function": "AdvanceParasol", "elapsed": 0.0, "first": True}, "Production call differs")
            inputs = shot["parasol"]["inputs"]
            require(inputs["rawMonth"] == inputs["month"] == date[1] and inputs["overcast"] == 0
                    and math.isfinite(inputs["sunHeight"]) and math.isfinite(inputs["daylight"])
                    and inputs["daylight"] >= 0, "Actual MPC inputs differ")
            actual = shot["parasol"]["actual"]
            state = actual["controller"]
            near([state["ParasolOpen"]], [fraction], 1e-8, "Actual ParasolOpen")
            require(state["ParasolReady"] is True and state["ParasolManual"] is False
                    and state["ParasolAuto"] is bool(fraction) and state["ParasolCanopy"] == initial["canopy"], "Controller/binding differs")
            require(all(actual[key] == initial[key] for key in preserved), "Canopy mesh/root/owner/parent changed")
            pose = pure["source_pose"](row, fraction)
            near(actual["relativeScale"], [pose["scale"][0], pose["scale"][2], pose["scale"][1]], 1e-4, "Actual scale")
            near(actual["relativeRotationRollPitchYaw"], [math.degrees(pose["rotationX"]), 0, 0], 1e-4, "Actual rotation")
            near(actual["relativeLocationCm"], expected_location, 1e-4, "Actual location")
            result["poses"].append({"name": name, "expectedFraction": fraction, "actual": actual, "mpc": inputs})
        editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
        require(isinstance(current_world, u.World) and editor.get_editor_world() == current_world, "Not the actual current native UWorld")
        require(editor.get_game_world() is None, "PIE world still exists")
        result["postDiscardWorld"] = current_world.get_path_name()
        result["postDiscardPackage"] = current_world.get_outermost().get_name()
        require(result["postDiscardPackage"] != MAP, "Capture map still current after promised discard")
        result["expectedPNGs"] = [str(output_dir / (name + ".png")) for name, _, _ in EXPECTED]
        result["requiredRawMarkers"] = ["LUNDEN_CAPTURE_WORLD_DISCARDED " + MAP + ".L_Lunden", "LUNDEN_LIGHTING_CAPTURE_OK 3 views"]
        result["metadataPassed"] = True
    except Exception as error:
        result["error"] = repr(error)
    return result


def verify_after_exit(metadata_result_path, raw_editor_log):
    """Pure post-exit reader; caller still requires existing PNG CRC/IEND/full-image gates."""
    result = {"logAndListPassed": False, "error": None, "pngIntegrity": "pending existing offline checker"}
    try:
        data, result["metadataReceipt"] = bind_file(metadata_result_path)
        metadata = json.loads(data)
        require(metadata["metadataPassed"] and metadata["error"] is None, "Native metadata did not pass")
        raw, result["rawLogReceipt"] = bind_file(raw_editor_log)
        messages = [(n+1, line.split("LogPython: ", 1)[1].strip()) for n, line in enumerate(raw.decode("utf-8", errors="replace").splitlines()) if "LogPython: " in line]
        last, matches = -1, []
        for name, _, _ in EXPECTED:
            rows = [(n, text) for n, text in messages if text.startswith("LUNDEN_LIGHTING_CAPTURE " + name + ": ")]
            require(len(rows) == 1 and rows[0][0] > last, "Missing/duplicate/out-of-order actual shot log: " + name)
            last = rows[0][0];matches.append(rows[0])
        for marker in metadata["requiredRawMarkers"]:
            rows = [(n, text) for n, text in messages if text == marker]
            require(len(rows) == 1 and rows[0][0] > last, "Missing/duplicate/premature actual marker: " + marker)
            last = rows[0][0];matches.append(rows[0])
        expected = [Path(p) for p in metadata["expectedPNGs"]]
        require(len({p.parent for p in expected}) == 1, "Image output directory differs")
        require(set(expected[0].parent.glob("*.png")) == set(expected), "Actual PNG list differs from the three originals")
        result.update(logAndListPassed=True, actualRawMarkers=matches, discardedWorldMarkerVerified=True,
                      originalList=[str(p) for p in expected])
    except Exception as error:
        result["error"] = repr(error)
    return result
