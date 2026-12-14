"""Watchdog: one file that says what is running, how far it has got, and what broke.

Reads only run artefacts and process tables. Emits
  watchdog_status.md   human-readable, regenerated every cycle
  watchdog_events.log  append-only, one line per new completion / new error / new stall

Designed to be safe to run repeatedly: no writes into run directories.
"""
import csv
import glob
import json
import os
import re
import subprocess
import sys
import time
from collections import defaultdict

ROOT = "/data/hxz/fsccl74_h6_autoresearch"
RUNS = os.path.join(ROOT, "runs")
REG = os.path.join(ROOT, "gate0_canonical_20261213", "registry.csv")
OUT_MD = os.path.join(ROOT, "analysis", "watchdog_status.md")
EVENTS = os.path.join(ROOT, "analysis", "watchdog_events.log")

BAD = ("Traceback (most recent call last)", "CUDA error", "illegal instruction",
       "out of memory", "RuntimeError", "AssertionError")

STALL_MIN = 20          # no log growth for this long = suspicious


def read_registry():
    rows = []
    if not os.path.exists(REG):
        return rows
    for r in csv.DictReader(open(REG, encoding="utf-8")):
        rows.append(r)
    return rows


def live_run_roots():
    """Run roots that actually have a python process right now.

    The registry status is written when a run starts and is not cleared when a process
    dies, so 'STARTED' also covers every historical crash. Liveness is therefore taken
    from /proc, which is the only ground truth; otherwise the watchdog reports months-old
    attempts as stalled and hides the runs that matter.
    """
    roots = set()
    for d in glob.glob("/proc/[0-9]*"):
        try:
            raw = open(os.path.join(d, "cmdline"), "rb").read().split(b"\0")
            argv = [x.decode("utf-8", "replace") for x in raw if x]
        except Exception:
            continue
        if not argv or "run_h6_reset.py" not in " ".join(argv[:3]) and not any(
                a.endswith(("run_h6_reset.py", "run_b0_official.py")) for a in argv[:3]):
            continue
        if "--run-root" in argv:
            i = argv.index("--run-root")
            if i + 1 < len(argv):
                roots.add(os.path.abspath(argv[i + 1]))
        if "--tag" in argv:
            i = argv.index("--tag")
            if i + 1 < len(argv):
                roots.add("TAG:" + argv[i + 1])
    return roots


def active_runs(rows, live):
    out = []
    for r in rows:
        if "ARCHIVED" in r["status"]:
            continue
        d = os.path.abspath(r["run_dir"])
        # exact run directory, or the tag of a live process.  Matching the PARENT
        # directory is wrong: several runs share a batch root, so a single live run
        # would resurrect every finished sibling in that batch.
        if d in live or ("TAG:" + r["experiment_id"].split("_")[-1]) in live:
            out.append(r)
    return out


def log_for(run_dir):
    hits = sorted(glob.glob(os.path.join(run_dir, "**", "stdout-*.txt"), recursive=True))
    return hits[0] if hits else None


def progress(path):
    if not path or not os.path.exists(path):
        return None
    txt = open(path, errors="replace").read()
    tasks = [int(m) for m in re.findall(r"^Task\s+(\d+)", txt, re.M)]
    epochs = len(re.findall(r"^Epoch \d+", txt, re.M))
    accs = re.findall(r"^Epoch \d+ \|.*acc ([\d.]+)", txt, re.M)
    return {
        "task": tasks[-1] if tasks else 0,
        "n_task_events": len(tasks),
        "epochs": epochs,
        "last_acc": float(accs[-1]) if accs else None,
        "mtime": os.path.getmtime(path),
        "size": os.path.getsize(path),
        "bad": next((b for b in BAD if b in txt), None),
    }


def main():
    rows = read_registry()
    roots = live_run_roots()
    live = active_runs(rows, roots)
    now = time.time()
    os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)

    done = sum(1 for r in rows if r["status"] == "COMPLETED" and r["A_last"])
    lines = ["# Watchdog status", "",
             "generated: %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
             "registry rows: %d | completed with metrics: %d | active: %d"
             % (len(rows), done, len(live)), ""]

    if live:
        lines += ["## Active", "",
                  "| run | class | proto | budget | seed | task | epochs | last acc | state |",
                  "|---|---|---|---:|---:|---:|---:|---:|---|"]
    worst = []
    for r in sorted(live, key=lambda x: (x["protocol"], str(x["budget_ep"]), str(x["seed"]))):
        p = progress(log_for(r["run_dir"]))
        if p is None:
            lines.append("| %s | %s | %s | %s | %s | - | - | - | no log |"
                         % (r["experiment_id"][:40], r["arm_class"], r["protocol"],
                            r["budget_ep"], r["seed"]))
            continue
        idle_min = (now - p["mtime"]) / 60.0
        state = "ok"
        if p["bad"]:
            state = "**ERROR: %s**" % p["bad"][:28]
        elif idle_min > STALL_MIN:
            state = "**STALL %.0f min**" % idle_min
        lines.append("| %s | %s | %s | %s | %s | %d | %d | %s | %s |"
                     % (r["experiment_id"][:40], r["arm_class"], r["protocol"],
                        r["budget_ep"], r["seed"], p["task"], p["epochs"],
                        "-" if p["last_acc"] is None else "%.2f" % p["last_acc"], state))
        if p["bad"] or idle_min > STALL_MIN:
            worst.append((r["experiment_id"], state))

    if not live:
        lines += ["_nothing running_", ""]

    # recent completions (last 12)
    comp = [r for r in rows if r["status"] == "COMPLETED" and r["A_last"]]
    comp.sort(key=lambda r: r.get("completed_utc") or "")
    lines += ["", "## Most recent completions", "",
              "| run | class | proto | budget | seed | A_last | A_inc | F_last |",
              "|---|---|---|---:|---:|---:|---:|---:|"]
    for r in comp[-12:]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |"
                     % (r["experiment_id"][:40], r["arm_class"], r["protocol"],
                        r["budget_ep"], r["seed"], r["A_last"], r["A_inc"], r["F_last"]))

    open(OUT_MD, "w", encoding="utf-8").write("\n".join(lines) + "\n")

    # event log: only new things
    seen = set()
    if os.path.exists(EVENTS):
        seen = {l.split("\t")[0] for l in open(EVENTS) if l.strip()}
    new_events = []
    for r in comp:
        key = "DONE:" + r["experiment_id"]
        if key not in seen:
            new_events.append("%s\tCOMPLETED\t%s\t%s\t%sep\ts%s\tA=%s I=%s F=%s\t%s"
                              % (key, r["arm_class"], r["protocol"], r["budget_ep"],
                                 r["seed"], r["A_last"], r["A_inc"], r["F_last"],
                                 r["candidate_knobs"]))
    for run_id, state in worst:
        key = "ERR:" + run_id + ":" + state[:20]
        if key not in seen:
            new_events.append("%s\tALERT\t%s" % (key, state))
    if new_events:
        with open(EVENTS, "a", encoding="utf-8") as fh:
            for e in new_events:
                fh.write(e + "\n")

    print("active=%d completed=%d alerts=%d" % (len(live), done, len(worst)))
    for run_id, state in worst:
        print("  ALERT %s : %s" % (run_id, state))
    for e in new_events:
        if "\tCOMPLETED\t" in e:
            print("  NEW", e.split("\t", 1)[1][:110])


if __name__ == "__main__":
    main()
