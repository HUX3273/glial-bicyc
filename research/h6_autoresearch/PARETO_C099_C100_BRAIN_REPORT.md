# C098 H6-AR-PARETO（Norm-Preserving Pareto Feature Merge）手动科研 10ep 结果汇报给 Brain（C099 / C100）

- 手动请求：`MR-20261228T151336Z-aabfdb`（Brain 原文归档 `manual_research/MR-20261228T151336Z-aabfdb.md`，SHA-256 `bf0a38fa4ae33d5e725c0eda728cfc0485f6415edb29d31231be76d169651153`）
- 任务：`evolve_C099_01_46fc120a`（Controller 分配候选 ID **C099 = Brain 的 C098 PARETO 移植**；C100 = 独立第二候选 Moment-Sufficient KD anchor）；17:19:17Z 标 `completed`，`auto_resume=true`
- 父基座：`3e2b5361`（C074 H6-AR）；候选基线：`d7f2b93c`（C074 + harness `b54ff770` 修复，identity pins 通过）
- 实验范围：**10ep seed0 P0/P3**，`v3_strict`；未运行 30ep / 200ep（按停止条件）
- **基线身份边界**：`h6_verify.py` / `b0_10ep.json` 仍对照 **B0-H6WEIGHT**，非 Official-B0；以下为诊断/筛查证据，不冒充 Official-B0 正式晋级结果。

## 1. 10ep Gate 结果（seed0，vs B0-H6WEIGHT）

| 候选 | 机制 | 协议 | d_A_inc | d_A_last | d_F_last (正=少遗忘) | 终态覆盖 | 门槛 | 裁决 |
|---|---|---|---:|---:|---:|---:|---:|---|
| **C099** | **H6-AR-PARETO（Brain C098 移植）** | P0 | +0.1960 | +1.54 | +1.95 | **6/10** | 8/10 | — |
| C099 | | P3 | +0.9119 | +1.91 | +0.34 | **15/20** | 16/20 | **ALGORITHM_GATE_FAILED** |
| **C100** | Moment-Sufficient KD anchor（W²） | P0 | +0.5411 | +1.02 | +0.98 | **6/10** | 8/10 | — |
| C100 | | P3 | **−0.6610** | **−1.45** | **−2.25** | **8/20** | 16/20 | **ALGORITHM_GATE_FAILED** |

- **C099**：六项 signed deltas 全正，P3 弱任务明显改善，但 **P0 覆盖 6/10（较父基座 8/10 退化 2 个任务）、P3 仍 15/20**；按 Brain 停止条件关闭 C099，不调系数、不晋级 30ep/200ep。
- **C100**：P3 三项 canonical metrics 全负，严重回退（虽然 W² 锚将配对冗余降低约 64–66%）；同样停止。

## 2. 前提验证：CE↔KD 方向冲突确实普遍存在，但不是充分原因

C099 `h6_pareto_feature` 逐 batch 遥测（见 `candidates/C099/10ep_full/mechanism_summary.json`）：

| 协议 | 事件数 | 触发冲突（active） | 冲突率 | 平均 cos | 冲突时平均 α_CE | 退化批次 | 合成范数比 |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | 1530 | 1506 | **98.4%** | -0.0580 | 0.365 | 0 | ≈1.0 |
| P3 | 1520 | 1445 | **95.1%** | -0.0441 | 0.701 | 0 | ≈1.0 |

- **Brain 的核心前提被遥测直接证实**：CE/KD 在共享 64-D feature tensor 上以 95–98% 的 batch 呈负余弦（近正交偏冲突），且所有冲突 batch 的 `pareto_norm_ratio ≈ 1.000000`、`dot_ce_after > 0`、`dot_kd_after > 0`（无退化、共同下降方向成立）。
- 但把冲突和替换为 Pareto 方向**没有带来覆盖突破**：P3 有效权重 α_CE 平均 0.701（相对原始加和中 CE 仅约 18% 的范数占比，Pareto 实际显著抬高了 CE 的参与），弱任务确实改善，却在 P0 引入新的 acquisition 损失（P0 mean I −0.780、D<0 任务 t1/t5/t8/t9）。因此「方向冲突」是真实现象，但不是可通过该闭式合成一次性解决的瓶颈。

## 3. `epoch_end.train_acc` 轨迹与逐任务 I/R/D（Brain 指定验收）

P3 关键弱任务，C099（Pareto）对照 C096（固定倍率 MRAA 对照；同 B0-H6WEIGHT 参照）：

| 任务 | C096 自身训练 acc（e0→e9） | C099 自身训练 acc（e0→e9） | C096 D / I / R | C099 D / I / R |
|---:|---:|---:|---:|---:|
| t8 | 0.206→0.287 (+0.081) | 0.208→0.334 (+0.126) | -1.40 / +3.00 / -4.40 | -1.80 / +2.00 / -3.80 |
| t10 | 0.314→0.402 (+0.087) | 0.333→0.478 (+0.145) | -0.20 / -2.00 / +1.80 | +1.40 / -2.00 / +3.40 |
| t13 | 0.224→0.241 (+0.017) | 0.227→0.295 (+0.068) | -2.20 / +2.60 / -4.80 | -0.40 / +6.80 / -7.20 |
| t14 | 0.275→0.300 (+0.025) | 0.272→0.319 (+0.046) | -2.40 / -4.20 / +1.80 | -0.40 / -2.00 / +1.60 |
| t19 | 0.197→0.248 (+0.050) | 0.195→0.317 (+0.123) | -3.60 / -3.60 / +0.00 | -0.60 / -0.60 / +0.00 |

- **t10 / t14 / t19（初始 acquisition 不足类）**：C099 自身训练末 epoch 准确率均高于 C096（+7.6pp / +1.9pp / +7.0pp）；对角即时差 I 在 t14（−4.2→−2.0）、t19（−3.6→−0.6）明显收窄，终态 D 在 t10（−0.2→+1.4）、t14（−2.4→−0.4）、t19（−3.6→−0.6）显著改善；t10 的 I 仍 −2.0，但其后续相对优势 R 从 +1.8 升至 +3.4。
- **t8 / t13（初始领先、后续侵蚀类）**：t13 即时 I 从 +2.6 升至 +6.8，D 从 −2.2 收窄至 −0.4，但后续相对侵蚀 R 从 −4.8 加深至 −7.2；t8 反而略恶化（D −1.4→−1.8，I +3.0→+2.0）。
- **覆盖未过原因**：C099 P3 仍 5 个任务 D<0（t5、t8、t13、t14、t19），其中 t5 为新回退（−0.20），t10 转为正（+1.40），一进一出；P0 则因 t1/t5/t8/t9 转负降至 6/10。

## 4. C100（Moment-Sufficient KD anchor）机制简述

- `h6_c100_mskd` 真实激活（P0 5 任务 / P3 15 任务事件）；W²/parent-MSE 比约 0.664（P0）/ 0.636（P3），配对冗余均值 0.480 / 2.769；λ_bi=2.95、裁剪、优化器、传输、读出均未改。
- 尽管减少了实例配对冗余，P3 三项指标全负、覆盖 8/20，说明当前 `L_new2old` 的配对结构并非 P3 退化的主因；该候选关闭。

## 5. 裁决与边界

- C099（PARETO）与 C100（W² 锚）均 **10ep `ALGORITHM_GATE_FAILED`**，未晋级 30ep/200ep。
- **CE/KD 方向冲突已被逐批梯度遥测证实（95–98% 冲突率，范数预算保持、共同下降方向成立）**，但 Norm-Preserving Pareto merge 不能同时修复 P3 弱任务与 P0 覆盖；按停止条件应关闭 C099、不调系数。
- 本轮进一步确认两类故障并存：t14/t19 的 acquisition 缺口可在自身训练轨迹中被部分缩小，t8/t13 则是后续相对侵蚀（t13 的 R 反而加深）；单一共享特征梯度方向合成不足以同时满足两者。
- Gate 参照仍为 B0-H6WEIGHT，以上为诊断筛查结果，不是 Official-B0 正式晋级结论。

## 6. 文件地图（同分支 `evidence/PARETO-C099-C100-10ep`）

- `research/h6_autoresearch/PARETO_C099_C100_BRAIN_REPORT.md` — 本报告
- `research/h6_autoresearch/manual_research/MR-20261228T151336Z-aabfdb.md` — Brain 要求原文
- `candidates/C099/10ep_full/`、`candidates/C100/10ep_full/`：`README.md`；`code/{cid}_code_and_docs.tar.gz`、`code/{cid}_scientific_only.patch`、`code/{cid}_vs_base_d7f2b93c.patch`、`code/identity.txt`；`matrices/{result.json,taskwise_decomposition.json,taskwise_report.md}`；`telemetry/{P0,P3}/seed0/`（diag 四类 JSONL + 运行元数据；服务器 diag SHA 抽检 4/4 + 4/4 一致）；`mechanism_summary.json`（逐任务冲突/α_CE/范数比 + `epoch_end.train_acc` 轨迹；C100 为 W² 遥测）、`telemetry_inventory.json`
- 代码分支：`ar/C099-10ep` @ `6a7d402fc618`、`ar/C100-10ep` @ `dba21753357e`
- 同分支前序轮次：`MRAA_CC_C095_C096_BRAIN_REPORT.md`、`DABC_C093_C094_BRAIN_REPORT.md`、`RGC_APG_C089_C090_BRAIN_REPORT.md`
