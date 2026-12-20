#!/usr/bin/env python3
"""R358-S8 Stage D: final aggregate tables for H1/H2/H3 verdicts."""
import csv, json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "research", "r358_s8", "outputs")
s = json.load(open(os.path.join(OUT, "analysis_summary.json"), encoding="utf-8"))
mat = json.load(open(os.path.join(OUT, "canonical_matrices.json"), encoding="utf-8"))


def write_csv(name, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def m(rows, k):
    v = [x[k] for x in rows if x.get(k) is not None]
    return float(np.mean(v)) if v else None


stage_rows = []
for proto in ("P0", "P3"):
    K = 10 if proto == "P0" else 20
    on = np.array(mat[f"D-{proto}-ON"]); off = np.array(mat[f"D-{proto}-OFF"])
    d = on - off
    for i in range(K):
        stage_rows.append({
            "protocol": proto, "task_1based": i + 1,
            "new_probe_delta_pp": float(d[i, i]),
            "old_probe_delta_pp": float(d[i, :i].mean()) if i else None,
            "row_probe_delta_pp": float(d[i, :i+1].mean()),
            "did_old_pp": float(((on[i, :i] - on[i-1, :i]) - (off[i, :i] - off[i-1, :i])).mean()) if i else None,
            "lebt_active": (i >= 5), "apg_active": (i >= 6),
        })
write_csv("probe_effect_stagewise.csv", stage_rows)

# per-task terminal probe effect
terminal_rows = []
for proto in ("P0", "P3"):
    on = np.array(mat[f"D-{proto}-ON"])[-1]; off = np.array(mat[f"D-{proto}-OFF"])[-1]
    for i, (a, b) in enumerate(zip(on, off)):
        terminal_rows.append({"protocol": proto, "task": i + 1,
                              "ON": float(a), "OFF": float(b), "probe_delta_pp": float(a - b)})
write_csv("probe_effect_terminal.csv", terminal_rows)

# B/C/D per-task compact
bcd_rows = []
for proto in ("P0", "P3"):
    for arm in ("ON", "OFF"):
        tag = f"D-{proto}-{arm}"
        for x in s["boundary_by_task"]:
            if x.get("tag") != tag:
                continue
            bcd_rows.append({"protocol": proto, "arm": arm, "task": x.get("task_1based"),
                             "routed": x.get("lebt_active"), "E_A": x.get("E_A"), "E_A_g": x.get("E_A_g"),
                             "route_gap": x.get("E_route_gap"), "R_atten_target": x.get("R_atten_target"),
                             "R_atten_learned": x.get("R_atten_learned"),
                             "P_A_trace": x.get("P_A_trace"), "P_A_eff_rank": x.get("P_A_effective_rank"),
                             "rho_nominal": x.get("rho_nominal"), "rho_actual": x.get("rho_actual_reference"),
                             "kappa_rho": x.get("kappa_rho"), "draws": x.get("actual_probe_draws"),
                             "distinct_probes": x.get("distinct_probes_sampled"),
                             "repeat_mean": x.get("probe_repeat_mean"), "repeat_max": x.get("probe_repeat_max"),
                             "L_cur": x.get("L_cur_batch"), "L_probe": x.get("L_probe_batch"),
                             "weighted_cur": x.get("weighted_cur"), "weighted_probe": x.get("weighted_probe"),
                             "g_cur_norm": x.get("g_cur_norm"), "g_probe_norm": x.get("g_probe_norm"),
                             "grad_cosine": x.get("grad_cosine")})
write_csv("telemetry_bcd_by_task.csv", bcd_rows)

print("=== canonical ON vs OFF (seed0) ===")
for proto in ("P0", "P3"):
    on = [r for r in s["identity"] if r["tag"] == f"D-{proto}-ON"][0]
    off = [r for r in s["identity"] if r["tag"] == f"D-{proto}-OFF"][0]
    print(proto, "A_last", round(on["A_last"]-off["A_last"],3),
          "A_inc", round(on["A_inc"]-off["A_inc"],3),
          "F_last", round(on["F_last"]-off["F_last"],3))
print("=== stage probe effect means pre/post LEBT ===")
for proto in ("P0", "P3"):
    rr = [x for x in stage_rows if x["protocol"] == proto]
    pre = [x for x in rr if not x["lebt_active"]]; post = [x for x in rr if x["lebt_active"]]
    print(proto, "pre row", round(m(pre,"row_probe_delta_pp"),3), "post row", round(m(post,"row_probe_delta_pp"),3),
          "pre new", round(m(pre,"new_probe_delta_pp"),3), "post new", round(m(post,"new_probe_delta_pp"),3),
          "pre old", round(m(pre,"old_probe_delta_pp"),3), "post old", round(m(post,"old_probe_delta_pp"),3))
print("=== terminal probe effect ===")
for proto in ("P0", "P3"):
    rr = [x for x in terminal_rows if x["protocol"] == proto]
    print(proto, [round(x["probe_delta_pp"],1) for x in rr], "wins", sum(x["probe_delta_pp"]>0 for x in rr),"/",len(rr))
print("=== B/C/D by protocol/arm (all + post-onset) ===")
for proto in ("P0", "P3"):
    for arm in ("ON", "OFF"):
        rr = [x for x in bcd_rows if x["protocol"] == proto and x["arm"] == arm]
        post = [x for x in rr if x["routed"]]
        print(proto, arm, "all E_A", round(m(rr,"E_A"),3), "E_Ag", round(m(rr,"E_A_g"),3), "gap", round(m(rr,"route_gap"),3),
              "Rt", round(m(rr,"R_atten_target"),3), "Rl", round(m(rr,"R_atten_learned"),3),
              "| post gap", round(m(post,"route_gap"),3), "Rt", round(m(post,"R_atten_target"),3), "Rl", round(m(post,"R_atten_learned"),3),
              "rho", round(m(post,"rho_nominal"),3) if m(post,"rho_nominal") else None,
              "kappa", round(m(post,"kappa_rho"),3) if m(post,"kappa_rho") else None,
              "cos", round(m(post,"grad_cosine"),3) if m(post,"grad_cosine") else None,
              "Lcur/Lprobe", round(m(post,"L_cur"),3) if m(post,"L_cur") else None, round(m(post,"L_probe"),3) if m(post,"L_probe") else None)
print("=== A semantics aggregate ===")
for proto in ("P0", "P3"):
    rr = [x for x in s["semantics_by_task"] if x["protocol"] == proto]
    print(proto, "R_conflict mean", round(m(rr,"R_conflict"),3), "range", round(min(x["R_conflict"] for x in rr),3), round(max(x["R_conflict"] for x in rr),3),
          "cur_xp_correct", round(sum(x["current_correct_xprime"] for x in rr)/sum(x["n_attempts"] for x in rr),3),
          "pred_changed", round(sum(x["pred_changed"] for x in rr)/sum(x["n_attempts"] for x in rr),3),
          "delta_margin", round(m(rr,"delta_margin_mean"),3), "old_margin", round(m(rr,"old_margin_mean"),3))
