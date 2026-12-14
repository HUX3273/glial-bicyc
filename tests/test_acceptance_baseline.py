"""The acceptance baseline is the hyperparameter-matched official run, and the default must say so.

R137 withdrew a FINAL_SUCCESS that had been computed against the paper-default official run
(lambda_bi 5.0).  This test builds a registry in which a candidate beats the paper-default baseline
on all three metrics but loses to the matched baseline on A_inc, and pins that:
  * the default invocation reports NOT_YET (it graded against the matched run);
  * --baseline official reports PASS (the run is only a reference, and the tool says which one it used).
If someone ever flips the default back, this fails.
"""
import csv
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "research", "tools", "final_verdict.py")

FIELDS = ["experiment_id", "arm_class", "arm", "candidate_knobs", "protocol", "budget_ep",
          "seed", "commit", "run_config_hash", "source_manifest_sha256", "status",
          "A_last", "A_inc", "F_last", "P_w", "n_tasks", "classes_first_task",
          "created_utc", "completed_utc", "notes", "run_dir"]

KNOBS = "lebt_onset=count;lebt_onset_classes=20"


def row(cls, arm, seed, a_last, a_inc, f_last, budget=200):
    return {"experiment_id": "%s_s%d_%dep" % (arm, seed, budget), "arm_class": cls, "arm": arm,
            "candidate_knobs": KNOBS if cls == "candidate" else "", "protocol": "P0",
            "budget_ep": str(budget), "seed": str(seed), "commit": "x", "run_config_hash": "y",
            "source_manifest_sha256": "z", "status": "COMPLETED",
            "A_last": str(a_last), "A_inc": str(a_inc), "F_last": str(f_last),
            "P_w": str(a_last + f_last), "n_tasks": "10", "classes_first_task": "10",
            "created_utc": "", "completed_utc": "2026-01-0%d" % (seed + 1), "notes": "",
            "run_dir": "/x/%s/%d" % (arm, seed)}


def build():
    rows = []
    # paper-default official: weaker on all three
    for s in range(3):
        for b in (10, 30, 200):
            rows.append(row("official_baseline", "Official-B0", s, 52.0, 64.4, 15.0, b))
            # hyperparameter-matched official: stronger A_inc, much worse F
            rows.append(row("aligned_control", "B0-H6WEIGHT", s, 52.8, 66.0, 17.0, b))
            # candidate: beats paper-default everywhere, loses A_inc to the matched run
            rows.append(row("candidate", "H6-RESET", s, 53.1, 65.6, 12.3, b))
    fh = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
    fh.close()
    return fh.name


def run(path, extra):
    out = subprocess.run([sys.executable, TOOL, "--registry", path, "--knobs", KNOBS,
                          "--budget", "200", "--protocols", "P0"] + extra,
                         capture_output=True, text=True)
    return out.stdout


def test_default_is_the_matched_baseline():
    path = build()
    try:
        out = run(path, [])
        assert "acceptance baseline = hyperparameter-matched official B0" in out, out
        assert "-> NOT_YET" in out, out
        assert "mean criterion not met" in out, out
    finally:
        os.unlink(path)


def test_paper_default_is_explicitly_reference_only():
    path = build()
    try:
        out = run(path, ["--baseline", "official"])
        assert "acceptance baseline = official B0 at paper defaults" in out, out
        assert "-> PASS" in out, out
    finally:
        os.unlink(path)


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
