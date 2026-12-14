"""Ladder guard: the two questions it answers must not be conflated.

The first version of check_ladder.py treated baselines as candidates (so a control measured
only at 10 and 200 looked like a violation), printed every offending group twice, and counted
the withdrawn P4 protocol. Those three faults are pinned here.
"""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "research", "tools", "check_ladder.py")

FIELDS = ["experiment_id", "arm_class", "arm", "candidate_knobs", "protocol", "budget_ep",
          "seed", "commit", "run_config_hash", "source_manifest_sha256", "status",
          "A_last", "A_inc", "F_last", "P_w", "n_tasks", "classes_first_task",
          "created_utc", "completed_utc", "notes", "run_dir"]


def row(cls, knobs, proto, budget, seed, status="COMPLETED"):
    return {"experiment_id": "e", "arm_class": cls, "arm": "H6-RESET",
            "candidate_knobs": knobs, "protocol": proto, "budget_ep": str(budget),
            "seed": str(seed), "commit": "", "run_config_hash": "",
            "source_manifest_sha256": "", "status": status,
            "A_last": "1.0", "A_inc": "1.0", "F_last": "1.0", "P_w": "2.0",
            "n_tasks": "10", "classes_first_task": "10",
            "created_utc": "", "completed_utc": "", "notes": "", "run_dir": "/x/%d" % seed}


def run(rows):
    fh = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
    fh.close()
    try:
        out = subprocess.run([sys.executable, TOOL, fh.name],
                             capture_output=True, text=True)
    finally:
        os.unlink(fh.name)
    return out.stdout


def test_baseline_needs_no_ladder():
    out = run([row("aligned_control", "", "P0", 10, 0),
               row("aligned_control", "", "P0", 200, 0),
               row("candidate", "knob=1", "P0", 10, 0),
               row("candidate", "knob=1", "P0", 30, 0),
               row("candidate", "knob=1", "P0", 200, 0)])
    assert "no ladder violations" in out, out
    # the control's 200ep is a stage match, not a violation
    assert "aligned_control" in out


def test_candidate_skipping_10ep_is_one_violation_not_two():
    out = run([row("candidate", "knob=1", "P0", 30, 0),
               row("candidate", "knob=1", "P0", 200, 0),
               row("official_baseline", "lambda_bi=5.0", "P0", 200, 0)])
    tail = out.split("VIOLATIONS:")[1]
    assert tail.count("knob=1") == 1, out  # the same group must not be listed twice
    assert "VIOLATIONS: 1" in out, out
    assert "missing 10ep" in out


def test_withdrawn_protocol_excluded():
    out = run([row("candidate", "knob=1", "P4", 30, 0)])
    assert "no ladder violations" in out, out


def test_undecidable_stage_reported():
    out = run([row("candidate", "knob=1", "P0", 10, 0)])
    assert "NO BASELINE AT THIS STAGE" in out, out
    assert "UNDECIDABLE STAGES: 1" in out, out


if __name__ == "__main__":
    import traceback
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("ok   %s" % name)
            except AssertionError as exc:
                failed += 1
                print("FAIL %s\n%s" % (name, exc))
            except Exception:
                failed += 1
                print("ERROR %s" % name)
                traceback.print_exc()
    print("%d failed" % failed)
    sys.exit(1 if failed else 0)
