"""#2921: close-up pictures of cat coats with the fur step (import_courtyard_cat.py), for web/Unreal pairs with
tools/unreal-engine/tests/cat-fur-web.cjs (same cat-relative camera and sun). Verification only, nothing is saved.

Each cat's imported skeletal mesh stands in its reference pose on a temporary lit blank level; the camera and the sun are
placed in the cat's own frame (front: body bone to nose bone, as rig_lie). Every cat is shot twice: with the fur step and with
FurStrands / FurGloss at 0 on dynamic instances (the coat as before #2921). With --shade a 2 x 2 m board 4 m toward the sun
(out of view) puts the cat in its shadow, as cat-fur-web.cjs --shade; --lumen renders with Lumen (sky light in the shade);
--order=plain,fur,fur sets the shots (default fur,plain). One discarded shot comes first (#3176). Needs a GPU but no window:
    UnrealEditor-Cmd.exe <uproject> -run=pythonscript -script="<repo>/tools/unreal-engine/tests/capture_cat_fur.py <out dir> <zone>..."
        -AllowCommandletRendering -RenderOffScreen -d3d12 -unattended -nosplash -nosound
Logs LUNDEN_CAT_FUR_CAPTURE_OK.
"""
import json
import math
import os
import sys
from pathlib import Path

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import import_courtyard_cat as cat  # noqa: E402
from screenshot_level import render_view, spawn  # noqa: E402

WIDTH, HEIGHT, FOV = 800, 600, 40.0
# in the cat's frame (m): x its side, y up, z its front; shared with cat-fur-web.cjs
CAMERA = (1.1, 0.3, 0.75)
SUN = (0.45, 0.75, 0.5)  # toward the sun


def skeletal(zone):
    folder = f"/Game/Lunden/Generated/{zone}"
    return next(a for p in u.EditorAssetLibrary.list_assets(folder, recursive=True)
                if isinstance(a := u.EditorAssetLibrary.load_asset(p), u.SkeletalMesh))


def frame(mesh):
    pose = u.AnimPoseExtensions.get_reference_pose(mesh.get_editor_property("skeleton"))
    names = [str(n) for n in u.AnimPoseExtensions.get_bone_names(pose)]
    at = {k: u.AnimPoseExtensions.get_bone_pose(pose, next(n for n in names if n.endswith(k)), u.AnimPoseSpaces.WORLD).translation
          for k in ("nose", "body")}
    fx, fy = at["nose"].x - at["body"].x, at["nose"].y - at["body"].y
    s = math.hypot(fx, fy)
    front, up = u.Vector(fx / s, fy / s, 0), u.Vector(0, 0, 1)
    side = u.Vector(front.y * up.z - front.z * up.y, front.z * up.x - front.x * up.z, front.x * up.y - front.y * up.x)
    return at["body"], side, up, front


def local(v, side, up, front, scale=1.0):
    return u.Vector(*[scale * (v[0] * getattr(side, a) + v[1] * getattr(up, a) + v[2] * getattr(front, a)) for a in "xyz"])


def main(argv):
    shade, lumen = "--shade" in argv, "--lumen" in argv  # (--lumen: Lumen GI, so the sky lights the shade as in the game)
    ev = float(next((a[5:] for a in argv if a.startswith("--ev=")), 0))  # exposure bias (the shade is dim on this blank level)
    # --order=plain,fur,...: the shots in this order (default fur,plain); a repeated state gets a numbered name
    order = next((a[8:] for a in argv if a.startswith("--order=")), "fur,plain").split(",")
    argv = [a for a in argv if a not in ("--shade", "--lumen") and not a.startswith(("--ev=", "--order="))]
    out_dir, zones = argv[0], argv[1:]
    tag = ("-shade" if shade else "") + ("-lumen" if lumen else "")
    os.makedirs(out_dir, exist_ok=True)
    meshes = {zone: skeletal(zone) for zone in zones}
    # the fur step's sun (MPC_LundenWeather SunDir) is the collection's default in this unsaved session, set before the
    # level makes its collection instance; every cat rig shares the export's axes (checked)
    frames = {zone: frame(mesh) for zone, mesh in meshes.items()}
    toward = local(SUN, *frames[zones[0]][1:]).normal()
    for zone in zones:
        t = local(SUN, *frames[zone][1:]).normal()
        if abs(t.x - toward.x) + abs(t.y - toward.y) + abs(t.z - toward.z) > 1e-3:
            raise RuntimeError(f"{zone}: its rig faces another way than {zones[0]}")
    mpc = u.load_asset(cat.WEATHER)
    vectors = mpc.get_editor_property("vector_parameters")
    for v in vectors:
        if str(v.get_editor_property("parameter_name")) == "SunDir":
            v.set_editor_property("default_value", u.LinearColor(toward.x, toward.y, toward.z, 0))
    mpc.set_editor_property("vector_parameters", vectors)
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    sky = spawn(u.SkyLight, u.Vector(0, 0, 500))
    sky.light_component.set_editor_property("real_time_capture", True)
    sky.light_component.set_intensity(1.0)
    spawn(u.SkyAtmosphere, u.Vector(0, 0, 0))
    ground = spawn(u.StaticMeshActor, u.Vector(0, 0, 0))
    ground.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Plane"))
    ground.set_actor_scale3d(u.Vector(20, 20, 1))
    report = {}
    for zone in zones:
        mesh = meshes[zone]
        body, side, up, front = frames[zone]
        actor = spawn(u.SkeletalMeshActor, u.Vector(0, 0, 0))
        comp = actor.skeletal_mesh_component
        comp.set_skinned_asset_and_update(mesh)
        sun = spawn(u.DirectionalLight, u.Vector(0, 0, 1000), u.MathLibrary.make_rot_from_x(toward * -1.0))
        sun.light_component.set_intensity(6.0)
        sun.light_component.set_editor_property("atmosphere_sun_light", True)
        board = None
        if shade:  # (the shade case) a board across the sun's way, 4 m toward it, out of the view
            board = spawn(u.StaticMeshActor, body + toward * 400.0, u.MathLibrary.make_rot_from_x(toward))
            board.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
            board.set_actor_scale3d(u.Vector(0.05, 2, 2))
        eye = body + local(CAMERA, side, up, front, 100.0)
        rot = u.MathLibrary.find_look_at_rotation(eye, body)
        shots = {}
        mids = [comp.create_dynamic_material_instance(i) for i in range(comp.get_num_materials())]
        fur = [{k: m.get_scalar_parameter_value(k) for k in ("FurStrands", "FurGloss")} for m in mids]
        # #3176: a first Lumen capture on the fresh level is shot before Lumen's scene (surface cache, sky) has settled,
        # so its cat comes out about a quarter darker in shade: one discarded shot first, then every shot sees the same scene
        warm = f"{zone}-warmup{tag}-unreal"
        render_view(world, out_dir, warm, eye, rot, WIDTH, HEIGHT, FOV, ev, [], lumen=lumen)
        Path(out_dir, warm + ".png").unlink(missing_ok=True)
        for n, state in enumerate(order):
            for mid, values in zip(mids, fur):
                for k, v in values.items():
                    mid.set_scalar_parameter_value(k, v if state == "fur" else 0.0)
            name = state if order.index(state) == n else f"{state}{n}"
            shots[name] = render_view(world, out_dir, f"{zone}-{name}{tag}-unreal", eye, rot, WIDTH, HEIGHT, FOV, ev, [], lumen=lumen)
        report[zone] = {"lie": cat.rig_lie(mesh, {"dir": [0, -0.55, -1]}), "shots": shots,
                        "slots": [comp.get_material(i).get_name() for i in range(comp.get_num_materials())]}
        actor.destroy_actor()
        sun.destroy_actor()
        if board:
            board.destroy_actor()
    Path(out_dir, f"capture{tag}.json").write_text(json.dumps(report, indent=1, default=str) + "\n", encoding="utf-8")
    u.log("LUNDEN_CAT_FUR_CAPTURE_OK " + ", ".join(zones))


main([a for a in sys.argv[1:] if a])
