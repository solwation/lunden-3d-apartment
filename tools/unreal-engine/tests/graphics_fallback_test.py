"""#3441: a GPU without SM6 must get D3D12 with SM5, not D3D11. Run: python3 tools/unreal-engine/tests/graphics_fallback_test.py"""
from pathlib import Path
import unittest

INI = Path(__file__).resolve().parents[3] / "unreal/Lunden/Config/DefaultEngine.ini"


class GraphicsFallback(unittest.TestCase):
    def test_d3d12_targets_both_shader_formats(self):
        lines = [line.strip() for line in INI.read_text(encoding="utf-8").splitlines()]
        self.assertIn("DefaultGraphicsRHI=DefaultGraphicsRHI_DX12", lines)
        for name in ("PCD3D_SM5", "PCD3D_SM6"):
            self.assertIn("+D3D12TargetedShaderFormats=" + name, lines)
            self.assertNotIn("-D3D12TargetedShaderFormats=" + name, lines)


if __name__ == "__main__":
    unittest.main()
