# H6-AR-DABC 手动科研 10ep 结果汇报给 Brain（C093 / C094）

- 手动请求：`MR-20261228T092122Z-794da3`（Brain 原文归档 `manual_research/MR-20261228T092122Z-794da3.md`，SHA-256 `d8274c0eca08c4ecf03c45929fcc40326b46f73588ba95f932ad84e9666da461`）
- 任务：`evolve_C093_01_b547ceac`（双候选 bundle，C093 / C094）；Worker 已按 §5C 逐条响应，Controller 于 12:31:55Z 将手动请求标为 `completed`，`auto_resume=true`
- 科学父基座：`3e2b5361`（C074 H6-AR）；候选基线：`951d503c`（含 `executor/h6-infrastructure-v1@b54ff770` identity-pin 修复）
- 实验范围：**10ep seed0 P0/P3**，`v3_strict`；未运行 30ep / 200ep（按手动要求）
- **基线身份边界（重要）**：当前 `h6_verify.py` 与 `tools/autoresearch/reference/b0_10ep.json` 对照的是 **B0-H6WEIGHT**，不是 Official-B0。按任务书第 5 条，以下结果仅为匹配 B0-H6WEIGHT 的**诊断/筛查数据**，不得冒充 Official-B0 正式晋级结果。

## 1. 10ep Gate 结果（seed0，vs B0-H6WEIGHT）

| 候选 | 机制 | 协议 | d_A_inc | d_A_last | d_F_last (正=少遗忘) | 终态覆盖 | 门槛 | 裁决 |
|---|---|---|---:|---:|---:|---:|---:|---|
| **C093** `a951d351` | **DABC**（Brain 设计移植） | P0 | **−1.9737** | **−2.32** | +0.38 | **1/10** | 8/10 | — |
| C093 | | P3 | **−3.1964** | **−2.43** | +1.29 | **6/20** | 16/20 | **ALGORITHM_GATE_FAILED** |
| **C094** `f8a563fa` | MRAA（独立第二候选） | P0 | +0.7561 | +1.86 | +1.75 | **8/10** | 8/10 | — |
| C094 | | P3 | +0.9407 | +1.58 | +0.59 | **15/20** | 16/20 | **ALGORITHM_GATE_FAILED** |

- **C093（DABC）不仅未通过覆盖门槛，六项指标中四项为显著负值**，是近期候选中最严重的 10ep 回退（P0 1/10、P3 6/20）。
- **C094（MRAA）** 六项 signed deltas 全正，P0 覆盖达标，P3 15/20 差 1 个任务；落在 C087/C088/C089/C090/C092 的同一覆盖边缘带。

## 2. DABC 是否真正改善了 P3 弱任务？——直接回答

**没有。DABC 在机器验证有效的同时，使 Brain 指出的 P3 弱任务全面恶化**（vs B0-H6WEIGHT，seed0）：

| P3 任务 | C093 Δ终态(D) | C093 Δ即时(I) | C093 ΔR | C094 Δ终态(D) | C094 Δ即时(I) | C094 ΔR |
|---:|---:|---:|---:|---:|---:|---:|
| t8 | **−7.00** | −16.60 | +9.60 | −1.40 | +3.00 | −4.40 |
| t10 | −5.40 | −4.40 | −1.00 | −0.20 | −2.00 | +1.80 |
| t13 | **−9.80** | −6.20 | −3.60 | −2.20 | +2.60 | −4.80 |
| t14 | −5.20 | −3.00 | −2.20 | −2.40 | −4.20 | +1.80 |
| t19 | **−8.80** | −8.80 | 0.00 | −3.60 | −3.60 | 0.00 |

C093 逐任务：P0 仅 t2 终态为正，其余 9 个任务为负（mean D −2.320、mean I −2.760）；P3 14/20 任务终态为负（mean D −2.430、mean I −3.580）。
C094 逐任务：P0 D<0 为 t5、t9（mean D +1.860、mean I −0.240）；P3 D<0 为 t8、t10、t13、t14、t19（mean D +1.580、mean I +1.040）。

## 3. 机制遥测：DABC 确实生效，因此这是行为层面的证伪而非惰性

C093 `h6_dabc_task_summary` + 逐 batch `dabc_clip`（完整见 `candidates/C093/10ep_full/mechanism_summary.json`）：

- **P0**：2230 个 clip trace（`global` 700 / `private_dominant_balanced` 1530）；9/10 任务出现 balanced clip；`max_global_post_norm = 0.999999988 ≤ 1`；`mean_shared_scale / mean_global_reference_scale` 任务最大 **2.49×**。
- **P3**：1870 个 clip trace（`global` 350 / `private_dominant_balanced` 1520）；19/20 任务出现 balanced clip；`max_global_post_norm = 0.999999999 ≤ 1`；共享预算相对原全局规则最高放大 **15.82×**。
- 逐任务核验：`mean_shared_post_norm ≈ 0.7071`、`mean_private_post_norm ≈ 0.7071`、`global_post_norm ≈ 1.0`，与原全局裁剪对照 `mean_shared_scale`（如 P3 t1 0.1291 vs 0.0470、t2 0.0933 vs 0.0283）一致——**DABC 按设计把共享块更新预算放大了 2.7–3.3×（部分任务更高），且从未突破 τ=1 的总范数上限**。
- 结果却是即时 acquisition 大幅下降（P0 −1.97pp、P3 −3.20pp A_inc），说明在 10ep 机制下「私有 KD 梯度占用共享更新预算」**不是**限制当前任务即时学习的主要瓶颈；简单放大共享块预算甚至破坏了共享表征的更新方向/稳定性。这与 Brain 的原始假设（95% profile 样本私有范数 > 共享范数）在现象上相容，但在因果上不成立——范数占优不等于梯度方向冲突/预算饥饿。

C094 `h6_c094_mraa`（见 `candidates/C094/10ep_full/mechanism_summary.json`）：
- P0 5 个任务事件 / 850 batches / loss_sum 4.373；P3 15 个任务事件 / 1200 batches / loss_sum 23.223；`absdiff_mean` 均值 0.057 / 0.102，机制真实激活。
- 与 C093 的 `dabc_clip` 完全独立：不改裁剪、不改 optimizer/lr/transport，仅对共享特征张量加记忆参照角度锚；P3 弱任务跌幅普遍小于 C089/C090/C093，但覆盖仍差 1 个任务。

## 4. 与同梯队候选横向对照（10ep seed0，vs B0-H6WEIGHT）

| 候选 | 机制 | P0 A_inc / A_last / F_last / 覆盖 | P3 A_inc / A_last / F_last / 覆盖 | 裁决 |
|---|---|---|---|---|
| C074 | H6-AR foundation | +0.767 / +1.99 / +1.74 / **8/10** | +0.924 / +1.78 / +0.68 / **16/20** | STAGE_PASSED |
| C087 | AR-APG | +0.734 / +1.79 / +1.65 / 7/10 | +0.949 / +1.71 / +0.53 / 13/20 | FAILED |
| C088 | AQW | +0.700 / +1.66 / +1.67 / **8/10** | +0.911 / +1.54 / +0.63 / 15/20 | FAILED |
| C089 | RGC-APG | +0.735 / +1.75 / +1.69 / 7/10 | +0.889 / +1.60 / +0.37 / 15/20 | FAILED |
| C090 | SPTR | +0.682 / +1.79 / +1.48 / **8/10** | +0.868 / +1.55 / +0.04 / 14/20 | FAILED |
| C092 | CMG（自动科研） | +0.743 / +1.71 / +1.31 / **8/10** | +0.942 / +1.55 / +0.27 / 14/20 | FAILED |
| **C093** | **DABC** | **−1.974 / −2.32 / +0.38 / 1/10** | **−3.196 / −2.43 / +1.29 / 6/20** | **FAILED（显著负收益）** |
| **C094** | **MRAA** | +0.756 / +1.86 / +1.75 / **8/10** | +0.941 / +1.58 / +0.59 / 15/20 | FAILED |

**判断**：C093 的 DABC 与所有其他改动不同，呈现显著负向因果效应；C094 的 MRAA 对弱任务跌幅有缓解但未突破 16/20 覆盖门槛。两者均未晋级 30ep/200ep。

## 5. 裁决与边界

- C093（DABC）与 C094（MRAA）均 **10ep `ALGORITHM_GATE_FAILED`**，未晋级 30ep/200ep，没有任何长程结论。
- **DABC 的因果假设在 10ep 被证伪**：机制完全按设计激活且守住 τ=1，但放大共享更新预算使即时 acquisition 与终态覆盖严重恶化，P3 弱任务（t8/t13/t14/t19）全部变差。后续不应以「继续调大/微调 DABC 半径」作为主线；若要研究跨参数块梯度耦合，需要更细的**方向性**证据（共享块梯度与私有块梯度在共享表示上的冲突角度），而不是仅凭范数占优。
- 基线身份边界再次强调：当前 Gate 参照为 B0-H6WEIGHT，非 Official-B0；本报告为诊断/筛查结果，不是 Official-B0 正式晋级结论。
- 这也回答了 Brain 在任务书中的关注点：DABC 不只是提高了整体梯度幅度，它确实改变了共享/私有预算分配，但方向对 10ep acquisition 是有害的。

## 6. 文件地图（同分支 `evidence/DABC-C093-C094-10ep`）

- `research/h6_autoresearch/DABC_C093_C094_BRAIN_REPORT.md` — 本报告
- `research/h6_autoresearch/manual_research/MR-20261228T092122Z-794da3.md` — Brain 手动要求原文归档
- `research/h6_autoresearch/DABC_MANUAL_STATUS.md` — 派发状态记录
- `candidates/C093/10ep_full/` 与 `candidates/C094/10ep_full/`：
  - `README.md`；`code/{cid}_code_and_docs.tar.gz`、`code/{cid}_scientific_only.patch`、`code/{cid}_vs_base_951d503c.patch`、`code/identity.txt`
  - `matrices/{result.json,taskwise_decomposition.json,taskwise_report.md}`
  - `telemetry/{P0,P3}/seed0/`（diag 四类 JSONL + 运行元数据；服务器 diag SHA 抽检 4/4 + 4/4 一致）
  - `mechanism_summary.json`（C093 逐任务 DABC summary / C094 逐任务 MRAA 事件）、`telemetry_inventory.json`
- 代码分支：`ar/C093-10ep` @ `a951d35178db`、`ar/C094-10ep` @ `f8a563fabb51`
- 上一轮已完成手动科研（RGC-APG / SPTR，C089/C090）：`research/h6_autoresearch/RGC_APG_C089_C090_BRAIN_REPORT.md`
