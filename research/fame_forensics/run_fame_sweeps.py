#!/usr/bin/env python3
"""FAMe Stage 3 sensitivity sweeps: sparsity k and active-set size K."""
import copy
import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

from fame.synthetic import make_linear_scenario, make_mlp_scenario, run_stream  # noqa: E402

OUT = os.path.join(REPO, "research", "fame_forensics", "outputs")
os.makedirs(os.path.join(OUT, "sweeps"), exist_ok=True)


def summarize(r):
    a = r.get("fame_audit", {})
    return {
        "scenario": r["scenario"], "seed": r["seed"], "method": r["method"],
        "K": r["K"], "k": r["k"],
        "avg_acc": r["final_eval"]["avg_old_acc"],
        "worst_task_acc": r["final_eval"]["worst_task_acc"],
        "worst_margin": r["final_eval"]["worst_margin"],
        "p10_margin": r["final_eval"]["p10_margin"],
        "mean_margin": r["final_eval"]["mean_margin"],
        "plasticity_ratio_mean": r["step_diag_summary"]["plasticity_ratio"]["mean"],
        "memory_bytes": r["memory"].get("state_bytes_fixed"),
        "wall_sec": round(r["wall_sec"], 4),
        "n_new_total": r["step_diag_summary"].get("n_new_total"),
        "n_evicted_total": r["step_diag_summary"].get("n_evicted_total"),
        "retained_all_lower_bounds_valid": a.get("retained_all_lower_bounds_valid"),
        "retained_all_affine_bounds_valid": a.get("retained_all_affine_bounds_valid"),
        "retained_true_margin_violations": a.get("retained_true_margin_violations"),
        "discarded_true_margin_violations_final": a.get("discarded_true_margin_violations_final"),
        "retained_gap_mean": a.get("retained_gap_mean"),
        "retained_d_mean": a.get("retained_d_mean"),
        "retained_kappa_mean": a.get("retained_kappa_mean"),
        "n_retained_final": a.get("n_retained_final"),
        "n_acquired_total": a.get("n_acquired_total"),
    }


def main():
    bases = [("linear_joint", make_linear_scenario("joint", seed=0), [8, 16, 32, 48], 32),
             ("linear_imbalanced", make_linear_scenario("imbalanced", seed=0), [8, 16, 32, 48], 32),
             ("mlp_joint", make_mlp_scenario("joint", seed=0), [8, 16, 32, 48], 48)]
    out_k, out_K = [], []
    for name, base, ks, k_for_K in bases:
        for k in ks:
            for method in ("fame_sparse_k0", "fame_sparse",
                           "sgd", "ogd", "sketchogd", "qgpm", "afcs"):
                sc = copy.deepcopy(base)
                sc.k = k
                sc.kappa_mode = "zero" if method == "fame_sparse_k0" else sc.kappa_mode
                r = run_stream(sc, method, seed=0)
                rec = summarize(r)
                rec["sweep"] = "k"
                out_k.append(rec)
                fn = os.path.join(OUT, "sweeps", f"k_{name}_k{k}_{method}.json")
                json.dump(r, open(fn, "w"), indent=1, sort_keys=True)
                print(f"[k] {name} k={k} {method} avg={rec['avg_acc']:.3f} "
                      f"wt={rec['worst_task_acc']:.3f} mem={rec['memory_bytes']}",
                      flush=True)
        for K in (4, 8, 16, 32):
            for method in ("fame_sparse_k0", "ogd", "qgpm", "sketchogd", "afcs"):
                sc = copy.deepcopy(base)
                sc.K = K
                sc.k = k_for_K
                sc.kappa_mode = "zero" if method == "fame_sparse_k0" else sc.kappa_mode
                r = run_stream(sc, method, seed=0)
                rec = summarize(r)
                rec["sweep"] = "K"
                out_K.append(rec)
                fn = os.path.join(OUT, "sweeps", f"K_{name}_K{K}_{method}.json")
                json.dump(r, open(fn, "w"), indent=1, sort_keys=True)
                print(f"[K] {name} K={K} {method} avg={rec['avg_acc']:.3f} "
                      f"wt={rec['worst_task_acc']:.3f} mem={rec['memory_bytes']}",
                      flush=True)
    json.dump(out_k, open(os.path.join(OUT, "sweep_k.json"), "w"), indent=1, sort_keys=True)
    json.dump(out_K, open(os.path.join(OUT, "sweep_K.json"), "w"), indent=1, sort_keys=True)
    print("done sweeps", len(out_k), len(out_K), flush=True)


if __name__ == "__main__":
    main()
