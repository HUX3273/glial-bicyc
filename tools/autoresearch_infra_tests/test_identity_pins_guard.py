#!/usr/bin/env python3
"""Hermetic tests for identity-pin consistency guard (C087/C088 bug class)."""
import json
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import pin_consistency as PC  # noqa: E402

CRITICAL = ("src/official_metrics.py", "tools/autoresearch/h6_rules.py", "tools/autoresearch/h6_guard.py")


def _snapshot():
    f = b"print('lifecycle')\n"
    g = b"print('runner')\n"
    pins = {
        "schema_version": 1,
        "hash_mode": "sha256 of CRLF->LF normalized bytes",
        "files": {
            "tools/autoresearch/lifecycle.py": PC.normalized_sha(f),
            "tools/autoresearch/remote_runner.py": PC.normalized_sha(g),
        },
        "note": "test",
    }
    return {
        "tools/autoresearch/identity_pins.json": (json.dumps(pins) + "\n").encode("utf-8"),
        "tools/autoresearch/lifecycle.py": f,
        "tools/autoresearch/remote_runner.py": g,
    }


class IdentityPinsGuardTests(unittest.TestCase):
    def test_consistent_snapshot_passes(self):
        ok, bad = PC.check_snapshot_pins(_snapshot())
        self.assertTrue(ok, bad)
        self.assertEqual(bad, [])

    def test_noncritical_drift_auto_healed(self):
        snap = _snapshot()
        snap["tools/autoresearch/lifecycle.py"] = b"print('lifecycle v2')\r\n"
        ok, bad = PC.check_snapshot_pins(snap)
        self.assertFalse(ok)
        self.assertEqual(bad[0][0], "tools/autoresearch/lifecycle.py")
        healed, changed = PC.repair_snapshot(snap, CRITICAL, "test auto-heal")
        self.assertEqual(len(changed), 1)
        self.assertTrue(PC.check_snapshot_pins(healed)[0])
        self.assertEqual(PC.read_pins_from_snapshot(healed)["files"]["tools/autoresearch/lifecycle.py"],
                         PC.normalized_sha(b"print('lifecycle v2')\n"))

    def test_critical_drift_fails_closed(self):
        snap = _snapshot()
        snap["tools/autoresearch/h6_rules.py"] = b"critical change"
        pins = PC.read_pins_from_snapshot(snap)
        pins["files"]["tools/autoresearch/h6_rules.py"] = "0" * 64
        snap["tools/autoresearch/identity_pins.json"] = (json.dumps(pins) + "\n").encode("utf-8")
        with self.assertRaises(RuntimeError) as ctx:
            PC.repair_snapshot(snap, CRITICAL, "should not heal")
        self.assertIn("critical identity pin drift", str(ctx.exception))

    def test_crlf_normalization_idempotent(self):
        self.assertEqual(PC.normalized_sha(b"a\r\nb\r\n"), PC.normalized_sha(b"a\nb\n"))

    def test_here_relative_snapshot_must_be_prefixed(self):
        # Regression: lifecycle._harness_snapshot() keys files relative to
        # tools/autoresearch; feeding it raw to repair_snapshot raised
        # "harness snapshot missing tools/autoresearch/identity_pins.json" and
        # took the Controller down (INFRA BLOCKED) on the next auto candidate.
        prefix = PC.TOOLS_PREFIX
        here_snap = {k[len(prefix):]: v for k, v in _snapshot().items()}
        with self.assertRaises(RuntimeError) as ctx:
            PC.repair_snapshot(here_snap, CRITICAL, "raw here-relative must fail")
        self.assertIn("harness snapshot missing", str(ctx.exception))
        repo_snap = PC.add_tools_prefix(here_snap)
        self.assertTrue(PC.check_snapshot_pins(repo_snap)[0])
        self.assertEqual(PC.strip_tools_prefix(repo_snap), here_snap)
        # Non-critical drift is still auto-healed through the converted view.
        drift = dict(here_snap)
        drift["lifecycle.py"] = b"print('lifecycle v3')\r\n"
        healed_repo, changed = PC.repair_snapshot(
            PC.add_tools_prefix(drift), CRITICAL, "test prefixed auto-heal")
        self.assertEqual([c[0] for c in changed], ["tools/autoresearch/lifecycle.py"])
        healed = PC.strip_tools_prefix(healed_repo)
        self.assertTrue(PC.check_snapshot_pins(PC.add_tools_prefix(healed))[0])

    def test_snapshot_scope_ignores_repo_level_pins(self):
        # Pins also cover src/ and fsccl74/ files that are not part of the
        # tools/autoresearch harness snapshot; they must not be reported MISSING
        # (which would look like critical pin drift and block Controller start).
        snap = _snapshot()
        pins = PC.read_pins_from_snapshot(snap)
        pins["files"]["src/official_metrics.py"] = "0" * 64
        pins["files"]["fsccl74/run_b0_official.py"] = "0" * 64
        snap["tools/autoresearch/identity_pins.json"] = (json.dumps(pins) + "\n").encode("utf-8")
        ok, bad = PC.check_snapshot_pins(snap)
        self.assertTrue(ok, bad)
        # Missing harness-scope pinned file is still fail-closed.
        del snap["tools/autoresearch/lifecycle.py"]
        ok2, bad2 = PC.check_snapshot_pins(snap)
        self.assertFalse(ok2)
        self.assertEqual(bad2[0][0], "tools/autoresearch/lifecycle.py")


if __name__ == "__main__":
    unittest.main(verbosity=2)
