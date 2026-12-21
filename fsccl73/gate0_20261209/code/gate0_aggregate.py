"""FSCCL-73 Gate 0 control and fold evaluation.

Pre-registered retrieval rule (fixed before labels were inspected):
  * state cosine in [-1,1]; state confidence = clip((cos_z - 0.5) / 0.5, 0, 1)
  * action cosine in [0,1] (negative cosine clipped to zero)
  * PDFEM logit = cos_z / 0.15 + 2.0 * log(action_cos), eligible iff state_conf>0
    and action_cos>0; softmax over eligible training events
  * prediction is the weighted vote of signed labels; a zero-weight query falls
    back to the training-fold sign majority
  * state-only / action-only use the same formula with only that term
  * state-shuffled / action-shuffled permute that vector across training events
  * random-event uses 10 random training events with equal weights
  * no-memory/base-rate uses training-fold sign majority only

No test label, test feature, or test event is used to construct memory.
"""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch

OUT_ROOT = Path("/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl73_pdfem_gate0_20261209")
RES = OUT_ROOT / "results"
OUT = OUT_ROOT / "results"
SEEDS = (0, 1, 2)
TASKS = tuple(range(1, 10))
METHODS = ("base_rate", "state_only", "action_only", "pdfem",
           "state_shuffled", "action_shuffled", "random_event")
SHUFFLES = ("state_shuffled", "action_shuffled", "random_event")
TEMP = 0.15
ACTION_POWER = 2.0
MIN_STATE = 0.5
TOP_RANDOM = 10
BOOT_B = 1000
LEVEL = 0.95


def load_events():
    rows = []
    for seed in SEEDS:
        n = np.load(RES / ("events_s%d.npz" % seed), allow_pickle=False)
        for i in range(len(n["event_id"])):
            rows.append({
                "event_id": str(n["event_id"][i]), "seed": int(n["seed"][i]),
                "task": int(n["task"][i]), "before_epoch": int(n["before_epoch"][i]),
                "after_epoch": int(n["after_epoch"][i]),
                "state": n["state"][i].astype(np.float64),
                "action": n["action"][i].astype(np.float64),
                "old_sign": int(n["old_sign"][i]), "new_sign": int(n["new_sign"][i]),
                "valid": int(n["valid"][i]),
            })
    return rows


def fold_specs(rows):
    specs = []
    for seed in SEEDS:
        test = [i for i, r in enumerate(rows) if r["seed"] == seed]
        train = [i for i, r in enumerate(rows) if r["seed"] != seed]
        specs.append({"fold_id": "seed%d" % seed, "fold_type": "leave_one_seed_out",
                      "held_out": str(seed), "train": train, "test": test})
    for task in TASKS:
        test = [i for i, r in enumerate(rows) if r["task"] == task]
        train = [i for i, r in enumerate(rows) if r["task"] != task]
        specs.append({"fold_id": "task%d" % task, "fold_type": "leave_one_task_out",
                      "held_out": str(task), "train": train, "test": test})
    return specs


def majority(y):
    pos = int(np.sum(y == 1)); neg = int(np.sum(y == -1))
    return 1 if pos >= neg else -1


def softmax(x):
    x = np.asarray(x, dtype=np.float64)
    m = float(x.max()) if x.size else 0.0
    e = np.exp(x - m)
    return e / e.sum() if e.size else x


def retrieval_weights(zq, aq, zm, am, method):
    ss = np.clip(zm @ zq, -1.0, 1.0)
    aa = np.clip(am @ aq, 0.0, 1.0)
    state_conf = np.clip((ss - MIN_STATE) / max(1.0 - MIN_STATE, 1e-8), 0.0, 1.0)
    if method in ("state_only", "state_shuffled"):
        elig = state_conf > 0
        logits = ss / TEMP
    elif method in ("action_only", "action_shuffled"):
        elig = aa > 0
        logits = ACTION_POWER * np.log(np.clip(aa, 1e-8, None))
    elif method == "pdfem":
        elig = (state_conf > 0) & (aa > 0)
        logits = ss / TEMP + ACTION_POWER * np.log(np.clip(aa, 1e-8, None))
    else:
        raise ValueError(method)
    w = np.zeros(len(zm), dtype=np.float64)
    if bool(elig.any()):
        w[elig] = softmax(logits[elig])
    return w, ss, aa, state_conf, elig


def predict_query(row, mem, method, rng, base_old, base_new):
    old = np.array([m["old_sign"] for m in mem], dtype=np.int64)
    new = np.array([m["new_sign"] for m in mem], dtype=np.int64)
    if method == "base_rate":
        return base_old, base_new, np.zeros(len(mem), dtype=bool), 0.0, 0.0
    if method == "random_event":
        k = min(TOP_RANDOM, len(mem))
        idx = rng.choice(len(mem), size=k, replace=False) if k else np.array([], dtype=np.int64)
        mask = np.zeros(len(mem), dtype=bool); mask[idx] = True
        w = np.zeros(len(mem), dtype=np.float64); w[idx] = 1.0 / max(k, 1)
        ss = np.array([float(np.dot(row["state"], mem[int(i)]["state"])) for i in idx]) if k else np.array([])
        aa = np.array([float(np.dot(row["action"], mem[int(i)]["action"])) for i in idx]) if k else np.array([])
    else:
        zm = np.stack([m["state"] for m in mem], 0).astype(np.float64)
        am = np.stack([m["action"] for m in mem], 0).astype(np.float64)
        if method == "state_shuffled":
            # Permute the stored state keys across events, keep each event's
            # action key and outcome labels in place.
            zm = zm[rng.permutation(len(mem))]
            w, ss, aa, _, elig = retrieval_weights(row["state"], row["action"], zm, am, "state_only")
        elif method == "action_shuffled":
            am = am[rng.permutation(len(mem))]
            w, ss, aa, _, elig = retrieval_weights(row["state"], row["action"], zm, am, "action_only")
        else:
            w, ss, aa, _, elig = retrieval_weights(row["state"], row["action"], zm, am, method)
        mask = w > 0
    if w.sum() <= 0:
        return base_old, base_new, mask, 0.0, 0.0
    old_pred = 1 if float(np.sum(w * old)) >= 0 else -1
    new_pred = 1 if float(np.sum(w * new)) >= 0 else -1
    conf = float(w.max()) if w.size else 0.0
    return old_pred, new_pred, mask, conf, float(w.sum())


def metrics_from_preds(y_old, y_new, p_old, p_new, dom_mem_mask, true_dom_test):
    def bal(y, p):
        vals = []
        for lab in (-1, 1):
            sel = y == lab
            if int(sel.sum()) > 0:
                vals.append(float(np.mean(p[sel] == lab)))
        return float(np.mean(vals)) if vals else float("nan")
    pred_dom = (p_old == -1) & (p_new == -1)
    true_dom = (y_old == -1) & (y_new == -1)
    tp = int(np.sum(pred_dom & true_dom)); fp = int(np.sum(pred_dom & ~true_dom))
    fn = int(np.sum(~pred_dom & true_dom)); tn = int(np.sum(~pred_dom & ~true_dom))
    dom_bal = float("nan")
    if true_dom.any() and (~true_dom).any():
        dom_bal = 0.5 * (tp / max(true_dom.sum(), 1) + tn / max((~true_dom).sum(), 1))
    precision = tp / (tp + fp) if (tp + fp) else float("nan")
    recall = tp / (tp + fn) if (tp + fn) else float("nan")
    cov_all = float(np.mean([bool(dom_mem_mask[i]) for i in range(len(true_dom))])) if len(true_dom) else float("nan")
    cov_dom = float(np.mean([bool(dom_mem_mask[i]) for i in range(len(true_dom)) if true_dom[i]])) if int(true_dom.sum()) else float("nan")
    return {
        "n_test": int(len(y_old)), "old_bal": bal(y_old, p_old), "new_bal": bal(y_new, p_new),
        "n_test_dom": int(true_dom.sum()), "dom_base_rate": float(true_dom.mean()) if len(true_dom) else float("nan"),
        "dom_bal": dom_bal, "dom_precision": precision, "dom_recall": recall,
        "n_pred_dom": int(pred_dom.sum()), "coverage_all": cov_all, "coverage_dom": cov_dom,
    }


def evaluate_fold(rows, spec, rng):
    train = [i for i in spec["train"] if rows[i]["valid"] == 1]
    test = [i for i in spec["test"] if rows[i]["valid"] == 1]
    if not train or not test:
        return None, None, None
    mem = [rows[i] for i in train]
    y_old_tr = np.array([rows[i]["old_sign"] for i in train])
    y_new_tr = np.array([rows[i]["new_sign"] for i in train])
    b_old, b_new = majority(y_old_tr), majority(y_new_tr)
    # Dominated training memory mask is label-derived and fixed for all controls.
    mem_dom = np.array([(m["old_sign"] == -1 and m["new_sign"] == -1) for m in mem], dtype=bool)
    records = {}
    for method in METHODS:
        y_old, y_new = [], []
        for qi, i in enumerate(test):
            row = rows[i]
            po, pn, mask, conf, wsum = predict_query(row, mem, method, rng, b_old, b_new)
            y_old.append(row["old_sign"]); y_new.append(row["new_sign"])
            dom_cov = bool(np.any(mem_dom & mask)) if mask.any() else False
            records.setdefault(method, []).append({
                "event_id": row["event_id"], "seed": row["seed"], "task": row["task"],
                "old_sign": row["old_sign"], "new_sign": row["new_sign"],
                "old_pred": po, "new_pred": pn, "dom_pred": int(po == -1 and pn == -1),
                "conf": conf, "weight_sum": wsum, "n_eligible": int(np.sum(mask)),
                "dom_covered": int(dom_cov),
            })
        y_old = np.asarray(y_old); y_new = np.asarray(y_new)
        po = np.asarray([r["old_pred"] for r in records[method]])
        pn = np.asarray([r["new_pred"] for r in records[method]])
        dom_mask = np.asarray([r["dom_covered"] for r in records[method]])
        met = metrics_from_preds(y_old, y_new, po, pn, dom_mask, None)
        met.update({"fold_id": spec["fold_id"], "fold_type": spec["fold_type"],
                    "held_out": spec["held_out"], "method": method,
                    "n_train": len(train), "n_train_dom": int(mem_dom.sum()),
                    "n_val_events": len(test),
                    "mean_eligible": float(np.mean([r["n_eligible"] for r in records[method]])),
                    "mean_conf": float(np.mean([r["conf"] for r in records[method]])),
                    "max_conf": float(np.max([r["conf"] for r in records[method]]))})
        records[method + "_metrics"] = met  # type: ignore
    return mem, test, records


def safe_metric(m, key):
    v = m.get(key, float("nan"))
    return float(v) if v is not None and not (isinstance(v, float) and math.isnan(v)) else float("nan")


def boot_dom_balanced(records, n_boot=BOOT_B, seed=0):
    """Paired bootstrap over test events for dominated-event balanced accuracy."""
    y_old = np.array([r["old_sign"] for r in records])
    y_new = np.array([r["new_sign"] for r in records])
    true_dom = (y_old == -1) & (y_new == -1)
    if not true_dom.any() or not (~true_dom).any():
        return None
    def stat(idx, key):
        p = np.array([records[i][key] for i in idx])
        td = true_dom[idx]
        pred = p == 1
        tp = int(np.sum(pred & td)); tn = int(np.sum(~pred & ~td))
        return 0.5 * (tp / max(td.sum(), 1) + tn / max((~td).sum(), 1))
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(records), len(records))
        a = stat(idx, "dom_pred_pdfem") if "dom_pred_pdfem" in records[0] else None
        b = stat(idx, "dom_pred_control") if "dom_pred_control" in records[0] else None
        if a is not None:
            diffs.append(a - b)
    diffs = np.asarray(diffs)
    lo, hi = np.quantile(diffs, [(1 - LEVEL) / 2, 1 - (1 - LEVEL) / 2])
    return {"delta_mean": float(diffs.mean()), "ci_low": float(lo), "ci_high": float(hi)}


def main():
    rows = load_events()
    # write combined event/audit/integrity tables
    for src, dst in [("events_s", "EVENTS_ALL.csv"),
                     ("event_label_audit_s", "EVENT_LABEL_AUDIT.csv"),
                     ("checkpoint_integrity_s", "CHECKPOINT_INTEGRITY.csv")]:
        all_rows = []
        for seed in SEEDS:
            p = RES / (src + "%d.csv" % seed)
            if p.exists():
                with open(p) as f:
                    all_rows.extend(list(csv.DictReader(f)))
        if all_rows:
            with open(OUT / dst, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
                w.writeheader(); w.writerows(all_rows)

    specs = fold_specs(rows)
    # fold assignments
    with open(OUT / "FOLD_ASSIGNMENTS.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["fold_id", "fold_type", "held_out", "event_id", "split"])
        w.writeheader()
        for spec in specs:
            for i in spec["train"]:
                w.writerow({"fold_id": spec["fold_id"], "fold_type": spec["fold_type"],
                            "held_out": spec["held_out"], "event_id": rows[i]["event_id"], "split": "train"})
            for i in spec["test"]:
                w.writerow({"fold_id": spec["fold_id"], "fold_type": spec["fold_type"],
                            "held_out": spec["held_out"], "event_id": rows[i]["event_id"], "split": "test"})

    all_metrics = []
    perfold = {}
    memory_budget = {}
    operator = {}
    rng = np.random.default_rng(73)
    for spec in specs:
        mem, test, rec = evaluate_fold(rows, spec, rng)
        if mem is None:
            continue
        perfold[spec["fold_id"]] = rec
        for method in METHODS:
            all_metrics.append(rec[method + "_metrics"])
        # memory/operator audit: actual module, all valid training events
        from approach.functional_event_memory import ParetoFunctionalEventMemory
        mm = ParetoFunctionalEventMemory(dim=64, capacity=256, state_temperature=TEMP,
                                        action_power=ACTION_POWER, min_state_similarity=MIN_STATE)
        for m in mem:
            mm.add(torch.tensor(m["state"], dtype=torch.float32),
                   torch.tensor(m["action"], dtype=torch.float32),
                   int(m["old_sign"]), int(m["new_sign"]))
        memory_budget[spec["fold_id"]] = {
            "n_valid_training_events": len(mem), "size": int(mm.size), "bytes": int(mm.bytes),
            "capacity": 256, "bytes_per_event": int(mm.bytes / max(mm.size, 1)),
            "n_dominated": int(sum(1 for m in mem if m["old_sign"] == -1 and m["new_sign"] == -1)),
        }
        audit_rows = []
        for i in test:
            row = rows[i]
            p, d = mm.operator(torch.tensor(row["state"], dtype=torch.float32),
                               torch.tensor(row["action"], dtype=torch.float32),
                               return_diagnostics=True)
            audit_rows.append({"event_id": row["event_id"], "trace": d["operator_trace"],
                               "min_eigenvalue": d.get("min_eigenvalue", 1.0),
                               "max_eigenvalue": d.get("max_eigenvalue", 1.0),
                               "n_eligible": d["n_eligible"], "match_confidence": d.get("match_confidence", 0.0),
                               "n_dominated": d["n_dominated"]})
        if audit_rows:
            operator[spec["fold_id"]] = {
                "n_queries": len(audit_rows),
                "trace_mean": float(np.mean([r["trace"] for r in audit_rows])),
                "trace_min": float(np.min([r["trace"] for r in audit_rows])),
                "trace_max": float(np.max([r["trace"] for r in audit_rows])),
                "min_eigenvalue": float(np.min([r["min_eigenvalue"] for r in audit_rows])),
                "max_eigenvalue": float(np.max([r["max_eigenvalue"] for r in audit_rows])),
                "n_eligible_mean": float(np.mean([r["n_eligible"] for r in audit_rows])),
                "match_confidence_mean": float(np.mean([r["match_confidence"] for r in audit_rows])),
                "identity_fraction": float(np.mean([r["n_eligible"] == 0 for r in audit_rows])),
            }
            with open(OUT / ("operator_queries_%s.csv" % spec["fold_id"]), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(audit_rows[0].keys()))
                w.writeheader(); w.writerows(audit_rows)

    with open(OUT / "GATE0_METRICS.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_metrics[0].keys()))
        w.writeheader(); w.writerows(all_metrics)
    with open(OUT / "SHUFFLE_CONTROLS.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_metrics[0].keys()))
        w.writeheader()
        for m in all_metrics:
            if m["method"] in SHUFFLES:
                w.writerow(m)
    with open(OUT / "MEMORY_BUDGET.json", "w") as f:
        json.dump(memory_budget, f, indent=2)
    with open(OUT / "OPERATOR_AUDIT.json", "w") as f:
        json.dump(operator, f, indent=2)

    # paired bootstrap PDFEM vs strongest shuffled control on held-out seeds
    strong = {}
    for method in SHUFFLES:
        vals = [safe_metric(perfold["seed%d" % s][method + "_metrics"], "dom_bal") for s in SEEDS]
        strong[method] = float(np.nanmean(vals))
    strongest = max(SHUFFLES, key=lambda k: strong[k])
    paired = []
    for s in SEEDS:
        rec = perfold.get("seed%d" % s)
        if not rec:
            continue
        pdf = rec["pdfem"]
        ctl = rec[strongest]
        joined = []
        for i, r in enumerate(pdf):
            joined.append({"old_sign": r["old_sign"], "new_sign": r["new_sign"],
                           "dom_pred_pdfem": int(r["dom_pred"] == 1),
                           "dom_pred_control": int(ctl[i]["dom_pred"] == 1)})
        p = boot_dom_balanced(joined, seed=1000 + s)
        if p:
            p.update({"seed": s, "control": strongest})
            paired.append(p)
    with open(OUT / "PAIRED_BOOTSTRAP.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["seed", "control", "delta_mean", "ci_low", "ci_high"])
        w.writeheader()
        for p in paired:
            w.writerow(p)

    # gate summary
    seed_metrics = {}
    for s in SEEDS:
        rec = perfold.get("seed%d" % s)
        if rec:
            seed_metrics[s] = {k: rec[k + "_metrics"] for k in METHODS}
    def get(s, m, k):
        return safe_metric(seed_metrics[s][m], k)
    gate = {}
    gate["strongest_shuffle"] = strongest
    gate["strongest_shuffle_mean_dom_bal"] = strong
    gate["pdfem_dom_bal"] = {str(s): get(s, "pdfem", "dom_bal") for s in seed_metrics}
    gate["shuffle_max_dom_bal"] = {str(s): max(get(s, k, "dom_bal") for k in SHUFFLES) for s in seed_metrics}
    gate["pdfem_vs_shuffle_delta"] = {str(s): get(s, "pdfem", "dom_bal") - max(get(s, k, "dom_bal") for k in SHUFFLES) for s in seed_metrics}
    gate["pdfem_vs_state_delta"] = {str(s): get(s, "pdfem", "dom_bal") - get(s, "state_only", "dom_bal") for s in seed_metrics}
    gate["pdfem_vs_action_delta"] = {str(s): get(s, "pdfem", "dom_bal") - get(s, "action_only", "dom_bal") for s in seed_metrics}
    gate["pdfem_precision"] = {str(s): get(s, "pdfem", "dom_precision") for s in seed_metrics}
    gate["dom_base_rate"] = {str(s): get(s, "pdfem", "dom_base_rate") for s in seed_metrics}
    gate["coverage_dom"] = {str(s): get(s, "pdfem", "coverage_dom") for s in seed_metrics}
    gate["paired"] = paired
    # Diagnostic leave-one-task-out support (not a substitute for held-out seeds).
    task_support = []
    for t in TASKS:
        rec = perfold.get("task%d" % t)
        if not rec:
            continue
        pdf = safe_metric(rec["pdfem_metrics"], "dom_bal")
        ctl = max(safe_metric(rec[k + "_metrics"], "dom_bal") for k in SHUFFLES)
        if math.isnan(pdf) or math.isnan(ctl):
            continue
        task_support.append({"task": t, "pdfem_dom_bal": pdf, "shuffle_max_dom_bal": ctl,
                             "delta": pdf - ctl, "positive": int(pdf > ctl)})
    n_task_positive = int(sum(x["positive"] for x in task_support))
    gate["task_support"] = task_support
    gate["task_support_n_evaluable"] = len(task_support)
    gate["task_support_n_positive"] = n_task_positive
    gate["conditions"] = {
        "c1_pdfem_beats_each_shuffle_all_seeds": all(get(s, "pdfem", "dom_bal") > max(get(s, k, "dom_bal") for k in SHUFFLES) for s in seed_metrics),
        "c2_delta_at_least_10pp_all_seeds": all(get(s, "pdfem", "dom_bal") - max(get(s, k, "dom_bal") for k in SHUFFLES) >= 0.10 for s in seed_metrics),
        "c3_paired_ci_lower_positive_all_seeds": all(p["ci_low"] > 0 for p in paired) and len(paired) == len(SEEDS),
        "c4_precision_above_base_all_seeds": all(get(s, "pdfem", "dom_precision") > get(s, "pdfem", "dom_base_rate") for s in seed_metrics),
        "c5_coverage_at_least_20pct_all_seeds": all(get(s, "pdfem", "coverage_dom") >= 0.20 for s in seed_metrics),
        "c6_pdfem_beats_state_and_action_all_seeds": all(get(s, "pdfem", "dom_bal") > get(s, "state_only", "dom_bal") and get(s, "pdfem", "dom_bal") > get(s, "action_only", "dom_bal") for s in seed_metrics),
        "c7_task_support_at_least_6_of_9": bool(len(task_support) >= 6 and n_task_positive >= 6),
    }
    gate["n_valid"] = int(sum(r["valid"] for r in rows))
    gate["n_dominated"] = int(sum(1 for r in rows if r["valid"] and r["old_sign"] == -1 and r["new_sign"] == -1))
    gate["n_uncertain"] = int(sum(1 for r in rows if not r["valid"]))
    gate["effective_enough"] = bool(gate["n_valid"] >= 30 and gate["n_dominated"] >= 10)
    gate["gate_pass"] = bool(all(gate["conditions"].values()) and gate["effective_enough"])
    gate["gate_status"] = ("PASS" if gate["gate_pass"] else
                           ("INCONCLUSIVE" if not gate["effective_enough"] else "FAIL"))
    with open(OUT / "GATE_SUMMARY.json", "w") as f:
        json.dump(gate, f, indent=2)
    print(json.dumps(gate, indent=2))


if __name__ == "__main__":
    main()

