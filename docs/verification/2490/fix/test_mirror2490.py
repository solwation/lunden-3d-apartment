"""#2490 verification fixture (not a product test): ordinary PIE game viewport on L_Lunden at graphics profile Hog,
21 June 2026, clear, 14:00 and 22:00, the locked stairs camera of ../README.md; writes 1440x810 originals to
Saved/Mirror2490/<label>/.

Copy into unreal/Lunden/Content/Python/ (untracked) and run with run-tests -WithRhi (D3D12, -RenderOffScreen).
Nothing is saved. Shots: stock (the instance as imported) by day and evening. LUNDEN_2490_SWEEP="g:e[:rrggbb],...": also draw
the SKOGSGRANSEN tint with an in-memory instance of a transient copy of its glTF master whose
BaseColor = alpha x texture x factor x g (lit), Emissive = (1 - alpha) x colour (default #d6c2b6) x e, Specular = 0.
LUNDEN_2490_PRODUCT=<name>: fail unless a mirror part's master contains <name> (the saved product).
"""
import json
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

LABEL = os.environ.get("LUNDEN_2490_LABEL", "run")
OUT = PROJECT / "Saved/Mirror2490" / LABEL
FOV = 104.50486755371094
LOC, PITCH, YAW = (215.0, 738.0, 162.0), 8.0, -7.0
TINT = "/Game/Lunden/Generated/l1007/Materials/std_ffffff_r15_m0_tex_t1655215ac2.std_ffffff_r15_m0_tex_t1655215ac2"
TINT_MESH = "mesh_l0_x548_z935_y165__1"
GLASS_KEY = "std_ffffff_r5_m10_e4a4a4a"
SWEEP = [tuple(float(v) for v in s.split(":")[:2]) + ((s.split(":") + ["d6c2b6"])[2],)
         for s in os.environ.get("LUNDEN_2490_SWEEP", "").split(",") if s]  # g:e[:reflect hex]
SHOTS = [("warmup", 14.0, None)] + [(f"stock-{p}", h, None) for p, h in (("day", 14.0), ("evening", 22.0))]
for g, e, c in SWEEP:
    SHOTS += [(f"g{g:g}-e{e:g}-{c}-{p}", h, (g, e, c)) for p, h in (("day", 14.0), ("evening", 22.0))]
PRODUCT = os.environ.get("LUNDEN_2490_PRODUCT")  # check only: the saved instance's master path must contain this
mel = u.MaterialEditingLibrary
TRANSIENT = "/Game/Lunden/Tests/Transient/Mirror2490/M_SkTint"


def transient_master():
    """A copy of the tint's glTF master with the sweep wiring (in memory; deleted again after play)."""
    src = u.load_asset("/InterchangeAssets/gltf/M_Default.M_Default")  # not the instance base: after the fix that is the product master
    if u.EditorAssetLibrary.does_asset_exist(TRANSIENT):
        u.EditorAssetLibrary.delete_asset(TRANSIENT)
    m = u.AssetToolsHelpers.get_asset_tools().duplicate_asset("M_SkTint", TRANSIENT.rsplit("/", 1)[0], src)
    P = u.MaterialProperty
    bc, bco = mel.get_material_property_input_node(m, P.MP_BASE_COLOR), mel.get_material_property_input_node_output_name(m, P.MP_BASE_COLOR)
    op, opo = mel.get_material_property_input_node(m, P.MP_OPACITY), mel.get_material_property_input_node_output_name(m, P.MP_OPACITY)
    u.log(f"LUNDEN_2490_MASTER {src.get_path_name()} basecolor={bc and bc.get_class().get_name()}:{bco} opacity={op and op.get_class().get_name()}:{opo}")
    g = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -600, 600)
    g.set_editor_property("parameter_name", "SkTintGain"); g.set_editor_property("default_value", 1.0)
    e = mel.create_material_expression(m, u.MaterialExpressionScalarParameter, -600, 700)
    e.set_editor_property("parameter_name", "SkReflect"); e.set_editor_property("default_value", 0.0)
    col = mel.create_material_expression(m, u.MaterialExpressionVectorParameter, -600, 800)
    col.set_editor_property("parameter_name", "SkColor"); col.set_editor_property("default_value", u.LinearColor(0.672, 0.539, 0.468, 1))
    out = {}
    for name, code, typ in (("Base", "return Alpha * Imported * Gain;", u.CustomMaterialOutputType.CMOT_FLOAT3),
                            ("Emit", "return (1 - Alpha) * Colour * Reflect;", u.CustomMaterialOutputType.CMOT_FLOAT3)):
        c = mel.create_material_expression(m, u.MaterialExpressionCustom, 300, 600 if name == "Base" else 800)
        pins = []
        for pn in ("Alpha", "Imported", "Gain") if name == "Base" else ("Alpha", "Reflect", "Colour"):
            p = u.CustomInput(); p.set_editor_property("input_name", pn); pins.append(p)
        c.set_editor_property("inputs", pins); c.set_editor_property("output_type", typ); c.set_editor_property("code", code)
        out[name] = c
    ok = [mel.connect_material_expressions(op, opo, out["Base"], "Alpha"), mel.connect_material_expressions(bc, bco, out["Base"], "Imported"),
          mel.connect_material_expressions(g, "", out["Base"], "Gain"), mel.connect_material_expressions(op, opo, out["Emit"], "Alpha"),
          mel.connect_material_expressions(e, "", out["Emit"], "Reflect"), mel.connect_material_expressions(col, "", out["Emit"], "Colour"),
          mel.connect_material_property(out["Base"], "", P.MP_BASE_COLOR), mel.connect_material_property(out["Emit"], "", P.MP_EMISSIVE_COLOR)]
    zero = mel.create_material_expression(m, u.MaterialExpressionConstant, 0, 900)
    ok.append(mel.connect_material_property(zero, "", P.MP_SPECULAR))
    if not all(ok):
        raise RuntimeError(f"wiring failed {ok}")
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mel.recompile_material(m)
    mic = u.AssetToolsHelpers.get_asset_tools().duplicate_asset("MI_SkTint", TRANSIENT.rsplit("/", 1)[0], u.load_asset(TINT))
    mel.set_material_instance_parent(mic, m)
    mel.update_material_instance(mic)
    return mic


if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Cannot load the composed world")
SWEEP_MIC = transient_master() if SWEEP else None
os.environ["LUNDEN_VIEWPORT_SIZE"] = "1440x810"
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(1200)
WEATHER = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
VIEW_TAG = "mirror2490-view"
_view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 0))
_view.tags = [u.Name(VIEW_TAG)]
_view.camera_component.set_editor_property("field_of_view", FOV)
_view.camera_component.set_editor_property("constrain_aspect_ratio", False)
saved = save_isolation.isolate()
levels.editor_request_begin_play()


def mirror_parts(game):
    found = []
    for a in u.GameplayStatics.get_all_actors_of_class(game, u.StaticMeshActor):
        c = a.static_mesh_component
        mats = [c.get_material(i) for i in range(c.get_num_materials())]
        if any(m and ("t1655215ac2" in m.get_name() or GLASS_KEY in m.get_name()) for m in mats):
            found.append((a, c, [(m.get_path_name(), m.get_base_material().get_path_name()) for m in mats if m]))
    return found


@u.AutomationScheduler.add_latent_command
def mirror2490():
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky") if pawn else []
            if skies:
                break
            yield
        else:
            raise RuntimeError("PIE did not load the player and the sky")
        sky, player = skies[0], pawn.get_controller()
        gus = u.GameUserSettings.get_game_user_settings()
        gus.set_overall_scalability_level(3)
        gus.apply_settings(False)
        cam, = u.GameplayStatics.get_all_actors_with_tag(game, VIEW_TAG)
        pawn.set_actor_hidden_in_game(True)
        tint = [c for a, c, _ in mirror_parts(game) if "t1655215ac2" in c.get_material(0).get_name()]
        if len(tint) != 1:
            raise RuntimeError(f"expected one SKOGSGRANSEN tint, got {len(tint)}")
        OUT.mkdir(parents=True, exist_ok=True)
        info = {"label": LABEL, "engine": u.SystemLibrary.get_engine_version(), "shots": {},
                "parts": [(a.get_name(), c.static_mesh.get_name(), m) for a, c, m in mirror_parts(game)]}
        if PRODUCT and not any(PRODUCT in base for _, _, ms in info["parts"] for _, base in ms):
            raise RuntimeError(f"no mirror part on {PRODUCT}: {info['parts']}")
        originals = [(c, c.get_material(0)) for c in tint]
        for name, hour, sweep in SHOTS:
            for k, v in (("UseClock", False), ("TimeScale", 0.0), ("Year", 2026), ("Month", 6), ("Day", 21), ("Hour", hour),
                         ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0), ("CloudOffsetX", 0.0), ("CloudOffsetY", 0.0)):
                sky.set_editor_property(k, v)
            sky.call_method("UpdateSky")
            pawn.teleport(u.Vector(*LOC), u.Rotator(roll=0.0, pitch=0.0, yaw=YAW))
            cam.set_actor_location_and_rotation(u.Vector(*LOC), u.Rotator(roll=0.0, pitch=PITCH, yaw=YAW), False, False)
            player.set_view_target_with_blend(cam, 0.0)
            if sweep is not None:
                mid = u.MaterialLibrary.create_dynamic_material_instance(game, SWEEP_MIC)
                mid.set_scalar_parameter_value("SkTintGain", sweep[0])
                mid.set_scalar_parameter_value("SkReflect", sweep[1])
                lin = [((int(sweep[2][i:i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in (0, 2, 4)]
                mid.set_vector_parameter_value("SkColor", u.LinearColor(*lin, 1.0))
                for c, _ in originals:
                    c.set_material(0, mid)
            start, frames, settled = time.monotonic(), 0, 0
            while settled < 300 or time.monotonic() - start < 10.0:
                frames += 1
                if player.get_view_target() != cam:  # the game may hand the view back to the pawn after a possession
                    player.set_view_target_with_blend(cam, 0.0)
                    cam.set_actor_location_and_rotation(u.Vector(*LOC), u.Rotator(roll=0.0, pitch=PITCH, yaw=YAW), False, False)
                seen = player.player_camera_manager.get_camera_location()
                settled = settled + 1 if (seen - u.Vector(*LOC)).length() < 5 else 0
                if time.monotonic() - start > 180:
                    raise RuntimeError(f"{name}: camera manager at {seen}, expected {LOC}")
                yield
            target = OUT / f"{name}.png"
            target.unlink(missing_ok=True)
            wanted = viewport_capture.request(game, target, player, (1440, 810))
            t = time.monotonic()
            while not target.is_file() or target.stat().st_size < 24:
                if time.monotonic() - t > 60:
                    raise RuntimeError("No screenshot " + str(target))
                yield
            for _ in range(10):
                yield
            lamps = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "auto:dusk")]
            on = sum(1 for a in lamps if a.get_editor_property("IsOn"))
            info["shots"][name] = {"size": list(viewport_capture.verify(target, wanted)), "hour": hour, "sweep": sweep,
                                   "duskLampsOn": [on, len(lamps)], "settleFrames": frames,
                                   "weather": {n: u.MaterialLibrary.get_scalar_parameter_value(game, WEATHER, n)
                                               for n in ("Daylight", "Night", "PowerAvailable")}}
            for c, m in originals:
                c.set_material(0, m)
        info["profile"] = {"overall": gus.get_overall_scalability_level(),
                           "r.ShadowQuality": u.SystemLibrary.get_console_variable_int_value("r.ShadowQuality"),
                           "r.Shadow.Virtual.Enable": u.SystemLibrary.get_console_variable_int_value("r.Shadow.Virtual.Enable"),
                           "r.Nanite": u.SystemLibrary.get_console_variable_int_value("r.Nanite"),
                           "r.AntiAliasingMethod": u.SystemLibrary.get_console_variable_int_value("r.AntiAliasingMethod")}
        (OUT / "capture.json").write_text(json.dumps(info, indent=2, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_MIRROR2490_OK " + json.dumps(info["profile"]))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
