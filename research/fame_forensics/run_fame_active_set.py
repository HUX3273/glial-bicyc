#!/usr/bin/env python3
"""FAMe active-set selection ablation: dual pressure vs random/recent/smallest slack."""
import copy
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

from fame.synthetic import make_linear_scenario, make_mlp_scenario, run_stream  # noqa: E402

OUT = os.path.join(REPO, "research", "fame_forensics", "outputs")
os.makedirs(os.path.join(OUT, "active_set"), exist_ok=True)


def main():
    cases = [
        ("linear_joint", make_linear_scenario("joint", seed=0), 32),
        ("linear_imbalanced", make_linear_scenario("imbalanced", seed=0), 32),
        ("mlp_joint", make_mlp_scenario("joint", seed=0), 48),
    ]
    selectors = ["dual", "random", "recent", "smallest"]
    results = []
    for name, base, k in cases:
        for seed in (0, 1):
            for sel in selectors:
                sc = copy.deepcopy(base)
                sc.k = k
                sc.kappa_mode = "zero"
                method = f"fame_sparse_k0_sel_{sel}"
                r = run_stream(sc, method, seed=seed)
                a = r["fame_audit"]
                rec = {
                    "scenario": name, "seed": seed, "selector": sel,
                    "K": r["K"], "k": r["k"],
                    "avg_acc": r["final_eval"]["avg_old_acc"],
                    "worst_task_acc": r["final_eval"]["worst_task_acc"],
                    "worst_margin": r["final_eval"]["worst_margin"],
                    "p10_margin": r["final_eval"]["p10_margin"],
                    "lower_decile_mean_margin": r["final_eval"]["lower_decile_mean_margin"],
                    "plasticity_ratio_mean": r["step_diag_summary"]["plasticity_ratio"]["mean"],
                    "memory_bytes": r["memory"].get("state_bytes_fixed"),
                    "n_new_total": r["step_diag_summary"].get("n_new_total"),
                    "n_evicted_total": r["step_diag_summary"].get("n_evicted_total"),
                    "probe_max_mu_mean": r["step_diag_summary"].get("probe_max_mu", {}).get("mean"),
                    "probe_active_dual_mean": r["step_diag_summary"].get("probe_active_dual", {}).get("mean"),
                    "retained_all_affine_bounds_valid": a.get("retained_all_affine_bounds_valid"),
                    "retained_true_margin_violations": a.get("retained_true_margin_violations"),
                    "discarded_true_margin_violations_final": a.get("discarded_true_margin_violations_final"),
                    "discarded_violated_after_eviction": a.get("discarded_violated_after_eviction"),
                    "retained_gap_mean": a.get("retained_gap_mean"),
                }
                results.append(rec)
                fn = os.path.join(OUT, "active_set", f"{name}_s{seed}_{sel}.json")
                json.dump(r, open(fn, "w"), indent=1, sort_keys=True)
                print(f"[sel] {name} s{seed} {sel} avg={rec['avg_acc']:.3f} "
                      f"wt={rec['worst_task_acc']:.3f} wm={rec['worst_margin']:.2f} "
                      f"p10={rec['p10_margin']:.2f} discV={rec['discarded_true_margin_violations_final']}",
                      flush=True)
    json.dump(results, open(os.path.join(OUT, "active_set_ablation.json"), "w"),
              indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
