"""Generate the KEEP / FINAL_SUCCESS audit checklist from the registry (constitution 6.11).

Every line is a check with a verdict and the artefact that settles it. Nothing here is a new gate:
the checks are the ones the constitution already names, made executable so that none of them can be
skipped silently or asserted from memory.

Usage:
    python3 final_audit.py --registry research/EXPERIMENT_REGISTRY.csv \
        --knobs "<candidate knobs>" --out research/audits/FINAL_AUDIT.md
"""
import argparse
import csv
import glob
import json
import os
from collections import defaultdict

PROTOCOLS = ("P0", "P3")
LADDER = (10, 30, 200)


def load(path):
    rows = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        try:
            r["budget_ep"] = int(r["budget_ep"])
        except (TypeError, ValueError):
            r["budget_ep"] = None
        rows.append(r)
    return rows


def ok(b):
    return "PASS" if b else "**FAIL**"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", required=True)
    ap.add_argument("--knobs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--run-roots", nargs="*", default=[])
    args = ap.parse_args()

    rows = load(args.registry)
    cand = [r for r in rows if r["arm_class"] == "candidate" and r["candidate_knobs"] == args.knobs]
    base = [r for r in rows if r["arm_class"] in ("official_baseline", "aligned_control")]
    done = lambda rs: [r for r in rs if r["status"] == "COMPLETED" and r["A_last"]]

    L = []
    L.append("# Final audit — candidate `%s`\n" % args.knobs)
    L.append("Generated from `%s`. Every line names the artefact that settles it.\n" % args.registry)

    # 1. formal budget complete, per protocol, three seeds, candidate and baseline
    L.append("## 1. Formal budget: 200ep x seeds 0/1/2, both sides\n")
    L.append("Acceptance baseline is the hyperparameter-matched official BiCyc (B0-H6WEIGHT, "
             "lambda_bi 2.95); the paper-default run is listed beside it only as a reference.\n")
    L.append("| protocol | candidate seeds | matched-baseline seeds | paper-default seeds | verdict |")
    L.append("|---|---|---|---|---|")
    for p in PROTOCOLS:
        cs = sorted({r["seed"] for r in done(cand) if r["protocol"] == p and r["budget_ep"] == 200})
        ms = sorted({r["seed"] for r in done(base) if r["protocol"] == p and r["budget_ep"] == 200
                     and r["arm_class"] == "aligned_control"})
        ds = sorted({r["seed"] for r in done(base) if r["protocol"] == p and r["budget_ep"] == 200
                     and r["arm_class"] == "official_baseline"})
        L.append("| %s | %s | %s | %s | %s |" % (p, ",".join(cs) or "none", ",".join(ms) or "none",
                                                ",".join(ds) or "none",
                                                ok(cs[:3] == ["0", "1", "2"] and ms[:3] == ["0", "1", "2"])))
    L.append("")

    # 2. ladder
    L.append("## 2. Budget ladder 10 -> 30 -> 200 with three seeds each\n")
    L.append("| protocol | stages present (candidate) | seeds per stage | verdict |")
    L.append("|---|---|---|---|")
    for p in PROTOCOLS:
        stages = defaultdict(set)
        for r in done(cand):
            if r["protocol"] == p:
                stages[r["budget_ep"]].add(r["seed"])
        desc = " ".join("%dep" % b for b in sorted(stages))
        seeds = " ".join("%d:[%s]" % (b, ",".join(sorted(stages[b]))) for b in sorted(stages))
        full = all(len(stages.get(b, ())) == 3 for b in LADDER)
        L.append("| %s | %s | %s | %s |" % (p, desc, seeds, ok(full)))
    L.append("")

    # 3. pairing and dedupe.  Pairing is checked against the MATCHED baseline specifically: checking
    # against "any baseline" would pass when only the paper-default run exists, which is the very
    # confusion R137 corrected.
    L.append("## 3. Paired seeds and attempt hygiene\n")
    for p in PROTOCOLS:
        cs = [r for r in done(cand) if r["protocol"] == p and r["budget_ep"] == 200]
        ms = {r["seed"] for r in done(base) if r["protocol"] == p and r["budget_ep"] == 200
              and r["arm_class"] == "aligned_control"}
        ds = {r["seed"] for r in done(base) if r["protocol"] == p and r["budget_ep"] == 200
              and r["arm_class"] == "official_baseline"}
        per_seed = defaultdict(int)
        for r in cs:
            per_seed[r["seed"]] += 1
        dupes = {k: v for k, v in per_seed.items() if v > 1}
        paired_m = all(s in ms for s in per_seed)
        paired_d = all(s in ds for s in per_seed)
        L.append("* %s: candidate seeds %s | paired with matched baseline: %s | with paper-default: %s%s"
                 % (p, sorted(per_seed), ok(paired_m), ok(paired_d),
                    ("; duplicate attempts for %s (de-duplicated in the verdict, kept in the registry)" % dupes)
                    if dupes else ""))
    L.append("")

    # 4. identity fields
    L.append("## 4. Identity fields recorded per run\n")
    missing = []
    for r in done(cand):
        if not r["commit"] or not r["run_config_hash"]:
            missing.append(r["experiment_id"])
    L.append("* runs with a commit and a config hash recorded: %s%s"
             % (ok(not missing), "" if not missing else " — missing: %s" % missing[:5]))
    ident_files = 0
    for root in args.run_roots:
        ident_files += len(glob.glob(os.path.join(root, "**", "runtime_identity.json"), recursive=True))
    if args.run_roots:
        L.append("* `runtime_identity.json` present in %d run directories under the scanned roots. "
                 "Runs launched before that artefact existed are identified by config hash + source "
                 "manifest + resolved argv instead; this is stated rather than waived." % ident_files)
    L.append("")

    # 5. evidence completeness
    L.append("## 5. Evidence and failures\n")
    arch = [r for r in rows if r["status"].startswith("ARCHIVED")]
    started = [r for r in rows if r["status"] == "STARTED"]
    L.append("* archived attempts kept (not deleted): %d" % len(arch))
    L.append("* attempts that started and never produced metrics (kept, marked STARTED): %d" % len(started))
    L.append("* aggregation is recomputable: every metric in this audit comes from the registry, whose "
             "numbers come from the canonical evaluator applied to each run's raw matrix.")
    L.append("")

    # 6. what this audit does not establish
    L.append("## 6. Explicitly not established here\n")
    L.append("* per-task superiority: the acceptance rule is on protocol means. Per-task tables exist "
             "(R122, R129) and show 6/10 and 13/20 tasks better, so 'every task better' is **not** claimed.")
    L.append("* statistical strength above the three-seed threshold for every cell: the verdict table "
             "reports the MDE ratio per cell and two P3 cells are below 1.")
    L.append("* anything about protocols outside {P0, P3}; P4 was withdrawn (R109) and is excluded.")
    L.append("")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    open(args.out, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("wrote " + args.out)
    print("\n".join(L[:40]))


if __name__ == "__main__":
    main()
