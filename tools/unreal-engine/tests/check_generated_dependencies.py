"""#3405: check the 13 cook references in an editor started after the restoration.

    run-python.ps1 tools/unreal-engine/tests/check_generated_dependencies.py
"""
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import generated_dependencies as deps  # noqa: E402

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
deps.ensure(project, check=True)
owners = ("Dishes/BPC_LundenDishes", "Paddock/BP_LundenPaddockPony", "Player/BPC_LundenHand", "Saber/BP_LundenSaber",
          "Tasks/BP_LundenTaskNote", "Tasks/BPC_LundenTasks", "Tasks/WBP_LundenTaskCard", "Tasks/WBP_LundenTasks")
packages = {deps.ROOT + name for group in deps.GROUPS.values() for name in group}
registry = u.AssetRegistryHelpers.get_asset_registry()
registry.scan_paths_synchronous(["/Game/Lunden/" + folder for folder in sorted({p.split("/")[0] for p in owners})], True)
options = u.AssetRegistryDependencyOptions(include_hard_package_references=True, include_soft_package_references=True)
references = []
for owner in owners:
    source = "/Game/Lunden/" + owner
    targets = packages.intersection(map(str, registry.get_dependencies(source, options) or []))
    if not targets:
        raise RuntimeError("No matching generated dependency of " + source)
    for path in sorted(targets):
        references.append(path)
        u.log(f"LUNDEN_REFERENCE {source} -> {path}")
missing = packages.difference(references)
if missing or len(references) != 13:
    raise RuntimeError(f"Expected 13 references to 12 packages, got {len(references)} references, missing {missing}")
u.log(f"LUNDEN_COOK_REFERENCES_OK references={len(references)} packages={len(packages)}")
