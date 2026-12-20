#!/usr/bin/env python3
"""R357: R354-30EP net-gain collapse forensics (offline, existing runs only).

Loads canonical stage x task matrices for:
  * R354 RAPG ON 10ep (P0/P3 seed0) and 30ep (P0/P3 seeds 0,1,2)
  * matched probes-off QMC-GC controls: R351 10ep (P0/P3 seed0), R344 30ep (P0/P3 seeds 0,1,2)
  * official B0-H6WEIGHT 10ep/30ep baselines (R351_B0_s0 / R330)
and computes metric / per-stage / per-task decompositions.
"""
import json, os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R = os.path.join(ROOT, "research")
OUT = os.path.join(R, "r357_forensics", "outputs")
os.makedirs(OUT, exist_ok=True)


def metrics(mat, nc):
    a = np.asarray(mat, dtype=float)
    K = a.shape[0]
    n = np.full(K, float(nc))
    stage_acc = [float(np.dot(n[:j+1], a[j, :j+1]) / n[:j+1].sum()) for j in range(K)]
    final = a[-1]
    a_last = float(np.dot(n, final) / n.sum())
    tf = [max(0.0, float(np.max(a[i:, i])) - float(a[-1, i])) for i in range(K)]
    f_last = float(np.dot(n, tf) / n.sum())
    return {"A_last": a_last, "A_inc": float(np.mean(stage_acc)), "F_last": f_last,
            "stage_acc": stage_acc, "per_task_final": final.tolist(),
            "per_task_forgetting": tf}


def load_cells(path):
    d = json.load(open(path, encoding="utf-8"))
    return [c for c in d if "A_last" in c and "matrix" in c]


def cell_map(cells, role_key="role", seed_key="seed"):
    out = {}
    for c in cells:
        out[(c.get(role_key), c.get("protocol"), c.get(seed_key))] = c
    return out


def main():
    # ---- 10ep ----
    c10 = load_cells(os.path.join(R, "r354_rapg", "outputs", "canonical_cells_full.json"))
    m10 = {(c["role"], c["flag"], c["protocol"]): c for c in c10}
    r351 = load_cells(os.path.join(R, "r351_stage0", "outputs", "canonical_cells_full.json"))
    m351 = {(c["role"], c["protocol"]): c for c in r351}

    # ---- 30ep ----
    c30 = load_cells(os.path.join(R, "r354_rapg", "outputs", "canonical_cells_full_30ep.json"))
    m30 = {(c["role"], c["protocol"], c["seed"]): c for c in c30}
    c344 = load_cells(os.path.join(R, "r344_stage2", "outputs", "analysis", "canonical_cells_full.json"))
    m344 = {(c["role"], c["protocol"], c["seed"]): c for c in c344}

    res = {"cells_10ep": {}, "cells_30ep": {}, "parity": {}, "decomposition": {},
           "per_stage_30ep": {}, "per_task_30ep": {}, "per_stage_10ep": {},
           "matched_class_count": {}, "probe_stats": {}, "a_budget": {}}

    def add10(key, c, nc):
        mt = metrics(c["matrix"], nc)
        res["cells_10ep"][key] = {"A_last": mt["A_last"], "A_inc": mt["A_inc"], "F_last": mt["F_last"],
                                  "acc": c.get("acc_tag_sha256", "")[:12],
                                  "commit": str(c.get("commit", ""))[:10]}

    for proto, nc in (("P0", 10), ("P3", 5)):
        add10(f"ON_{proto}", m10[("candidate", "on", proto)], nc)
        add10(f"CTRL_{proto}", m351[("control_qmc", proto)], nc)
        add10(f"B0_{proto}", m10[("B0", "b0", proto)], nc)
        if ("candidate", "off", proto) in m10:
            add10(f"OFF_{proto}", m10[("candidate", "off", proto)], nc)
    for proto, nc in (("P0", 10), ("P3", 5)):
        for s in (0, 1, 2):
            add10(f"ON30_{proto}_s{s}", m30[("candidate", proto, s)], nc)
            add10(f"CTRL30_{proto}_s{s}", m344[("candidate", proto, s)], nc)
            add10(f"B030_{proto}_s{s}", m30[("B0", proto, s)], nc)

    # ---- parity checks: ON vs CTRL (same seed), ON vs B0 ----
    for proto, nc in (("P0", 10), ("P3", 5)):
        # 10ep
        on = np.array(m10[("candidate", "on", proto)]["matrix"])
        ctrl = np.array(m351[("control_qmc", proto)]["matrix"])
        b0 = np.array(m10[("B0", "b0", proto)]["matrix"])
        eq_on_ctrl = [bool(np.allclose(on[r], ctrl[r])) for r in range(on.shape[0])]
        eq_on_b0 = [bool(np.allclose(on[r], b0[r])) for r in range(on.shape[0])]
        res["parity"][f"10ep_{proto}"] = {
            "rows_on_eq_ctrl": eq_on_ctrl,
            "first_row_on_ne_ctrl": next((r for r, e in enumerate(eq_on_ctrl) if not e), None),
            "rows_on_eq_b0": eq_on_b0,
            "first_row_on_ne_b0": next((r for r, e in enumerate(eq_on_b0) if not e), None),
            "max_abs_on_ctrl_before_first_div": None,
        }
        for s in (0, 1, 2):
            on30 = np.array(m30[("candidate", proto, s)]["matrix"])
            ctrl30 = np.array(m344[("candidate", proto, s)]["matrix"])
            b030 = np.array(m30[("B0", proto, s)]["matrix"])
            eq = [bool(np.allclose(on30[r], ctrl30[r])) for r in range(on30.shape[0])]
            eqb = [bool(np.allclose(on30[r], b030[r])) for r in range(on30.shape[0])]
            res["parity"][f"30ep_{proto}_s{s}"] = {
                "rows_on_eq_ctrl": eq,
                "first_row_on_ne_ctrl": next((r for r, e in enumerate(eq) if not e), None),
                "rows_on_eq_b0": eqb,
                "first_row_on_ne_b0": next((r for r, e in enumerate(eqb) if not e), None),
            }

    # ---- decomposition of metrics ----
    def decomp_10(proto):
        nc = 10 if proto == "P0" else 5
        on = metrics(m10[("candidate", "on", proto)]["matrix"], nc)
        ctrl = metrics(m351[("control_qmc", proto)]["matrix"], nc)
        b0 = metrics(m10[("B0", "b0", proto)]["matrix"], nc)
        out = {"ON": on, "CTRL": ctrl, "B0": b0}
        for k in ("A_last", "A_inc", "F_last"):
            out[f"total_ON_minus_B0_{k}"] = on[k] - b0[k]
            out[f"base_CTRL_minus_B0_{k}"] = ctrl[k] - b0[k]
            out[f"probe_ON_minus_CTRL_{k}"] = on[k] - ctrl[k]
            out[f"additivity_residual_{k}"] = (on[k] - b0[k]) - ((ctrl[k] - b0[k]) + (on[k] - ctrl[k]))
        return out

    def decomp_30(proto):
        nc = 10 if proto == "P0" else 5
        per = {}
        for s in (0, 1, 2):
            on = metrics(m30[("candidate", proto, s)]["matrix"], nc)
            ctrl = metrics(m344[("candidate", proto, s)]["matrix"], nc)
            b0 = metrics(m30[("B0", proto, s)]["matrix"], nc)
            d = {}
            for k in ("A_last", "A_inc", "F_last"):
                d[k] = {"ON": on[k], "CTRL": ctrl[k], "B0": b0[k],
                        "total": on[k] - b0[k], "base": ctrl[k] - b0[k], "probe": on[k] - ctrl[k]}
            per[s] = d
        mean = {}
        for k in ("A_last", "A_inc", "F_last"):
            for arm in ("ON", "CTRL", "B0"):
                mean.setdefault(k, {})[arm] = float(np.mean([per[s][k][arm] for s in (0, 1, 2)]))
            for part in ("total", "base", "probe"):
                mean[k][part] = float(np.mean([per[s][k][part] for s in (0, 1, 2)]))
            mean[k]["per_seed_total"] = [per[s][k]["total"] for s in (0, 1, 2)]
            mean[k]["per_seed_base"] = [per[s][k]["base"] for s in (0, 1, 2)]
            mean[k]["per_seed_probe"] = [per[s][k]["probe"] for s in (0, 1, 2)]
        return {"per_seed": per, "mean": mean}

    for proto in ("P0", "P3"):
        res["decomposition"][f"10ep_{proto}"] = decomp_10(proto)
        res["decomposition"][f"30ep_{proto}"] = decomp_30(proto)

    # ---- per-stage 30ep (3-seed mean) and 10ep seed0 ----
    def stage_table_30(proto, arm):
        nc = 10 if proto == "P0" else 5
        mats = []
        for s in (0, 1, 2):
            if arm == "ON":
                mats.append(np.array(m30[("candidate", proto, s)]["matrix"]))
            elif arm == "CTRL":
                mats.append(np.array(m344[("candidate", proto, s)]["matrix"]))
            else:
                mats.append(np.array(m30[("B0", proto, s)]["matrix"]))
        return np.mean(mats, axis=0)

    for proto in ("P0", "P3"):
        nc = 10 if proto == "P0" else 5
        K = 10 if proto == "P0" else 20
        on = stage_table_30(proto, "ON"); ctrl = stage_table_30(proto, "CTRL"); b0 = stage_table_30(proto, "B0")
        rows = []
        for t in range(K):
            old_on = on[t, :t].mean() if t > 0 else None
            old_ctrl = ctrl[t, :t].mean() if t > 0 else None
            old_b0 = b0[t, :t].mean() if t > 0 else None
            row_on = on[t, :t+1].mean(); row_ctrl = ctrl[t, :t+1].mean(); row_b0 = b0[t, :t+1].mean()
            rec = {"t": t + 1, "new_ON": on[t, t], "new_CTRL": ctrl[t, t], "new_B0": b0[t, t],
                   "new_total": on[t, t] - b0[t, t], "new_base": ctrl[t, t] - b0[t, t],
                   "new_probe": on[t, t] - ctrl[t, t],
                   "old_total": (old_on - old_b0) if t > 0 else None,
                   "old_base": (old_ctrl - old_b0) if t > 0 else None,
                   "old_probe": (old_on - old_ctrl) if t > 0 else None,
                   "row_total": row_on - row_b0, "row_base": row_ctrl - row_b0, "row_probe": row_on - row_ctrl}
            if t > 0:
                # DiD of old-task change from row t-1 to row t (tasks 0..t-1)
                ch_on = on[t, :t] - on[t-1, :t]
                ch_ctrl = ctrl[t, :t] - ctrl[t-1, :t]
                ch_b0 = b0[t, :t] - b0[t-1, :t]
                rec["old_change_total"] = float((ch_on - ch_b0).mean())
                rec["old_change_base"] = float((ch_ctrl - ch_b0).mean())
                rec["old_change_probe"] = float((ch_on - ch_ctrl).mean())
                rec["did_total_vec"] = (ch_on - ch_b0).tolist()
                rec["did_base_vec"] = (ch_ctrl - ch_b0).tolist()
                rec["did_probe_vec"] = (ch_on - ch_ctrl).tolist()
            rows.append(rec)
        res["per_stage_30ep"][proto] = rows

        # 10ep seed0 stage table
        on10 = np.array(m10[("candidate", "on", proto)]["matrix"])
        ctrl10 = np.array(m351[("control_qmc", proto)]["matrix"])
        b010 = np.array(m10[("B0", "b0", proto)]["matrix"])
        rows10 = []
        for t in range(K):
            old_on = on10[t, :t].mean() if t > 0 else None
            old_ctrl = ctrl10[t, :t].mean() if t > 0 else None
            old_b0 = b010[t, :t].mean() if t > 0 else None
            rec = {"t": t + 1, "new_ON": on10[t, t], "new_CTRL": ctrl10[t, t], "new_B0": b010[t, t],
                   "new_total": on10[t, t] - b010[t, t], "new_base": ctrl10[t, t] - b010[t, t],
                   "new_probe": on10[t, t] - ctrl10[t, t],
                   "old_total": (old_on - old_b0) if t > 0 else None,
                   "old_base": (old_ctrl - old_b0) if t > 0 else None,
                   "old_probe": (old_on - old_ctrl) if t > 0 else None,
                   "row_total": on10[t, :t+1].mean() - b010[t, :t+1].mean(),
                   "row_base": ctrl10[t, :t+1].mean() - b010[t, :t+1].mean(),
                   "row_probe": on10[t, :t+1].mean() - ctrl10[t, :t+1].mean()}
            if t > 0:
                ch_on = on10[t, :t] - on10[t-1, :t]
                ch_ctrl = ctrl10[t, :t] - ctrl10[t-1, :t]
                ch_b0 = b010[t, :t] - b010[t-1, :t]
                rec["old_change_total"] = float((ch_on - ch_b0).mean())
                rec["old_change_base"] = float((ch_ctrl - ch_b0).mean())
                rec["old_change_probe"] = float((ch_on - ch_ctrl).mean())
            rows10.append(rec)
        res["per_stage_10ep"][proto] = rows10

        # per-task terminal (final row) 30ep 3-seed mean and 10ep seed0
        term30 = {"ON": on[-1], "CTRL": ctrl[-1], "B0": b0[-1]}
        res["per_task_30ep"][proto] = {
            "terminal_ON": term30["ON"].tolist(),
            "terminal_CTRL": term30["CTRL"].tolist(),
            "terminal_B0": term30["B0"].tolist(),
            "terminal_total_ON_minus_B0": (term30["ON"] - term30["B0"]).tolist(),
            "terminal_base_CTRL_minus_B0": (term30["CTRL"] - term30["B0"]).tolist(),
            "terminal_probe_ON_minus_CTRL": (term30["ON"] - term30["CTRL"]).tolist(),
            "n_strict_win_ON_vs_B0": int((term30["ON"] > term30["B0"]).sum()),
            "n_strict_win_ON_vs_CTRL": int((term30["ON"] > term30["CTRL"]).sum()),
            "n_strict_win_CTRL_vs_B0": int((term30["CTRL"] > term30["B0"]).sum()),
        }
        res["per_task_30ep"][proto]["per_seed_total"] = [
            (np.array(m30[("candidate", proto, s)]["matrix"])[-1] -
             np.array(m30[("B0", proto, s)]["matrix"])[-1]).tolist() for s in (0, 1, 2)]
        res["per_task_30ep"][proto]["per_seed_probe"] = [
            (np.array(m30[("candidate", proto, s)]["matrix"])[-1] -
             np.array(m344[("candidate", proto, s)]["matrix"])[-1]).tolist() for s in (0, 1, 2)]

        term10 = {"ON": on10[-1], "CTRL": ctrl10[-1], "B0": b010[-1]}
        res["per_task_10ep"] = res.get("per_task_10ep", {})
        res["per_task_10ep"][proto] = {
            "terminal_ON": term10["ON"].tolist(),
            "terminal_CTRL": term10["CTRL"].tolist(),
            "terminal_B0": term10["B0"].tolist(),
            "terminal_total_ON_minus_B0": (term10["ON"] - term10["B0"]).tolist(),
            "terminal_base_CTRL_minus_B0": (term10["CTRL"] - term10["B0"]).tolist(),
            "terminal_probe_ON_minus_CTRL": (term10["ON"] - term10["CTRL"]).tolist(),
            "n_strict_win_ON_vs_B0": int((term10["ON"] > term10["B0"]).sum()),
            "n_strict_win_ON_vs_CTRL": int((term10["ON"] > term10["CTRL"]).sum()),
        }

    # ---- P0 vs P3 at matched cumulative old-class count (30ep 3-seed mean) ----
    # P0 task t (1-based) has 10*(t-1) old classes; P3 task t' has 5*(t'-1). Match 10*(t-1)=5*(t'-1) -> t'=2t-1.
    p0_rows = res["per_stage_30ep"]["P0"]
    p3_rows = res["per_stage_30ep"]["P3"]
    matched = []
    for t in range(2, 11):
        t3 = 2 * t - 1
        if t3 > 20:
            continue
        r0 = p0_rows[t-1]; r3 = p3_rows[t3-1]
        matched.append({"old_classes": 10*(t-1), "P0_task": t, "P3_task": t3,
                        "P0_row_total": r0["row_total"], "P3_row_total": r3["row_total"],
                        "P0_row_base": r0["row_base"], "P3_row_base": r3["row_base"],
                        "P0_row_probe": r0["row_probe"], "P3_row_probe": r3["row_probe"],
                        "P0_old_total": r0["old_total"], "P3_old_total": r3["old_total"],
                        "P0_old_probe": r0["old_probe"], "P3_old_probe": r3["old_probe"],
                        "P0_new_probe": r0["new_probe"], "P3_new_probe": r3["new_probe"]})
    res["matched_class_count"]["30ep"] = matched

    json.dump(res, open(os.path.join(OUT, "r357_analysis.json"), "w"), indent=1, sort_keys=True)

    # ---- compact stdout ----
    print("=== identity/metrics (10ep seed0) ===")
    for k, v in res["cells_10ep"].items():
        print(f"  {k:12s} A_last={v['A_last']:7.3f} A_inc={v['A_inc']:7.3f} F_last={v['F_last']:6.3f} acc={v['acc']}")
    print("=== identity/metrics (30ep) ===")
    for k, v in res["cells_30ep"].items():
        print(f"  {k:14s} A_last={v['A_last']:7.3f} A_inc={v['A_inc']:7.3f} F_last={v['F_last']:6.3f} acc={v['acc']}")
    print("=== parity ===")
    for k, v in res["parity"].items():
        print(f"  {k}: first_row ON!=CTRL = {v['first_row_on_ne_ctrl']} ; first_row ON!=B0 = {v['first_row_on_ne_b0']} ; eq ON-CTRL rows = {v['rows_on_eq_ctrl'][:6]}...")
    print("=== decomposition ===")
    for key in ("10ep_P0", "10ep_P3", "30ep_P0", "30ep_P3"):
        d = res["decomposition"][key]
        if key.startswith("10ep"):
            print(f"  {key}:")
            for k in ("A_last", "A_inc", "F_last"):
                print(f"    {k}: ON={d['ON'][k]:.3f} CTRL={d['CTRL'][k]:.3f} B0={d['B0'][k]:.3f} | total={d['total_ON_minus_B0_'+k]:+.3f} base={d['base_CTRL_minus_B0_'+k]:+.3f} probe={d['probe_ON_minus_CTRL_'+k]:+.3f}")
        else:
            print(f"  {key} (3-seed mean):")
            for k in ("A_last", "A_inc", "F_last"):
                m = d["mean"][k]
                print(f"    {k}: ON={m['ON']:.3f} CTRL={m['CTRL']:.3f} B0={m['B0']:.3f} | total={m['total']:+.3f} base={m['base']:+.3f} probe={m['probe']:+.3f} | seed_total={[round(x,2) for x in m['per_seed_total']]} seed_base={[round(x,2) for x in m['per_seed_base']]} seed_probe={[round(x,2) for x in m['per_seed_probe']]}")
    print("=== per-stage 30ep 3-seed mean ===")
    for proto in ("P0", "P3"):
        print(" --", proto)
        print("  t  new_tot new_base new_probe | old_tot old_base old_probe | row_tot row_base row_probe | dOld_tot dOld_base dOld_probe")
        for r in res["per_stage_30ep"][proto]:
            print(f"  {r['t']:2d} {r['new_total']:+7.2f} {r['new_base']:+8.2f} {r['new_probe']:+9.2f} | " +
                  (f"{r['old_total']:+7.2f} {r['old_base']:+8.2f} {r['old_probe']:+9.2f}" if r['old_total'] is not None else "   n/a      n/a       n/a") +
                  f" | {r['row_total']:+7.2f} {r['row_base']:+8.2f} {r['row_probe']:+9.2f} | " +
                  (f"{r['old_change_total']:+8.2f} {r['old_change_base']:+9.2f} {r['old_change_probe']:+10.2f}" if 'old_change_total' in r else "     n/a       n/a        n/a"))
    print("=== per-task terminal 30ep 3-seed mean ===")
    for proto in ("P0", "P3"):
        p = res["per_task_30ep"][proto]
        print(" --", proto, "wins ON>B0", p["n_strict_win_ON_vs_B0"], "ON>CTRL", p["n_strict_win_ON_vs_CTRL"], "CTRL>B0", p["n_strict_win_CTRL_vs_B0"])
        print("  total:", [round(x, 2) for x in p["terminal_total_ON_minus_B0"]])
        print("  base :", [round(x, 2) for x in p["terminal_base_CTRL_minus_B0"]])
        print("  probe:", [round(x, 2) for x in p["terminal_probe_ON_minus_CTRL"]])
    print("=== matched old-class count (30ep 3-seed mean) ===")
    for m in matched:
        print(f"  C={m['old_classes']:3d} P0t{m['P0_task']:2d}/P3t{m['P3_task']:2d}: row_tot {m['P0_row_total']:+6.2f}/{m['P3_row_total']:+6.2f} base {m['P0_row_base']:+6.2f}/{m['P3_row_base']:+6.2f} probe {m['P0_row_probe']:+6.2f}/{m['P3_row_probe']:+6.2f} | old_tot {m['P0_old_total']:+6.2f}/{m['P3_old_total']:+6.2f} old_probe {m['P0_old_probe']:+6.2f}/{m['P3_old_probe']:+6.2f}")
    print("=== per-stage 10ep seed0 ===")
    for proto in ("P0", "P3"):
        print(" --", proto)
        for r in res["per_stage_10ep"][proto]:
            print(f"  {r['t']:2d} new_tot {r['new_total']:+7.2f} new_base {r['new_base']:+7.2f} new_probe {r['new_probe']:+7.2f} | row_tot {r['row_total']:+7.2f} row_base {r['row_base']:+7.2f} row_probe {r['row_probe']:+7.2f}")
    print("=== per-task terminal 10ep seed0 ===")
    for proto in ("P0", "P3"):
        p = res["per_task_10ep"][proto]
        print(" --", proto, "wins ON>B0", p["n_strict_win_ON_vs_B0"], "ON>CTRL", p["n_strict_win_ON_vs_CTRL"])
        print("  total:", [round(x, 2) for x in p["terminal_total_ON_minus_B0"]])
        print("  base :", [round(x, 2) for x in p["terminal_base_CTRL_minus_B0"]])
        print("  probe:", [round(x, 2) for x in p["terminal_probe_ON_minus_CTRL"]])


if __name__ == "__main__":
    main()
