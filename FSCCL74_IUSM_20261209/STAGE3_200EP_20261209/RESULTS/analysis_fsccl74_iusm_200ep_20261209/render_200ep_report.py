#!/usr/bin/env python3
"""Render the FSCCL-74 Stage 3 200ep report from GATE.json and CSV outputs."""
from __future__ import annotations

import csv
import json
import pathlib
import sys


def f3(x):
    return f"{float(x):.3f}"


def main(root: str) -> int:
    out = pathlib.Path(root)
    gate = json.loads((out / "GATE.json").read_text(encoding="utf-8"))
    arms = gate["arms"]
    official = gate["official_b0_200ep"]
    hist = gate["historical_h6_200ep"]
    ga = gate["gate_a_benchmark"]
    gb = gate["gate_b_iusm_incremental"]
    state = gate["state_audit"]

    def row(label, a_last, a_inc, forget, cur9):
        return f"| {label} | {f3(a_last)} | {f3(a_inc)} | {f3(forget)} | {f3(cur9)} |"

    official5 = ga["official_5seed"]
    official3 = ga["official_3seed_subset"]
    reset = arms["H6-RESET"]
    iusm = arms["H6-IUSM"]
    hist_vals = {k: hist[k]["mean"] for k in ("A_last", "A_inc", "Forget", "cur9")}

    lines = []
    lines.append("# FSCCL-74 Stage 3 · IUSM 200ep 全预算配对验证")
    lines.append("")
    lines.append(f"**Gate A（H6_eff/IUSM 整体 vs 官方 BiCyC B0）：`{ga['status']}`**  ")
    lines.append(f"**Gate B（IUSM vs 同 seed H6-RESET 的独立增量）：`{gb['status']}`**  ")
    lines.append("**范围：** CIFAR-100 B0-Inc10，strict exemplar-free，10 tasks × 200 epochs，seeds 0/1/2，official `acc_tag`；6 个正式 run。  ")
    lines.append("**原则：** Gate A 是整套配置的观测性 benchmark 判断；Gate B 是 IUSM 的配对机制判断。两者互不覆盖，也不把整体优势归因于 IUSM。")
    lines.append("")
    lines.append("## 1. 两个 Gate 的结论")
    lines.append("")
    lines.append("| 裁决对象 | 结果 | 解释 |")
    lines.append("|---|---|---|")
    lines.append(f"| H6_eff/IUSM 整体相对官方 B0 | `{ga['status']}` | 三 seed 候选 vs 官方五 seed 归档；`strict_same_hyperparameters=false` |")
    lines.append(f"| IUSM 相对 H6-RESET | `{gb['status']}` | 同 seed/同 commit/同配置族配对；只检验 62 个 backbone momentum buffer 的增量 |")
    lines.append(f"| H6_eff 长期配置 | `{gate['verdicts']['h6_eff_configuration_long_term']}` | 本报告只给出 200ep 的两条独立结论，不把 Gate A 正结果改写成 IUSM 机制 PASS |")
    lines.append("")
    lines.append("## 2. 三套参考与六 run 汇总")
    lines.append("")
    lines.append("| Arm | A_last ↑ | A_inc ↑ | Forget ↓ | cur9 ↑ |")
    lines.append("|---|---:|---:|---:|---:|")
    lines.append(row("Official BiCyC B0 200ep（5 seeds）", official5["A_last"], official5["A_inc"], official5["Forget"], official5["cur9"]))
    lines.append(row("Official B0（seeds 0/1/2 子集）", official3["A_last"], official3["A_inc"], official3["Forget"], official3["cur9"]))
    lines.append(row("Historical H6 200ep（3 seeds）", hist_vals["A_last"], hist_vals["A_inc"], hist_vals["Forget"], hist_vals["cur9"]))
    lines.append(row("H6-RESET（3 seeds）", reset["A_last"]["mean"], reset["A_inc"]["mean"], reset["Forget"]["mean"], reset["cur9"]["mean"]))
    lines.append(row("H6-IUSM（3 seeds）", iusm["A_last"]["mean"], iusm["A_inc"]["mean"], iusm["Forget"]["mean"], iusm["cur9"]["mean"]))
    lines.append("")
    lines.append("### 2.1 Gate A 差值")
    lines.append("")
    lines.append("| 指标 | IUSM − Official5 | RESET − Official5 | IUSM − Historical H6 | RESET − Historical H6 |")
    lines.append("|---|---:|---:|---:|---:|")
    for k in ("A_last", "A_inc", "Forget", "cur9"):
        lines.append(f"| {k} | {f3(iusm[k]['mean'] - official5[k])} | {f3(reset[k]['mean'] - official5[k])} | {f3(iusm[k]['mean'] - hist_vals[k])} | {f3(reset[k]['mean'] - hist_vals[k])} |")
    lines.append("")
    lines.append("Gate A 的判定使用 A_last、A_inc、Forget；cur9 只报告。官方 B0 是 5 seeds，不是与候选严格五 seed 配对；`strict_same_hyperparameters=false`，因为官方使用 `lambda-bi=5.0`，H6_eff 使用 `lambda-bi=2.95`，且 H6 含 glia/LEBT 结构。")
    lines.append("")
    lines.append("### 2.2 Forget 口径审计")
    lines.append("")
    fc = ga["forget_convention"]
    lines.append("| 来源 | F9（9-task，官方 200ep 口径） | F10（10-task，runner 汇总口径） |")
    lines.append("|---|---:|---:|")
    lines.append(f"| Official B0 200ep JSON | {f3(fc['official_F9'])} | {f3(fc['official_F10'])} |")
    lines.append(f"| H6-RESET 200ep | {f3(fc['reset_F9'])} | {f3(fc['reset_F10'])} |")
    lines.append(f"| H6-IUSM 200ep | {f3(fc['candidate_F9'])} | {f3(fc['candidate_F10'])} |")
    lines.append(f"| Historical H6 200ep | {f3(fc['historical_F9'])} | {f3(fc['historical_F10'])} |")
    lines.append("")
    lines.append("**关键修正：** 官方 200ep 归档 `official5_paired_baseline.json` 的 `Forget` 是 F9（排除末端当前任务，16.431）；runner 的 `summary.json` 是 F10（14.170）。Gate A 必须用 candidate F9 对 official F9。历史 H6 任务书的 `14.690` 是 F10，不能直接与官方 F9 比较；本表历史 H6 同时给出 F9 `16.311` 和 F10 `14.680`。30ep 官方对照是 F10 vs F10（8.840 vs 8.8467），因此 30ep 的“基本持平”不能直接搬用到 200ep 的 F9 对照。")
    lines.append("")
    lines.append("## 3. Gate B：IUSM 配对增量")
    lines.append("")
    lines.append("| 预注册条件 | 观测 | 通过 |")
    lines.append("|---|---:|---|")
    crit = gb["criteria"]
    lines.append(f"| A_last 三 seed 均值提高 | Δ = {f3(gb['mean_deltas']['A_last'])} | {crit['A_last_mean_improved']} |")
    lines.append(f"| A_inc 三 seed 均值提高 | Δ = {f3(gb['mean_deltas']['A_inc'])} | {crit['A_inc_mean_improved']} |")
    lines.append(f"| Forget 不恶化 | Δ = {f3(gb['mean_deltas']['Forget'])} | {crit['Forget_not_worse']} |")
    lines.append(f"| ≥2/3 seed 的 A_last 提高 | {crit['paired_A_last_seed_count']}/3 | {crit['paired_A_last_seed_count'] >= 2} |")
    lines.append(f"| 无明显局部灾难 | min per-task Δ = {f3(crit['min_task_delta_final'])} | {crit['task_sanity_ge_-1pt']} |")
    lines.append(f"| 身份 / 状态生命周期 | identity={crit['identity_config_ok']}；state={crit['state_lifecycle_ok']} | {crit['identity_config_ok'] and crit['state_lifecycle_ok']} |")
    lines.append("")
    lines.append("### 3.1 逐 seed 配对差值")
    lines.append("")
    lines.append("| Seed | RESET A_last | IUSM A_last | Δ A_last | RESET A_inc | IUSM A_inc | Δ A_inc | Δ Forget | Δ cur9 |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in gate["paired"]["rows"]:
        lines.append(f"| {r['seed']} | {f3(r['reset_A_last'])} | {f3(r['iusm_A_last'])} | {f3(r['delta_A_last'])} | {f3(r['reset_A_inc'])} | {f3(r['iusm_A_inc'])} | {f3(r['delta_A_inc'])} | {f3(r['delta_Forget'])} | {f3(r['delta_cur9'])} |")
    lines.append("")
    lines.append("## 4. 逐任务最终准确率")
    lines.append("")
    lines.append("| Task | Official5 final | Historical H6 final | RESET final | IUSM final | IUSM−Official5 | IUSM−Historical | IUSM−RESET |")
    lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in csv.DictReader((out / "PER_TASK.csv").open(encoding="utf-8")):
        lines.append(f"| {r['task']} | {f3(r['official5_final'])} | {f3(r['historical_h6_final'])} | {f3(r['reset_final'])} | {f3(r['iusm_final'])} | {f3(r['iusm_minus_official5'])} | {f3(r['iusm_minus_historical'])} | {f3(float(r['iusm_final']) - float(r['reset_final']))} |")
    lines.append("")
    lines.append("## 5. 状态与身份审计")
    lines.append("")
    lines.append("| 项 | 结果 |")
    lines.append("|---|---|")
    lines.append(f"| 单 commit | {gate['identity']['single_commit']} (`{gate['identity']['all_commits'][0][:8]}`) |")
    lines.append(f"| 配置 hash 一致 | {gate['identity']['config_hashes_match']} |")
    lines.append(f"| 单一 source manifest | {gate['identity']['single_source_manifest']}（134 files = {gate['identity']['source_manifest_134_files']}） |")
    lines.append(f"| IUSM 生命周期 | {state['lifecycle_ok']}（每 seed 10 saves / 9 restores；62 params/tensors；checksum 全部匹配） |")
    lines.append(f"| RESET 负控制 | {state['reset_ok']}（无 IUSM audit、无 state dir、无 restore） |")
    lines.append(f"| 综合 state_ok | {state['state_ok']} |")
    lines.append("")
    lines.append("## 6. 协议边界与审计备注")
    lines.append("")
    lines.append("1. 官方 B0 使用官方代码和官方超参，H6_eff/IUSM 使用 `lambda-bi=2.95` 且含 glia/LEBT；Gate A 是同数据/同任务/同 200ep/同 official `acc_tag` 的观测性对照，不是同超参消融。")
    lines.append("2. 官方 B0 是 5 seeds（0–4）；候选是 3 seeds（0/1/2）。本报告同时给出官方 5-seed 均值与官方 0/1/2 子集，不能声称严格五 seed 配对。")
    lines.append("3. 任务书 §1.2 的官方 A_inc `64.464` 与 §8 的 `66.854` 冲突；服务器归档 `official5_paired_baseline.json` 的权威值是 `66.854`，本报告采用归档值并保留任务书矛盾。")
    lines.append("4. 历史 H6 200ep 的 `acc_tag` 有两种 Forget 口径：F10 `14.6800`（任务书 `14.690` 的来源）与 F9 `16.3111`（与官方 200ep JSON 同口径）。本报告的官方对照用 F9；历史 H6 的排名/差值也应以 F9 对齐。A_last `53.3067`、A_inc `67.9867`、cur9 `63.8000` 不变；任务书 A_last `53.310` 与精确值差 `0.0033`。")
    lines.append("5. `results/autoresearch/gate_h6_200ep_s*.json` 的 A_inc/Forget 与官方 `acc_tag` 矩阵重算不一致；Gate B/历史对照以 `acc_tag` 矩阵为准，原始 JSON 仅作为口径差异审计对象。")
    lines.append("6. H6-IUSM s2 的正式 run identity 是 `fsccl74_200ep_rerun2`：此前有一次重复启动（共用日志）和一次缺 `PYTHONPATH`/`LD_LIBRARY_PATH` 的 import 失败，二者均未进入训练并保留在 `failed_pre_duplicate_launch/`、`failed_pre_import_env/`。正式 s2 与其余五臂同 commit/config/arm/seed。")
    lines.append("7. 六个正式 run 使用 GPU 1/3/4/5/6/7；GPU 0 按项目规则排除，GPU 2 被外部进程占用约 9.2 GB，未使用。")
    lines.append("8. 200ep 预注册见 `GATE_PREREGISTRATION.md` / `.json` / `.SHA256`；本报告不预判 200ep 之外的新机制。")
    lines.append("")
    lines.append("## 7. 结论")
    lines.append("")
    lines.append(f"**Gate A = `{ga['status']}`。** H6_eff/IUSM 整体相对官方 B0 的观测差值为 A_last `{f3(iusm['A_last']['mean'] - official5['A_last'])}`、A_inc `{f3(iusm['A_inc']['mean'] - official5['A_inc'])}`、Forget `{f3(iusm['Forget']['mean'] - official5['Forget'])}`；这不等于 IUSM 机制有效。")
    lines.append("")
    lines.append(f"**Gate B = `{gb['status']}`。** IUSM−RESET 的三 seed 均值为 A_last `{f3(gb['mean_deltas']['A_last'])}`、A_inc `{f3(gb['mean_deltas']['A_inc'])}`、Forget(F9) `{f3(gb['mean_deltas']['Forget'])}`；A_last 提高 seed 数为 `{gb['criteria']['paired_A_last_seed_count']}/3`。A_inc 的均值为 `{gb['mean_deltas']['A_inc']:.2e}`（数值上为 0，严格 `> 0` 不成立），因此不是 PASS；但也不是所有指标都退化：A_last 与 Forget 同向改善，局部任务最小差 `{f3(gb['criteria']['min_task_delta_final'])}`。这是一次“接近但未通过”的混合 Gate B，必须保留完整矩阵交由 Brain 裁决，不能自行改判。")
    lines.append("")
    lines.append("最终是否把 H6_eff/IUSM 作为后续主线配置、是否继续 200ep 之外的验证，由 Brain 依据本报告和原始证据裁决；Executor 不自行改判 Gate B，也不把 Gate A 的 benchmark 优势归因于 IUSM。")
    lines.append("")
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")

    readme = f"""# FSCCL-74 Stage 3 — IUSM 200ep Paired Validation

**Gate A:** `{ga['status']}` (H6_eff/IUSM whole-config vs Official BiCyC B0; observational, `strict_same_hyperparameters=false`)  
**Gate B:** `{gb['status']}` (IUSM vs same-seed H6-RESET; 62 backbone momentum buffers only)  
**Scope:** CIFAR-100 B0-Inc10, strict exemplar-free, 10 tasks × 200 epochs, seeds 0/1/2, official `acc_tag`, 6 formal runs.

## Contents

- `summary.md` — full report with both gates, per-seed deltas, per-task matrix, lifecycle and identity audit.
- `GATE.json` / `summary.json` — machine-readable verdicts and metrics.
- `GATE_PREREGISTRATION.md` / `.json` / `.SHA256` — criteria locked before any completed 200ep summary.
- `PER_SEED.csv`, `PER_SEED_TASK.csv`, `PAIRED_DELTA.csv`, `PER_TASK.csv`
- `OFFICIAL_COMPARISON.csv`, `HISTORICAL_H6_COMPARISON.csv`, `ACC_TAG_MANIFEST.csv`
- `IUSM_SAVE_RESTORE.csv`, `STATE_CHECKSUMS.csv`, `RESET_STATE_AUDIT.csv`
- `fig_metrics.png`, `fig_per_task.png`, `fig_paired_delta.png`, `fig_stability_plasticity.png`
- `SHA256SUMS` — final evidence manifest.

## Quick result

| Arm | A_last | A_inc | Forget | cur9 |
|---|---:|---:|---:|---:|
| Official B0 (5 seeds) | {f3(official5['A_last'])} | {f3(official5['A_inc'])} | {f3(official5['Forget'])} | {f3(official5['cur9'])} |
| H6-RESET | {f3(reset['A_last']['mean'])} | {f3(reset['A_inc']['mean'])} | {f3(reset['Forget']['mean'])} | {f3(reset['cur9']['mean'])} |
| H6-IUSM | {f3(iusm['A_last']['mean'])} | {f3(iusm['A_inc']['mean'])} | {f3(iusm['Forget']['mean'])} | {f3(iusm['cur9']['mean'])} |
| IUSM − RESET | {f3(gb['mean_deltas']['A_last'])} | {f3(gb['mean_deltas']['A_inc'])} | {f3(gb['mean_deltas']['Forget'])} | {f3(gb['mean_deltas']['cur9'])} |

Gate A and Gate B are deliberately separate. See `summary.md` for the full caveats (official 5 vs candidate 3 seeds; official hyperparameters differ; official A_inc task-book conflict; historical H6 JSON vs `acc_tag` discrepancy; IUSM s2 rerun2 provenance).
"""
    (out / "README.md").write_text(readme, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
