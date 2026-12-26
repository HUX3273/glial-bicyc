#!/usr/bin/env python3
"""Regression tests for deterministic candidate-code runtime crash handling.

Ensures a Python exception raised from candidate training code:
  * is classified as CANDIDATE_RUNTIME_ERROR (not INFRA_RETRYING),
  * is detected by the remote runner as a fatal cell error with no retry,
  * fails the candidate terminally on 10ep AND 30ep/200ep without retry budget,
  * never replays the last attempt index forever (uncapped next_attempt_number),
  * and never leaves a stale remote runner for the next attempt to collide with.
"""
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
TOOLS = (HERE.parent / "autoresearch").resolve()
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import h6_rules as R  # noqa: E402
import remote_runner as RR  # noqa: E402
import h6_verify as V  # noqa: E402


CRASH_LOG = """[adapt_distributions] epoch 010
[h6-affine-support] pairs=4500 centres=90 weight=0.02
Traceback (most recent call last):
  File "/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/b7739d2f85a8/fsccl74/run_h6_reset.py", line 649, in <module>
    raise SystemExit(main())
  File "/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/b7739d2f85a8/src/approach/bicyc_lebt.py", line 1587, in _adapt_routed
    samples_new, _pmeta = _pgq.map_class(
  File "/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/b7739d2f85a8/src/approach/pgq_state.py", line 152, in safe_cholesky_pgq
    L = torch.linalg.cholesky(0.5 * (cov_spd + cov_spd.T))
torch._C._LinAlgError: torch.linalg_cholesky: The factorization could not be completed because the input is not positive-definite (the leading minor of order 48 is not positive-definite).
"""


class TestCandidateRuntimeCrashClassification(unittest.TestCase):
    def test_rules_classifier_marker_wins_over_incidental_infra_words(self):
        text = "[h6_verify] ERROR: CANDIDATE_RUNTIME_ERROR: deterministic candidate-code exception (timeout job=3600)\n" + CRASH_LOG
        self.assertEqual(R.classify_measurement_failure(2, None, text), R.CANDIDATE_RUNTIME_ERROR)
        self.assertEqual(R.classify_measurement_failure(77, None, text), R.CANDIDATE_RUNTIME_ERROR)
        self.assertEqual(R.classify_measurement_failure(2, {"ok": False, "failure_class": R.CANDIDATE_RUNTIME_ERROR}, ""),
                         R.CANDIDATE_RUNTIME_ERROR)
        # Generic infra / incomplete failures still classify as before.
        self.assertEqual(R.classify_measurement_failure(2, None, "ssh: connection timed out"), R.INFRA_RETRYING)
        self.assertEqual(R.classify_measurement_failure(2, None, "runner rc=2 timed_out=False"), R.EXPERIMENT_INCOMPLETE)

    def test_remote_runner_detects_deterministic_candidate_exception(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "attempt1.log"
            p.write_text(CRASH_LOG, encoding="utf-8")
            got = RR.classify_runner_failure(str(p))
            self.assertTrue(got, "must detect candidate exception")
            self.assertIn("LinAlgError", got)
            # OOM is transient infra -> must NOT be marked fatal.
            p.write_text(CRASH_LOG.replace("torch._C._LinAlgError", "RuntimeError: CUDA out of memory"), encoding="utf-8")
            self.assertIsNone(RR.classify_runner_failure(str(p)))
            # No traceback / infra ssh error -> retryable.
            p.write_text("ssh: connection reset by peer\n", encoding="utf-8")
            self.assertIsNone(RR.classify_runner_failure(str(p)))
            # Exception without candidate source frame -> retryable.
            p.write_text(CRASH_LOG.replace("src/approach/", "site-packages/"), encoding="utf-8")
            self.assertIsNone(RR.classify_runner_failure(str(p)))

    def test_next_attempt_number_uncapped(self):
        with tempfile.TemporaryDirectory() as td:
            for n in range(1, 13):
                (pathlib.Path(td) / ("attempt%d" % n)).mkdir()
            (pathlib.Path(td) / "attempt13.log").write_text("x", encoding="utf-8")
            # Real 12 attempt dirs -> next is 13 (> budget 12), so exhaustion is
            # detected instead of replaying attempt12 forever.
            self.assertEqual(RR.next_attempt_number(td), 13)
            (pathlib.Path(td) / "attempt13").mkdir()
            self.assertEqual(RR.next_attempt_number(td), 14)

    def test_crash_exit_code_and_cleanup_helper_exist(self):
        self.assertEqual(RR.CANDIDATE_CRASH_EXIT, V.CANDIDATE_CRASH_EXIT)
        self.assertTrue(callable(V.cleanup_remote_for_sha))
        rr_src = (TOOLS / "remote_runner.py").read_text(encoding="utf-8")
        self.assertIn("candidate_runtime_error", rr_src)
        self.assertIn("ABORT remaining cells", rr_src)


if __name__ == "__main__":
    unittest.main(verbosity=2)
