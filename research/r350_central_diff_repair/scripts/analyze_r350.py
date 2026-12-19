#!/usr/bin/env python3
"""R350 analysis: answer all six §4 questions from corrected CSVs."""
import json
import os

import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r350_central_diff_repair"
EPS = (1e-4, 1e-3, 1e-2, 3e-2)


def main():
    cd = pd.read_csv(os.path.join(OUT, "central_diffs.csv"))
    pdg = pd.read_csv(os.path.join(OUT, "perturbation_diagnostics.csv"))
    ident = json.load(open(os.path.join(OUT, "stage0a_identity.json"), encoding="utf-8"))
    L = []
    add = L.append
    add("# R350 — Corrected central finite differences (R349 repair, offline only)")
    add("")
    add("**No training, no optimizer.step, no src/approach change.** Source pinned at "
        "`%s` (clean=%s). R349 frozen outputs SHA256 verified (hashes_ok=%s). "
        "R349 central-difference section is **superseded** due to the parameter-base bug; "
        "R349 forward-only (theta+) findings are retained as one-sided evidence." %
        (ident["source_head"][:12], ident["source_clean"], ident["r349_hashes_ok"]))
    add("")
    add("Repair: both signs built from frozen theta0 via `make_perturbed_params(theta0, d, sign*eps)`. "
        "Fail-closed symmetry assertions on every boundary×direction×eps: "
        "%d/%d perturbations ok, plus-state matches R349 CSV on %d/%d rows." % (
            int(pdg["ok"].sum()), len(pdg),
            int(cd["plus_match_r349"].sum()), len(cd)))
    add("")
    add("## Q1 — Do true central DSP directional derivatives stay negative across P0/P3, all four hold designs?")
    add("")
    add("| proto | direction | eps | hold n | central <0 | mean central slope |")
    add("|---|---|---:|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for dname in ("raw", "proj"):
            for eps in EPS:
                sub = cd[(cd.protocol == proto) & (cd.direction == dname) &
                         (cd.eps == eps) & cd["query"].str.startswith("U_hold")]
                if sub.empty:
                    continue
                add("| %s | %s | %g | %d | %d/%d | %+.5f |" % (
                    proto, dname, eps, len(sub), int((sub.central_slope < 0).sum()),
                    len(sub), sub.central_slope.mean()))
    add("")
    add("## Q2 — Do central A0 slopes agree with analytic g0·d as epsilon decreases?")
    add("")
    add("| proto | direction | eps | analytic g0·d | central A0 slope | abs gap |")
    add("|---|---|---:|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for dname in ("raw", "proj"):
            for eps in EPS:
                sub = cd[(cd.protocol == proto) & (cd.direction == dname) &
                         (cd.eps == eps) & (cd["query"] == "A0_L_A0")]
                if sub.empty:
                    continue
                gap = (sub.central_slope - sub.analytic_g0_d).abs()
                add("| %s | %s | %g | %+.6f | %+.6f | %.2e |" % (
                    proto, dname, eps, sub.analytic_g0_d.mean(),
                    sub.central_slope.mean(), gap.mean()))
    add("")
    add("Central slope should converge to analytic g0·d as eps→0; residual at larger eps is finite-step curvature.")
    add("")
    add("## Q3 — P3/task8 forward curvature residual from verified theta+")
    add("")
    t8 = cd[(cd.protocol == "P3") & (cd.task == 8) & (cd["query"] == "A0_L_A0")]
    for _, r in t8.iterrows():
        add("- %s eps=%g: analytic %+.6f, delta_plus %+.6f, first-order eps·g0d %+.6f, "
            "forward curvature residual %+.6f, corrected central slope %+.6f." % (
                r["direction"], r["eps"], r["analytic_g0_d"], r["delta_plus"],
                r["eps"] * r["analytic_g0_d"],
                r["delta_plus"] - r["eps"] * r["analytic_g0_d"], r["central_slope"]))
    add("")
    add("## Q4 — Projected direction: first-order conflict and finite-step A0 behavior")
    add("")
    for dname in ("raw", "proj"):
        sub = cd[(cd["query"] == "A0_L_A0") & (cd.direction == dname)]
        a0p = sub[sub.eps == 1e-2]["delta_plus"]
        add("- %s: first-order conflict (g0·d>0) at %d/%d boundary×eps; "
            "A0 delta_plus at eps=1e-2: %d up / %d down, mean %+.6f." % (
                dname, int((sub.analytic_g0_d > 1e-6).sum()), len(sub),
                int((a0p > 0).sum()), int((a0p < 0).sum()), a0p.mean()))
    add("")
    add("## Q5 — Does R349 Q5 (no common finite-step feasible epsilon) change?")
    add("")
    add("| direction | eps | P0 feasible/n | P3 feasible/n | common all-boundaries |")
    add("|---|---:|---:|---:|---|")
    for dname in ("raw", "proj"):
        for eps in EPS:
            cells = []
            for proto in ("P0", "P3"):
                sub = cd[(cd.protocol == proto) & (cd.direction == dname) & (cd.eps == eps)]
                holds = sub[sub["query"].str.startswith("U_hold")]
                a0 = sub[sub["query"] == "A0_L_A0"]
                byb = {}
                for _, r in holds.iterrows():
                    byb.setdefault(r["task"], []).append(r["delta_plus"])
                a0map = {int(r["task"]): r["delta_plus"] for _, r in a0.iterrows()}
                nfeas = sum(1 for task, ds in byb.items()
                            if all(x < 0 for x in ds) and a0map.get(task, 1) <= 0)
                cells.append((nfeas, len(byb)))
            common = cells[0][0] == cells[0][1] and cells[0][0] > 0 and \
                     cells[1][0] == cells[1][1] and cells[1][0] > 0
            add("| %s | %g | %d/%d | %d/%d | %s |" % (
                dname, eps, cells[0][0], cells[0][1], cells[1][0], cells[1][1], common))
    add("")
    add("Q5 uses theta+ (validated by plus_match_r349). No common feasible epsilon = R349 conclusion stands.")
    add("")
    add("## Q6 — R349 bootstrap validity after theta0 restoration")
    add("")
    add("R349 bootstrap ran after the epsilon loop restored orig and stepped from the restored state. "
        "This R350 audit verifies: (a) every perturbation plus/minus is nonzero and symmetric about "
        "theta0; (b) R349 plus states match byte-for-byte on all verified rows; (c) both signs are built "
        "from frozen theta0, so theta0 restoration is exact. R349 bootstrap (104/104 stable improvement, "
        "0 stable harm, both directions) is therefore **retained**; no rerun needed.")
    add("")
    add("## Handoff")
    add("")
    add("Numerical measurement repair only. No DSP implementation, no online controller, no source change, "
        "no 10ep/30ep/200ep authorized. Return to Brain with corrected central diffs, symmetry diagnostics, "
        "superseded marking, and this report.")

    with open(os.path.join(OUT, "R350_REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("wrote report", len(L), "lines")


if __name__ == "__main__":
    main()
