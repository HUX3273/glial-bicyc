import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.analyze_h6_tc2_gate_b import rankdata, spearman, verify_manifest


class OfflineAnalysisHelpersTest(unittest.TestCase):
    def test_average_ranks_handle_ties(self):
        self.assertEqual([1.0, 2.5, 2.5, 4.0], rankdata([3, 1, 1, 5]).tolist())

    def test_spearman_monotonic(self):
        self.assertAlmostEqual(1.0, spearman([1, 2, 3, 4], [2, 4, 6, 8]))

    def test_manifest_hash_and_size_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            root = run / "diag" / "h6_internal"
            root.mkdir(parents=True)
            artifact = root / "support.json"
            artifact.write_text('{"ok": true}\n', encoding="utf-8")
            import hashlib
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            manifest = {
                "schema": "h6_tc2_instrumentation_v1",
                "tasks_completed": [0],
                "artifacts": [{
                    "path": "support.json",
                    "bytes": artifact.stat().st_size,
                    "sha256": digest,
                }],
            }
            (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            _, loaded = verify_manifest(run)
            self.assertEqual("h6_tc2_instrumentation_v1", loaded["schema"])
            artifact.write_text('{"ok": false}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_manifest(run)


if __name__ == "__main__":
    unittest.main()
