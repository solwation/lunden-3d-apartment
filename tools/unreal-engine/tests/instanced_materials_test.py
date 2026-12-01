#!/usr/bin/env python3
"""#2550: Generated materials that foliage instances draw get persisted InstancedStaticMeshes usage. Runs without Unreal:

    python3 tools/unreal-engine/tests/instanced_materials_test.py

A fake `unreal` module models the parts of MaterialEditingLibrary the helper uses, including the trap of the bug: the
editor reports a usage for the session (has_material_usage) without a saved override on the instance.
"""
import ast
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PYTHON = ROOT / "tools/unreal-engine/python"
sys.path.insert(0, str(PYTHON))
import instanced_materials as im  # noqa: E402

ISM = "ISM"


class Asset:
    def __init__(self, path, parent=None, usage=False, override=False):
        self.path, self.parent, self.usage, self.override = path, parent, usage, override
        self.saved = 0

    def get_path_name(self):
        return self.path

    def get_name(self):
        return self.path.rsplit("/", 1)[-1].split(".")[0]

    def get_editor_property(self, name):
        assert name == "parent"
        return self.parent


class Material(Asset):
    pass


class MaterialInstance(Asset):
    pass


class MaterialInstanceConstant(MaterialInstance):
    pass


class Slot:
    def __init__(self, material):
        self.material = material

    def get_editor_property(self, name):
        assert name == "material_interface"
        return self.material


class StaticMesh:
    def __init__(self, materials):
        self.slots = [Slot(m) for m in materials]

    def get_editor_property(self, name):
        assert name == "static_materials"
        return self.slots


def fake_unreal(meshes=None):
    logs = []

    class MEL:
        @staticmethod
        def has_material_usage(m, usage):
            assert usage == ISM
            node = m
            while node is not None:  # an instance inherits its base material's usage
                if node.usage or node.override:
                    return True
                node = node.parent
            return False

        @staticmethod
        def has_material_usage_override(m, usage):
            return m.override

        @staticmethod
        def set_material_usage_override(m, usage, value, persist):
            assert usage == ISM and value and persist
            m.override = True

        @staticmethod
        def set_base_material_usage(m, usage, value):
            assert usage == ISM and value
            m.usage = True

        @staticmethod
        def update_material_instance(m):
            pass

        @staticmethod
        def recompile_material(m):
            return []

    class EAL:
        @staticmethod
        def save_loaded_asset(asset, only_if_is_dirty=True):
            asset.saved += 1
            return True

        @staticmethod
        def does_directory_exist(folder):
            return folder in (meshes or {})

        @staticmethod
        def list_assets(folder, recursive=True, include_folder=False):
            return sorted((meshes or {})[folder])

        @staticmethod
        def load_asset(path):
            for found in (meshes or {}).values():
                if path in found:
                    return found[path]
            return None

    return types.SimpleNamespace(
        MaterialUsage=types.SimpleNamespace(MATUSAGE_INSTANCED_STATIC_MESHES=ISM),
        MaterialEditingLibrary=MEL, EditorAssetLibrary=EAL, Material=Material, MaterialInstance=MaterialInstance,
        MaterialInstanceConstant=MaterialInstanceConstant, StaticMesh=StaticMesh, log=logs.append, logs=logs)


GLTF = "/InterchangeAssets/gltf/M_Default.M_Default"
VEG = "/Game/Lunden/Generated/vegetation/Materials/"


def mic(name, parent, **kw):
    return MaterialInstanceConstant(VEG + name + "." + name, parent, **kw)


class InstancedMaterialsTest(unittest.TestCase):
    def test_issue_materials_get_a_saved_override(self):
        """The four #2550 materials: an engine glTF parent, a session-only usage and no override before the import."""
        engine = Material(GLTF)
        names = ["std_6e8342_r100_m0_ds", "std_48733c_r92_m0_vc_tex", "std_f2efe8_r100_m0_tex_birch",
                 "std_8a735f_r100_m0_tex_bark"]
        mats = [mic(n, engine) for n in names]
        mats[0].usage = True  # the editor's session usage must not count as persisted
        u = fake_unreal()
        with self.assertRaisesRegex(RuntimeError, "Missing persisted"):
            im.prepare_materials(mats, check_only=True, unreal_mod=u)
        result = im.prepare_materials(mats, unreal_mod=u)
        self.assertEqual(sorted(result["saved"]), sorted(m.path for m in mats))
        self.assertTrue(all(m.override and m.saved == 1 for m in mats))
        self.assertEqual(engine.saved, 0)  # the engine parent is never touched
        self.assertEqual(im.prepare_materials(mats, check_only=True, unreal_mod=u)["saved"], [])
        self.assertEqual(im.prepare_materials(mats, unreal_mod=u)["saved"], [])  # a second import saves nothing

    def test_generated_hedge_master_gets_base_usage(self):
        """#2461's continuous hedge chain: the Generated master is prepared before the imported instance."""
        master = Material("/Game/Lunden/Generated/HedgeMaterials/M_abc.M_abc")
        middle = MaterialInstanceConstant("/Game/Lunden/Generated/HedgeMaterials/MI_def.MI_def", master)
        hedge = mic("std_48733c_r92_m0_vc_tex", middle)
        u = fake_unreal()
        saved = im.ensure_material(hedge, unreal_mod=u)
        self.assertEqual(saved, [master.path, hedge.path])
        self.assertTrue(master.usage and hedge.override)

    def test_authored_and_engine_materials_stay_read_only(self):
        u = fake_unreal()
        authored = MaterialInstanceConstant("/Game/Lunden/Materials/MI_Bark.MI_Bark", Material(GLTF))
        with self.assertRaisesRegex(RuntimeError, "Read-only"):
            im.ensure_material(authored, unreal_mod=u)
        self.assertEqual(authored.saved, 0)
        # An authored leaf instance under a master with the usage passes without an override of its own.
        leaf = MaterialInstanceConstant("/Game/Lunden/Vegetation/MI_LundenLeaf.MI_LundenLeaf",
                                        Material("/Game/Lunden/Vegetation/M_LundenFoliage.M_LundenFoliage", usage=True))
        self.assertEqual(im.ensure_material(leaf, check_only=True, unreal_mod=u), [])

    def test_zone_skips_leaf_keys_and_checks_every_slot(self):
        engine = Material(GLTF)
        bark, leaf = mic("std_8a735f_r100_m0_tex_bark", engine), mic("std_leaf_r100_m0_tex", engine)
        folder = "/Game/Lunden/Generated/vegetation/StaticMeshes"
        meshes = {folder: {folder + "/SM_a": StaticMesh([bark, leaf, None]), folder + "/SM_b": StaticMesh([bark])}}
        u = fake_unreal(meshes)
        result = im.prepare_zone("vegetation", skip_keys={"std_leaf_r100_m0_tex"}, unreal_mod=u)
        self.assertEqual(result, {"checked": [bark.path], "saved": [bark.path]})
        self.assertFalse(leaf.override)
        self.assertIn("1 materials checked, 1 saved", u.logs[-1])
        # build_vegetation's read-only check sees the leaf key too, which it would have replaced
        with self.assertRaisesRegex(RuntimeError, "std_leaf"):
            im.check_folder(folder, unreal_mod=u)

    def test_wiring(self):
        """The importer runs the rule for the foliage zone (and in --check) and stamps it; the builder checks its copies."""
        importer = (PYTHON / "import_world.py").read_text(encoding="utf-8")
        self.assertIn("instanced_materials.prepare_zone(zone, instanced_skip)", importer)
        self.assertIn("instanced_materials.prepare_zone(zone, instanced_skip, check_only=True)", importer)
        self.assertIn('"instancedUsage": instanced_signature(zone)', importer)
        builder = (PYTHON / "build_vegetation.py").read_text(encoding="utf-8")
        self.assertIn('instanced_materials.check_folder(FOLDER + "/Meshes", u)', builder)
        self.assertIn('ZONE = "vegetation"', builder)
        self.assertEqual(im.ZONES, ("vegetation",))
        # the helper imports no Unreal at module level, so this test and closure_alias_test can load it
        tree = ast.parse((PYTHON / "instanced_materials.py").read_text(encoding="utf-8"))
        self.assertFalse([n for n in tree.body if isinstance(n, ast.Import) and any(a.name == "unreal" for a in n.names)])
        self.assertEqual(len(im.signature()), 64)


if __name__ == "__main__":
    unittest.main()
