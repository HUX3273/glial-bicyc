#!/usr/bin/env python3
"""R357: probe pool / A-optimizer budget derived from saved asp + apg diagnostics."""
import json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "research", "r357_forensics", "outputs")
os.makedirs(OUT, exist_ok=True)
diag = json.load(open(os.path.join(ROOT, "research", "r357_forensics", "collected_diag.json")))
BATCH = 256
MIN_ACCEPT = 8

runs = {}
for name, v in diag.items():
    if not v.get("asp"):
        continue
    proto = "P0" if "_P0_" in name else "P3"
    stage = 30 if "30ep" in name else 10
    bpe = v["apg_init"]["batches_per_epoch"]
    nepochs = v["apg_init"]["nepochs"]
    a_epochs = nepochs // 2
    a_steps = bpe * a_epochs
    draws = a_steps * BATCH
    rows = []
    for r in v["asp"]:
        apc = r["accepted_per_class"]
        valid = [x for x in apc if x >= MIN_ACCEPT]
        pool = int(sum(valid))
        n_invalid = int(sum(1 for x in apc if x < MIN_ACCEPT))
        rows.append({
            "task": r["task"], "C_old": r["C_old"], "C_valid": r["C_valid"],
            "coverage": r["C_valid"] / r["C_old"], "accepted": r["accepted"],
            "attempts": r["attempts"], "accept_rate": r["accepted"] / r["attempts"],
            "pool_size": pool, "n_invalid_classes": n_invalid,
            "min_accepted": min(apc), "median_accepted": float(np.median(apc)), "max_accepted": max(apc),
            "rho": r["rho"], "a_epochs": a_epochs, "batches_per_epoch": bpe,
            "a_steps": a_steps, "probe_draws": draws,
            "draws_per_probe": draws / pool if pool else None,
            "draws_per_class": draws / r["C_valid"] if r["C_valid"] else None,
            "rho_formula_check": 32 * r["C_valid"] / (r["N_t"] + 32 * r["C_valid"]),
            "N_t": r["N_t"],
        })
    cum_draws_per_class = float(sum(x["probe_draws"] / x["C_old"] for x in rows))
    runs[name] = {
        "protocol": proto, "stage": stage, "n_boundaries": len(rows),
        "a_epochs": a_epochs, "batches_per_epoch": bpe, "a_steps_per_boundary": a_steps,
        "probe_draws_per_boundary": draws, "total_a_steps": a_steps * len(rows),
        "total_probe_draws": draws * len(rows),
        "mean_coverage": float(np.mean([x["coverage"] for x in rows])),
        "late_coverage": float(np.mean([x["coverage"] for x in rows[-3:]])),
        "mean_accept_rate": float(np.mean([x["accept_rate"] for x in rows])),
        "mean_rho": float(np.mean([x["rho"] for x in rows])),
        "max_rho": float(max(x["rho"] for x in rows)),
        "rho_first": rows[0]["rho"], "rho_last": rows[-1]["rho"],
        "draws_per_probe_first": rows[0]["draws_per_probe"],
        "draws_per_probe_last": rows[-1]["draws_per_probe"],
        "cum_draws_per_old_class": cum_draws_per_class,
        "boundaries": rows,
    }

# ON vs CTRL lebt diag comparison (backbone/router coupling check)
lebt_cmp = {}
for proto in ("P0", "P3"):
    for s in (0, 1, 2):
        on = diag[f"R354_30ep_{proto}_s{s}"]["lebt"]
        ct = diag[f"R344_ctrl30_{proto}_s{s}"]["lebt"]
        diff_tasks = []
        max_rel = 0.0
        for a, b in zip(on, ct):
            keys = ("P_A_trace", "P_A_fro", "lebt_old_sig_trace", "lebt_old_snr_between_over_within",
                    "lebt_bridge_mean", "lebt_core_mean")
            d = {}
            for k in keys:
                va, vb = a.get(k), b.get(k)
                if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and va is not None and vb is not None:
                    if abs(va - vb) > 1e-12:
                        d[k] = [va, vb, abs(va - vb) / max(abs(vb), 1e-9)]
                        if k == "P_A_trace":
                            max_rel = max(max_rel, abs(va - vb) / max(abs(vb), 1e-9))
            if d:
                diff_tasks.append({"task": a.get("task"), "diffs": d})
        lebt_cmp[f"30ep_{proto}_s{s}"] = {
            "n_tasks": len(on), "first_diff_task": diff_tasks[0]["task"] if diff_tasks else None,
            "n_diff_tasks": len(diff_tasks), "max_rel_P_A_trace": max_rel,
        }
    on = diag[f"R354_10ep_{proto}_s0"]["lebt"]
    ct = diag[f"R351_ctrl10_{proto}_s0"]["lebt"]
    diff_tasks = []
    for a, b in zip(on, ct):
        if json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True):
            diff_tasks.append(a.get("task"))
    lebt_cmp[f"10ep_{proto}_s0"] = {"n_tasks": len(on), "first_diff_task": diff_tasks[0] if diff_tasks else None,
                                     "n_diff_tasks": len(diff_tasks)}

out = {"batch_size": BATCH, "min_accept": MIN_ACCEPT, "runs": runs, "lebt_on_vs_ctrl": lebt_cmp}
json.dump(out, open(os.path.join(OUT, "probe_budget.json"), "w"), indent=1, sort_keys=True)

print("=== A budget & probe sampling summary ===")
for name, r in runs.items():
    print(f"{name:22s} proto={r['protocol']} stage={r['stage']:2d} A_epochs={r['a_epochs']:2d} bpe={r['batches_per_epoch']:2d} "
          f"steps/bnd={r['a_steps_per_boundary']:3d} total_steps={r['total_a_steps']:4d} draws/bnd={r['probe_draws_per_boundary']:5d} "
          f"cov={r['mean_coverage']:.2f} late_cov={r['late_coverage']:.2f} acc={r['mean_accept_rate']:.2f} "
          f"rho {r['rho_first']:.3f}->{r['rho_last']:.3f} draws/probe {r['draws_per_probe_first']:.0f}->{r['draws_per_probe_last']:.0f} "
          f"cum_draws/class={r['cum_draws_per_old_class']:.0f}")
print("=== lebt ON vs CTRL ===")
for k, v in lebt_cmp.items():
    print(f"  {k}: {v}")
print("=== P0 vs P3 at matched old-class count (30ep s0) ===")
p0 = runs["R354_30ep_P0_s0"]["boundaries"]
p3 = runs["R354_30ep_P3_s0"]["boundaries"]
for C in (10, 20, 30, 40, 50, 60, 70, 80, 90):
    r0 = next((x for x in p0 if x["C_old"] == C), None)
    r3 = next((x for x in p3 if x["C_old"] == C), None)
    if r0 and r3:
        print(f"  C={C:2d}: P0 t{r0['task']} cov={r0['coverage']:.2f} acc={r0['accept_rate']:.2f} pool={r0['pool_size']} rho={r0['rho']:.3f} d/probe={r0['draws_per_probe']:.0f} | "
              f"P3 t{r3['task']} cov={r3['coverage']:.2f} acc={r3['accept_rate']:.2f} pool={r3['pool_size']} rho={r3['rho']:.3f} d/probe={r3['draws_per_probe']:.0f}")
