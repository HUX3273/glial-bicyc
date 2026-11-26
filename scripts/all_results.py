"""Build the README result tables (30ep / 200ep) from raw logs only.

Rules enforced here (checked independently by TABLE_AUDIT.md):

1. **Only arms with >= 2 independent seeds enter the main tables.** Single-seed arms are
   demoted to a clearly separated archive table, never mixed into a comparison.
2. Every number is recomputed from `evidence/**/raw_log-*.txt` or `evidence/dpcr/*.log`
   with the same FACIL task-agnostic formulas used by `ecaf_metrics.py`.
3. Two-seed arms get a mean row **and** a per-seed detail table.
4. DPCR logs are appended multi-launch logs: they are split into runs by the
   `Epoch e/N` denominator and the growing block keys, then each run is measured
   separately. Same-config reruns are reported as separate attempts, not averaged away.

Usage:
    python scripts/all_results.py             # print
    python scripts/all_results.py --write     # splice into README between markers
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
MIN_SEEDS = 2

# ---------------------------------------------------------------- metadata ----
META = {
    # ---- round 3 -------------------------------------------------------------
    "p0_30_s1993": ("R3", "P0B3", "shared=1 谱掩码"),
    "p0_30_s1994": ("R3", "P0B3", "shared=1 谱掩码"),
    "p0_200_s1993": ("R3", "P0B3", "shared=1 谱掩码"),
    "p0_200_s1994": ("R3", "P0B3", "shared=1 谱掩码"),
    "d1_30_s1993": ("R3", "D1", "shared=0（floor_D 默认）"),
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
    # ---- round 4 -------------------------------------------------------------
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
    # ---- round 5 -------------------------------------------------------------
    "ecafr_fix_30_s1993": ("R5", "ECAF-R fix", "仅修 covs_raw 坐标"),
    "ecafr_d_30_s1993": ("R5", "ECAF-R D", "D 路 KL **替换** MSE"),
    "ecafr_a_30_s1993": ("R5", "ECAF-R A", "A 路 −log π_c 支持域"),
    "ecafr_full_30_s1993": ("R5", "ECAF-R full", "D 关系 + A 支持域"),
    "ecafr_full_30_s1994": ("R5", "ECAF-R full", "D 关系 + A 支持域"),
    "ecafr_fullF_30_s1993": ("R5", "ECAF-R fullF", "同上 + Fisher 掩码（任务 8 崩）"),
    "ecafr_dadd_30_s1993": ("R5", "ECAF-R dadd", "MSE + 1.0×KL（加性）"),
    "ecafr_loweng_30_s1993": ("R5", "ECAF-R loweng", "支持域 λ=0.05"),
    # ---- round 7 -------------------------------------------------------------
    "r3_base_30_s1993": ("R7", "R3-base", "ECAF 全关（新 covs_raw 语义）"),
    "r3_base_30_s1994": ("R7", "R3-base", "ECAF 全关（新 covs_raw 语义）"),
    "r3_pair_30_s1993": ("R7", "R3-Pair", "持久 pairwise 关系，等权"),
    "r3_pair_30_s1994": ("R7", "R3-Pair", "持久 pairwise 关系，等权"),
    "r3_cap_30_s1993": ("R7", "R3-Capture", "pairwise + 成对捕获加权"),
    "r3_cap_30_s1994": ("R7", "R3-Capture", "pairwise + 成对捕获加权"),
    "r3_full_30_s1993": ("R7", "R3-Full", "pairwise + 捕获 + R5 D 加性"),
    "r3_full_30_s1994": ("R7", "R3-Full", "pairwise + 捕获 + R5 D 加性"),
    # ---- round 6 -------------------------------------------------------------
    "ecafr2_d_30_s1993": ("R6", "ECAF-R2 D", "D: MSE+KL，A: 原配对"),
    "ecafr2_a_30_s1993": ("R6", "ECAF-R2 A", "A: W2 分布 + 类间"),
    "ecafr2_full_30_s1993": ("R6", "ECAF-R2 full", "修 Jacobian + 分布稳态"),
    "ecafr2_full_30_s1994": ("R6", "ECAF-R2 full", "修 Jacobian + 分布稳态"),
    "probe_base_30_s1993": ("R6", "基线 + 搬运审计", "ECAF 全关，仅开探针"),
    "probe_r2a_30_s1993": ("R6", "ECAF-R2 A + 审计", "与 ECAF-R2 A 逐位相同"),
    "probe_r2b_30_s1993": ("R6", "ECAF-R2 A + 梯度探针", "与 ECAF-R2 A 逐位相同"),
}

SKIP = {"diag", "ecafr_smoke", "ecafr2_smoke"}

# evidence defects found while auditing: never listed as their own arm
DROP = {
    # At 200ep both the C arm (theta=0.2) and the NULL arm (lambda_ca=0) left M_D
    # untouched: their glial_diag shows dM_n_changed_mean = 0 for every task, so both
    # reduce to the same base computation and their 55 points are identical. They are
    # therefore one effective configuration, not two arms -- reporting them separately
    # would invent a replicate that does not exist. On top of that, the s1994 side is a
    # single file copied into both directories. At 30ep the two do differ (1/55 cells).
    "c1b_200_s1993": ("配置不可区分",
                      "与 `null_200_s1993` 55/55 点相同；diag 显示两者 `dM` 均为 0（都未改动掩码）"),
    "c1b_200_s1994": ("配置不可区分",
                      "与 `null_200_s1994` 共用同一个 raw_log 文件（md5 相同）"),
    "null_200_s1993": ("配置不可区分",
                       "与 `c1b_200_s1993` 55/55 点相同：两者在 200ep 都是空转（`dM`=0）"),
    "null_200_s1994": ("配置不可区分",
                       "与 `c1b_200_s1994` 共用同一个 raw_log 文件（md5 相同）"),
    "ecafr_fullF_30_s1993": ("不完整", "任务 8 崩于 cholesky，只有 36/55 个点"),
}


# ---------------------------------------------------------------- parsers ----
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


def metrics_from_rows(a, rows):
    """a[t][u] = accuracy on task u after finishing task t (u <= t)."""
    f = [max(a[t][u] for t in range(u, 10)) - a[9][u] for u in range(9)]
    return {"A_inc": sum(rows) / len(rows), "A_last": rows[-1],
            "Forget": sum(f) / len(f), "cur9": a[9][9], "task0": a[9][0], "rows": rows}


def metrics(d):
    p = points(d)
    if len(p) != 55:
        return None
    a = {t: {u: p[(t, u)] for u in range(t + 1)} for t in range(10)}
    return metrics_from_rows(a, [sum(a[t].values()) / len(a[t]) for t in range(10)])


def budget_seed(d):
    g = sorted(glob.glob(os.path.join(d, "args-*.txt")))
    if not g:
        return None, None
    try:
        a = json.load(open(g[0], errors="ignore"))
        return int(a.get("nepochs")), int(a.get("seed"))
    except Exception:
        return None, None


# ------------------------------------------------------------------- DPCR ----
BLK = re.compile(r"'(\d\d)-(\d\d)': ([0-9.]+)")


def dpcr_runs():
    """Split each appended DPCR log into independent runs and measure them.

    The logs hold several launches back to back (restarts and reruns), so a run is a
    group of 10 evaluations whose block keys grow 1..10 under a constant epoch
    denominator. `attempt` numbers them in file order.
    """
    out, seen = [], set()
    for f in sorted(glob.glob(os.path.join(EVID, "dpcr", "*.log"))):
        evals, ep = [], None
        for line in open(f, errors="ignore"):
            m = re.search(r"Epoch (\d+)/(\d+)", line)
            if m:
                ep = int(m.group(2))
            m = re.search(r"CNN: \{(.*)\}", line)
            if not m:
                continue
            body = m.group(1)
            total = float(re.search(r"'total': ([0-9.]+)", body).group(1))
            blocks = {int(a) // 10: float(v) for a, _b, v in BLK.findall(body)}
            evals.append((ep, total, blocks))
        i = 0
        while i + 10 <= len(evals):
            g = evals[i:i + 10]
            if [len(e[2]) for e in g] == list(range(1, 11)):
                a = {t: g[t][2] for t in range(10)}
                rows = [sum(a[t].values()) / len(a[t]) for t in range(10)]
                err = max(abs(rows[t] - g[t][1]) for t in range(10))
                seed_m = re.search(r"s(\d{4})", os.path.basename(f))
                b = g[0][0]
                sd = int(seed_m.group(1))
                # The 30ep log also contains the earlier 200ep runs, so the same run shows
                # up in two files. Dedupe on the full 55-cell matrix, then number attempts
                # per (budget, seed).
                sig = tuple(round(a[t][u], 3) for t in range(10) for u in range(t + 1))
                if sig in seen:
                    i += 10
                    continue
                seen.add(sig)
                n_prev = sum(1 for r in out if r["budget"] == b and r["seed"] == sd)
                out.append({"budget": b, "seed": sd, "attempt": n_prev,
                            "src": os.path.basename(f), "parse_err": err,
                            **metrics_from_rows(a, rows)})
            i += 10
    return out


# ------------------------------------------------------------------ tables ----
def fmt(x):
    return "%.2f" % x


def collect():
    runs, notes = [], []
    for sub in ("runs", "ecaf", "ecafr", "ecafr2", "ecafr3"):
        for d in sorted(glob.glob(os.path.join(EVID, sub, "*"))):
            if not os.path.isdir(d):
                continue
            name = os.path.basename(d)
            if name in DROP:
                notes.append((name, DROP[name][0], DROP[name][1]))
                continue
            if name in SKIP:
                continue
            ep, seed = budget_seed(d)
            m = metrics(d)
            if ep is None or m is None:
                notes.append((name, "不完整", "评测点不足 55 个"))
                continue
            rd, arm, note = META.get(name, ("?", name, ""))
            runs.append({"name": name, "ep": ep, "seed": seed, "round": rd,
                         "arm": arm, "note": note, **m})
    for r in dpcr_runs():
        runs.append({"name": "%s#%d" % (r["src"], r["attempt"]), "ep": r["budget"],
                     "seed": r["seed"], "round": "R0",
                     "arm": "DPCR" + ("（第 %d 次）" % (r["attempt"] + 1) if r["attempt"] else ""),
                     "note": "官方 DPCR 复现（同 config，10×10 task）", **r})
    return runs, notes


ORDER = {"R0": 0, "R3": 1, "R4": 2, "R5": 3, "R6": 4, "R7": 5, "?": 9}


def split_by_seeds(runs):
    g = {}
    for r in runs:
        g.setdefault((r["ep"], r["round"], r["arm"], r["note"]), []).append(r)
    kept, dropped = {}, {}
    for k, rs in g.items():
        if len({r["seed"] for r in rs}) >= MIN_SEEDS:
            kept[k] = sorted(rs, key=lambda r: r["seed"])
        else:
            dropped[k] = rs
    return kept, dropped


def table(kept, ep):
    keys = sorted([k for k in kept if k[0] == ep],
                  key=lambda k: (ORDER.get(k[1], 9), k[2], k[3]))
    if not keys:
        return "_（该预算下没有双 seed 臂）_"
    lines = ["| 轮次 | 方案 | 配置 | A_inc | A_last | Forget | cur9 | task0 | runs |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    multi = []
    for k in keys:
        rs = kept[k]
        m = {key: sum(r[key] for r in rs) / len(rs)
             for key in ("A_inc", "A_last", "Forget", "cur9", "task0")}
        lines.append("| %s | %s | %s | %s | **%s** | %s | %s | %s | %d |" % (
            k[1], k[2], k[3], fmt(m["A_inc"]), fmt(m["A_last"]), fmt(m["Forget"]),
            fmt(m["cur9"]), fmt(m["task0"]), len(rs)))
        multi.append((k[1], k[2], k[3], rs))
    lines += ["", "**逐 seed 明细**（不用池化均值代替单 seed 数字）", "",
              "| 轮次 | 方案 | 配置 | seed | A_inc | A_last | Forget | cur9 | task0 |",
              "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for rd, arm, note, rs in multi:
        for r in rs:
            lines.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s |" % (
                rd, arm, note, r["seed"], fmt(r["A_inc"]), fmt(r["A_last"]),
                fmt(r["Forget"]), fmt(r["cur9"]), fmt(r["task0"])))
    return "\n".join(lines)


def archived(dropped):
    if not dropped:
        return ""
    lines = ["### C. 单 seed 臂（不进主表；列出仅为存档，不能用于比较）", "",
             "| 轮次 | 方案 | 配置 | seed | A_inc | A_last | Forget | cur9 | task0 |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for k in sorted(dropped, key=lambda k: (-k[0], ORDER.get(k[1], 9), k[2])):
        for r in dropped[k]:
            lines.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s |" % (
                k[1], k[2], k[3], r["seed"], fmt(r["A_inc"]), fmt(r["A_last"]),
                fmt(r["Forget"]), fmt(r["cur9"]), fmt(r["task0"])))
    return "\n".join(lines)


def dpcr_note(runs):
    d = [r for r in runs if r["round"] == "R0"]
    if not d:
        return ""
    by = {}
    for r in d:
        by.setdefault(r["ep"], []).append(r)
    out = ["**DPCR 的口径与离散度**", ""]
    for ep in sorted(by):
        rs = by[ep]
        attempts = sorted({r["arm"] for r in rs})
        if len(attempts) > 1:
            out.append("- %dep：%d 次运行（%s）。同 config、同 seed 的重跑差：AIA %.2f、Last %.2f。" % (
                ep, len(rs), "、".join(attempts),
                max(r["A_inc"] for r in rs) - min(r["A_inc"] for r in rs),
                max(r["A_last"] for r in rs) - min(r["A_last"] for r in rs)))
        else:
            out.append("- %dep：%d 次运行（每 seed 一次，无重跑）。" % (ep, len(rs)))
    g = [r for r in d if r["ep"] == 200]
    if g:
        d_aia = max(r["A_inc"] for r in g) - min(r["A_inc"] for r in g)
        d_last = max(r["A_last"] for r in g) - min(r["A_last"] for r in g)
        out += ["",
                "> DPCR 200ep 的两个 attempt 是**同一 config、同一 seed 的两次独立重跑**"
                "（日志按 `Epoch e/N` 与 block 增长切分，见 `TABLE_AUDIT.md` A5）。"
                "同一 seed 的重跑差 **AIA %.2f / Last %.2f**，"
                "大于我们与官方之间 0.2–0.6 的差距 ⇒ 200ep 上"
                "「是否反超 DPCR」在当前证据下**不可分辨**；"
                "只有 D1 相对 P0B3、以及相对官方 BiCyC 的差（同种子、同协议、同代码路径）可判读。" % (d_aia, d_last)]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    runs, notes = collect()
    kept, dropped = split_by_seeds(runs)
    body = ["### A. 30 ep / 10 task", "", table(kept, 30), "",
            "### B. 200 ep / 10 task", "", table(kept, 200), ""]
    dn = dpcr_note(runs)
    if dn:
        body += [dn, ""]
    ar = archived(dropped)
    if ar:
        body += [ar, ""]
    if notes:
        body += ["**剔除项（证据缺陷，不是口径选择）**", ""]
        body += ["- `%s`（%s）：%s" % (n, why, detail) for n, why, detail in notes]
        body += [""]
    txt = "\n".join(body)
    print(txt)
    if a.write:
        p = os.path.join(DELIV, "README.md")
        s = open(p, encoding="utf-8").read()
        if "<!-- RESULTS-TABLES:BEGIN -->" not in s:
            raise SystemExit("README has no marker")
        s = re.sub(r"<!-- RESULTS-TABLES:BEGIN -->.*?<!-- RESULTS-TABLES:END -->",
                   "<!-- RESULTS-TABLES:BEGIN -->\n" + txt + "\n<!-- RESULTS-TABLES:END -->",
                   s, flags=re.S)
        open(p, "w", encoding="utf-8").write(s)
        print("[write] README updated")


if __name__ == "__main__":
    main()
