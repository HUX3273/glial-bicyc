#!/usr/bin/env python3
"""R357 extra: immediate forgetting decomposition, seed stats, rho-probe correlations."""
import json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R = os.path.join(ROOT, "research")
OUT = os.path.join(R, "r357_forensics", "outputs")

a = json.load(open(os.path.join(OUT, "r357_analysis.json")))
pb = json.load(open(os.path.join(OUT, "probe_budget.json")))
diag = json.load(open(os.path.join(R, "r357_forensics", "collected_diag.json")))


def load_cells(path):
    return [c for c in json.load(open(path, encoding="utf-8")) if "A_last" in c and "matrix" in c]


c10 = load_cells(os.path.join(R, "r354_rapg", "outputs", "canonical_cells_full.json"))
m10 = {(c["role"], c["flag"], c["protocol"]): c for c in c10}
r351 = load_cells(os.path.join(R, "r351_stage0", "outputs", "canonical_cells_full.json"))
m351 = {(c["role"], c["protocol"]): c for c in r351}
c30 = load_cells(os.path.join(R, "r354_rapg", "outputs", "canonical_cells_full_30ep.json"))
m30 = {(c["role"], c["protocol"], c["seed"]): c for c in c30}
c344 = load_cells(os.path.join(R, "r344_stage2", "outputs", "analysis", "canonical_cells_full.json"))
m344 = {(c["role"], c["protocol"], c["seed"]): c for c in c344}


def imm_forget(mat):
    a = np.asarray(mat, dtype=float)
    K = a.shape[0]
    return float(np.mean([a[i, i] - a[-1, i] for i in range(K)]))


out = {"immediate_forgetting": {}, "seed_stats": {}, "rho_corr": {}}
for proto in ("P0", "P3"):
    on = np.array(m10[("candidate", "on", proto)]["matrix"])
    ct = np.array(m351[("control_qmc", proto)]["matrix"])
    b0 = np.array(m10[("B0", "b0", proto)]["matrix"])
    out["immediate_forgetting"][f"10ep_{proto}"] = {
        "ON": imm_forget(on), "CTRL": imm_forget(ct), "B0": imm_forget(b0),
        "total": imm_forget(on) - imm_forget(b0),
        "base": imm_forget(ct) - imm_forget(b0),
        "probe": imm_forget(on) - imm_forget(ct),
    }
    per = []
    for s in (0, 1, 2):
        o = np.array(m30[("candidate", proto, s)]["matrix"])
        c = np.array(m344[("candidate", proto, s)]["matrix"])
        b = np.array(m30[("B0", proto, s)]["matrix"])
        per.append({"seed": s, "ON": imm_forget(o), "CTRL": imm_forget(c), "B0": imm_forget(b),
                    "total": imm_forget(o) - imm_forget(b),
                    "base": imm_forget(c) - imm_forget(b),
                    "probe": imm_forget(o) - imm_forget(c)})
    out["immediate_forgetting"][f"30ep_{proto}"] = {
        "per_seed": per,
        "mean": {k: float(np.mean([p[k] for p in per])) for k in ("ON", "CTRL", "B0", "total", "base", "probe")},
        "sd_probe": float(np.std([p["probe"] for p in per], ddof=1)),
    }
    # seed stats for A_last etc from existing decomposition
    d = a["decomposition"][f"30ep_{proto}"]["mean"]
    out["seed_stats"][proto] = {}
    for k in ("A_last", "A_inc", "F_last"):
        pv = d[k]["per_seed_probe"]
        out["seed_stats"][proto][k] = {
            "probe_mean": float(np.mean(pv)), "probe_sd": float(np.std(pv, ddof=1)),
            "probe_se": float(np.std(pv, ddof=1) / np.sqrt(3)),
            "probe_per_seed": pv,
            "base_per_seed": d[k]["per_seed_base"],
        }

# rho vs probe-effect correlations across stages (30ep, per protocol, 3-seed mean)
for proto in ("P0", "P3"):
    stages = a["per_stage_30ep"][proto]
    # mean rho per boundary across seeds
    rhos = []
    for t in range(1, len(stages) + 1):
        vals = []
        for s in (0, 1, 2):
            rows = pb["runs"][f"R354_30ep_{proto}_s{s}"]["boundaries"]
            row = next((x for x in rows if x["task"] == t), None)
            if row:
                vals.append(row["rho"])
        rhos.append(float(np.mean(vals)) if vals else None)
    xs = []; rp = []; npv = []; opv = []
    for r, rho in zip(stages, rhos):
        if rho is None or r["old_probe"] is None:
            continue
        xs.append(rho)
        rp.append(r["row_probe"])
        npv.append(r["new_probe"])
        opv.append(r["old_probe"])
    def corr(x, y):
        if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
            return None
        return float(np.corrcoef(x, y)[0, 1])
    out["rho_corr"][proto] = {
        "n": len(xs), "rho_range": [min(xs), max(xs)],
        "corr_rho_row_probe": corr(xs, rp),
        "corr_rho_new_probe": corr(xs, npv),
        "corr_rho_old_probe": corr(xs, opv),
    }

json.dump(out, open(os.path.join(OUT, "r357_extra.json"), "w"), indent=1, sort_keys=True)
print("=== immediate forgetting (row i -> final) ===")
for k, v in out["immediate_forgetting"].items():
    if k.startswith("10ep"):
        print(f"  {k}: ON={v['ON']:.3f} CTRL={v['CTRL']:.3f} B0={v['B0']:.3f} total={v['total']:+.3f} base={v['base']:+.3f} probe={v['probe']:+.3f}")
    else:
        m = v["mean"]
        print(f"  {k}: ON={m['ON']:.3f} CTRL={m['CTRL']:.3f} B0={m['B0']:.3f} total={m['total']:+.3f} base={m['base']:+.3f} probe={m['probe']:+.3f} (sd_probe={v['sd_probe']:.3f}) per_seed_probe={[round(p['probe'],3) for p in v['per_seed']]}")
print("=== seed stats (30ep probe effect) ===")
for proto, d in out["seed_stats"].items():
    for k, v in d.items():
        print(f"  {proto} {k}: probe {v['probe_mean']:+.3f} ± {v['probe_sd']:.3f} (se {v['probe_se']:.3f}) seeds={[round(x,2) for x in v['probe_per_seed']]} base seeds={[round(x,2) for x in v['base_per_seed']]}")
print("=== rho vs probe-effect correlations ===")
for proto, d in out["rho_corr"].items():
    print(f"  {proto}: n={d['n']} rho_range={[round(x,3) for x in d['rho_range']]} corr(row_probe)={d['corr_rho_row_probe']:.3f} corr(new_probe)={d['corr_rho_new_probe']:.3f} corr(old_probe)={d['corr_rho_old_probe']:.3f}")
