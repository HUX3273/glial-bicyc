"""Generate the markdown tables of ECAF_RESULTS.md from the shipped evidence.

Everything printed here is derived from files inside the delivery package:
  evidence/ecaf/<run>/raw_log-*.txt     (55 evaluation points per run)
  evidence/ecaf/diag/<run>.jsonl        (per-task Fisher/capture/operator audit)
  evidence/runs/<run>/raw_log-*.txt     (round-3 reference rows)

    python scripts/ecaf_report_tables.py            # all tables
    python scripts/ecaf_report_tables.py --diag     # per-task audit table only
"""
from __future__ import annotations

import argparse
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CANDS = [os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126"), ROOT]
DELIV = next((c for c in _CANDS if os.path.isdir(os.path.join(c, "evidence", "ecaf"))), _CANDS[0])

REF = [
    # label, evidence dir, note
    ("D1 fd=0.05 s1993", "evidence/runs/d1fd005_30_s1993", "reference (ECAF off)"),
    ("D1 fd=0.05 s1994", "evidence/runs/d1fd005_30_s1994", "reference (ECAF off)"),
    ("P0B3 s1993", "evidence/runs/p0_30_s1993", "shared=1, ECAF off"),
    ("official BiCyC s1993", "evidence/runs/official_30ep_lbi1_s1993", "official"),
]
ARMS = [
    ("ecaf_sham s1993", "ecaf_sham_30_s1993", "FISHER=2 dose-matched variance control"),
    ("ecaf_f s1993", "ecaf_f_30_s1993", "Fisher D operator only"),
    ("ecaf_fe s1993", "ecaf_fe_30_s1993", "Fisher + engram geometry"),
    ("ecaf_fc s1993", "ecaf_fc_30_s1993", "Fisher + class capture"),
    ("ecaf_c s1993", "ecaf_c_30_s1993", "capture on the cov-mode (D1) base"),
    ("ecaf_full s1993", "ecaf_full_30_s1993", "complete ECAF"),
    ("ecaf_full s1994", "ecaf_full_30_s1994", "complete ECAF, 2nd seed"),
    ("ecaf_fullA s1993", "ecaf_fullA_30_s1993", "saturating capture (alpha=1)"),
]


def tag(d):
    g = sorted(glob.glob(os.path.join(d, "raw_log-*.txt")))
    if not g:
        return {}
    # A re-launch can leave a truncated second raw_log behind; pick the one with the
    # most evaluation points instead of blindly taking the newest by name.
    g = [max(g, key=lambda f: sum(1 for l in open(f, errors="ignore") if '"acc_tag"' in l))]
    out = {}
    for line in open(g[-1], errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out


def metrics(d):
    if len(d) != 55:
        return None
    rows = [sum(d[(t, u)] for u in range(t + 1)) / (t + 1) for t in range(10)]
    f = [max(d[(t, u)] for t in range(u, 10)) - d[(9, u)] for u in range(9)]
    return {"A_inc": sum(rows) / 10, "A_last": rows[-1], "Forget": sum(f) / 9,
            "cur9": d[(9, 9)], "task0": d[(9, 0)],
            "rows": rows, "matrix": d}


R5 = [
    ("ecafr_fix s1993", "ecafr_fix_30_s1993", "coordinate fix only"),
    ("ecafr_d s1993", "ecafr_d_30_s1993", "fix + relational D / old cycle"),
    ("ecafr_a s1993", "ecafr_a_30_s1993", "fix + A-path engram support"),
    ("ecafr_full s1993", "ecafr_full_30_s1993", "complete ECAF-R (D1 router)"),
    ("ecafr_full s1994", "ecafr_full_30_s1994", "complete ECAF-R, 2nd seed"),
    ("ecafr_fullF s1993", "ecafr_fullF_30_s1993", "complete ECAF-R on the Fisher router"),
    ("ecafr_dadd s1993", "ecafr_dadd_30_s1993", "MSE + KL (additive), no A support"),
    ("ecafr_loweng s1993", "ecafr_loweng_30_s1993", "A support at 1/10 weight"),
]


def metrics5(d):
    m = metrics(d)
    if m is None:
        return None
    return m


R6 = [
    ("ecafr2_d s1993", "ecafr2_d_30_s1993", "D: MSE+KL, A: plain pair MSE"),
    ("ecafr2_a s1993", "ecafr2_a_30_s1993", "D: MSE, A: W2 distribution + between"),
    ("ecafr2_full s1993", "ecafr2_full_30_s1993", "complete R2"),
    ("ecafr2_full s1994", "ecafr2_full_30_s1994", "complete R2, 2nd seed"),
    ("probe_base s1993", "probe_base_30_s1993", "baseline + transport audit"),
    ("probe_r2a s1993", "probe_r2a_30_s1993", "= ecafr2_a + transport audit"),
    ("probe_r2b s1993", "probe_r2b_30_s1993", "= ecafr2_a + gradient balance"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diag", action="store_true")
    ap.add_argument("--r5", action="store_true")
    ap.add_argument("--r6", action="store_true")
    ap.add_argument("--r7", action="store_true")
    a = ap.parse_args()

    if a.r7:
        R7 = [
            ("R3-base s1993", "r3_base_30_s1993", "ECAF 全关（新 covs_raw 语义）"),
            ("R3-base s1994", "r3_base_30_s1994", "ECAF 全关（新 covs_raw 语义）"),
            ("R3-Pair s1993", "r3_pair_30_s1993", "持久 pairwise 关系，等权"),
            ("R3-Pair s1994", "r3_pair_30_s1994", "持久 pairwise 关系，等权"),
            ("R3-Capture s1993", "r3_cap_30_s1993", "pairwise + 成对捕获加权"),
            ("R3-Capture s1994", "r3_cap_30_s1994", "pairwise + 成对捕获加权"),
            ("R3-Full s1993", "r3_full_30_s1993", "pairwise + 捕获 + R5 D 加性"),
            ("R3-Full s1994", "r3_full_30_s1994", "pairwise + 捕获 + R5 D 加性"),
        ]
        print("### ECAF-R3（第 7 轮）30ep 主表\\n")
        print("| run | 配置 | A_inc | A_last | Forget | cur9 | task0 | Δ A_last vs R3-base s1993 |")
        print("|---|---|---:|---:|---:|---:|---:|---:|")
        base = metrics(tag(os.path.join(DELIV, "evidence/ecafr3", "r3_base_30_s1993")))
        for label, run, note in R7:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecafr3", run)))
            if m is None:
                print("| %s | %s | (pending) | | | | | |" % (label, note))
                continue
            d = (m["A_last"] - base["A_last"]) if base else float("nan")
            print("| %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f | %+.3f |" %
                  (label, note, m["A_inc"], m["A_last"], m["Forget"], m["cur9"],
                   m["task0"], d))
        print("\\n### 逐任务 A_t\\n")
        print("| run | " + " | ".join("t%d" % t for t in range(10)) + " |")
        print("|---|" + "---:1" * 0 + "---: |" * 10)
        for label, run, _ in R7:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecafr3", run)))
            if m:
                print("| %s | %s |" % (label, " | ".join("%.1f" % x for x in m["rows"])))
        print("\\n### 逐任务 R3 审计（关系记忆 / 捕获 / 边缘损失）\\n")
        print("| run | task | valid pairs | J*_mean | A_max | n_A>0.1 | edge | g_edge/g_pair |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|")
        for label, run, _ in R7:
            p = os.path.join(DELIV, "evidence/ecafr3/diag", run + ".jsonl")
            if not os.path.exists(p):
                print("| %s | — | (pending) | | | | | |" % label)
                continue
            for line in open(p, encoding="utf-8"):
                r = json.loads(line)
                pr = r.get("pairs") or {}
                cp = r.get("pair_capture") or {}
                au = r.get("audit") or {}
                def _g(k):
                    v = (au.get(k) or {}).get("last")
                    return "—" if v is None else round(v, 4)
                print("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
                    label, r["task"], pr.get("n_valid", "—"), pr.get("J_ref_mean", "—"),
                    cp.get("max", "—"), cp.get("n_gt_0.1", "—"), _g("r3_edge"),
                    _g("r3_g_edge")))
        return
    if a.r6:
        print("### ECAF-R2（第 6 轮）30ep 主表\n")
        print("| run | 配置 | A_inc | A_last | Forget | cur9 | task0 | Δ A_last vs D1 s1993 |")
        print("|---|---|---:|---:|---:|---:|---:|---:|")
        base = metrics(tag(os.path.join(DELIV, REF[0][1])))
        for label, rel, note in REF:
            m = metrics(tag(os.path.join(DELIV, rel)))
            if m:
                print("| %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f | %+.3f |" %
                      (label, note, m["A_inc"], m["A_last"], m["Forget"], m["cur9"],
                       m["task0"], m["A_last"] - base["A_last"]))
        for label, run, note in R6:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecafr2", run)))
            if m is None:
                print("| %s | %s | (pending) | | | | | |" % (label, note))
                continue
            print("| %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f | %+.3f |" %
                  (label, note, m["A_inc"], m["A_last"], m["Forget"], m["cur9"],
                   m["task0"], m["A_last"] - base["A_last"]))
        print("\n### 逐任务 A_t\n")
        print("| run | " + " | ".join("t%d" % t for t in range(10)) + " |")
        print("|---|" + "---:|" * 10)
        for label, rel, _ in REF:
            m = metrics(tag(os.path.join(DELIV, rel)))
            if m:
                print("| %s | %s |" % (label, " | ".join("%.1f" % x for x in m["rows"])))
        for label, run, _ in R6:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecafr2", run)))
            if m:
                print("| %s | %s |" % (label, " | ".join("%.1f" % x for x in m["rows"])))
        print("\n### 逐任务 R2 审计（分布稳态是否真的动作）\n")
        print("| run | task | dist | between | W2 | cov_ratio | sep_all | hit_old | shift | a_max | P_D |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for label, run, _ in R6:
            p = os.path.join(DELIV, "evidence/ecafr2/diag", run + ".jsonl")
            if not os.path.exists(p):
                print("| %s | — | (pending) | | | | | |" % label)
                continue
            for line in open(p, encoding="utf-8"):
                r = json.loads(line)
                ls = r.get("losses", {}) or {}
                cp = r.get("capture", {}) or {}
                def _m(k):
                    return ls.get(k, {}).get("mean", "—")
                au = r.get("audit", {}) or {}
                def _a(k):
                    v = au.get(k, {}).get("last")
                    return "—" if v is None else ("%.3f" % v if isinstance(v, float) else v)
                print("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    label, r["task"], _m("dist"), _m("between"), _m("w2_mean"),
                    _m("cov_ratio"), _a("x_sep_all"), _a("x_hit_old"), _a("x_proto_shift"),
                    cp.get("max", "—"), r.get("P_D_trace", "—")))
        return
    if a.r5:
        print("### ECAF-R（第 5 轮）30ep 主表\n")
        print("| run | 配置 | A_inc | A_last | Forget | cur9 | task0 | Δ A_last vs D1 s1993 |")
        print("|---|---|---:|---:|---:|---:|---:|---:|")
        base = metrics(tag(os.path.join(DELIV, REF[0][1])))
        for label, rel, note in REF:
            m = metrics(tag(os.path.join(DELIV, rel)))
            if m:
                print("| %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f | %+.3f |" %
                      (label, note, m["A_inc"], m["A_last"], m["Forget"], m["cur9"],
                       m["task0"], m["A_last"] - base["A_last"]))
        for label, run, note in R5:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecafr", run)))
            if m is None:
                print("| %s | %s | (pending) | | | | | |" % (label, note))
                continue
            print("| %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f | %+.3f |" %
                  (label, note, m["A_inc"], m["A_last"], m["Forget"], m["cur9"],
                   m["task0"], m["A_last"] - base["A_last"]))
        print("\n### 逐任务 A_t\n")
        print("| run | " + " | ".join("t%d" % t for t in range(10)) + " |")
        print("|---|" + "---:|" * 10)
        for label, rel, _ in REF:
            m = metrics(tag(os.path.join(DELIV, rel)))
            if m:
                print("| %s | %s |" % (label, " | ".join("%.1f" % x for x in m["rows"])))
        for label, run, _ in R5:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecafr", run)))
            if m:
                print("| %s | %s |" % (label, " | ".join("%.1f" % x for x in m["rows"])))
        print("\n### 逐任务 ECAF-R 审计\n")
        print("| run | task | KL_mean | q_mean | clamp | eng_mean | w_max | P_D_trace | mse_D | leng | mse_A | sep |")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for label, run, _ in R5:
            p = os.path.join(DELIV, "evidence/ecafr/diag", run + ".jsonl")
            if not os.path.exists(p):
                print("| %s | — | (pending) | | | | | |" % label)
                continue
            for line in open(p, encoding="utf-8"):
                r = json.loads(line)
                rd = r.get("relational_D", {}) or {}
                au = r.get("a_support", {}) or {}
                cp = r.get("capture", {}) or {}
                ls = r.get("loss_scale", {}) or {}
                def _m(k):
                    return ls.get(k, {}).get("mean", "—")
                print("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    label, r["task"], rd.get("kl_mean", "—"), rd.get("q_mean", "—"),
                    rd.get("batches_with_clamp", "—"), au.get("eng_mean", "—"),
                    cp.get("w_max", "—"), r.get("P_D_trace", "—"),
                    _m("mse_D"), _m("leng"), _m("mse_old2new"), _m("transport_sep")))
        return

    if not a.diag:
        print("### 主表（30ep / CIFAR-100 B0-Inc10 / 10 task）\n")
        print("| run | 配置 | A_inc | A_last | Forget | cur9 | task0 | Δ A_last vs D1 s1993 |")
        print("|---|---|---:|---:|---:|---:|---:|---:|")
        base = metrics(tag(os.path.join(DELIV, REF[0][1])))
        for label, rel, note in REF:
            m = metrics(tag(os.path.join(DELIV, rel)))
            if m is None:
                print("| %s | %s | — | — | — | — | — | — |" % (label, note))
                continue
            d = m["A_last"] - base["A_last"]
            print("| %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f | %+.3f |" %
                  (label, note, m["A_inc"], m["A_last"], m["Forget"], m["cur9"],
                   m["task0"], d))
        for label, run, note in ARMS:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecaf", run)))
            if m is None:
                print("| %s | %s | (pending) | | | | | |" % (label, note))
                continue
            d = m["A_last"] - base["A_last"]
            print("| %s | %s | %.3f | %.3f | %.3f | %.2f | %.2f | %+.3f |" %
                  (label, note, m["A_inc"], m["A_last"], m["Forget"], m["cur9"],
                   m["task0"], d))

        print("\n### 逐任务 A_t（平均已见任务精度）\n")
        print("| run | " + " | ".join("t%d" % t for t in range(10)) + " |")
        print("|---|" + "---:|" * 10)
        for label, rel, _ in REF:
            m = metrics(tag(os.path.join(DELIV, rel)))
            if m:
                print("| %s | %s |" % (label, " | ".join("%.1f" % x for x in m["rows"])))
        for label, run, _ in ARMS:
            m = metrics(tag(os.path.join(DELIV, "evidence/ecaf", run)))
            if m:
                print("| %s | %s |" % (label, " | ".join("%.1f" % x for x in m["rows"])))

        print("\n### 末任务类组：task0 / cur9（保留 vs 可塑性）\n")
        print("| run | task0 | cur9 | A_last |")
        print("|---|---:|---:|---:|")
        for label, rel, _ in REF + [(l, "evidence/ecaf/" + r, n) for l, r, n in ARMS]:
            m = metrics(tag(os.path.join(DELIV, rel)))
            if m:
                print("| %s | %.2f | %.2f | %.3f |" % (label, m["task0"], m["cur9"], m["A_last"]))

    print("\n### 逐任务 ECAF 审计（层 1–5 是否真的动作）\n")
    print("| run | task | K_F | K90 | base_trace | now_trace | gain | a_mean | a_max | ν>0.5 | L_engram |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, run, _ in ARMS:
        p = os.path.join(DELIV, "evidence/ecaf/diag", run + ".jsonl")
        if not os.path.exists(p):
            print("| %s | — | (pending) | | | | | | | | |" % label)
            continue
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            f = r.get("fisher", {}) or {}
            pb = r.get("P_D_base", {}) or {}
            pn = r.get("P_D_now", {}) or {}
            cap = r.get("capture", {}) or {}
            sur = r.get("surprise", {}) or {}
            eng = r.get("engram", {}) or {}
            if r.get("task", 0) == 0 and not f:
                continue
            print("| %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                label, r["task"], f.get("K", "—"), f.get("K90_cov_energy", "—"),
                pb.get("trace", "—"), pn.get("trace", "—"), r.get("P_D_gain", "—"),
                cap.get("mean", "—"), cap.get("max", "—"), sur.get("frac_gt_half", "—"),
                eng.get("mean", "—")))


if __name__ == "__main__":
    main()
