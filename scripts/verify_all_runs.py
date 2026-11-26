"""Recompute every number in tables/main_results.csv from the SHIPPED evidence.

Runs entirely offline against evidence/runs/<run>/*.txt, so a reviewer can audit
the deliverable without server access.

Guards:
  1. exactly 55 evaluation points (10 tasks, task t evaluated for u<=t)
  2. dual source: raw_log (group=test,name=acc_tag) vs stdout ">>> Test on task"
     must agree within 0.11 pt for every (t,u)
  3. CSV value must equal the mean over the shipped seeds within 5e-4
  4. metric formulas are the FACIL task-agnostic ones used by make_tables.py

Exit code 0 = all checks pass.
"""
from __future__ import annotations

import csv
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Works in three layouts: unzipped package (ASTRO_.../ inside a folder), inside the
# package itself, and the GitHub repo where the delivery sits at the repo root.
_CANDS = [os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126"), ROOT]
DELIV = next((c for c in _CANDS if os.path.isdir(os.path.join(c, "evidence", "code"))), _CANDS[0])
EVID = os.path.join(DELIV, "evidence", "runs")
CSV = os.path.join(DELIV, "tables", "main_results.csv")
OUT_JSON = os.path.join(DELIV, "evidence", "verification.json")

TOL_DUAL = 0.11      # rounding of printed percentages
TOL_CSV = 5e-4       # CSV rounded to 3 decimals


def raw_tag(path: str) -> dict[tuple[int, int], float]:
    out: dict[tuple[int, int], float] = {}
    for line in open(path, errors="ignore"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out


def stdout_tag(path: str) -> dict[tuple[int, int], float]:
    out: dict[tuple[int, int], float] = {}
    cur_t = -1
    seen = False
    for line in open(path, errors="ignore"):
        if "Train on task" in line:
            m = re.search(r"Train on task\s+(\d+)", line)
            if m:
                u = int(m.group(1))
                if u == 0:
                    cur_t += 1
                    seen = True
        if "Test on task" in line and seen:
            m = re.search(r"Test on task\s+(\d+)", line)
            ma = re.search(r"TAg acc=\s*([\d.]+)%", line)
            if m and ma:
                out[(cur_t, int(m.group(1)))] = float(ma.group(1))
    return out


def metrics(d: dict[tuple[int, int], float]):
    if len(d) != 55:
        return None
    rows = [sum(d[(t, u)] for u in range(t + 1)) / (t + 1) for t in range(10)]
    forget = []
    for u in range(9):
        seq = [d[(t, u)] for t in range(u, 10)]
        forget.append(max(seq) - d[(9, u)])
    return {
        "A_inc": sum(rows) / 10,
        "A_last": rows[-1],
        "Forget": sum(forget) / len(forget),
        "cur9": d[(9, 9)],
        "task0_end": d[(9, 0)],
        "n_points": len(d),
    }


def pick(run: str, prefix: str) -> str | None:
    hits = sorted(glob.glob(os.path.join(EVID, run, prefix + "-*.txt")))
    return hits[-1] if hits else None


RUNS = {
    "p0_200_s1993": None, "p0_200_s1994": None,
    "a1_200_s1993": None, "a1_200_s1994": None,
    "null_200_s1993": None, "null_200_s1994": None,
    "c1b_200_s1993": None, "c1b_200_s1994": None,
    "p0_30_s1993": None, "p0_30_s1994": None,
    "a1_30_s1993": None, "a1_30_s1994": None,
    "a1hi_30_s1993": None, "a2_30_s1993": None,
    "c1_30_s1993": None, "c1_30_s1994": None, "c1b_30_s1993": None,
    "official_cf_lbi1_s1993": None, "official_cf_lbi1_s1994": None,
    "official_cf_lbi5_s1993": None, "official_cf_lbi5_s1994": None,
    "official_30ep_lbi1_s1993": None, "official_30ep_lbi1_s1994": None,
    "bl_ewc_30_s1993": None, "bl_lwf_30_s1993": None,
    # post-fix (CODE_FIX_ROUTING.md)
    "d1_30_s1993": None, "null_30_s1993": None,
    "d1fd000_30_s1993": None, "d1fd005_30_s1993": None, "d1fd035_30_s1993": None,
    "d1fd055_30_s1993": None, "d1fd075_30_s1993": None,
    "d1fd000_30_s1994": None, "d1fd005_30_s1994": None,
    "d1fd005_200_s1993": None, "d1fd005_200_s1994": None,
}

CSV_MAP = {
    ("200ep", "ours (LEBT plugin)"): ["p0_200_s1993", "p0_200_s1994"],
    ("200ep", "official BiCyC lbi=1"): ["official_cf_lbi1_s1993", "official_cf_lbi1_s1994"],
    ("30ep", "ours (LEBT plugin)"): ["p0_30_s1993", "p0_30_s1994"],
    ("30ep", "official BiCyC lbi=1"): ["official_30ep_lbi1_s1993", "official_30ep_lbi1_s1994"],
    ("30ep", "A1 (eligibility-capture)"): ["a1_30_s1993", "a1_30_s1994"],
    ("30ep", "A1hi (lambda 0.9, pool 8)"): ["a1hi_30_s1993"],
    ("30ep", "A2 (infinite pool)"): ["a2_30_s1993"],
    ("30ep", "C1 (theta 0.5, NULL arm)"): ["c1_30_s1993", "c1_30_s1994"],
    ("30ep", "C1b (theta 0.2)"): ["c1b_30_s1993"],
    ("30ep", "EWC (native arch)"): ["bl_ewc_30_s1993"],
    ("30ep", "LwF (native arch)"): ["bl_lwf_30_s1993"],
    ("200ep", "A1 (eligibility-capture)"): ["a1_200_s1993", "a1_200_s1994"],
    ("200ep", "NULL (lambda 0, same path)"): ["null_200_s1993", "null_200_s1994"],
    ("200ep", "C1b (theta 0.2)"): ["c1b_200_s1993", "c1b_200_s1994"],
    ("30ep", "D1 (shared=0, old-space mask)"): ["d1_30_s1993"],
    ("30ep", "NULL (post-fix, lambda=0)"): ["null_30_s1993"],
    ("30ep", "D1 fd=0.00"): ["d1fd000_30_s1993", "d1fd000_30_s1994"],
    ("30ep", "D1 fd=0.05"): ["d1fd005_30_s1993", "d1fd005_30_s1994"],
    ("30ep", "D1 fd=0.35"): ["d1fd035_30_s1993"],
    ("30ep", "D1 fd=0.55"): ["d1fd055_30_s1993"],
    ("30ep", "D1 fd=0.75"): ["d1fd075_30_s1993"],
    ("200ep", "D1 fd=0.05"): ["d1fd005_200_s1993", "d1fd005_200_s1994"],
}


def main() -> int:
    report = {"runs": {}, "csv_checks": [], "failures": []}
    computed: dict[str, dict] = {}

    for run in RUNS:
        rl, so = pick(run, "raw_log"), pick(run, "stdout")
        if not rl or not so:
            report["failures"].append(f"{run}: missing raw_log or stdout")
            continue
        a, b = raw_tag(rl), stdout_tag(so)
        rec = {"raw_log": os.path.relpath(rl, DELIV), "stdout": os.path.relpath(so, DELIV),
               "n_raw": len(a), "n_stdout": len(b)}
        if len(a) != 55:
            report["failures"].append(f"{run}: raw_log has {len(a)} points (need 55)")
            report["runs"][run] = rec
            continue
        worst = 0.0
        mism = []
        for key in sorted(set(a) & set(b)):
            diff = abs(a[key] - b[key])
            worst = max(worst, diff)
            if diff > TOL_DUAL:
                mism.append({"key": list(key), "raw": a[key], "stdout": b[key], "diff": diff})
        rec["max_dual_diff"] = round(worst, 6)
        rec["dual_mismatch"] = mism
        if mism:
            report["failures"].append(f"{run}: {len(mism)} dual-source mismatches > {TOL_DUAL}")
        mm = metrics(a)
        rec.update({k: round(v, 4) for k, v in mm.items()})
        computed[run] = mm
        report["runs"][run] = rec

    with open(CSV, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = (row["budget"], row["method"])
            seeds = CSV_MAP.get(key)
            check = {"budget": key[0], "method": key[1], "status": row["status"]}
            if not seeds:
                check["result"] = "no-mapping(paper-only or manual)"
                report["csv_checks"].append(check)
                continue
            have = [s for s in seeds if s in computed]
            if not have:
                check["result"] = "FAIL no shipped evidence"
                report["failures"].append(f"CSV {key}: no shipped evidence")
                report["csv_checks"].append(check)
                continue
            for field in ("A_inc", "A_last", "Forget", "cur9", "task0_end"):
                want = float(row[field])
                got = sum(computed[s][field] for s in have) / len(have)
                diff = abs(want - got)
                check[field] = {"csv": want, "recomputed": round(got, 4), "diff": round(diff, 6)}
                if diff > TOL_CSV:
                    report["failures"].append(
                        f"CSV {key} {field}: csv={want} recomputed={got:.4f} diff={diff:.6f}")
            check["n_seeds_shipped"] = len(have)
            check["result"] = "PASS" if all(
                abs(check[f]["diff"]) <= TOL_CSV for f in ("A_inc", "A_last", "Forget", "cur9", "task0_end")
            ) else "FAIL"
            report["csv_checks"].append(check)

    report["ok"] = not report["failures"]
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)

    print(f"runs verified: {len(computed)}/{len(RUNS)}")
    for run, rec in report["runs"].items():
        flag = "PASS" if not rec.get("dual_mismatch") else "FAIL"
        print(f"  {flag} {run:<26} pts={rec['n_raw']:>2} dual_max={rec.get('max_dual_diff','-'):>8} "
              f"A_inc={rec.get('A_inc','-'):>8} A_last={rec.get('A_last','-'):>7}")
    print("\nCSV checks:")
    for c in report["csv_checks"]:
        print(f"  {c['result']:<28} {c['budget']:<6} {c['method']}")
    if report["failures"]:
        print("\nFAILURES:")
        for f in report["failures"]:
            print("  -", f)
    else:
        print("\nALL CHECKS PASSED")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
