#!/usr/bin/env python3
"""R349 analysis: answer all six §6 questions from saved CSVs (no re-audit)."""
import json
import os

import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r349_a0_curvature"
EPS = (1e-4, 1e-3, 1e-2, 3e-2)
DIRS = ("raw", "proj")


def rd(name):
    return pd.read_csv(os.path.join(OUT, name))


def main():
    fd = rd("finite_diffs.csv")
    crv = rd("curvature.csv")
    boot = rd("bootstrap_by_design.csv")
    bsum = rd("boundary_summary.csv")
    ident = json.load(open(os.path.join(OUT, "stage0a_identity.json"), encoding="utf-8"))

    L = []
    add = L.append
    add("# R349 — DSP finite-step feasibility and A0 curvature audit (offline only)")
    add("")
    add("**No training, no optimizer.step, no src/approach change.** Source pinned at "
        "`%s` (clean=%s). R348 inputs hashed and immutable. ECAF/ECAFR/ECAFR2/ECAFR3 all "
        "inactive (zero keys in exact env.json for P0/P3); GLIA_VAR=lebt (no APG adapter "
        "operator); alpha=beta=1.0. A0 = L_MSE + L_AC exactly." %
        (ident["head"][:12], ident["clean"]))
    add("")
    add("## Q1 — Does raw DSP decrease held-out profile loss in central AND one-sided differences?")
    add("")
    add("| proto | direction | eps | hold n | one-sided + <0 | one-sided − <0 | central slope <0 |")
    add("|---|---|---:|---:|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for dname in DIRS:
            for eps in EPS:
                sub = fd[(fd.protocol == proto) & (fd.direction == dname) &
                         (fd.eps == eps) & fd["query"].str.startswith("U_hold")]
                if sub.empty:
                    continue
                add("| %s | %s | %g | %d | %d/%d | %d/%d | %d/%d |" % (
                    proto, dname, eps, len(sub),
                    int((sub.delta_plus < 0).sum()), len(sub),
                    int((sub.delta_minus < 0).sum()), len(sub),
                    int((sub.central_slope < 0).sum()), len(sub)))
    add("")
    add("Note: these are 4 hold designs × boundaries × eps, clustered by boundary; not independent n.")
    add("")
    add("## Q2 — P3 task 8 A0 increase: first-order, curvature, cancellation?")
    add("")
    t8 = bsum[(bsum.protocol == "P3") & (bsum.task == 8)]
    t8c = crv[(crv.protocol == "P3") & (crv.task == 8)]
    if len(t8):
        r = t8.iloc[0]
        add("R348 preserved: A0 %.6f → %.6f (+0.0032386 absolute, +13.92%% relative). "
            "R349 reconstructs base L_MSE=%.6f, L_AC=%.6f (signed), L_A0=%.6f, S_A0=%.6f." %
            (r["base_L_A0"] - 0.0032386, r["base_L_A0"], r["base_L_MSE"], r["base_L_AC"],
             r["base_L_A0"], r["base_S_A0"]))
    for _, c in t8c.iterrows():
        add("- %s eps=%g: analytic g0·d=%.6f, A0 central slope=%.6f (gap %.6f), "
            "one-sided A0 change=%.6f vs first-order %.6f → curvature residual %.6f." %
            (c["direction"], c["eps"], c["analytic_g0_d"], c["a0_central_slope"],
             c["central_vs_analytic_gap"], c["a0_delta_plus"], c["a0_first_order_plus"],
             c["curvature_residual_plus"]))
    a0c = fd[(fd.protocol == "P3") & (fd.task == 8) & (fd["query"] == "A0_L_A0")]
    for _, r in a0c.iterrows():
        add("- %s eps=%g component deltas: L_MSE %+.6f, L_AC %+.6f, total %+.6f, scale-aware %+.6f." % (
            r["direction"], r["eps"],
            float(fd[(fd.protocol == "P3") & (fd.task == 8) & (fd.direction == r["direction"]) &
                     (fd.eps == r["eps"]) & (fd["query"] == "A0_L_MSE")]["delta_plus"].iloc[0]),
            float(fd[(fd.protocol == "P3") & (fd.task == 8) & (fd.direction == r["direction"]) &
                     (fd.eps == r["eps"]) & (fd["query"] == "A0_L_AC")]["delta_plus"].iloc[0]),
            r["delta_plus"],
            float(fd[(fd.protocol == "P3") & (fd.task == 8) & (fd.direction == r["direction"]) &
                     (fd.eps == r["eps"]) & (fd["query"] == "A0_S_A0")]["delta_plus"].iloc[0])))
    add("")
    add("## Q3 — How often does raw DSP increase A0 at each epsilon (absolute + scale-aware)?")
    add("")
    add("| proto | eps | n | A0 total + | A0 total − | mean ΔL_A0 | mean ΔL_A0/S_A0 |")
    add("|---|---:|---:|---:|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for eps in EPS:
            sub = fd[(fd.protocol == proto) & (fd.direction == "raw") &
                     (fd.eps == eps) & (fd["query"] == "A0_L_A0")]
            sa = fd[(fd.protocol == proto) & (fd.direction == "raw") &
                    (fd.eps == eps) & (fd["query"] == "A0_S_A0")]
            if sub.empty:
                continue
            add("| %s | %g | %d | %d | %d | %+.6f | %+.6f |" % (
                proto, eps, len(sub), int((sub.delta_plus > 0).sum()),
                int((sub.delta_plus < 0).sum()), sub.delta_plus.mean(),
                (sub.delta_plus.values / sa.J_before.values.clip(min=1e-12)).mean()))
    add("")
    add("## Q4 — Does half-space projection remove first-order A0 conflict and retain DSP improvement?")
    add("")
    for dname in DIRS:
        s = bsum[bsum.protocol.isin(("P0", "P3"))]
        col = "analytic_g0_d_proj" if dname == "proj" else "analytic_g0_d_raw"
        viol = int((s[col] > 1e-6).sum())
        add("- %s: first-order conflict (g0·d > 0) at %d/%d boundaries; "
            "median proj_coeff=%.4f; infeasible projections=%d." % (
                dname, viol, len(s), s["proj_coeff"].median(), int(s["proj_infeasible"].sum())))
    add("")
    add("## Q5 — Is there a single common epsilon where raw or projected decreases held-out DSP "
        "and does not increase exact A0 on BOTH P0 and P3?")
    add("")
    add("| direction | eps | P0 feasible/P0 n | P3 feasible/P3 n | "
        "mean hold ΔDSP P0 | mean hold ΔDSP P3 | mean A0 Δ P0 | mean A0 Δ P3 |")
    add("|---|---:|---:|---:|---:|---:|---:|---:|")
    feas = []
    for dname in DIRS:
        for eps in EPS:
            cells = []
            for proto in ("P0", "P3"):
                hold = fd[(fd.protocol == proto) & (fd.direction == dname) &
                          (fd.eps == eps) & fd["query"].str.startswith("U_hold")]
                a0 = fd[(fd.protocol == proto) & (fd.direction == dname) &
                        (fd.eps == eps) & (fd["query"] == "A0_L_A0")]
                # feasible per boundary: all hold deltas < 0 AND A0 delta <= 0
                byb = {}
                for _, r in hold.iterrows():
                    byb.setdefault(r["task"], []).append(r["delta_plus"])
                a0map = {int(r["task"]): r["delta_plus"] for _, r in a0.iterrows()}
                n_feas = 0
                for task, ds in byb.items():
                    if all(x < 0 for x in ds) and a0map.get(task, 1) <= 0:
                        n_feas += 1
                cells.append((n_feas, len(byb), hold.delta_plus.mean() if len(hold) else None,
                              a0.delta_plus.mean() if len(a0) else None))
            p0, p3 = cells
            common = (p0[0] == p0[1] and p0[0] > 0 and p3[0] == p3[1] and p3[0] > 0)
            feas.append({"direction": dname, "eps": eps, "common_feasible": common,
                         "p0_feas": p0[0], "p0_n": p0[1], "p3_feas": p3[0], "p3_n": p3[1]})
            add("| %s | %g | %d/%d | %d/%d | %s | %s | %s | %s |" % (
                dname, eps, p0[0], p0[1], p3[0], p3[1],
                ("%+.5f" % p0[2]) if p0[2] is not None else "NA",
                ("%+.5f" % p3[2]) if p3[2] is not None else "NA",
                ("%+.6f" % p0[3]) if p0[3] is not None else "NA",
                ("%+.6f" % p3[3]) if p3[3] is not None else "NA"))
    add("")
    add("**Common feasible (all boundaries both protocols, held-out DSP down and A0 not up): %s.**" %
        ", ".join("%s@%g" % (f["direction"], f["eps"]) for f in feas if f["common_feasible"]) or "NONE")
    add("")
    add("## Q6 — Does true generating-class accuracy stay within R348 range on every hold design?")
    add("")
    r348_rng = {"P0": (0.3752, 0.4014), "P3": (0.2349, 0.2679)}  # student,teacher from R348
    for proto in ("P0", "P3"):
        for dname in DIRS:
            for eps in EPS:
                gc = fd[(fd.protocol == proto) & (fd.direction == dname) &
                        (fd.eps == eps) & fd["query"].str.startswith("GC_")]
                if gc.empty:
                    continue
                add("- %s %s eps=%g: GC after-step change on 4 designs range [%+.4f, %+.4f]; "
                    "per-design before range [%.4f, %.4f], after range [%.4f, %.4f]; "
                    "no design drops >1pp=%s." % (
                        proto, dname, eps, gc.delta_plus.min(), gc.delta_plus.max(),
                        gc.J_before.min(), gc.J_before.max(),
                        (gc.J_before + gc.delta_plus).min(), (gc.J_before + gc.delta_plus).max(),
                        bool((gc.delta_plus > -0.01).all())))
    add("")
    add("## Bootstrap (all four designs, eps=1e-2)")
    add("")
    add("| direction | design rows | stable improve (hi<0) | stable harm (lo>0) |")
    add("|---|---:|---:|---:|")
    for dname in DIRS:
        s = boot[boot.direction == dname]
        add("| %s | %d | %d | %d |" % (dname, len(s), int((s["hi"] < 0).sum()), int((s["lo"] > 0).sum())))
    add("")
    add("## Handoff")
    add("")
    add("Geometry diagnostic only. No DSP candidate, no online controller, no source change, "
        "no 10ep/30ep/200ep authorized. Return to Brain with CSVs, component A0 tables, "
        "curvature residuals, per-design GC/bootstrap and this report.")

    with open(os.path.join(OUT, "R349_REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    # machine-readable summary
    summary = {
        "identity_ok": ident["all_ok"],
        "n_boundaries": int(len(bsum)),
        "q5_common_feasible": [f for f in feas if f["common_feasible"]],
        "q5_all": feas,
        "q4_conflict_counts": {},
    }
    for dname in DIRS:
        col = "analytic_g0_d_proj" if dname == "proj" else "analytic_g0_d_raw"
        summary["q4_conflict_counts"][dname] = int((bsum[col] > 1e-6).sum())
    json.dump(summary, open(os.path.join(OUT, "r349_summary.json"), "w"), indent=1, sort_keys=True)
    print("wrote report", len(L), "lines; common feasible:",
          [f["direction"] + "@" + str(f["eps"]) for f in summary["q5_common_feasible"]])


if __name__ == "__main__":
    main()
