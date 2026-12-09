#!/usr/bin/env python3
"""Build the corrected FSCCL-60 final report and dashboard from raw runs."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/data/hxz/official_repro/BiCyc_official30_v1")
PIPE = ROOT / "runs_fsccl60" / "pipeline"
GATE0 = ROOT / "runs_fsccl60" / "gate0"
OFFICIAL = ROOT / "results" / "historical_200ep" / "official_phase_summary.json"
OUT_MD = PIPE / "FSCCL60_FINAL_REPORT.md"
OUT_PNG = PIPE / "fsccl60_stage_summary.png"


def load_matrix(run_dir: Path):
    fs = sorted(glob.glob(str(run_dir / "**" / "results" / "acc_tag-*.txt"), recursive=True))
    if not fs:
        return None
    M = np.loadtxt(fs[0])
    if M.ndim == 1:
        M = M.reshape(1, -1)
    if M.shape[0] < 10 or M.shape[1] < 10:
        return None
    final = M[9, :10].astype(float) * 100.0
    diag = np.diag(M)[:10].astype(float) * 100.0
    return {"final": final, "diag": diag, "A_inc": float(diag.mean()),
            "A_last": float(final.mean()), "Forget": float((diag - final).mean())}


def load_seeds(stage: Path, arm: str, seeds=(0, 1, 2)):
    rows = {}
    for s in seeds:
        m = load_matrix(stage / arm / f"s{s}")
        if m is not None:
            rows[str(s)] = m
    return rows


def mean_metrics(rows):
    if not rows:
        return None
    finals = np.array([r["final"] for r in rows.values()])
    diags = np.array([r["diag"] for r in rows.values()])
    return {"mean_final": finals.mean(0), "A_inc": float(diags.mean()),
            "A_last": float(finals.mean()), "Forget": float((diags - finals).mean())}


def official_rows():
    d = json.loads(OFFICIAL.read_text(encoding="utf-8"))
    rows = []
    for r in d["runs"]:
        m = r["metrics"]["matrix"]
        rows.append([float(m[f"9,{j}"]) for j in range(10)])
    return np.array(rows)


def jread(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def fmt(x):
    return f"{x:.2f}"


def main():
    off = official_rows()
    off_mean = off.mean(0)
    b0_rows = load_seeds(GATE0, "B0", (0, 1, 2))
    b0 = mean_metrics(b0_rows)
    h6eff_rows = load_seeds(GATE0, "H6_noLEBT", (0, 1, 2))
    h6eff = mean_metrics(h6eff_rows)

    s10 = jread(PIPE / "10ep_summary.json")
    sel10 = jread(PIPE / "10ep_selection.json")
    keep10 = sel10["keep"]

    s30 = jread(PIPE / "30ep_summary.json")
    ctrl30 = jread(PIPE / "30ep_h6_control" / "h6_eff_summary.json")
    sel30 = jread(PIPE / "30ep_selection.json")
    keep30 = sel30["keep"]

    s200 = jread(PIPE / "200ep_summary.json")
    arms200 = [a for a in s200.get("arms", {}) if s200["arms"][a].get("seeds")]

    # Acceptance against official 5-seed mean and paired B0 seeds 0/1/2.
    accept = {}
    for arm in arms200:
        rows = load_seeds(PIPE / "200ep", arm, (0, 1, 2))
        if not rows:
            continue
        mean_final = np.mean([r["final"] for r in rows.values()], axis=0)
        pass_off = []
        pass_b0 = []
        for t in range(10):
            n_off = 0
            n_b0 = 0
            for s in (0, 1, 2):
                if str(s) in rows:
                    n_off += int(rows[str(s)]["final"][t] > off[s, t])
                    n_b0 += int(rows[str(s)]["final"][t] > b0_rows[str(s)]["final"][t])
            pass_off.append(n_off)
            pass_b0.append(n_b0)
        accept[arm] = {
            "mean_final": mean_final,
            "mean_above_official5": int((mean_final > off_mean).sum()),
            "mean_above_b0": int((mean_final > b0["mean_final"]).sum()),
            "seed_pass_official": pass_off,
            "seed_pass_b0": pass_b0,
            "all_2of3_official": bool(all(x >= 2 for x in pass_off)),
            "all_2of3_b0": bool(all(x >= 2 for x in pass_b0)),
            "A_inc": s200["arms"][arm]["A_inc"],
            "A_last": s200["arms"][arm]["A_last"],
            "Forget": s200["arms"][arm]["Forget"],
            "seed_means": [float(rows[str(s)]["final"].mean()) for s in (0, 1, 2) if str(s) in rows],
        }

    # H6_eff reference acceptance for context.
    h6_mean = h6eff["mean_final"]
    h6_pass = [sum(int(h6eff_rows[str(s)]["final"][t] > off[s, t]) for s in (0, 1, 2)) for t in range(10)]
    h6_pass_b0 = [sum(int(h6eff_rows[str(s)]["final"][t] > b0_rows[str(s)]["final"][t]) for s in (0, 1, 2)) for t in range(10)]
    h6_above_off = int((h6_mean > off_mean).sum())
    h6_above_b0 = int((h6_mean > b0["mean_final"]).sum())

    lines = []
    lines.append("# FSCCL-60 最终结果")
    lines.append("")
    lines.append("协议：CIFAR-100 BiCyc train-val，10 个任务；Gate 0（200ep 对照）→ 10ep/2 seeds → 30ep/3 seeds → 200ep/3 seeds。")
    lines.append("")
    lines.append("200ep 最终值取 `acc_tag` 第 10 行；正式验收同时对照 Official BiCyc 5-seed 均值和 Gate0 B0（官方 seeds 0/1/2）逐 seed 结果。")
    lines.append("")
    lines.append("## 1. Gate 0：三个有效配置")
    lines.append("")
    lines.append("| 组 | seeds | A_inc | A_last | Forget |")
    lines.append("|---|---:|---:|---:|---:|")
    for name, r in [("B0（官方 5/5）", b0), ("H6_l5（当前 policy + 5/5）", mean_metrics(load_seeds(GATE0, "H6_l5", (0, 1, 2)))), ("H6_eff（当前 policy + 1/2.95）", h6eff)]:
        lines.append(f"| {name} | 3 | {fmt(r['A_inc'])} | {fmt(r['A_last'])} | {fmt(r['Forget'])} |")
    lines.append("")
    lines.append("`H6_noLEBT`、`H6_noAPG`、`H6_noBoth` 被 `apply_policy()` 覆盖为同一 effective policy，三者逐位相同；不能作为 LEBT/APG 的独立消融。H6_eff 三 seed 均值 53.32，对 B0 +1.44；但相对原始 H6 200ep（53.31）只是总均值相同、任务画像不同（t9 约 -4.7，t0–t2 约 +2–3）。")
    lines.append("")
    lines.append("## 2. 10ep 筛选")
    lines.append("")
    lines.append("44 个 run（H6/R00S 对照 + R41–R60 × 2 seeds）全部完成。晋级：`" + "`, `".join(keep10) + "`。")
    lines.append("")
    lines.append("| 机制 | A_inc | A_last | Forget | 动作 std | 状态-动作 corr | 晋级 |")
    lines.append("|---|---:|---:|---:|---:|---:|---|")
    for arm in [f"R{i}" for i in range(41, 61)]:
        r = s10["arms"].get(arm, {})
        if not r.get("A_last"):
            continue
        lines.append(f"| {arm} | {fmt(r['A_inc'])} | {fmt(r['A_last'])} | {fmt(r['Forget'])} | {r['action']['std_mean']:.4f} | {r['action']['corr_mean']:.3f} | {'YES' if arm in keep10 else 'no'} |")
    lines.append("")
    lines.append("10ep 的增量本身很小（最好约 +0.3pp）；它只用于筛选，不作为性能结论。")
    lines.append("")
    lines.append("## 3. 30ep Keep")
    lines.append("")
    lines.append("30ep 使用当前 H6_eff 控制（三 seed：34.30 / 35.04 / 34.17，均值 34.50；A_inc 43.25；Forget 8.74），不是原始 H6 的 35.11。")
    lines.append("")
    lines.append("| 机制 | A_inc | A_last | Forget | 最差任务 vs H6_eff | 严格 Keep |")
    lines.append("|---|---:|---:|---:|---:|---|")
    for arm in keep10:
        r = s30["arms"].get(arm, {})
        if not r.get("A_last"):
            continue
        worst = float(np.min(np.array(r["mean_final"]) - np.array(ctrl30["mean_final"])))
        strict = (r["A_inc"] >= ctrl30["A_inc"] - 0.20 and r["A_last"] >= ctrl30["A_last"] - 0.15
                  and r["Forget"] <= ctrl30["Forget"] + 0.20 and worst >= -0.15)
        lines.append(f"| {arm} | {fmt(r['A_inc'])} | {fmt(r['A_last'])} | {fmt(r['Forget'])} | {worst:+.2f}（t0） | {'YES' if strict else 'no'} |")
    lines.append("")
    lines.append("六个候选的平均 A_last 都高于 H6_eff（+0.24 到 +0.55），但全部在 t0 上低约 2.3–2.5pp；严格 30ep Keep = 0。R44 / R42 是 controller fallback 按 score 选出的探索性 200ep 候选，不是协议意义上的 Keep。")
    lines.append("")
    lines.append("## 4. 200ep 验收")
    lines.append("")
    lines.append("| 机制 | A_inc | A_last | Forget | 任务均值 > Official5 | 任务均值 > B0 | 每任务 2/3 seed > Official | 结论 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for arm, x in sorted(accept.items(), key=lambda kv: -kv[1]["mean_above_official5"]):
        verdict = "PASS" if (x["mean_above_official5"] == 10 and x["all_2of3_official"]) else "not pass"
        lines.append(f"| {arm} | {fmt(x['A_inc'])} | {fmt(x['A_last'])} | {fmt(x['Forget'])} | {x['mean_above_official5']}/10 | {x['mean_above_b0']}/10 | {'YES' if x['all_2of3_official'] else 'no'} | {verdict} |")
    lines.append(f"| H6_eff（参考） | {fmt(h6eff['A_inc'])} | {fmt(h6eff['A_last'])} | {fmt(h6eff['Forget'])} | {h6_above_off}/10 | {h6_above_b0}/10 | {'YES' if all(x >= 2 for x in h6_pass) else 'no'} | 参考基线 |")
    lines.append("")
    lines.append("H6_eff 参考：53.32，任务均值 > Official5 为 8/10；t7 与 t9 落后。")
    lines.append("")
    for arm, x in sorted(accept.items(), key=lambda kv: -kv[1]["mean_above_official5"]):
        lines.append(f"### {arm} 逐任务")
        lines.append("")
        lines.append("seed 均值：" + " / ".join(f"{v:.2f}" for v in x["seed_means"]))
        lines.append("")
        lines.append("| 任务 | 本方法 3-seed 均值 | Official5 | 差值 | B0 3-seed | 差值 | seed > Official |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for t in range(10):
            lines.append(f"| t{t} | {x['mean_final'][t]:.2f} | {off_mean[t]:.2f} | {x['mean_final'][t]-off_mean[t]:+.2f} | {b0['mean_final'][t]:.2f} | {x['mean_final'][t]-b0['mean_final'][t]:+.2f} | {x['seed_pass_official'][t]}/3 |")
        lines.append("")
    lines.append("## 5. 结论")
    lines.append("")
    lines.append("本轮没有机制在 200ep 同时满足“十个任务均值全部超过 Official BiCyc”和“每任务至少 2/3 seed 超过对应官方 seed”。")
    lines.append("")
    lines.append("H6_eff 仍是当前最强底座（200ep 53.32，8/10 任务高于 Official5）。30ep 的候选只在均值上小幅超过 H6_eff，代价是 t0 约 -2.4pp；这不是可以宣称的 FSCCL 增益。")
    lines.append("")
    lines.append("因此 FSCCL 的下一步不应继续堆叠统一风险分数或固定动作，而应针对 t0/t7/t9 的功能状态分化：t0 需要历史功能保护，t7/t9 需要有效获取；且必须在 200ep 的逐任务、逐 seed 门槛上证明，而不是只报均值。")
    lines.append("")
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print("wrote", OUT_MD)

    # Dashboard
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    ax = axes[0, 0]
    arms10 = [f"R{i}" for i in range(41, 61)]
    vals = [s10["arms"].get(a, {}).get("A_last", np.nan) for a in arms10]
    colors = ["#2b8a3e" if a in keep10 else "#adb5bd" for a in arms10]
    ax.bar(range(len(arms10)), vals, color=colors)
    ax.axhline(s10["arms"]["H6"]["A_last"], color="#e03131", ls="--", lw=1.2, label="H6 control")
    ax.set_ylim(18.8, 20.0)
    ax.set_xticks(range(len(arms10)))
    ax.set_xticklabels(arms10, rotation=90, fontsize=8)
    ax.set_ylabel("10ep A_last")
    ax.set_title("A. 10ep screen (green = promoted)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    ax = axes[0, 1]
    arms30 = [a for a in keep10 if a in s30["arms"]]
    x = np.arange(len(arms30))
    base30 = ctrl30["A_last"]
    vals30 = [s30["arms"][a]["A_last"] for a in arms30]
    ax.bar(x, [v - base30 for v in vals30], bottom=base30, color="#1971c2", label="candidate")
    ax.axhline(base30, color="#e03131", ls="--", label="H6_eff control (34.50)")
    ax.set_ylim(34.0, 35.5)
    for xi, v in zip(x, vals30):
        ax.text(xi, v + 0.03, f"{v:.2f}", ha="center", va="bottom", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(arms30, rotation=45, fontsize=9)
    ax.set_ylabel("30ep A_last")
    ax.set_title("B. 30ep Keep (3 seeds; strict keep = 0)")
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(axis="y", alpha=0.25)

    ax = axes[1, 0]
    for arm in arms200:
        ax.plot(np.arange(10), accept[arm]["mean_final"], marker="o", lw=1.8, label=arm)
    ax.plot(np.arange(10), h6_mean, color="#2b8a3e", marker="s", lw=1.6, label="H6_eff (53.32)")
    ax.plot(np.arange(10), off_mean, color="black", ls="--", lw=2, label="Official 5-seed")
    ax.plot(np.arange(10), b0["mean_final"], color="#868e96", ls=":", lw=1.8, label="B0 3-seed")
    ax.set_xticks(np.arange(10))
    ax.set_xticklabels([f"t{i}" for i in range(10)])
    ax.set_ylabel("final accuracy (%)")
    ax.set_title("C. 200ep per-task final")
    ax.legend(fontsize=7, ncol=2)
    ax.grid(alpha=0.25)

    ax = axes[1, 1]
    width = 0.8 / max(1, len(arms200))
    for i, arm in enumerate(arms200):
        ax.bar(np.arange(10) + (i - (len(arms200)-1)/2) * width, accept[arm]["seed_pass_official"],
               width=width, label=arm)
    ax.axhline(2, color="#e03131", ls="--", lw=1.5, label="2/3 threshold")
    ax.set_xticks(np.arange(10))
    ax.set_xticklabels([f"t{i}" for i in range(10)])
    ax.set_ylim(0, 3.2)
    ax.set_ylabel("seeds above official")
    ax.set_title("D. seed pass count vs Official")
    ax.legend(fontsize=7, ncol=2)
    ax.grid(axis="y", alpha=0.25)

    fig.suptitle("FSCCL-60 · Gate0 -> 10ep -> 30ep -> 200ep", fontsize=16, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(OUT_PNG, dpi=180)
    print("wrote", OUT_PNG)


if __name__ == "__main__":
    main()
