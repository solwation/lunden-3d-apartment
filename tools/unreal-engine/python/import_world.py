"""Lunden (#2245) web -> Unreal import: zone GLBs -> /Game/Lunden/Generated/<zone>/ (a level with one actor per node).

Verified on UE 5.8.4 (phase B, 2026-11-20; docs/development/unreal.md "Import into Unreal").

Run (Windows checkout, after tools/unreal-engine/export-world.mjs has written the export to unreal/Lunden/Import/):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/import_world.py [<export dir>] [--zones l1007,fixture] [--force] [--measure <id>,<id>]
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/import_world.py --check

Import (default):
  1. reads export-manifest.json, refuses a newer formatVersion and any file whose SHA-256 differs from the manifest;
  2. per zone: if Content/Lunden/Generated/<zone>/import-stamp.json says this exact GLB (SHA-256) was imported by this
     importer version on this engine, and every package file it lists is still byte-identical, the zone is SKIPPED
     (nothing is written: a second import changes no asset). Otherwise the folder is deleted and rebuilt: a new level
     Level_<zone>, then an Interchange *scene* import (glTF translator + the project's default glTF scene pipelines),
     which creates StaticMesh/MaterialInstance assets under <zone>/StaticMeshes|Materials and one actor per glTF node
     with its transform. Interchange's glTF conversion IS the target axis mapping (Unreal X = 100*x, Y = 100*z,
     Z = 100*y), measured with the fixture zone, so no axis correction exists anywhere;
  3. post-processing: actor object names and labels = the node's stable id; tags = [id, kind:<kind>, zone:<zone>,
     level:<n>, webId:<id>, source:<pointer>, parent:<id>] from the node extras (read from the GLB itself); a node
     with `seasonal` extras and all its descendants also get [seasonal, season:<what>, seasonFrom:<MMDD>,
     seasonTo:<MMDD>] and, with an hour window, [seasonHourFrom:<H>, seasonHourTo:<H>] (season_tags; read at run time
     by /Game/Lunden/Seasons/BPC_LundenSeasons, #2295, #2406);
     `collision` nodes become hidden-in-game BlockAll actors whose (shared unit cube) mesh has one simple box;
     material keys listed in tools/unreal-engine/material-map.json are replaced by hand-made materials;
     the web's unlit signs and labels (measurements.json materials[].unlit) go onto the unlit label master with their
     power-cut share (material-map.json `unlitLabel`, #2435);
     standard lit glTF translucency uses the common forward master (material-map.json `gltfTranslucency`, #2459);
     every mesh's complex collision is double-sided (Interchange leaves it single-sided, #2299);
     every imported image gets mip levels from its texture group: Interchange imports a non-power-of-two PNG with
     NoMipmaps, and the web's WebGL2 mips every texture (#2498: the 256 x 320 window soldier atlas aliased into
     bright arcs at a distance without temporal AA);
     a node with `castShadow: false` gets Cast Shadow off, except explicit architectural casters (#2426, #2438);
     prepare_nanite_materials.prepare_zone moves meshes with unsupported material slots to the raster path and
     rebuilds their render data at once (the fingerprint must equal what a fresh editor computes, #2297), and keeps
     every Nanite mesh's fallback (collision, traces, non-Nanite drawing) at all its triangles (#2298);
     the zone `vegetation`, which build_vegetation.py draws as foliage instances, gets the InstancedStaticMeshes usage
     persisted on its non-leaf Generated materials (instanced_materials.py, #2550; its signature is in that stamp);
  4. saves, writes import-stamp.json (export hashes, a content fingerprint and the SHA-256 of every package file);
  5. checks (also run by --check without importing): fixture markers within 1 cm of measurements.json `fixture`,
     arrow tips (north -> Unreal -Y, east -> +X) within 1 cm, every door/window/light/furniture/interactive id present
     as an actor name, label and tag, every collision actor's single simple box, every mesh's double-sided complex
     collision, every imported image's mip levels, every component's Cast Shadow against source plus architecture policy, and (--check) the stamp's package
     hashes and content fingerprint; logs LUNDEN_IMPORT_OK / LUNDEN_CHECK_OK.
Any failure raises, so run-python.ps1 exits non-zero.
"""
from functools import partial
import hashlib
import json
import os
import re
import shutil
import struct
import sys

import unreal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prepare_nanite_materials import prepare_zone, static_mesh_editor
from season_tags import season_tags
from build_materials import prepare_generated_materials, prepare_landscape_materials, set_translucent_light
import site_glass
import import_courtyard_cat
import garage_materials
import stair_daylight
import start_night
import rack_glass
import patio_glass_material
import hedge_material
import instanced_materials
import emissive_import

SUPPORTED_FORMAT_VERSION = 1
IMPORTER_VERSION = 12  # #2498: every imported image keeps mip levels (Interchange drops them for non-power-of-two sizes)
GENERATED_ROOT = "/Game/Lunden/Generated"
TOLERANCE_CM = 1.0
ID_KINDS = ("door", "window", "light", "furniture", "interactive")
STAMP = "import-stamp.json"

eal = unreal.EditorAssetLibrary


# ---------------------------------------------------------------- paths, hashes, export
def project_dir():
    return os.path.normpath(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))


def repo_root():
    return os.path.normpath(os.path.join(project_dir(), "..", ".."))


def zone_disk_dir(zone):
    return os.path.join(project_dir(), "Content", "Lunden", "Generated", zone)


def level_path(zone):
    return f"{GENERATED_ROOT}/{zone}/Level_{zone}"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_manifest(export_dir):
    path = os.path.join(export_dir, "export-manifest.json")
    if not os.path.isfile(path):
        raise RuntimeError(f"no export at {export_dir}: run tools/unreal-engine/export-world.mjs first")
    with open(path, encoding="utf-8") as f:
        manifest = json.load(f)
    version = manifest.get("formatVersion")
    if not isinstance(version, int) or version > SUPPORTED_FORMAT_VERSION:
        raise RuntimeError(f"export formatVersion {version!r} is newer than this importer ({SUPPORTED_FORMAT_VERSION}); update tools/unreal-engine/python/import_world.py")
    for entry in manifest["files"]:
        file_path = os.path.join(export_dir, entry["path"])
        if not os.path.isfile(file_path) or sha256_file(file_path) != entry["sha256"]:
            raise RuntimeError(f"{entry['path']} is missing or differs from the manifest: re-export")
    return manifest


def glb_json(path):
    """The glTF JSON chunk of a GLB (node names and extras: the ids, kinds and sources)."""
    with open(path, "rb") as f:
        magic, _version, _length, chunk_len, chunk_type = struct.unpack("<5I", f.read(20))
        if magic != 0x46546C67 or chunk_type != 0x4E4F534A:
            raise RuntimeError(f"{path} is not a GLB with a JSON chunk")
        return json.loads(f.read(chunk_len).decode("utf-8"))


def node_extras(path):
    """id -> extras for every named node of a zone GLB."""
    return {n["name"]: n.get("extras") or {} for n in glb_json(path).get("nodes", []) if n.get("name")}


def material_map():
    path = os.path.join(repo_root(), "tools", "unreal-engine", "material-map.json")
    with open(path, encoding="utf-8") as f:
        table = json.load(f)
    with open(path, "rb") as f:  # line endings normalised: a CRLF checkout keeps the stamp (#2309)
        digest = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
    return table, digest


# ---------------------------------------------------------------- stamp and fingerprint
def package_files(zone):
    """relative path -> sha256 of every file the import wrote for the zone (the stamp itself excluded)."""
    root, out = zone_disk_dir(zone), {}
    for d, _, files in os.walk(root):
        for name in files:
            rel = os.path.relpath(os.path.join(d, name), root).replace("\\", "/")
            if rel != STAMP:
                out[rel] = sha256_file(os.path.join(d, name))
    return dict(sorted(out.items()))


def read_stamp(zone):
    path = os.path.join(zone_disk_dir(zone), STAMP)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def r2(v):
    return round(v + 0.0, 2) + 0.0  # + 0.0 turns -0.0 into 0.0


def level_actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def content_fingerprint(zone):
    """A hash of what the import produced, independent of package GUIDs and save order: every actor (name, label,
    class, parent, transform to 0.01, tags, mesh, collision) and every StaticMesh (vertices, triangles, bounds to
    0.01, materials). Two imports of the same export must give the same fingerprint even though the .uasset bytes
    differ (a new package always gets a new persistent GUID)."""
    actors = []
    for a in level_actors():
        comp = a.get_component_by_class(unreal.StaticMeshComponent)
        mesh = comp.static_mesh.get_name() if comp and comp.static_mesh else None
        loc, rot, scale = a.get_actor_location(), a.get_actor_rotation(), a.get_actor_scale3d()
        parent = a.get_attach_parent_actor()
        entry = [a.get_name(), a.get_actor_label(), a.get_class().get_name(), parent.get_name() if parent else None,
                 [r2(loc.x), r2(loc.y), r2(loc.z)], [r2(rot.pitch), r2(rot.yaw), r2(rot.roll)],
                 [r2(scale.x), r2(scale.y), r2(scale.z)], sorted(str(t) for t in a.tags), mesh,
                 str(comp.get_collision_profile_name()) if comp else None, bool(a.get_editor_property("hidden"))]
        if comp and not comp.get_editor_property("cast_shadow"):
            entry.append("noShadow")  # #2426: only when off, so a zone without such actors keeps its fingerprint
        actors.append(entry)
    actors.sort(key=lambda x: x[0])
    meshes = []
    for p in sorted(eal.list_assets(f"{GENERATED_ROOT}/{zone}", recursive=True, include_folder=False)):
        asset = eal.load_asset(p)
        if isinstance(asset, unreal.StaticMesh):
            b = asset.get_bounding_box()
            mats = [m.material_interface.get_path_name() if m.material_interface else None for m in asset.static_materials]
            meshes.append([p, asset.get_num_vertices(0), asset.get_num_triangles(0),
                           [r2(b.min.x), r2(b.min.y), r2(b.min.z), r2(b.max.x), r2(b.max.y), r2(b.max.z)], mats, simple_boxes(asset)])
        else:
            meshes.append([p, asset.get_class().get_name() if asset else None])
    text = json.dumps({"actors": actors, "assets": meshes}, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest(), len(actors), len(meshes)


def instanced_signature(zone):
    """#2550: only the zones drawn as foliage instances carry the rule's signature, so a change re-imports only them."""
    return instanced_materials.signature() if zone in instanced_materials.ZONES else None


def label_signature(glb_path, labels):
    """#2597: the power-cut shares below 1 of the zone's unlit labels (export-scene.js labelPower). The GLB does not carry
    them, so a changed share alone must still re-import the zone; None (as in older stamps) when the zone has none.
    #2801: also every named interaction label (export-scene.js nameInteractionMaterial: not a std_/bas_ key), whatever its
    share, so a named key that becomes a label re-imports its own zone (l1007-hob, paddock) and no other."""
    names = {m.get("name") for m in glb_json(glb_path).get("materials", [])}
    shares = {k: labels[k].get("powerCut") for k in sorted(names & labels.keys())
              if labels[k].get("powerCut", 1) != 1 or not re.match(r"(std|bas)_", k)}
    shares.update({k + " cutoff": labels[k]["alphaCutoff"] for k in sorted(names & labels.keys()) if labels[k].get("alphaCutoff")})  # #3096
    return hashlib.sha256(json.dumps(shares, sort_keys=True).encode()).hexdigest() if shares else None


def stamp_current(zone, glb_entry, map_sha, hedge_sha, asset_importer=None, label_power=None):
    """(True, why) when the zone needs no re-import: same export file, importer, engine, material/conversion inputs, and every
    package file byte-identical to what the last import wrote (a hand edit or a lost file forces a re-import)."""
    stamp = read_stamp(zone)
    if not stamp:
        return False, "no earlier import"
    want = {"glb": glb_entry["sha256"], "importerVersion": IMPORTER_VERSION, "engine": unreal.SystemLibrary.get_engine_version(),
            "materialMap": map_sha, "hedgeImport": hedge_sha, "instancedUsage": instanced_signature(zone),
            "emissiveImport": emissive_import.signature(), "labelPower": label_power,
            "startNight": start_night.signature(zone)}  # #2799: the START asphalt copy follows its master
    have = {"glb": stamp.get("export", {}).get("sha256"), "importerVersion": stamp.get("importerVersion"),
            "engine": stamp.get("engine"), "materialMap": stamp.get("materialMap"), "hedgeImport": stamp.get("hedgeImport"),
            "instancedUsage": stamp.get("instancedUsage"),
            "emissiveImport": stamp.get("emissiveImport"), "labelPower": stamp.get("labelPower"),
            "startNight": stamp.get("startNight")}
    if zone == "l1007":
        want["rackGlass"], have["rackGlass"] = rack_glass.signature(), stamp.get("rackGlass")
    if asset_importer is not None:
        want["assetImporter"], have["assetImporter"] = asset_importer, stamp.get("assetImporter")
    changed = [k for k in want if want[k] != have[k]]
    if changed:
        return False, "changed: " + ", ".join(changed)
    files = package_files(zone)
    if files != stamp.get("files"):
        diff = sorted(set(files.items()) ^ set(stamp.get("files", {}).items()))
        return False, f"{len(diff)} package files differ from the stamp (hand edit or partial import), e.g. {diff[0][0]}"
    return True, f"unchanged since import of {stamp['export']['sha256'][:12]}"


# ---------------------------------------------------------------- import
def apply_tags(extras):
    """Name, label and tag every actor with its node's id and extras; return actors by id."""
    by_id = {}
    for actor in level_actors():
        label = actor.get_actor_label()
        ex = extras.get(label)
        if ex is None:
            continue
        node_id = ex.get("id", label)
        tags = [node_id] + [f"{k}:{ex[k]}" for k in ("kind", "zone", "level", "webId", "source", "parent") if ex.get(k) is not None]
        tags += season_tags(extras, ex)
        if ex.get("patioStringBulb"):
            tags.append("patio:string-bulb")
        if ex.get("stairDaylight"):
            tags.append("stair:daylight")
        actor.tags = [unreal.Name(t) for t in tags]
        if actor.get_name() != node_id:
            actor.rename(node_id)  # Interchange names actors <zone>_node_<index>; the id is stable between exports
        actor.set_actor_label(node_id)
        by_id[node_id] = actor
    return by_id


def simple_boxes(mesh):
    body = mesh.get_editor_property("body_setup")
    return len(body.get_editor_property("agg_geom").get_editor_property("box_elems")) if body else 0


def apply_collision(by_id, extras):
    """`collision` nodes: one simple box on the shared unit-cube mesh, BlockAll, never rendered in game."""
    # not EditorStaticMeshLibrary: in the pythonscript commandlet (5.8.4) it silently added no box (#2297)
    sme = static_mesh_editor()
    done, count = set(), 0
    for node_id, actor in by_id.items():
        if extras[node_id].get("kind") != "collision":
            continue
        comp = actor.get_component_by_class(unreal.StaticMeshComponent)
        mesh = comp.static_mesh
        if mesh.get_path_name() not in done:
            sme.remove_collisions(mesh)
            sme.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
            if simple_boxes(mesh) != 1:
                raise RuntimeError(f"{mesh.get_path_name()}: {simple_boxes(mesh)} simple boxes after adding one")
            done.add(mesh.get_path_name())
        comp.set_collision_profile_name("BlockAll")
        actor.set_actor_hidden_in_game(True)
        count += 1
    return count


def casts_shadow(ex):
    """#2438: explicit architecture casts; otherwise preserve the web flag (#2426)."""
    if "unrealArchitectureShadow" in ex:
        if ex["unrealArchitectureShadow"] is not True:
            raise RuntimeError("Invalid unrealArchitectureShadow: expected true")
        return True
    return ex.get("castShadow", True) is not False


def apply_shadows(by_id, extras):
    """Apply source off flags and explicitly turn architectural components ON, including reimports.
    Only source-tagged structural batches override the web; collision and small objects keep their prior rules.
    Unreal has no equivalent opaque receiveShadow switch. #2438 is a documented intentional difference.
    """
    count = 0
    for node_id, actor in by_id.items():
        want = casts_shadow(extras[node_id])
        if want and not extras[node_id].get("unrealArchitectureShadow"):
            continue
        comp = actor.get_component_by_class(unreal.StaticMeshComponent)
        if comp is None:
            raise RuntimeError(f"{node_id}: shadow policy requires a StaticMeshComponent")
        comp.set_editor_property("cast_shadow", want)
        count += not want
    return count


def zone_meshes(zone):
    for p in eal.list_assets(f"{GENERATED_ROOT}/{zone}/StaticMeshes", recursive=True, include_folder=False):
        mesh = eal.load_asset(p)
        if isinstance(mesh, unreal.StaticMesh):
            yield p, mesh


def apply_double_sided(zone):
    """Interchange leaves complex collision single-sided: a trace or a complex-as-simple body from behind a face went
    through it (the A/B entrance glass, #2299). The web counts every face from both sides, so every mesh gets
    double-sided complex collision. The flag lives on the BodySetup and is saved with the mesh."""
    count = 0
    for p, mesh in zone_meshes(zone):
        body = mesh.get_editor_property("body_setup")
        if body is None:
            raise RuntimeError(f"{p} has no BodySetup after the import")
        if not body.get_editor_property("double_sided_geometry"):
            body.set_editor_property("double_sided_geometry", True)
            count += 1
    return count


def zone_textures(zone):
    for p in eal.list_assets(f"{GENERATED_ROOT}/{zone}/Textures", recursive=True, include_folder=False):
        texture = eal.load_asset(p)
        if isinstance(texture, unreal.Texture2D):
            yield p, texture


def apply_texture_mips(zone):
    """#2498: Interchange's texture pipeline imports a non-power-of-two image with MipGenSettings NoMipmaps. Without
    mips a distant surface samples single texels: the A/B/C windows' soldier atlas (256 x 320) aliased into bright
    arcs above the frames whenever no temporal AA hid it (FXAA, the Linux profile). The web's WebGL2 builds mips for
    every canvas, whatever its size, and UE 5.8 builds them for these sizes too (the soldier atlas: 9 levels)."""
    count = 0
    for _p, texture in zone_textures(zone):
        if texture.get_editor_property("mip_gen_settings") == unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS:
            texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
            count += 1
    return count


def check_texture_mips(zone):
    """Every imported image of the zone has mips (#2498), also after a restart."""
    textures = list(zone_textures(zone))
    flat = [p for p, t in textures if t.get_editor_property("mip_gen_settings") == unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS]
    if flat:
        raise RuntimeError(f"{zone}: {len(flat)} of {len(textures)} imported textures have no mips, e.g. {flat[:3]}: run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_TEXTURE_MIPS zone {zone}: {len(textures)} imported textures with mips")


def stair_daylight_meshes(zone, extras, by_id):
    meshes = {}
    for node_id, ex in extras.items():
        if ex.get("stairDaylight") is not True:
            continue
        actor = by_id[node_id]
        if ex.get("source") != stair_daylight.SOURCE_BY_ZONE.get(zone) or not isinstance(actor, unreal.StaticMeshActor):
            raise RuntimeError(f"Unexpected stair daylight actor: {zone}/{node_id}")
        mesh = actor.static_mesh_component.static_mesh
        if not mesh or len(mesh.static_materials) != 1:
            raise RuntimeError(f"Expected one stair daylight material slot: {zone}/{node_id}")
        meshes[mesh.get_path_name()] = mesh
    if zone in stair_daylight.SOURCE_BY_ZONE and not meshes:
        raise RuntimeError(f"No exported stair daylight meshes in {zone}")
    return meshes


def apply_materials(zone, table, daylight_meshes):
    """Replace imported material instances whose key matches a rule in material-map.json by the hand-made material."""
    # optional "mesh": a regex on the StaticMesh asset name (= the id of the first export node using it, #2282), for
    # keys whose web texture differs per surface (one shared tile key covers hall/wet-room tiles, paving and boards)
    rules = [(re.compile(r["match"]), re.compile(r["mesh"]) if r.get("mesh") else None, r["material"]) for r in table.get("rules", [])]
    loaded, replaced, daylight_assigned = {}, 0, set()
    for p in eal.list_assets(f"{GENERATED_ROOT}/{zone}/StaticMeshes", recursive=True, include_folder=False):
        mesh = eal.load_asset(p)
        if not isinstance(mesh, unreal.StaticMesh):
            continue
        slots, changed = list(mesh.static_materials), False
        for slot in slots:
            key = slot.material_interface.get_name() if slot.material_interface else ""
            target = next((m for rx, mx, m in rules if rx.search(key) and (mx is None or mx.search(mesh.get_name()))), None)
            if mesh.get_path_name() in daylight_meshes:
                if target != stair_daylight.object_path(stair_daylight.LEGACY):
                    raise RuntimeError(f"Stair daylight source no longer uses the lamp bake: {mesh.get_path_name()}")
                target = stair_daylight.object_path(stair_daylight.MATERIAL)
                daylight_assigned.add(mesh.get_path_name())
            if target is None:
                continue
            if target not in loaded:
                loaded[target] = eal.load_asset(target)
                if loaded[target] is None:
                    raise RuntimeError(f"material-map.json names {target}, which does not exist: run tools/unreal-engine/python/build_materials.py")
            slot.material_interface = loaded[target]
            changed, replaced = True, replaced + 1
        if changed:
            mesh.set_editor_property("static_materials", slots)
    if daylight_assigned != set(daylight_meshes):
        raise RuntimeError(f"Could not assign stair daylight in {zone}: {set(daylight_meshes) - daylight_assigned}")
    if daylight_assigned:
        editor = static_mesh_editor()
        for mesh in daylight_meshes.values():
            settings = editor.get_lod_build_settings(mesh, 0)
            if not settings.get_editor_property("bUseFullPrecisionUVs"):
                settings.set_editor_property("bUseFullPrecisionUVs", True)
                editor.set_lod_build_settings(mesh, 0, settings)
    return replaced


def check_stair_daylight(zone, extras):
    by_id = {actor.get_actor_label(): actor for actor in level_actors()}
    meshes = stair_daylight_meshes(zone, extras, by_id)
    if not meshes:
        return
    editor = static_mesh_editor()
    slot_path = stair_daylight.object_path(stair_daylight.MATERIAL)
    for path, mesh in meshes.items():
        material = mesh.static_materials[0].material_interface
        if (not material or material.get_path_name() != slot_path
                or editor.get_num_uv_channels(mesh, 0) < 1
                or not editor.get_lod_build_settings(mesh, 0).get_editor_property("bUseFullPrecisionUVs")):
            raise RuntimeError(f"Missing stair daylight material or full-precision UV0: {path}")
    unreal.log(f"LUNDEN_STAIR_DAYLIGHT {zone}: {len(meshes)} saved static meshes with daylight material and UV0")


# BasePropertyOverrides flags and the value each one guards; the ones MaterialInstanceBasePropertyOverrides lacks on
# this engine (5.8.4 has no override_is_thin_surface) are left out at run time
OVERRIDES = (("override_blend_mode", "blend_mode"), ("override_two_sided", "two_sided"),
             ("override_opacity_mask_clip_value", "opacity_mask_clip_value"), ("override_shading_model", "shading_model"),
             ("override_dithered_lod_transition", "dithered_lod_transition"),
             ("override_cast_dynamic_shadow_as_masked", "cast_dynamic_shadow_as_masked"),
             ("override_is_thin_surface", "is_thin_surface"))


def known_overrides():
    probe, out = unreal.MaterialInstanceBasePropertyOverrides(), []
    for flag, value in OVERRIDES:
        try:
            probe.get_editor_property(flag)
            probe.get_editor_property(value)
        except Exception:
            continue
        out.append((flag, value))
    return out


def effective_overrides(mi):
    """The base property overrides mi gets from itself and its instance parents (nearest wins), as one struct."""
    chain, x = [], mi
    while isinstance(x, unreal.MaterialInstance):
        chain.append(x)
        x = x.get_editor_property("parent")
    out = unreal.MaterialInstanceBasePropertyOverrides()
    pairs = known_overrides()
    for inst in reversed(chain):  # farthest first, so the nearest override is written last
        o = inst.get_editor_property("base_property_overrides")
        for flag, value in pairs:
            if o.get_editor_property(flag):
                out.set_editor_property(flag, True)
                out.set_editor_property(value, o.get_editor_property(value))
    return out


def vertex_color_masters(table):
    """(key regex, {Interchange glTF master path: project vertex-colour master path}) from material-map.json."""
    vc = table.get("vertexColor") or {}
    return re.compile(vc.get("match", "_vc")), dict(vc.get("masters", {}))


TEXTURED = "bHasBaseColorTexture"  # Interchange's static switch: its textured base colour path multiplies the vertex colour


def textured(mi):
    """True when Interchange's own master already draws mi's vertex colour: MF_BaseColor multiplies the vertex colour
    only in its base-colour-texture branch (the static switch bHasBaseColorTexture; the furnishing images, #2289)."""
    try:
        return bool(unreal.MaterialEditingLibrary.get_material_instance_static_switch_parameter_value(mi, TEXTURED))
    except Exception:
        return False


def apply_vertex_color(zone, table):
    """#2321: Interchange's glTF masters (M_Default, M_Unlit) ignore the meshes' vertex colours (COLOR_0, imported
    onto the StaticMesh), so a key whose web material has vertexColors (`_vc`) and white or light base colour came out
    white: the plants, fruit and bridge railings. (Its textured branch, bHasBaseColorTexture, does multiply them: those
    instances, the furnishing images of #2289, stay as they are.) Each other such instance of the zone is re-parented from its
    Interchange parent (MI_Default_Opaque, ..._DS, ...) onto the project's copy of the same glTF master that multiplies
    the vertex colour in (material-map.json `vertexColor`, built by build_materials.py). The parameters keep their names
    and values; the parent chain's blend, two-sided and mask overrides are copied onto the instance itself."""
    rx, masters = vertex_color_masters(table)
    loaded, done, kept = {}, set(), set()
    for p in eal.list_assets(f"{GENERATED_ROOT}/{zone}/StaticMeshes", recursive=True, include_folder=False):
        mesh = eal.load_asset(p)
        if not isinstance(mesh, unreal.StaticMesh):
            continue
        for slot in mesh.static_materials:
            mi = slot.material_interface
            if not isinstance(mi, unreal.MaterialInstanceConstant) or not rx.search(mi.get_name()):
                continue
            if mi.get_path_name() in done or not mi.get_path_name().startswith(f"{GENERATED_ROOT}/{zone}/"):
                continue  # once per instance; a rule's hand-made material is not the import's to change
            base = mi.get_base_material().get_path_name()
            if base in masters.values():
                done.add(mi.get_path_name())
                continue
            if mi.get_path_name() in kept or textured(mi):
                kept.add(mi.get_path_name())
                continue
            done.add(mi.get_path_name())
            target = masters.get(base)
            if target is None:
                raise RuntimeError(f"{mi.get_path_name()} (vertex colours) has glTF master {base}, which material-map.json "
                                   f"`vertexColor.masters` does not map: add its vertex-colour copy")
            if target not in loaded:
                loaded[target] = eal.load_asset(target)
                if loaded[target] is None:
                    raise RuntimeError(f"material-map.json names {target}, which does not exist: run tools/unreal-engine/python/build_materials.py")
            blend = mi.get_blend_mode()
            overrides = effective_overrides(mi)
            unreal.MaterialEditingLibrary.set_material_instance_parent(mi, loaded[target])
            mi.set_editor_property("base_property_overrides", overrides)
            unreal.MaterialEditingLibrary.update_material_instance(mi)
            if mi.get_blend_mode() != blend:
                raise RuntimeError(f"{mi.get_path_name()}: blend mode {blend} became {mi.get_blend_mode()} on the vertex-colour master")
    unreal.log(f"LUNDEN_IMPORT_VERTEX_COLOR zone {zone}: {len(done)} vertex-coloured instances on a vertex-colour master, "
               f"{len(kept)} textured ones on Interchange's master (its texture branch draws the vertex colour)")
    return len(done)


def check_vertex_color(zone, table, checked_garage, start_night_sources):
    """--check (#2321): every vertex-coloured key's instance in the zone draws the vertex colour."""
    rx, masters = vertex_color_masters(table)
    wanted, bad, seen = set(masters.values()), [], set()
    vc_sources = {v.split(".")[0] for v in wanted}
    wanted |= {f"{path}.{path.rsplit('/', 1)[-1]}" for path, spec in table["materials"].items()  # #2792, #2963, #2783, #2798: their frost, snow, snow-cap and wet copies
               if spec.get("graph") in ("gltf-frost", "gltf-season-snow", "gltf-snowcap", "gltf-wet") and str(spec.get("from")).split(".")[0] in vc_sources}
    for _, mesh in zone_meshes(zone):
        for slot in mesh.static_materials:
            mi = slot.material_interface
            if mi is None or not rx.search(mi.get_name()) or mi.get_path_name() in seen:
                continue
            seen.add(mi.get_path_name())
            if not mi.get_path_name().startswith(f"{GENERATED_ROOT}/{zone}/"):
                continue  # a rule's hand-made material: tests/test_materials.py checks that it uses the vertex colour
            if mi.get_path_name() in checked_garage:
                continue  # the garage and unlit material checks already verified the vertex-colour graph
            source = start_night_sources.get(mi.get_path_name(), mi)
            if source.get_base_material().get_path_name() not in wanted and not textured(source):
                bad.append(f"{mi.get_name()} ({mi.get_base_material().get_path_name()})")
    if bad:
        raise RuntimeError(f"{zone}: {len(bad)} vertex-coloured keys on a master without vertex colour, e.g. {bad[:3]}: run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_VERTEX_COLOR zone {zone}: {len(seen)} vertex-coloured keys, each drawing its vertex colour")


def unlit_labels(measurements):
    """#2424/#2435: source descriptors for every exported Basic, including plain/vertex-coloured surfaces."""
    return {k: v for k, v in measurements.get("materials", {}).items()
            if v.get("unlit") and not v.get("garageBake") and not k.endswith("_patio_string_bulb")}


def label_master(table):
    entry = table.get("unlitLabel") or {}
    if not entry.get("master") or not entry.get("from"):
        raise RuntimeError("material-map.json has no unlitLabel master/from (#2435)")
    return entry["from"], entry["master"]


def instance_scalar(mi, name):
    for v in mi.get_editor_property("scalar_parameter_values"):
        if str(v.get_editor_property("parameter_info").get_editor_property("name")) == name:
            return v.get_editor_property("parameter_value")
    return None


def label_scalars(info):
    """An unlit label's own numbers: the power-cut share, and the cut-out's threshold (#3096: Interchange leaves the glTF
    master's AlphaCutoff at 0, so the empty part of the gym's lettering was drawn as a black strip)."""
    return {"PowerCut": float(info.get("powerCut", 1)), **({"AlphaCutoff": float(info["alphaCutoff"])} if info.get("alphaCutoff") else {})}


def baked_unlit(mi, table):
    """Existing source stairwell rules own their power/display graph; never replace it with the generic Basic copy."""
    base = mi.get_base_material()
    spec = table["materials"].get(base.get_path_name().split(".")[0], {})
    return (spec.get("graph") == "baked-light"
            and base.get_editor_property("shading_model") == unreal.MaterialShadingModel.MSM_UNLIT)


def unlit_target(mi, info, table):
    """Same unlit/display/power graph for plain Basic and labels; only plain VC needs the VC copy."""
    # (#2801: a named interaction label carries its canvas in the GLB without a texture id: `textured`)
    expected_texture = bool(info.get("texture") or info.get("map") or info.get("textured"))
    if textured(mi) != expected_texture:
        raise RuntimeError("Unlit source base-colour texture mismatch: " + mi.get_path_name())
    return garage_materials.target_for(mi, info, table)


def prepare_unlit_vertex_material(table, labels, check_only):
    # The garage VC graph already has precisely the generic Basic inputs: COLOR_0, display gain and PowerCut.
    if not any(v.get("vertexColors") and not (v.get("texture") or v.get("map")) for v in labels.values()):
        return
    from build_materials import build_entries, check
    spec = {garage_materials.VC_PATH: garage_materials.vc_spec(table)}
    if check_only:
        check({"materials": spec})
    else:
        build_entries(spec)


def apply_unlit_labels(zone, table, labels):
    """#2424/#2435: retain plain Basic colours, vertex colours and mapped labels as unlit. The export writes them with
    KHR_materials_unlit, so Interchange gives each an instance of its unlit master (M_Unlit, the base colour texture as
    EmissiveColor). Each is re-parented onto the project's copy that multiplies the display gain and the power supply in
    (material-map.json `unlitLabel`), and gets the export's power-cut share as its PowerCut parameter. Like the
    vertex-colour step the instance keeps its parameters, texture switch and the parent chain's overrides."""
    if not labels:
        return 0
    source, _ = label_master(table)
    targets, done = {}, set()
    for _, mesh in zone_meshes(zone):
        for slot in mesh.static_materials:
            mi = slot.material_interface
            if not isinstance(mi, unreal.MaterialInstanceConstant) or mi.get_name() not in labels or mi.get_path_name() in done:
                continue
            if not mi.get_path_name().startswith(f"{GENERATED_ROOT}/{zone}/"):
                if baked_unlit(mi, table):
                    continue
                raise RuntimeError(f"{mi.get_name()}: a material-map.json rule replaces an unlit label (its image would be lost)")
            done.add(mi.get_path_name())
            target_path = unlit_target(mi, labels[mi.get_name()], table)
            base = mi.get_base_material().get_path_name()
            if base != target_path:
                original_vc = table["vertexColor"]["masters"][source + "." + source.rsplit("/", 1)[-1]]
                if base.split(".")[0] != source and base != original_vc:
                    raise RuntimeError(f"{mi.get_path_name()} (an unlit web label) has master {base}, not {source}: "
                                       "the export lost KHR_materials_unlit")
                if target_path not in targets:
                    targets[target_path] = eal.load_asset(target_path)
                    if targets[target_path] is None:
                        raise RuntimeError(f"material-map.json names {target_path}, which does not exist (prepare_generated_materials)")
                blend, overrides = mi.get_blend_mode(), effective_overrides(mi)
                unreal.MaterialEditingLibrary.set_material_instance_parent(mi, targets[target_path])
                mi.set_editor_property("base_property_overrides", overrides)
                if mi.get_blend_mode() != blend or unlit_target(mi, labels[mi.get_name()], table) != target_path:
                    raise RuntimeError(f"{mi.get_path_name()}: blend mode or base colour texture changed on the unlit label master")
            # written as a struct: a master built in this commandlet does not yet expose its names to the setters
            wanted = label_scalars(labels[mi.get_name()])
            scalars = [v for v in mi.get_editor_property("scalar_parameter_values")
                       if str(v.get_editor_property("parameter_info").get_editor_property("name")) not in wanted]
            for name, number in wanted.items():
                info = unreal.MaterialParameterInfo()
                info.set_editor_property("name", name)
                value = unreal.ScalarParameterValue()
                value.set_editor_property("parameter_info", info)
                value.set_editor_property("parameter_value", number)
                scalars.append(value)
            mi.set_editor_property("scalar_parameter_values", scalars)
            unreal.MaterialEditingLibrary.update_material_instance(mi)
    dimmed = sum(1 for p in done if labels[p.rsplit(".", 1)[-1]].get("powerCut", 1) < 1)
    unreal.log(f"LUNDEN_IMPORT_UNLIT_LABELS zone {zone}: {len(done)} unlit source instances, "
               f"{dimmed} dimmed by a power cut")
    return len(done)


def check_unlit_labels(zone, table, labels):
    """--check: every generic Basic keeps its unlit model, optional texture/vertex colour and power share."""
    if not labels:
        return
    bad, seen = [], set()
    for _, mesh in zone_meshes(zone):
        for slot in mesh.static_materials:
            mi = slot.material_interface
            if mi is None or mi.get_name() not in labels or mi.get_path_name() in seen:
                continue
            seen.add(mi.get_path_name())
            if baked_unlit(mi, table):
                continue
            target_path = unlit_target(mi, labels[mi.get_name()], table)
            base = mi.get_base_material()
            wanted = label_scalars(labels[mi.get_name()])
            have = {name: instance_scalar(mi, name) if isinstance(mi, unreal.MaterialInstanceConstant) else None for name in wanted}
            if (base.get_path_name() != target_path or base.get_editor_property("shading_model") != unreal.MaterialShadingModel.MSM_UNLIT
                    or any(have[name] is None or abs(have[name] - number) > 1e-4 for name, number in wanted.items())):
                bad.append(f"{mi.get_name()} ({base.get_path_name()}, {have}, want {wanted})")
    if bad:
        raise RuntimeError(f"{zone}: {len(bad)} web unlit labels are lit or lost their image or power share, e.g. {bad[:3]}: run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_UNLIT_LABELS zone {zone}: {len(seen)} unlit label keys, each unlit with its source map/vertex colour and power share")
    return seen


def emissive_instances(zone, sources, glb_path):
    """Each actual imported emissive once; mapped/custom materials retain their own graph contract."""
    seen, seen_keys = set(), set()
    wanted = {m["name"] for m in glb_json(glb_path).get("materials", []) if m.get("name") in sources}
    for _, mesh in zone_meshes(zone):
        for slot in mesh.static_materials:
            mi = slot.material_interface
            if mi is None or mi.get_name() not in wanted or mi.get_path_name() in seen:
                continue
            seen.add(mi.get_path_name())
            seen_keys.add(mi.get_name())
            if not isinstance(mi, unreal.MaterialInstanceConstant) or not mi.get_path_name().startswith(f"{GENERATED_ROOT}/{zone}/"):
                raise RuntimeError(f"{mi.get_path_name()}: source emissive key replaced by a custom material")
            yield mi, sources[mi.get_name()]
    if wanted != seen_keys:
        raise RuntimeError(f"{zone}: imported source emissive keys missing: {sorted(wanted - seen_keys)}")


def apply_emissive(zone, sources, glb_path):
    """#2460: reconstruct source radiance, not a cumulative correction of Interchange's current factor."""
    count = 0
    edit = unreal.MaterialEditingLibrary
    for mi, rgb in emissive_instances(zone, sources, glb_path):
        vectors = set(map(str, edit.get_vector_parameter_names(mi)))
        scalars = set(map(str, edit.get_scalar_parameter_names(mi)))
        if "EmissiveFactor" not in vectors or "EmissiveStrength" not in scalars:
            raise RuntimeError(f"{mi.get_path_name()}: glTF emissive factor/strength inputs are missing")
        # Source GLBs may fold intensity into Factor, Strength, or both. Write both from the descriptor once.
        # UE's setters return False when a parameter already holds the requested value (e.g. EmissiveStrength == 1.0),
        # so verify the stored values explicitly after updating the instance.
        edit.set_material_instance_vector_parameter_value(mi, "EmissiveFactor", unreal.LinearColor(*rgb, 1))
        edit.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", 1.0)
        edit.update_material_instance(mi)
        actual_v = edit.get_material_instance_vector_parameter_value(mi, "EmissiveFactor")
        actual_s = edit.get_material_instance_scalar_parameter_value(mi, "EmissiveStrength")
        if any(abs(a - b) > 1e-5 * max(1.0, abs(b)) for a, b in zip((actual_v.r, actual_v.g, actual_v.b), rgb)) or abs(actual_s - 1.0) > 1e-5:
            raise RuntimeError(f"{mi.get_path_name()}: could not preserve the source emissive radiance ({(actual_v.r, actual_v.g, actual_v.b)} x {actual_s}, wanted {rgb} x 1.0)")
        count += 1
    unreal.log(f"LUNDEN_IMPORT_EMISSIVE zone {zone}: {count} source factors in display units")
    return count


def check_emissive(zone, sources, glb_path):
    count = 0
    edit = unreal.MaterialEditingLibrary
    for mi, want in emissive_instances(zone, sources, glb_path):
        value = edit.get_material_instance_vector_parameter_value(mi, "EmissiveFactor")
        actual = (value.r, value.g, value.b)
        strength = edit.get_material_instance_scalar_parameter_value(mi, "EmissiveStrength")
        if any(abs(a - b) > 1e-5 * max(1.0, abs(b)) for a, b in zip(actual, want)) or abs(strength - 1) > 1e-5:
            raise RuntimeError(f"{mi.get_path_name()}: emissive {actual} x {strength}, wanted source {want} x 1")
        count += 1
    unreal.log(f"LUNDEN_IMPORT_EMISSIVE zone {zone}: {count} source emissives checked")
    return count


def instance_overrides(table, zone):
    """#2440: material-map.json `instanceOverrides.entries` that apply to the zone, with their key regex."""
    entries = (table.get("instanceOverrides") or {}).get("entries", [])
    return [(re.compile(e["match"]), e) for e in entries if not e.get("zones") or zone in e["zones"]]


def imported_instances(zone):
    """Yield each instance owned by this zone once. Authored replacements have their own rules."""
    prefix, seen = f"{GENERATED_ROOT}/{zone}/", set()
    for _, mesh in zone_meshes(zone):
        for slot in mesh.static_materials:
            mi = slot.material_interface
            if not isinstance(mi, unreal.MaterialInstanceConstant):
                continue
            path = mi.get_path_name()
            if path.startswith(prefix) and path not in seen:
                seen.add(path)
                yield mi


def overridden_instances(zone, table):
    """Yield the first zone-scoped instanceOverrides entry matching each imported instance (entries with `mesh` change a
    copy per mesh instead, mesh_overrides)."""
    entries = [(rx, e) for rx, e in instance_overrides(table, zone) if not e.get("mesh")]
    if not entries:
        return
    for mi in imported_instances(zone):
        entry = next((e for rx, e in entries if rx.search(mi.get_name())), None)
        if entry is not None:
            yield mi, entry


MESH_COPY = "__mesh"  # #2792: <key>__mesh<n>, the copy of a key's instance for the meshes a `mesh` entry names


def mesh_overrides(zone, table):
    """#2792: yield (mesh, slot index, entry) for every slot of a mesh whose asset name matches a zone-scoped
    instanceOverrides entry's `mesh` regex and whose instance key matches its `match`: the key's instance is shared with
    meshes the entry does not name (the bus-stop furniture's key also draws the campus window frames), so the override
    goes onto a copy of the instance for those meshes only."""
    entries = [(rx, re.compile(e["mesh"]), e) for rx, e in instance_overrides(table, zone) if e.get("mesh")]
    if not entries:
        return
    for _, mesh in zone_meshes(zone):
        for i, slot in enumerate(mesh.static_materials):
            mi = slot.material_interface
            if not isinstance(mi, unreal.MaterialInstanceConstant) or not mi.get_path_name().startswith(f"{GENERATED_ROOT}/{zone}/"):
                continue
            key = re.sub(MESH_COPY + r"\d+$", "", mi.get_name())
            entry = next((e for rx, mx, e in entries if rx.search(key) and mx.search(mesh.get_name())), None)
            if entry is not None:
                yield mesh, i, entry


def apply_gltf_translucency(zone, table, check_only=False):
    """#2459: move the standard lit alpha-blended glTF instances to the common forward master."""
    target_path = table["gltfTranslucency"]["master"]
    source_path = table["materials"][target_path.split(".")[0]]["from"]
    target = eal.load_asset(target_path)
    if target is None:
        raise RuntimeError(f"Missing generated translucent master {target_path}")
    blend = unreal.BlendMode.BLEND_TRANSLUCENT
    count, missing = 0, []
    for mi in imported_instances(zone):
        base = mi.get_base_material().get_path_name()
        if mi.get_blend_mode() != blend or base not in (source_path, target_path):
            continue
        if base == source_path:
            if check_only:
                missing.append(mi.get_name())
                continue
            overrides = effective_overrides(mi)
            unreal.MaterialEditingLibrary.set_material_instance_parent(mi, target)
            mi.set_editor_property("base_property_overrides", overrides)
            unreal.MaterialEditingLibrary.update_material_instance(mi)
            if mi.get_blend_mode() != blend:
                raise RuntimeError(f"{mi.get_path_name()}: translucent blend lost on {target_path}")
        count += 1
    if missing:
        raise RuntimeError(f"{zone}: {len(missing)} standard translucent instances still on {source_path}: {missing[:3]}")
    unreal.log(f"LUNDEN_IMPORT_GLTF_TRANSLUCENCY zone {zone}: {count} translucent instances on {target_path}")


def apply_instance_overrides(zone, table):
    """#2440: change Interchange's own instance of a listed key instead of replacing it, so it keeps the export's colour,
    roughness, metalness and emissive. `blend: opaque` draws a translucent key opaque (Unreal lights a translucent surface
    from its translucency volume, which lit the patio beer at about 0.3 of an opaque surface and added blue sky light);
    `masters` re-parents the instance from its Interchange master onto the listed project copy (a `gltf-surface-forward`
    master: Surface ForwardShading instead of the volume), keeping the parent chain's blend and two-sided overrides."""
    loaded, done = {}, 0
    for mi, entry in overridden_instances(zone, table):
        blend = mi.get_blend_mode()
        overrides = effective_overrides(mi)
        masters = entry.get("masters") or {}
        if masters:
            base = mi.get_base_material().get_path_name()
            target = masters.get(base)
            if target is None:
                raise RuntimeError(f"{mi.get_path_name()} has glTF master {base}, which instanceOverrides entry {entry['match']} "
                                   f"does not map")
            if target not in loaded:
                loaded[target] = eal.load_asset(target)
                if loaded[target] is None:
                    raise RuntimeError(f"material-map.json names {target}, which does not exist: run tools/unreal-engine/python/build_materials.py")
            unreal.MaterialEditingLibrary.set_material_instance_parent(mi, loaded[target])
        if entry.get("blend") == "opaque":
            overrides.set_editor_property("override_blend_mode", True)
            overrides.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
        mi.set_editor_property("base_property_overrides", overrides)
        unreal.MaterialEditingLibrary.update_material_instance(mi)
        want = unreal.BlendMode.BLEND_OPAQUE if entry.get("blend") == "opaque" else blend
        if mi.get_blend_mode() != want:
            raise RuntimeError(f"{mi.get_path_name()}: blend mode {mi.get_blend_mode()} after the override, wanted {want}")
        done += 1
    copies = {}
    for mesh, i, entry in list(mesh_overrides(zone, table)):
        slots = list(mesh.static_materials)
        mi = slots[i].material_interface
        own = (mi.get_path_name(), entry["match"], entry["mesh"])  # #2798: one copy per entry (two entries may share a key)
        if own not in copies:
            folder, n = mi.get_path_name().rsplit("/", 1)[0], len(copies) + 1
            copy = eal.duplicate_asset(mi.get_path_name(), f"{folder}/{mi.get_name()}{MESH_COPY}{n}")
            if copy is None:
                raise RuntimeError(f"could not copy {mi.get_path_name()} for instanceOverrides entry {entry['match']}")
            base = copy.get_base_material().get_path_name()
            target = (entry.get("masters") or {}).get(base)
            if target is None:
                raise RuntimeError(f"{mi.get_path_name()} has master {base}, which instanceOverrides entry {entry['match']} does not map")
            if target not in loaded:
                loaded[target] = eal.load_asset(target)
                if loaded[target] is None:
                    raise RuntimeError(f"material-map.json names {target}, which does not exist: run tools/unreal-engine/python/build_materials.py")
            overrides = effective_overrides(mi)
            unreal.MaterialEditingLibrary.set_material_instance_parent(copy, loaded[target])
            copy.set_editor_property("base_property_overrides", overrides)
            unreal.MaterialEditingLibrary.update_material_instance(copy)
            if copy.get_blend_mode() != mi.get_blend_mode():
                raise RuntimeError(f"{copy.get_path_name()}: blend mode {copy.get_blend_mode()} after the override, wanted {mi.get_blend_mode()}")
            copies[own] = copy
        slots[i].material_interface = copies[own]
        mesh.set_editor_property("static_materials", slots)
        done += 1
    unreal.log(f"LUNDEN_IMPORT_INSTANCE_OVERRIDES zone {zone}: {done} imported instances or mesh slots changed")
    return done


WET_KIND = "WetKind"  # #2798: the gltf-wet copies' scalar parameter (python/wet_surface.py PARAMETER)


def wet_kind_slots(zone, table):
    """#2798: yield (instance, entry) for each imported instance (or #2792 mesh copy) of the zone that a material-map.json
    `instanceOverrides.wetKinds` entry names: `match` on the instance key, optional `mesh` on the mesh asset name."""
    rows = [(re.compile(e["match"]), re.compile(e["mesh"]) if e.get("mesh") else None, e)
            for e in (table.get("instanceOverrides") or {}).get("wetKinds", []) if not e.get("zones") or zone in e["zones"]]
    if not rows:
        return
    seen = set()
    for _, mesh in zone_meshes(zone):
        for slot in mesh.static_materials:
            mi = slot.material_interface
            if not isinstance(mi, unreal.MaterialInstanceConstant) or not mi.get_path_name().startswith(f"{GENERATED_ROOT}/{zone}/"):
                continue
            key = re.sub(MESH_COPY + r"\d+$", "", mi.get_name()).removesuffix(start_night.SUFFIX)  # (a START copy keeps the kind)
            entry = next((e for rx, mx, e in rows if rx.search(key) and (mx is None or mx.search(mesh.get_name()))), None)
            if entry is not None and mi.get_path_name() not in seen:
                seen.add(mi.get_path_name())
                yield mi, entry


def wet_kind_value(mi):
    names = {str(n) for n in unreal.MaterialEditingLibrary.get_scalar_parameter_names(mi.get_base_material())}
    return unreal.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi, WET_KIND) if WET_KIND in names else None


def apply_wet_kinds(zone, table):
    """#2798: set each listed instance's WetKind (the web's wetSurface / wetGround class of its key) on its wet copy."""
    import wet_surface
    done = 0
    for mi, entry in wet_kind_slots(zone, table):
        if wet_kind_value(mi) is None:
            raise RuntimeError(f"{mi.get_path_name()}: instanceOverrides.wetKinds {entry['match']} needs a wet master (it is on "
                               f"{mi.get_base_material().get_path_name()}, which has no {WET_KIND})")
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, WET_KIND, wet_surface.kind_index(entry["kind"]))
        unreal.MaterialEditingLibrary.update_material_instance(mi)
        done += 1
    unreal.log(f"LUNDEN_IMPORT_WET_KINDS zone {zone}: {done} instances wet by their kind")
    return done


def check_wet_kinds(zone, table):
    """--check (#2798): every listed instance is on a wet master with its kind's WetKind."""
    import wet_surface
    bad, n = [], 0
    for mi, entry in wet_kind_slots(zone, table):
        n += 1
        got, want = wet_kind_value(mi), wet_surface.kind_index(entry["kind"])
        if got is None or abs(got - want) > 1e-6:
            bad.append(f"{mi.get_name()} WetKind {got} on {mi.get_base_material().get_name()}, wanted {want} ({entry['kind']})")
    if bad:
        raise RuntimeError(f"{zone}: {len(bad)} instances without their wet kind, e.g. {bad[:3]}: run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_WET_KINDS zone {zone}: {n} instances, each with its wet kind")


def check_instance_overrides(zone, table):
    """--check (#2440): every imported instance an instanceOverrides entry matches carries the override."""
    bad, n = [], 0
    for mi, entry in overridden_instances(zone, table):
        n += 1
        if entry.get("blend") == "opaque" and mi.get_blend_mode() != unreal.BlendMode.BLEND_OPAQUE:
            bad.append(f"{mi.get_name()} is {mi.get_blend_mode()}, not opaque")
        masters = {v.split(".")[0] for v in (entry.get("masters") or {}).values()}
        if masters and mi.get_base_material().get_path_name().split(".")[0] not in masters:
            bad.append(f"{mi.get_name()} is on {mi.get_base_material().get_path_name()}, not {sorted(masters)}")
    for mesh, i, entry in mesh_overrides(zone, table):  # #2792: the named meshes wear a copy on the listed master
        n += 1
        mi = mesh.static_materials[i].material_interface
        masters = {v.split(".")[0] for v in (entry.get("masters") or {}).values()}
        if not re.search(MESH_COPY + r"\d+$", mi.get_name()) or mi.get_base_material().get_path_name().split(".")[0] not in masters:
            bad.append(f"{mesh.get_name()} slot {i} wears {mi.get_name()} on {mi.get_base_material().get_path_name()}, not a copy on {sorted(masters)}")
    if bad:
        raise RuntimeError(f"{zone}: {len(bad)} imported instances without their instanceOverrides entry, e.g. {bad[:3]}: run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_INSTANCE_OVERRIDES zone {zone}: {n} overridden instances, each as listed")


def clear_zone(zone):
    """Remove everything an earlier import wrote for the zone. EditorAssetLibrary.delete_directory is unusable at this
    size on 5.8.4: it left the .umap behind, logged "Error opening file" for every package and took > 7 minutes for
    l1007's 2,426 assets (reference gathering per asset). Generated/<zone>/ belongs to this importer alone, so when none
    of its packages is loaded the folder is removed on disk and the asset registry rescans it; otherwise (a level of the
    zone is open in this editor session) the slow editor deletion is used."""
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    unreal.SystemLibrary.collect_garbage()
    folder, disk = f"{GENERATED_ROOT}/{zone}", zone_disk_dir(zone)
    assets = eal.list_assets(folder, recursive=True, include_folder=False) if eal.does_directory_exist(folder) else []
    loaded = [p for p in assets if unreal.find_object(None, p) is not None]
    if loaded:
        unreal.log_warning(f"LUNDEN_IMPORT zone {zone}: {len(loaded)} packages are loaded (e.g. {loaded[0]}): deleting through the editor (slow)")
        eal.delete_directory(folder)
    if os.path.isdir(disk):
        shutil.rmtree(disk)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([folder], True)
    left = eal.list_assets(folder, recursive=True, include_folder=False) if eal.does_directory_exist(folder) else []
    if left:
        raise RuntimeError(f"{folder} still lists {len(left)} assets after clearing, e.g. {left[0]}")


def write_import_stamp(zone, glb_entry, manifest, map_sha, hedge_sha, content, asset_importer=None, label_power=None):
    fingerprint, n_actors, n_assets = content
    directory = zone_disk_dir(zone)
    files = package_files(zone)
    if not files:
        raise RuntimeError(f"{zone}: cannot stamp an import without package files")
    stamp = {"formatVersion": 1, "importer": "tools/unreal-engine/python/import_world.py", "importerVersion": IMPORTER_VERSION,
             "engine": unreal.SystemLibrary.get_engine_version(), "materialMap": map_sha, "hedgeImport": hedge_sha,
             **({"instancedUsage": instanced_signature(zone)} if instanced_signature(zone) else {}),
             **({"assetImporter": asset_importer} if asset_importer is not None else {}),
             "emissiveImport": emissive_import.signature(),
             **({"labelPower": label_power} if label_power else {}),
             **({"rackGlass": rack_glass.signature()} if zone == "l1007" else {}),
             **({"startNight": start_night.signature(zone)} if start_night.signature(zone) else {}),  # #2799
             "export": {"path": glb_entry["path"], "sha256": glb_entry["sha256"], "sourceCommit": manifest["sourceCommit"],
                        "sourceDirty": manifest["sourceDirty"], "sourceHash": manifest.get("sourceHash")},
             "level": None if asset_importer is not None else level_path(zone), "actors": n_actors, "assets": n_assets,
             "contentFingerprint": fingerprint,
             "bytes": sum(os.path.getsize(os.path.join(directory, p)) for p in files), "files": files}
    stamp_file = os.path.join(directory, STAMP)
    with open(stamp_file + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(stamp, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(stamp_file + ".tmp", stamp_file)
    return stamp


def import_skeletal_zone(zone, glb_path, glb_entry, manifest, map_sha, hedge_sha, adapter, rebuild, inspect,
                         force=False, check_only=False):
    """Run an art adapter under the ordinary manifest, hash and package-stamp contract.

    The adapter imports and inspects a folder of skeletal art. Its runtime actors are built separately into a
    derived level, so loading or rebinding those actors never changes the stamped zone's package files.
    """
    def file_sha(path):
        with open(path, "rb") as f:
            return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
    if isinstance(adapter, (list, tuple)):  # #3270: an adapter with a helper module it imports with (the ponies' coat)
        signature = hashlib.sha256("".join(file_sha(path) for path in adapter).encode()).hexdigest()
    else:
        signature = file_sha(adapter)
    folder = f"{GENERATED_ROOT}/{zone}"
    if check_only:
        check_stamp(zone, glb_entry, map_sha, hedge_sha, signature)
    else:
        current, why = stamp_current(zone, glb_entry, map_sha, hedge_sha, signature)
        if force or not current:
            unreal.log(f"LUNDEN_IMPORT zone {zone}: importing skeletal assets ({'forced' if force else why})")
            clear_zone(zone)
            rebuild(glb_path, folder)
            stamp = write_import_stamp(zone, glb_entry, manifest, map_sha, hedge_sha, inspect(folder), signature)
            unreal.log(f"LUNDEN_IMPORT zone {zone}: imported {len(stamp['files'])} skeletal package files")
            return
        unreal.log(f"LUNDEN_IMPORT zone {zone}: skipped, {why} ({len(read_stamp(zone)['files'])} package files byte-identical)")
    fingerprint, _, _ = inspect(folder)
    if fingerprint != read_stamp(zone)["contentFingerprint"]:
        raise RuntimeError(f"{zone}: current skeletal assets differ from their import fingerprint")
    unreal.log(f"LUNDEN_IMPORT_FINGERPRINT zone {zone}: {fingerprint[:16]} matches the stamp")


def import_zone(zone, glb_path, glb_entry, manifest, table, map_sha, hedge_sha, labels, garage_data=None, hedges=None,
                instanced_skip=(), emissives=None):
    folder = f"{GENERATED_ROOT}/{zone}"
    clear_zone(zone)
    # the actors go into a fresh blank (not World Partition) map, saved as Level_<zone> only after the import worked:
    # LevelEditorSubsystem.new_level would save an empty level at once and refuse the path after a failed import
    world = unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    params = unreal.ImportAssetParameters()
    params.is_automated = True
    source = unreal.InterchangeManager.create_source_data(glb_path)
    # scene import with the project's default glTF scene pipeline stack; assets go to <root>/<file name>/ = <zone>/
    if not unreal.InterchangeManager.get_interchange_manager_scripted().import_scene(GENERATED_ROOT, source, params):
        raise RuntimeError(f"Interchange scene import of {glb_path} failed")
    extras = node_extras(glb_path)
    by_id = apply_tags(extras)
    missing = sorted(i for i, ex in extras.items() if ex.get("kind") not in ("zone", None) and i not in by_id)
    if missing:
        raise RuntimeError(f"{zone}: {len(missing)} nodes have no actor after import, e.g. {missing[:5]}")
    collisions = apply_collision(by_id, extras)
    materials = apply_materials(zone, table, stair_daylight_meshes(zone, extras, by_id))
    apply_vertex_color(zone, table)  # after the rules: a key a rule maps keeps its hand-made material
    apply_unlit_labels(zone, table, labels)  # #2424/#2435: plain, vertex-coloured and textured Basic
    garage_materials.apply(zone, table, garage_data or {})  # #2404: actual Basic bake, maps and cut-outs remain unlit
    apply_instance_overrides(zone, table)  # #2440: beer becomes opaque before the translucent master selection
    apply_wet_kinds(zone, table)  # #2798: after the overrides (the wet copies and the mesh copies exist now)
    hedge_material.process(zone, hedges or {}, glb_path)
    apply_emissive(zone, emissives or {}, glb_path)
    apply_gltf_translucency(zone, table)  # before prepare_zone, which reads the blend mode for Nanite
    if zone == "l1007":
        rack_glass.apply(by_id, GENERATED_ROOT)
    start_night.apply(zone, by_id, GENERATED_ROOT)
    double = apply_double_sided(zone)
    mipped = apply_texture_mips(zone)
    shadows = apply_shadows(by_id, extras)
    prepare_zone(zone)
    if zone in instanced_materials.ZONES:  # #2550: build_vegetation.py draws these meshes as foliage instances
        instanced_materials.prepare_zone(zone, instanced_skip)
    if not unreal.EditorLoadingAndSavingUtils.save_map(world, level_path(zone)):
        raise RuntimeError(f"could not save {level_path(zone)}")
    eal.save_directory(folder, only_if_is_dirty=False, recursive=True)
    render_only = [node_id for node_id, ex in extras.items() if ex.get("noCollision") is True]
    if render_only:
        # Change the completed level, after Interchange and the mesh rebuild have finished
        # registering their collision bodies. The component profile remains as imported.
        world = unreal.EditorLoadingAndSavingUtils.load_map(level_path(zone))
        if not world:
            raise RuntimeError(f"could not reopen {level_path(zone)} for render collision policy")
        actors = {actor.get_name(): actor for actor in level_actors()}
        for node_id in render_only:
            actors[node_id].set_actor_enable_collision(False)
        if not unreal.EditorLoadingAndSavingUtils.save_map(world, level_path(zone)):
            raise RuntimeError(f"could not save render collision policy for {level_path(zone)}")
    content = content_fingerprint(zone)
    stamp = write_import_stamp(zone, glb_entry, manifest, map_sha, hedge_sha, content, label_power=label_signature(glb_path, labels))
    fingerprint, n_actors, n_assets = content
    unreal.log(f"LUNDEN_IMPORT zone {zone}: imported {glb_entry['path']} ({glb_entry['sha256'][:12]}) -> {folder}: "
               f"{n_actors} actors, {n_assets} assets, {len(stamp['files'])} files, {stamp['bytes']} bytes, {collisions} collision boxes, "
               f"{materials} material slots mapped, {double} meshes made double-sided, {mipped} textures given mips, {shadows} actors without cast shadow, fingerprint {fingerprint[:16]}")
    return stamp


# ---------------------------------------------------------------- checks
def load_level(zone):
    if not unreal.EditorLoadingAndSavingUtils.load_map(level_path(zone)):
        raise RuntimeError(f"{level_path(zone)} does not exist: import first")


def check_fixture(measurements):
    """Max error (cm) of the fixture markers and arrow tips against measurements.json, in the loaded fixture level."""
    actors = {a.get_name(): a for a in level_actors()}
    worst, found = 0.0, 0
    for p in measurements["fixture"]["points"]:
        a = actors.get(p["id"])
        if a is None:
            raise RuntimeError(f"fixture marker {p['id']} has no actor")
        loc = a.get_actor_location()
        got = [loc.x, loc.y, loc.z]
        err = sum((g - w) ** 2 for g, w in zip(got, p["unreal"])) ** 0.5
        unreal.log(f"LUNDEN_IMPORT_FIXTURE {p['id']}: got [{got[0]:.2f}, {got[1]:.2f}, {got[2]:.2f}], want {p['unreal']}, error {err:.3f} cm")
        worst, found = max(worst, err), found + 1
    for arrow in measurements["fixture"]["arrows"]:
        base, head = actors.get(arrow["id"]), actors.get(arrow["id"] + "__2")
        if base is None or head is None:
            raise RuntimeError(f"fixture arrow {arrow['id']} (or its head part) has no actor")
        origin, _extent = head.get_actor_bounds(False)
        b = base.get_actor_location()
        want = [b.x + arrow["unreal"][0], b.y + arrow["unreal"][1], b.z + arrow["unreal"][2]]  # the head's centre: 1 m along
        got = [origin.x, origin.y, origin.z]
        err = sum((g - w) ** 2 for g, w in zip(got, want)) ** 0.5
        unreal.log(f"LUNDEN_IMPORT_FIXTURE {arrow['id']} ({arrow['direction']}): tip at [{got[0]:.2f}, {got[1]:.2f}, {got[2]:.2f}], "
                   f"want {[round(w, 2) for w in want]} (direction {arrow['unreal']}), error {err:.3f} cm")
        worst, found = max(worst, err), found + 1
    if found < 4:
        raise RuntimeError(f"only {found} fixture markers found (need >= 4)")
    unreal.log(f"LUNDEN_IMPORT_FIXTURE max error {worst:.3f} cm over {found} markers (tolerance {TOLERANCE_CM} cm)")
    if worst > TOLERANCE_CM:
        raise RuntimeError(f"fixture markers are off by up to {worst:.2f} cm: Interchange's axis conversion differs from the target mapping (docs/development/unreal.md)")
    return worst


def check_ids(zone, glb_path):
    """Every door/window/light/furniture/interactive id exists as an actor name, label and first tag."""
    extras = node_extras(glb_path)
    want = sorted(i for i, ex in extras.items() if ex.get("kind") in ID_KINDS)
    actors = {a.get_name(): a for a in level_actors()}
    bad = [i for i in want if i not in actors or actors[i].get_actor_label() != i or not actors[i].tags or str(actors[i].tags[0]) != i]
    if bad:
        raise RuntimeError(f"{zone}: {len(bad)} of {len(want)} ids are missing as actor name/label/tag, e.g. {bad[:5]}")
    counts = {}
    for i in want:
        counts[extras[i]["kind"]] = counts.get(extras[i]["kind"], 0) + 1
    unreal.log(f"LUNDEN_IMPORT_IDS zone {zone}: {len(want)} ids present as actor name, label and tag {json.dumps(counts, sort_keys=True)}")


def check_collision(zone, glb_path):
    """Every `collision` node is a hidden BlockAll actor whose mesh has exactly one simple box (lost before #2297)."""
    extras = node_extras(glb_path)
    want = [i for i, ex in extras.items() if ex.get("kind") == "collision"]
    actors = {a.get_name(): a for a in level_actors()}
    bad = []
    for i in want:
        comp = actors[i].get_component_by_class(unreal.StaticMeshComponent) if i in actors else None
        if (comp is None or comp.static_mesh is None or simple_boxes(comp.static_mesh) != 1
                or str(comp.get_collision_profile_name()) != "BlockAll" or not actors[i].get_editor_property("hidden")):
            bad.append(i)
    if bad:
        raise RuntimeError(f"{zone}: {len(bad)} of {len(want)} collision actors lack a hidden BlockAll mesh with one simple box, e.g. {bad[:5]}")
    for node_id, ex in extras.items():
        if ex.get("noCollision") is not True:
            continue
        if actors[node_id].get_actor_enable_collision():
            raise RuntimeError(f"{zone}: {node_id} render mesh must leave collision to the explicit blockers")
    if want:
        unreal.log(f"LUNDEN_IMPORT_COLLISION zone {zone}: {len(want)} collision actors, each a hidden BlockAll mesh with one simple box")


def check_double_sided(zone):
    """Every mesh's complex collision is double-sided (#2299), also after a restart."""
    meshes = list(zone_meshes(zone))
    single = [p for p, mesh in meshes if not (mesh.get_editor_property("body_setup")
                                              and mesh.get_editor_property("body_setup").get_editor_property("double_sided_geometry"))]
    if single:
        raise RuntimeError(f"{zone}: {len(single)} of {len(meshes)} meshes have single-sided complex collision, e.g. {single[:3]}: run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_DOUBLE_SIDED zone {zone}: {len(meshes)} meshes with double-sided complex collision")


def check_shadows(zone, glb_path):
    """Every mesh actor follows source casting plus the explicit architecture exception (#2426, #2438)."""
    extras = node_extras(glb_path)
    bad, off, total = [], 0, 0
    for a in level_actors():
        ex = extras.get(a.get_name())
        comp = a.get_component_by_class(unreal.StaticMeshComponent)
        if ex is None or comp is None or comp.static_mesh is None:
            continue
        total += 1
        want = casts_shadow(ex)
        off += not want
        if bool(comp.get_editor_property("cast_shadow")) != want:
            bad.append(f"{a.get_name()} (want {want})")
    if bad:
        raise RuntimeError(f"{zone}: {len(bad)} of {total} mesh actors violate their source/architecture shadow policy, e.g. {bad[:5]}: run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_SHADOW zone {zone}: {total} mesh actors, {off} without cast shadow under source/architecture policy, {total - off} casting")


def check_stamp(zone, glb_entry, map_sha, hedge_sha, asset_importer=None, label_power=None):
    ok, why = stamp_current(zone, glb_entry, map_sha, hedge_sha, asset_importer, label_power)
    if not ok:
        raise RuntimeError(f"{zone}: the import does not match the export ({why}): run import_world.py")
    unreal.log(f"LUNDEN_IMPORT_STAMP zone {zone}: {why}, {len(read_stamp(zone)['files'])} package files byte-identical")


def log_measures(zone, ids):
    """Log the world bounds (cm) of the named actors, e.g. --measure door_l0_x80_z0 for a round-trip check."""
    actors = {a.get_name(): a for a in level_actors()}
    for node_id in ids:
        a = actors.get(node_id)
        if a is None:
            continue
        lo, hi, stack = [float("inf")] * 3, [float("-inf")] * 3, [a]
        while stack:  # the object's actor and its attached part actors
            x = stack.pop()
            stack.extend(x.get_attached_actors())
            if x.get_component_by_class(unreal.StaticMeshComponent) is None:
                continue
            origin, extent = x.get_actor_bounds(False)
            for i, (o, e) in enumerate(((origin.x, extent.x), (origin.y, extent.y), (origin.z, extent.z))):
                lo[i], hi[i] = min(lo[i], o - e), max(hi[i], o + e)
        size = [h - l for h, l in zip(hi, lo)]
        unreal.log(f"LUNDEN_IMPORT_MEASURE zone {zone} {node_id}: bounds min [{lo[0]:.2f}, {lo[1]:.2f}, {lo[2]:.2f}] "
                   f"max [{hi[0]:.2f}, {hi[1]:.2f}, {hi[2]:.2f}] cm, size [{size[0]:.2f}, {size[1]:.2f}, {size[2]:.2f}] cm")


# ---------------------------------------------------------------- main
def main(argv):
    args = [a for a in argv if a]
    zones, force, check_only = None, "--force" in args, "--check" in args
    args = [a for a in args if a not in ("--force", "--check")]
    measure = []
    if "--measure" in args:
        i = args.index("--measure")
        measure = args[i + 1].split(",")
        del args[i:i + 2]
    if "--zones" in args:
        i = args.index("--zones")
        zones = set(args[i + 1].split(","))
        if "gard" in zones:
            zones.add(import_courtyard_cat.ZONE)
        del args[i:i + 2]
    export_dir = args[0] if args else os.path.join(project_dir(), "Import")
    manifest = read_manifest(export_dir)
    with open(os.path.join(export_dir, "measurements.json"), encoding="utf-8") as f:
        measurements = json.load(f)
    # Versioned materials can reference these textures before build_lighting runs.
    patio_glass_material.prepare_textures(measurements.get("site"), check_only=check_only)
    table, map_sha = material_map()
    hedges = hedge_material.entries(measurements.get("materials", {}))
    hedge_sha = hedge_material.import_signature(hedges)
    # #2550: the leaf-card slots get build_vegetation.py's versioned leaf instances, not the imported ones
    instanced_skip = set(measurements.get("vegetation", {}).get("look", {}).get("leafKeys", []))
    # All source profiles must be represented by an actual GLB primitive somewhere
    # in the complete export, even when this invocation imports only a zone subset.
    hedge_inventory = {entry["zone"]: hedge_material.expected_keys(glb_json(os.path.join(export_dir, entry["path"])), hedges)
                       for entry in manifest["files"] if entry["kind"] == "glb"}
    hedge_material.require_coverage("export", hedges, set().union(*hedge_inventory.values()))
    unreal.log(f"LUNDEN_IMPORT export from {manifest['sourceCommit']} (dirty: {manifest['sourceDirty']}), engine {unreal.SystemLibrary.get_engine_version()}"
               f"{', check only' if check_only else ''}{', forced' if force else ''}")
    duck_models = {m["zone"]: m for m in measurements["site"].get("riverDucks", {}).get("models", [])}
    # #2654: the other outdoor cats' model zones come with the courtyard, as Kanel's does
    cat_models = {m["zone"]: m for m in measurements.get("interaction", {}).get("outdoorCats", {}).get("cats", [])}
    # #2926: the butterflies they chase (one zone, both colours)
    butterfly_models = {m["zone"]: m for m in [measurements.get("interaction", {}).get("outdoorCats", {}).get("butterflies")] if m}
    if zones and "gard" in zones:
        zones.update(cat_models)
        zones.update(butterfly_models)
    # #2663: the squirrels' model zones come with the site, as the mallards' do
    hedgehog_models = {m["zone"]: m for m in [measurements["site"].get("hedgehogs")] if m}  # #3581
    squirrel_models = {m["zone"]: m for m in measurements["site"].get("squirrels", {}).get("animals", [])}
    # #2655: the indoor cat's model zones come with L1007
    indoor_models = {m["zone"]: m for m in measurements.get("interaction", {}).get("indoorCats", {}).get("cats", [])}
    cat_models.update(indoor_models)
    if zones and "l1007" in zones:
        zones.update(indoor_models)
    # #2664: the fish species meshes and the ring come with the site too
    fish_models = {m["zone"]: m for m in [measurements["site"].get("riverFish")] if m}
    # #2665: the river's flora, mussel and drift meshes come with the site too
    habitat_models = {m["zone"]: m for m in [measurements["site"].get("riverHabitat")] if m}
    # #2945: the small birds' and corvids' meshes come with the site too
    bird_models = {m["zone"]: m for m in [measurements["site"].get("smallBirds")] if m}
    if zones and "omgivning" in zones:
        zones.update(duck_models)
        zones.update(squirrel_models)
        zones.update(hedgehog_models)
        zones.update(fish_models)
        zones.update(habitat_models)
        zones.update(bird_models)
    pony_models = {m["zone"]: m for m in measurements["site"].get("paddockPonies", {}).get("models", [])}  # #2658
    if zones and "paddock" in zones:
        zones.update(pony_models)
    entries = [e for e in manifest["files"] if e["kind"] == "glb" and (not zones or e["zone"] in zones)]
    if any(e["zone"] in ("fond", "omgivning") for e in entries):
        prepare_landscape_materials(table, check_only, measurements["site"].get("riverSurface"))
    labels = unlit_labels(measurements)
    emissives = emissive_import.values(measurements.get("materials", {}))
    garage_data = garage_materials.entries(measurements)
    if any(entry["zone"] in stair_daylight.SOURCE_BY_ZONE for entry in entries):
        data = measurements["site"].get("stairDaylight")
        if data is None:
            raise RuntimeError("Missing stair daylight coefficients: rerun export-world.mjs")
        table["materials"][stair_daylight.MATERIAL] = stair_daylight.spec(table["materials"][stair_daylight.LEGACY], data)
        if check_only:  # #2521: the detail texture the master samples
            if not stair_daylight.check_texture(unreal, data):
                raise RuntimeError(f"Missing or stale {stair_daylight.TEXTURE}: run import_world.py")
        else:
            what = stair_daylight.build_texture(unreal, data, os.path.join(repo_root(), "unreal", "Lunden", "Saved", "stair-detail"))
            unreal.log(f"LUNDEN_STAIR_DETAIL {stair_daylight.TEXTURE}: {what}")
    if any(entry["zone"] == "kvarteret" for entry in entries):
        site_glass.set_source(table["materials"], measurements)
    set_translucent_light(table["materials"], measurements)  # #2810: every import builds or checks the common translucent master
    if entries:  # Generated material dependencies must exist before the zone rules load their instances.
        prepare_generated_materials(table, check_only)
        prepare_unlit_vertex_material(table, labels, check_only)
    if not check_only and any(e["zone"] == "kvarteret" for e in entries):
        garage_materials.prepare(table, garage_data)
    for entry in entries:
        zone, glb_path = entry["zone"], os.path.join(export_dir, entry["path"])
        if zone == import_courtyard_cat.ZONE:
            cat = measurements["interaction"]["courtyardCat"]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, import_courtyard_cat.__file__,
                                 partial(import_courtyard_cat.import_assets, spec=cat, overrides=effective_overrides),
                                 partial(import_courtyard_cat.fingerprint, spec=cat), force, check_only)
            continue
        if zone in cat_models:
            cat = cat_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, import_courtyard_cat.__file__,
                                 partial(import_courtyard_cat.import_assets, spec=cat, overrides=effective_overrides,
                                         coat=import_courtyard_cat.CAT_COAT),
                                 partial(import_courtyard_cat.fingerprint, spec=cat, coat=import_courtyard_cat.CAT_COAT), force, check_only)
            continue
        if zone in butterfly_models:
            import cat_butterflies
            model = butterfly_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, cat_butterflies.__file__,
                                 partial(cat_butterflies.import_model, model=model, overrides=effective_overrides),
                                 partial(cat_butterflies.fingerprint, spec=model), force, check_only)
            continue
        if zone in duck_models:
            import river_ducks
            model = duck_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, river_ducks.__file__,
                                 partial(river_ducks.import_model, model=model, overrides=effective_overrides),
                                 partial(river_ducks.fingerprint, spec=model), force, check_only)
            continue
        if zone in pony_models:
            import paddock_ponies
            import pony_motion
            model = pony_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha,
                                 (paddock_ponies.__file__, pony_motion.__file__),
                                 partial(paddock_ponies.import_model, model=model, overrides=effective_overrides,
                                         motion=measurements["site"]["paddockPonies"].get("motion")),
                                 partial(paddock_ponies.fingerprint, spec=model), force, check_only)
            continue
        if zone in squirrel_models:
            import squirrels
            model = squirrel_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, squirrels.__file__,
                                 partial(squirrels.import_model, model=model, overrides=effective_overrides),
                                 partial(squirrels.fingerprint, spec=model), force, check_only)
            continue
        if zone in hedgehog_models:
            import hedgehogs
            import squirrels
            model = hedgehog_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, squirrels.__file__,  # (its importer)
                                 partial(hedgehogs.import_model, model=model, overrides=effective_overrides),
                                 partial(hedgehogs.fingerprint, spec=model), force, check_only)
            continue
        if zone in fish_models:
            import river_fish
            model = fish_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha,
                                 (river_fish.__file__, river_fish.river_shark.__file__),  # #2965: and the shark's materials
                                 partial(river_fish.import_model, model=model, overrides=effective_overrides),
                                 partial(river_fish.fingerprint, spec=model), force, check_only)
            continue
        if zone in bird_models:
            import small_birds
            model = bird_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, small_birds.__file__,
                                 partial(small_birds.import_model, model=model, overrides=effective_overrides),
                                 partial(small_birds.fingerprint, spec=model), force, check_only)
            continue
        if zone in habitat_models:
            import river_habitat
            model = habitat_models[zone]
            import_skeletal_zone(zone, glb_path, entry, manifest, map_sha, hedge_sha, river_habitat.__file__,
                                 partial(river_habitat.import_model, model=model, overrides=effective_overrides),
                                 partial(river_habitat.fingerprint, spec=model), force, check_only)
            continue
        shares = label_signature(glb_path, labels)
        if check_only:
            check_stamp(zone, entry, map_sha, hedge_sha, label_power=shares)
        else:
            current, why = stamp_current(zone, entry, map_sha, hedge_sha, label_power=shares)
            if current and not force:
                unreal.log(f"LUNDEN_IMPORT zone {zone}: skipped, {why} ({len(read_stamp(zone)['files'])} package files byte-identical)")
            else:
                unreal.log(f"LUNDEN_IMPORT zone {zone}: importing ({'forced' if force else why})")
                import_zone(zone, glb_path, entry, manifest, table, map_sha, hedge_sha, labels, garage_data, hedges=hedges,
                            instanced_skip=instanced_skip, emissives=emissives)
        load_level(zone)
        check_ids(zone, glb_path)
        check_collision(zone, glb_path)
        check_double_sided(zone)
        check_texture_mips(zone)
        check_shadows(zone, glb_path)
        checked_garage = garage_materials.check(zone, table, garage_data)
        checked_unlit = check_unlit_labels(zone, table, labels) or set()
        if zone == "l1007":
            rack_glass.apply({actor.get_actor_label(): actor for actor in level_actors()}, GENERATED_ROOT, check_only=True)
        start_night_sources = {}
        if zone in start_night.SURFACES:
            by_id = {actor.get_actor_label(): actor for actor in level_actors()}
            start_night_sources = start_night.apply(zone, by_id, GENERATED_ROOT, check_only=True)
        if zone == "kvarteret" and site_glass.PATH in table["materials"]:
            site_glass.check_meshes(mesh for _, mesh in zone_meshes(zone))
        check_vertex_color(zone, table, checked_garage | checked_unlit, start_night_sources)
        if zone in stair_daylight.SOURCE_BY_ZONE:
            check_stair_daylight(zone, node_extras(glb_path))
        check_instance_overrides(zone, table)
        check_wet_kinds(zone, table)  # #2798
        hedge_material.process(zone, hedges, glb_path, check_only=True)
        if zone in instanced_materials.ZONES:
            instanced_materials.prepare_zone(zone, instanced_skip, check_only=True)
        apply_gltf_translucency(zone, table, check_only=True)
        check_emissive(zone, emissives, glb_path)
        if zone == "fixture":
            check_fixture(measurements)
        log_measures(zone, measure)
        if check_only:
            fingerprint, _, _ = content_fingerprint(zone)
            want = read_stamp(zone)["contentFingerprint"]
            if fingerprint != want:
                raise RuntimeError(f"{zone}: content fingerprint {fingerprint[:16]} differs from the stamp's {want[:16]}")
            unreal.log(f"LUNDEN_IMPORT_FINGERPRINT zone {zone}: {fingerprint[:16]} matches the stamp")
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    unreal.log("LUNDEN_CHECK_OK" if check_only else "LUNDEN_IMPORT_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
