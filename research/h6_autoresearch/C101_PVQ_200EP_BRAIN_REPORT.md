# C101 (PVQ) 200ep two-seed 汇报给 Brain

- 候选：`C101` PVQ（pooled-view query readout，仅评估侧读出头改造；父 C074 TTFC），code SHA `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`，base `4ec168c2c4ebd968e782191fa9a85cae0dc082bf`，branch `ar/C101-10ep`
- 手动晋级：`manual_promotion_skip_30ep_gate`（用户授权；10ep `STAGE_PASSED`、30ep `ALGORITHM_GATE_FAILED` 证据原样保留）
- 200ep 实验：`EXP-C101-200ep-1-f580b345`，stage config = 200ep × seeds {0,1} × protocols {P0,P3}，4/4 cells `COMPLETED`，gate policy `v3_strict`
- **基线身份（2026-12-29 已定论，不再讨论）**：对照 **B0-H6WEIGHT 200ep**（`tools/autoresearch/reference/b0_200ep.json`）。B0-H6WEIGHT 即 Official BiCyc B0 经超参搜索后性能更好的版本，是唯一正式验收基线；不存在独立的 Official-B0 身份缺口。
- 证据：`autoresearch-evidence@62b0c696`（Controller 自动同步 verified=True）；本分支 `evidence/C101-PVQ-200ep` 为完整代码/矩阵/逐任务分解/telemetry 归档
- 手动科研队列：严格 SCC 重派 `MR-20261229T005135Z-821278` 已由 Controller 绑定到 `candidate_C109_01_cbe0d948`（C109/C110，`auto_resume=true`，6 个 anchor 强制），`waiting_for_slot`/pending

## 1. Gate 结果：六个带符号 delta 全正，但覆盖不过 → ALGORITHM_GATE_FAILED

| 协议 | d_A_inc (2-seed mean) | d_A_last | d_F_last (正=少遗忘) | 覆盖 seed0 / seed1 | 要求 |
|---|---:|---:|---:|---|---:|
| P0 | +1.0538 | +0.2150 | +0.9700 | 6/10, 6/10 | 8/10 |
| P3 | +0.3424 | +0.2050 | +4.7650 | 9/20, 10/20 | 16/20 |

gate reasons（v3_strict 要求 per-seed 覆盖达标）：
- `coverage P0 seed0 6/10 < 8/10 (80%)`
- `coverage P0 seed1 6/10 < 8/10 (80%)`
- `coverage P3 seed0 9/20 < 16/20 (80%)`
- `coverage P3 seed1 10/20 < 16/20 (80%)`

逐 seed 指标（vs B0-H6WEIGHT，正=更好）：

| 协议 | seed | cand A_inc | base A_inc | Δ | cand A_last | base A_last | Δ | cand F_last | base F_last | ΔF |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P0 | 0 | 66.626 | 65.807 | +0.819 | 52.710 | 53.050 | −0.340 | 16.280 | 16.730 | +0.450 |
| P0 | 1 | 67.206 | 65.917 | +1.289 | 53.680 | 52.910 | +0.770 | 14.960 | 16.450 | +1.490 |
| P3 | 0 | 58.239 | 57.798 | +0.441 | 42.990 | 42.720 | +0.270 | 17.380 | 21.640 | +4.260 |
| P3 | 1 | 58.401 | 58.158 | +0.243 | 43.530 | 43.390 | +0.140 | 17.220 | 22.490 | +5.270 |

## 2. 逐任务分解（D = I + R）

定义：`I` = 候选对角线 − 基线对角线（即时获取差）；`D` = 候选终态 − 基线终态；`R = P_C − P_B`，其中 `P = 终态 − 对角线`（对角→终态的相对优势，非 recovery，非官方 F_last）；覆盖计 `D ≥ 0`（平局计入）。

| 协议 | seed | mean I | mean R | mean D | 覆盖 | D<0 任务 |
|---|---:|---:|---:|---:|---:|---|
| P0 | 0 | −0.960 | +0.620 | −0.340 | 6/10 | t3, t7, t8, t9 |
| P0 | 1 | −1.040 | +1.810 | +0.770 | 6/10 | t1, t7, t8, t9 |
| P3 | 0 | −6.920 | +7.190 | +0.270 | 9/20 | t7, t9, t10, t11, t13–t19 |
| P3 | 1 | −7.760 | +7.900 | +0.140 | 10/20 | t5, t7, t10, t11, t13, t14, t16–t19 |

完整逐任务即时/终态准确率表见 `candidates/C101/200ep_full/matrices/taskwise_report.md` 与 `taskwise_decomposition.json`。

## 3. 诊断结论

1. **失败形态从 30ep 的“F_last 走负”变成 200ep 的“三项指标转正但覆盖不足”**：
   - 10ep（seed0）：六项全正，P0/P3 覆盖 8/10、16/20，`STAGE_PASSED`；
   - 30ep（seed0）：P0 d_F_last −0.92、P3 −0.01，P0 覆盖 6/10，`ALGORITHM_GATE_FAILED`；
   - 200ep（seeds 0/1）：六项 2-seed 均值全正（P0 +1.054/+0.215/+0.970；P3 +0.342/+0.205/+4.765），但 P0 覆盖两 seed 均 6/10、P3 覆盖 9/20 与 10/20。
2. **尾部任务稳定是短板，机制是“获取不足”而非“遗忘”**：
   - P0 的 t7/t8/t9 两 seed 均负（均值 D −6.95/−2.15/−3.45），对应 I 均值 −5.85/−5.50/−3.45；t7 的 R 也为负；
   - P3 的 t11–t19 几乎全部 D<0（后段 I 低至 −23.0，seed1 t17），R 虽普遍 +3 到 +17.6（官方 F_last 因此大幅改善 +4.77），仍不足以补回获取缺口；t19 因 R≡0 只能看 I，两 seed 均 −13.8/−15.4。
3. **官方 A_inc 与对角线均值方向相反的解读**：A_inc 是各 stage 对已见任务加权准确率的均值，200ep 上为正（P0 +1.054、P3 +0.342）反映训练过程保持更好；而逐任务对角线的 mean I 在 P0 −1.00、P3 −7.34，说明“刚学完的瞬时获取”普遍偏低。A_last 的 2-seed 均值仅微正（+0.215/+0.205），且 P0 seed0 单 seed 为负（−0.340）。
4. 结论上，PVQ 读出头改造在 200ep 长程下能保住总体指标与遗忘优势，却无法提升跨任务边界处的即时获取覆盖；与 C074/C076/C082 的 10ep→30ep/200ep 衰减模式一致，且现在 P0+P3 两协议覆盖均明确不达标。

## 4. 文件地图（本分支 `evidence/C101-PVQ-200ep`）

- `research/h6_autoresearch/C101_PVQ_200EP_BRAIN_REPORT.md` — 本报告
- `research/h6_autoresearch/candidates/C101/200ep_full/README.md`
- `.../code/`：`C101_code_and_docs.tar.gz`、`C101_scientific_only.patch`、`C101_vs_base_4ec168c2.patch`、`identity.txt`
- `.../matrices/`：`result.json`、`taskwise_decomposition.json`、`taskwise_report.md`
- `.../telemetry/`：`P0/seed0`、`P0/seed1`、`P3/seed0`、`P3/seed1` 全量 diag + 运行时 telemetry；`telemetry_inventory.json` 含 SHA-256 与行数
