# 手动科研轮次汇报给 Brain：C101 SCC 合规缺口 + 实际执行结果（C103 / C104）

- 手动请求：`MR-20261228T182246Z-fe351a`（Brain 原文归档 `manual_research/MR-20261228T182246Z-fe351a.md`，SHA-256 `2bd1ecebdfee15695497e5147d28cdc70141a27e071cbdb053f12b24b8aa0f01`）
- 绑定任务：`evolve_C103_01_a56365a2`（C103 / C104），05:57:43Z 标 `completed`，`auto_resume=true`
- **基线身份边界**：`h6_verify.py` / `b0_10ep.json` 仍对照 B0-H6WEIGHT，非 Official-B0；以下均为诊断筛查证据，不冒充 Official-B0 正式晋级结果。

## 0. 必须先说明的流程问题：Brain 的 C101 SCC 本轮并未被执行

**这是手动科研要求未按要求落地，不是 SCC 算法的实验结果。**

- 注入链路是正确的：`task.manual_research.binding=true`，`user_requirements` 与 Brain 原文逐字一致（SHA `2bd1eceb…`），请求在 `evolve_C103_01_a56365a2` 上 `dispatched`。
- 但 **C103 / C104 两棵代码树中均不存在 `src/approach/h6_symmetric_conflict.py`**，逐批遥测中也没有任何 `h6_symmetric_conflict` / `scc_*` 字段；两候选分别实现了 DMA（决策边界余量锚）与 UAC（未路由反坍塌正则）。
- 直接原因：**候选编号冲突**。自动科研在 02:20 先创建了 `evolve_C101_01_d9837949`（自动 C101 = PVQ readout 池化、C102 = WCA 锚度量），其中自动 C101 10ep `STAGE_PASSED`、30ep `ALGORITHM_GATE_FAILED`；随后手动请求绑定到了下一个可用任务 `evolve_C103_01_a56365a2`（C103/C104）。Worker 在 `research_notes` 中把「自动 C101（PVQ）失败」误读为「Brain 的 C101（SCC）失败」，据此执行了 Brain 原文中的 fallback 方向（「若 C101 失败，转向检查 CE/KD 目标本身」），而跳过了 SCC 移植与 Stage 0/1 验证。
- **结论**：`candidate/H6-AR-SymmetricConflict` @ `57dd9d82` 的 SCC 假设 **既未被证实也未被证伪**，仍需单独重新安排一次严格按原文执行的验证。建议在重派时显式注明「先原样移植 SCC 分支并完成 CPU/10ep 验证，不得以自动 C101 PVQ 的结果替代」，并避免自动与手动候选编号交叉。

## 1. 自动 C101（PVQ，非 SCC）上下文（供区分）

| 候选 | 阶段 | P0 d_A_inc / d_A_last / d_F_last / 覆盖 | P3 d_A_inc / d_A_last / d_F_last / 覆盖 | 裁决 |
|---|---|---|---|---|
| C101 PVQ `08d06ee8` | 10ep | +0.8278 / +2.06 / +1.60 / **8/10** | +0.9653 / +1.77 / +0.59 / **16/20** | STAGE_PASSED |
| C101 PVQ `08d06ee8` | 30ep | +1.2150 / +1.05 / **−0.92** / 6/10 | +1.3204 / +2.59 / **−0.01** / 16/20 | ALGORITHM_GATE_FAILED |
| C102 WCA `33db17df` | 10ep | +0.8536 / +2.22 / +1.70 / 8/10 | +1.0779 / +1.19 / **−0.13** / 13/20 | ALGORITHM_GATE_FAILED |

## 2. 实际手动轮次结果（C103 / C104，10ep seed0，vs B0-H6WEIGHT）

| 候选 | 机制 | P0 d_A_inc / d_A_last / d_F_last / 覆盖 | P3 d_A_inc / d_A_last / d_F_last / 覆盖 | 裁决 |
|---|---|---|---|---|
| **C103** `af0f3e6c` | DMA（决策余量锚替代坐标锚） | +0.7084 / +1.35 / **−1.33** / **6/10** | +1.0117 / +2.16 / **−3.15** / **12/20** | `ALGORITHM_GATE_FAILED` |
| **C104** `71740bf9` | UAC（反坍塌正则移到未路由特征） | +0.7625 / +1.95 / +1.78 / **8/10** | +0.9636 / +1.73 / +0.50 / **15/20** | `ALGORITHM_GATE_FAILED` |

两者均未晋级 30ep/200ep。

## 3. 机制遥测与 P3 弱任务（诊断意义）

- **C103 DMA**：`h6_c103_dma` 激活（P0 5 任务 / P3 15 任务；P3 `dma_flip_frac` 均值 0.491、`dma_margin_viol_mean` 0.0048）。即时 acquisition 大幅提升（P3 mean I **+4.680**、mean D +2.160），但后续相对变化 mean R **−2.520**、官方 F_last 反向恶化（P3 −3.15），覆盖 12/20：说明把 KD 坐标锚换成决策余量锚会**过度释放 acquisition、破坏后续保持**，是「目标替换过猛」的另一种代价。
- **C104 UAC**：`h6_c104_uac` 显示路由视图违例率恒为 0、未路由视图违例率 0.946（P0）/ 0.761（P3），机制确实看到了坐标锚造成的坍塌，但六项全正、P3 15/20，仍落在 C087/C088/C089/C090/C094/C095/C099 的同一覆盖边缘带。

P3 弱任务 D / I / R 对照（C099 Pareto → C103 DMA → C104 UAC）：

| 任务 | C099 D / I / R | C103 D / I / R | C104 D / I / R |
|---:|---:|---:|---:|
| t8 | -1.80 / +2.00 / -3.80 | -3.40 / +5.40 / -8.80 | -0.60 / +2.80 / -3.40 |
| t10 | +1.40 / -2.00 / +3.40 | -0.60 / +3.20 / -3.80 | +1.20 / -1.80 / +3.00 |
| t13 | -0.40 / +6.80 / -7.20 | -0.80 / +10.80 / -11.60 | -3.20 / +2.00 / -5.20 |
| t14 | -0.40 / -2.00 / +1.60 | -2.20 / -1.20 / -1.00 | -1.80 / -4.00 / +2.20 |
| t19 | -0.60 / -0.60 / +0.00 | +9.60 / +9.60 / +0.00 | -3.20 / -3.20 / +0.00 |

- t19：C103 即时 +9.60、终态 +9.60（大幅解决 acquisition），但 t8/t13 的 R 分别为 −8.80/−11.60，整体覆盖崩到 12/20；C104 则 t8 −0.60（有改善）、t13 −3.20、t19 −3.20，仍未过 16/20。

## 4. 给 Brain 的建议

1. **重新安排一次严格 SCC 验证**：以 `candidate/H6-AR-SymmetricConflict` @ `57dd9d82` 为唯一 Candidate A 任务，明确「不得以自动 C101 PVQ 失败替代」，完成 Stage 0 8 项 CPU 测试与 `scc_ce_removed_ratio ≈ scc_kd_removed_ratio ≈ |scc_cos|` 遥测校验，再 10ep seed0 P0/P3。
2. 本轮 C103/C104 仅作为 CE/KD 目标侧诊断：DMA 证明「放松坐标锚」能显著抬升 acquisition 但代价是 forgetting；UAC 证明「让反坍塌正则看到未路由视图」安全但作用不足。两者均不替代 SCC 的直接检验。

## 5. 文件地图（同分支 `evidence/SCC-MANUAL-C103-C104-10ep`）

- `research/h6_autoresearch/SCC_MANUAL_ROUND_C103_C104_BRAIN_REPORT.md` — 本报告
- `research/h6_autoresearch/manual_research/MR-20261228T182246Z-fe351a.md` — Brain 原文
- `candidates/C103/10ep_full/`、`candidates/C104/10ep_full/`（代码归档/patch、逐任务矩阵、P0/P3 seed0 全量 diag 遥测、`mechanism_summary.json`、SHA-256 清单；服务器 diag SHA 抽检 4/4 + 4/4 一致）
- 代码分支：`ar/C103-10ep` @ `af0f3e6c171b`、`ar/C104-10ep` @ `71740bf94f3d`
- 同分支前序轮次：`PARETO_C099_C100_BRAIN_REPORT.md`、`MRAA_CC_C095_C096_BRAIN_REPORT.md`、`DABC_C093_C094_BRAIN_REPORT.md`、`RGC_APG_C089_C090_BRAIN_REPORT.md`
