"""#2550 probe (read-only): the saved InstancedStaticMeshes usage of the four imported vegetation materials, read in a
fresh editor process after the import (so nothing the session set in memory can count).

    python3 tools/unreal-engine/run-linux.py python docs/verification/2550/probe_instanced_usage.py

Logs LUNDEN_2550_PROBE <json> per material (class, usage, saved override, parent chain) and LUNDEN_2550_PROBE_DONE.
Saves nothing. A commandlet frame of unsaved foliage instances drew nothing on the Linux CPU device, so the engine's
own warning is not reproduced here; it needs a PIE run of the composed world (as #2544's rendered-2).
"""
import json

import unreal as u

NAMES = ["std_6e8342_r100_m0_ds", "std_48733c_r92_m0_vc_tex", "std_f2efe8_r100_m0_tex_birch", "std_8a735f_r100_m0_tex_bark"]
ROOT = "/Game/Lunden/Generated/vegetation"


def main():
    eal, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    ism = u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES
    report = {}
    for name in NAMES:
        mat = eal.load_asset(f"{ROOT}/Materials/{name}")
        chain, node = [], mat
        while node is not None and isinstance(node, u.MaterialInstance):
            node = node.get_editor_property("parent")
            chain.append(node)
        report[name] = None if mat is None else {
            "class": mat.get_class().get_name(), "usage": mel.has_material_usage(mat, ism),
            "override": mel.has_material_usage_override(mat, ism),
            "parents": [p.get_path_name() for p in chain if p],
            "baseUsage": [mel.has_material_usage(p, ism) for p in chain if isinstance(p, u.Material)]}
    u.log("LUNDEN_2550_PROBE " + json.dumps(report, sort_keys=True))
    u.log("LUNDEN_2550_PROBE_DONE")


main()
