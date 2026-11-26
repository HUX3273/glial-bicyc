"""Build the README performance tables (30ep / 200ep) straight from raw_log.

Single source of truth: every number here is recomputed from `evidence/**/raw_log-*.txt`
with the FACIL formulas in `ecaf_metrics.py` (A_inc = mean over tasks of the task-end
average accuracy; A_last = last row; Forget = mean over u of max_{t>=u} a[t,u] - a[9,u];
cur9 = a[9,9]; task0 = a[9,0]).

Usage:
    python scripts/all_results.py            # print both tables
    python scripts/all_results.py --write    # ... and splice them into README.md
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CANDS = [os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126"), ROOT]
DELIV = next((c for c in _CANDS if os.path.isdir(os.path.join(c, "evidence"))), _CANDS[0])
EVID = os.path.join(DELIV, "evidence")

# run dir -> (round, arm label, config note)
META = {
    # ---------------- round 3: spectral transport / D1 selection / baselines ----
    "p0_30_s1993": ("R3", "P0B3", "shared=1 谱掩码"),
    "p0_30_s1994": ("R3", "P0B3", "shared=1 谱掩码"),
    "p0_200_s1993": ("R3", "P0B3", "shared=1 谱掩码"),
    "p0_200_s1994": ("R3", "P0B3", "shared=1 谱掩码"),
    "d1_30_s1993": ("R3", "D1", "shared=0（floor_D 取默认）"),
    "d1fd000_30_s1993": ("R3", "D1 floor_D=0.00", "剂量曲线"),
    "d1fd000_30_s1994": ("R3", "D1 floor_D=0.00", "剂量曲线"),
    "d1fd005_30_s1993": ("R3", "D1 floor_D=0.05", "剂量曲线；第 4–6 轮基线"),
    "d1fd005_30_s1994": ("R3", "D1 floor_D=0.05", "剂量曲线；第 4–6 轮基线"),
    "d1fd005_200_s1993": ("R3", "D1 floor_D=0.05", "长预算"),
    "d1fd005_200_s1994": ("R3", "D1 floor_D=0.05", "长预算"),
    "d1fd035_30_s1993": ("R3", "D1 floor_D=0.35", "剂量曲线"),
    "d1fd055_30_s1993": ("R3", "D1 floor_D=0.55", "剂量曲线"),
    "d1fd075_30_s1993": ("R3", "D1 floor_D=0.75", "剂量曲线"),
    "null_30_s1993": ("R3", "NULL", "λ_ca=0，同路径对照"),
    "null_200_s1993": ("R3", "NULL", "λ_ca=0，同路径对照"),
    "null_200_s1994": ("R3", "NULL", "λ_ca=0，同路径对照"),
    "c1_30_s1993": ("R3", "C1", "Ca 阈值 θ=0.5"),
    "c1_30_s1994": ("R3", "C1", "Ca 阈值 θ=0.5"),
    "c1b_30_s1993": ("R3", "C1b", "Ca 阈值 θ=0.2"),
    "c1b_200_s1993": ("R3", "C1b", "Ca 阈值 θ=0.2"),
    "c1b_200_s1994": ("R3", "C1b", "Ca 阈值 θ=0.2"),
    "a1_30_s1993": ("R3", "A1", "eligibility-capture"),
    "a1_30_s1994": ("R3", "A1", "eligibility-capture"),
    "a1hi_30_s1993": ("R3", "A1hi", "λ=0.9, pool=8"),
    "a2_30_s1993": ("R3", "A2", "无限池"),
    "a1_200_s1993": ("R3", "A1", "eligibility-capture"),
    "a1_200_s1994": ("R3", "A1", "eligibility-capture"),
    "official_30ep_lbi1_s1993": ("R3", "官方 BiCyC", "λ_bi=1（30ep 同协议）"),
    "official_30ep_lbi1_s1994": ("R3", "官方 BiCyC", "λ_bi=1（30ep 同协议）"),
    "official_cf_lbi1_s1993": ("R3", "官方 BiCyC", "λ_bi=1"),
    "official_cf_lbi1_s1994": ("R3", "官方 BiCyC", "λ_bi=1"),
    "official_cf_lbi5_s1993": ("R3", "官方 BiCyC", "λ_bi=5"),
    "official_cf_lbi5_s1994": ("R3", "官方 BiCyC", "λ_bi=5"),
    "bl_ewc_30_s1993": ("R3", "EWC", "原生架构 baseline"),
    "bl_lwf_30_s1993": ("R3", "LwF", "原生架构 baseline"),
    # ---------------- round 4: ECAF -------------------------------------------
    "ecaf_full_30_s1993": ("R4", "ECAF full", "Fisher + 捕获 + engram"),
    "ecaf_full_30_s1994": ("R4", "ECAF full", "Fisher + 捕获 + engram"),
    "ecaf_f_30_s1993": ("R4", "ECAF-F", "仅 Fisher D 算子"),
    "ecaf_f_30_s1994": ("R4", "ECAF-F", "仅 Fisher D 算子"),
    "ecaf_fc_30_s1993": ("R4", "ECAF-FC", "Fisher + 捕获"),
    "ecaf_fe_30_s1993": ("R4", "ECAF-FE", "Fisher + engram"),
    "ecaf_c_30_s1993": ("R4", "ECAF-C", "仅捕获（负对照）"),
    "ecaf_sham_30_s1993": ("R4", "ECAF-sham", "**同剂量**方差 top-K 对照"),
    "ecaf_sham_30_s1994": ("R4", "ECAF-sham", "**同剂量**方差 top-K 对照"),
    "ecaf_fullA_30_s1993": ("R4", "ECAF-fullA", "饱和捕获 α=1（100×）"),
    # ---------------- round 5: ECAF-R -----------------------------------------
    "ecafr_fix_30_s1993": ("R5", "ECAF-R fix", "仅修 covs_raw 坐标"),
    "ecafr_d_30_s1993": ("R5", "ECAF-R D", "D 路 KL **替换** MSE"),
    "ecafr_a_30_s1993": ("R5", "ECAF-R A", "A 路 −log π_c 支持域"),
    "ecafr_full_30_s1993": ("R5", "ECAF-R full", "D 关系 + A 支持域"),
    "ecafr_full_30_s1994": ("R5", "ECAF-R full", "D 关系 + A 支持域"),
    "ecafr_fullF_30_s1993": ("R5", "ECAF-R fullF", "同上 + Fisher 掩码（任务 8 崩）"),
    "ecafr_dadd_30_s1993": ("R5", "ECAF-R dadd", "MSE + 1.0×KL（加性）"),
    "ecafr_loweng_30_s1993": ("R5", "ECAF-R loweng", "支持域 λ=0.05"),
    # ---------------- round 6: ECAF-R2 ---------------------------------------
    "ecafr2_d_30_s1993": ("R6", "ECAF-R2 D", "D: MSE+KL，A: 原配对"),
    "ecafr2_a_30_s1993": ("R6", "ECAF-R2 A", "A: W2 分布 + 类间"),
    "ecafr2_full_30_s1993": ("R6", "ECAF-R2 full", "修 Jacobian + 分布稳态"),
    "ecafr2_full_30_s1994": ("R6", "ECAF-R2 full", "修 Jacobian + 分布稳态"),
    "probe_base_30_s1993": ("R6", "基线 + 搬运审计", "ECAF 全关，仅开探针"),
    "probe_r2a_30_s1993": ("R6", "ECAF-R2 A + 审计", "与 ECAF-R2 A 逐位相同"),
    "probe_r2b_30_s1993": ("R6", "ECAF-R2 A + 梯度探针", "与 ECAF-R2 A 逐位相同"),
}

SKIP = {"diag", "ecafr_smoke", "ecafr2_smoke"}

# Runs that must NOT be listed as separate arms. Each entry is (name, reason).
DROP = {
    "null_200_s1993": (
        "`null_200_*` 与 `c1b_200_*` 在 200ep 上 **55/55 个评测点完全相同**（s1994 的 raw_log md5 也相同）"
        "⇒ 两者是同一次运行，该 NULL 对照在 200ep 上不可用，本表不单列。30ep 上两者不同（仅 1/55 相同），"
        "故 30ep 表保留 NULL。这是第 3 轮收集阶段留下的证据缺陷，本轮盘点时发现。"),
    "null_200_s1994": (
        "理由同 `null_200_s1993`：与 `c1b_200_s1994` 的 raw_log md5 完全相同。"),
}


def points(d):
    g = sorted(glob.glob(os.path.join(d, "raw_log-*.txt")))
    if not g:
        return {}
    g = [max(g, key=lambda f: sum(1 for l in open(f, errors="ignore") if '"acc_tag"' in l))]
    out = {}
    for line in open(g[0], errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out


def metrics(d):
    a = points(d)
    if len(a) != 55:
        return None
    rows = [sum(a[(t, u)] for u in range(t + 1)) / (t + 1) for t in range(10)]
    f = []
    for u in range(9):
        f.append(max(a[(t, u)] for t in range(u, 10)) - a[(9, u)])
    return {"A_inc": sum(rows) / 10, "A_last": rows[-1], "Forget": sum(f) / len(f),
            "cur9": a[(9, 9)], "task0": a[(9, 0)], "rows": rows}


def budget(d):
    g = sorted(glob.glob(os.path.join(d, "args-*.txt")))
    if not g:
        return None, None
    try:
        a = json.load(open(g[0], errors="ignore"))
        return int(a.get("nepochs")), int(a.get("seed"))
    except Exception:
        return None, None


def collect():
    out = []
    for sub in ("runs", "ecaf", "ecafr", "ecafr2"):
        for d in sorted(glob.glob(os.path.join(EVID, sub, "*"))):
            if not os.path.isdir(d):
                continue
            name = os.path.basename(d)
            if name in SKIP or name in DROP:
                continue
            ep, seed = budget(d)
            m = metrics(d)
            if ep is None or m is None:
                continue
            meta = META.get(name, ("?", name, ""))
            out.append({"name": name, "sub": sub, "ep": ep, "seed": seed,
                        "round": meta[0], "arm": meta[1], "note": meta[2], **m})
    return out


def grouped(rows):
    """group by (ep, round, arm) keeping per-seed results."""
    g = {}
    for r in rows:
        # NOTE key includes the config note: two arms with the same label but a
        # different lambda (official lambda_bi=1 vs 5) must never be averaged.
        g.setdefault((r["ep"], r["round"], r["arm"], r["note"]), []).append(r)
    return g


def fmt(x):
    return "%.2f" % x


def table(rows, ep):
    g = grouped([r for r in rows if r["ep"] == ep])
    order = {"R3": 0, "R4": 1, "R5": 2, "R6": 3, "?": 9}
    keys = sorted(g, key=lambda k: (order.get(k[1], 9), k[2], k[3]))
    lines = ["| 轮次 | 方案 | 配置 | A_inc | A_last | Forget | cur9 | task0 | seed |",
             "|---|---|---|---:|---:|---:|---:|---:|---|"]
    multi = []
    for k in keys:
        rs = sorted(g[k], key=lambda r: r["seed"])
        m = {key: sum(r[key] for r in rs) / len(rs) for key in
             ("A_inc", "A_last", "Forget", "cur9", "task0")}
        s = "均值" if len(rs) > 1 else str(rs[0]["seed"])
        lines.append("| %s | %s | %s | %s | **%s** | %s | %s | %s | %s |" % (
            k[1], k[2], k[3], fmt(m["A_inc"]), fmt(m["A_last"]),
            fmt(m["Forget"]), fmt(m["cur9"]), fmt(m["task0"]), s))
        if len(rs) > 1:
            multi.append((k[1], k[2], k[3], rs))
    if multi:
        lines += ["", "**双 seed 明细**（逐 seed，不用池化均值代替）", "",
                  "| 轮次 | 方案 | 配置 | seed | A_inc | A_last | Forget | cur9 | task0 |",
                  "|---|---|---|---:|---:|---:|---:|---:|---:|"]
        for rd, arm, note, rs in multi:
            for r in rs:
                lines.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s |" % (
                    rd, arm, note, r["seed"], fmt(r["A_inc"]), fmt(r["A_last"]),
                    fmt(r["Forget"]), fmt(r["cur9"]), fmt(r["task0"])))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    rows = collect()
    t30, t200 = table(rows, 30), table(rows, 200)
    notes = []
    for name, why in DROP.items():
        ep, _ = budget(os.path.join(EVID, "runs", name))
        if ep is not None:
            notes.append("- `%s`：%s" % (name, why))
    tail = ("\n\n**表 B 的剔除项（证据缺陷，不是口径选择）**\n\n" + "\n".join(notes) + "\n") if notes else ""
    body = ("### A. 30 ep / 10 task（主表：第 4–6 轮的机制筛选都在这个预算下做）\n\n"
            + t30 + "\n\n### B. 200 ep / 10 task（长预算）\n\n" + t200 + tail + "\n")
    print(body)
    if a.write:
        p = os.path.join(DELIV, "README.md")
        s = open(p, encoding="utf-8").read()
        if "<!-- RESULTS-TABLES:BEGIN -->" not in s:
            raise SystemExit("README has no <!-- RESULTS-TABLES:BEGIN --> marker")
        s = re.sub(r"<!-- RESULTS-TABLES:BEGIN -->.*?<!-- RESULTS-TABLES:END -->",
                   "<!-- RESULTS-TABLES:BEGIN -->\n" + body + "\n<!-- RESULTS-TABLES:END -->",
                   s, flags=re.S)
        open(p, "w", encoding="utf-8").write(s)
        print("[write] README tables updated")


if __name__ == "__main__":
    main()
