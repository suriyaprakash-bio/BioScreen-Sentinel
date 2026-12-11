import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from tools.bio_verifier import LAST_VERIFIED_PATCH, apply_autonomous_patch


class TestBioVerifier(unittest.TestCase):
    def test_autonomous_patch_fixes_format_coords_and_exhaustiveness(self) -> None:
        sample_broken = (
            "receptor = 1HSG_protein.pdb\n"
            "ligand = indinavir.pdbqt\n"
            "center_x = 245.5\n"
            "center_y = -180.2\n"
            "center_z = 310.0\n"
        )

        with tempfile.NamedTemporaryFile("w+", delete=False, suffix=".txt", encoding="utf-8") as tmp:
            tmp.write(sample_broken)
            tmp_path = tmp.name

        try:
            LAST_VERIFIED_PATCH.clear()
            LAST_VERIFIED_PATCH.update({
                "pdb_id": "1HSG",
                "center_x": 13.07,
                "center_y": 22.47,
                "center_z": 5.56,
            })

            msg = apply_autonomous_patch(tmp_path)
            with open(tmp_path, "r", encoding="utf-8") as f:
                patched = f.read()

            self.assertIn("1HSG", msg)
            self.assertIn("receptor = 1HSG_protein.pdbqt", patched)
            self.assertIn("center_x = 13.07", patched)
            self.assertIn("center_y = 22.47", patched)
            self.assertIn("center_z = 5.56", patched)
            self.assertIn("exhaustiveness = 8", patched)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)


if __name__ == "__main__":
    unittest.main()
