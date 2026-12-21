#!/usr/bin/env python3
"""Run FAMe Stage 3 synthetic falsification experiments and save JSON results."""
import copy
import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

from fame.synthetic import (make_linear_scenario, make_mlp_scenario,  # noqa: E402
                            run_stream)

OUT = os.path.join(REPO, "research", "fame_forensics", "outputs")
os.makedirs(os.path.join(OUT, "runs"), exist_ok=True)

METHODS = ["sgd", "ewc", "ogd", "sketchogd", "qgpm", "afcs",
           "fame_dense", "fame_sparse", "fame_dense_k0", "fame_sparse_k0"]


def scenarios():
    out = []
    for kind in ("joint", "imbalanced"):
        for seed in (0, 1, 2):
            out.append((f"linear_{kind}", make_linear_scenario(kind, seed=seed), seed, False))
        sc = make_linear_scenario(kind, seed=0)
        sc_rev = copy.deepcopy(sc)
        sc_rev.tasks = list(reversed(sc_rev.tasks))
        sc_rev.name = sc.name + "_rev"
        out.append((f"linear_{kind}_rev", sc_rev, 0, True))
    for seed in (0, 1):
        out.append(("linear_conflict", make_linear_scenario("conflict", seed=seed), seed, False))
    for kind in ("joint", "conflict"):
        for seed in (0, 1):
            out.append((f"mlp_{kind}", make_mlp_scenario(kind, seed=seed), seed, False))
    return out


def main():
    results = []
    t_all = time.time()
    for name, sc, seed, _rev in scenarios():
        for method in METHODS:
            t0 = time.time()
            r = run_stream(sc, method, seed=seed)
            r["wall_sec"] = round(r["wall_sec"], 4)
            fn = os.path.join(OUT, "runs", f"{name}_s{seed}_{method}.json")
            json.dump(r, open(fn, "w"), indent=1, sort_keys=True)
            results.append({
                "scenario": name, "seed": seed, "method": method,
                "avg_acc": r["final_eval"]["avg_old_acc"],
                "worst_task_acc": r["final_eval"]["worst_task_acc"],
                "worst_margin": r["final_eval"]["worst_margin"],
                "p10_margin": r["final_eval"]["p10_margin"],
                "lower_decile_mean_margin": r["final_eval"]["lower_decile_mean_margin"],
                "mean_margin": r["final_eval"]["mean_margin"],
                "wall_sec": r["wall_sec"],
                "memory_bytes": r["memory"].get("state_bytes_fixed"),
                "plasticity_ratio_mean": r["step_diag_summary"]["plasticity_ratio"]["mean"],
                "solver_time_mean": r["step_diag_summary"].get("solver_time", {}).get("mean"),
                "n_evicted_total": r["step_diag_summary"].get("n_evicted_total"),
                "n_new_total": r["step_diag_summary"].get("n_new_total"),
                "file": fn,
            })
            print(f"[{len(results)}] {name} s{seed} {method} "
                  f"avg={r['final_eval']['avg_old_acc']:.3f} "
                  f"wt={r['final_eval']['worst_task_acc']:.3f} "
                  f"wm={r['final_eval']['worst_margin']:.3f} "
                  f"wall={r['wall_sec']:.1f}s", flush=True)
    json.dump(results, open(os.path.join(OUT, "summary_main.json"), "w"),
              indent=1, sort_keys=True)
    print("TOTAL wall", round(time.time() - t_all, 1), "s", flush=True)


if __name__ == "__main__":
    main()
