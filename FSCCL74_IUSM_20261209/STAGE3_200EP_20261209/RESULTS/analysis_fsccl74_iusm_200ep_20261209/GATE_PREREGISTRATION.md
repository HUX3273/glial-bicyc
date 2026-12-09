# FSCCL-74 Stage 3 · 200ep 预注册裁决文件

**锁定时间：** 2026-12-09 15:20（UTC+8），六个正式 run 已经启动、尚无任何 200ep `summary.json` / `acc_tag` 完成结果时写入。  
**范围：** H6-RESET / H6-IUSM × seeds 0/1/2，10 tasks × 200 epochs，CIFAR-100 B0-Inc10，strict exemplar-free，official `acc_tag`。  
**原则：** 本文件只锁定裁决口径，不预判结果；Gate A 与 Gate B 必须分开报告，互不覆盖。

## 1. 实验身份

| 项 | 值 |
|---|---|
| Code commit | `e7b2946509eefe699e0246096dbd840a49a40476` |
| Branch | `fsccl74-iusm-30ep` |
| Base config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| RESET config hash | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` |
| IUSM config hash | `b5aa234e6b051474e2efc50797964a34142aad946645e7934e979e13556675db` |
| Run root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep` |
| Formal seeds | 0, 1, 2 |
| Formal arms | H6-RESET, H6-IUSM |
| Formal runs | 6 |
| IUSM implementation | reuses the 30ep-tested 62 backbone momentum buffers; no code/config change |
| IUSM s2 exception | formal run tag is `fsccl74_200ep_rerun2` after an isolated launch failure; same commit/config/arm/seed, documented in `RUN_PROVENANCE.md` |

## 2. 参考基线

### 2.1 官方 BiCyC B0 200ep

采用服务器归档 `runs_fsccl61/stage1c/official5_paired_baseline.json`，不重跑：

- 5 seeds：0/1/2/3/4
- A_last `52.0660`、A_inc `66.8540`、Forget `16.4311`
- protocol `official5_200ep_full_budget_cifar100_icarl`
- official `bicyc.eval()`, train-val, `nepochs=200`
- 代码 commit `989ebd3a969c9f5d9394de8e67151cc3b4d04f82`
- 上游官方 commit `73c9717621cfdb9d47d2a07b74809b1c2156a046`

**协议边界：** 官方 B0 使用官方代码和官方超参（`lambda-bi=5.0`, `lambda-cycle=2.0`, `lr=0.1`, `lr-backbone=0.01`），H6_eff 使用 `lambda-bi=2.95` 且含 glia/LEBT 结构。`strict_same_hyperparameters=false`。因此 Gate A 只能报告“同数据/同任务/同 epoch/同官方读出口径下的观测性 benchmark 差异”，不能把差值归因于 IUSM。

**种子边界：** 官方有 5 seeds，本轮候选 3 seeds；主比较使用官方 5-seed 均值，另列官方 seeds 0/1/2 子集作为同 seed 参考。不得声称严格五 seed 配对。

**数值冲突：** 任务书 §1.2 写官方 A_inc `64.464`，§8 写 `66.854`；服务器归档权威值是 `66.854`，本预注册采用 `66.854`，最终报告标注该内部矛盾。

### 2.2 历史 H6 200ep

采用 `runs_autoresearch/gate_h6_200ep_s{0,1,2}` 的官方 `acc_tag` 重新计算：

- A_last `53.3067`、A_inc `67.9867`、Forget `14.6800`、cur9 `63.8000`
- 任务书舍入值 `53.310 / 67.990 / 14.690`；正式报告同时列出精确复算值，差值约 `0.0033` 属舍入/版本差异
- `results/autoresearch/gate_h6_200ep_s*.json` 的 A_inc/Forget 与 `acc_tag` 重算不一致；Gate B 以官方 `acc_tag` 矩阵为准，原始 JSON 保留为口径差异审计对象

## 3. Gate A：H6_eff/IUSM 整体相对官方 B0

**裁决对象：** H6_eff/IUSM 这一整套配置，不是 IUSM 的机制增量。

| 条件 | 口径 |
|---|---|
| A_last | H6-IUSM 三 seed 均值 > 官方 B0 五 seed 均值 |
| A_inc | H6-IUSM 三 seed 均值 > 官方 B0 五 seed 均值 |
| Forget | H6-IUSM 三 seed 均值 ≤ 官方 B0 五 seed 均值 + 0.1（平手容差） |
| cur9 | 仅报告，不作为 Gate A 的硬条件 |

**状态枚举：**

- `BENCHMARK_ADVANTAGE`：A_last、A_inc 同时为正，且 Forget 在容差内；
- `BENCHMARK_REGRESSION`：A_last、A_inc 同时为负；
- `BENCHMARK_NOT_ESTABLISHED`：其余混合情形，或官方参考缺失；
- 另外单独报告 H6-RESET 相对官方 B0 的状态，用于区分“整套配置优势”与“IUSM 机制贡献”。

## 4. Gate B：IUSM 相对 H6-RESET 的独立增量

**裁决对象：** 同 seed、同 commit、同配置族下的配对机制验证。

| # | 预注册条件 | 通过定义 |
|---:|---|---|
| 1 | A_last 三 seed 均值提高 | IUSM mean − RESET mean > 0 |
| 2 | A_inc 三 seed 均值提高 | IUSM mean − RESET mean > 0 |
| 3 | Forget 不恶化 | IUSM mean − RESET mean ≤ 0 |
| 4 | 至少 2/3 seed 的 A_last 提高 | paired positive seeds ≥ 2 |
| 5 | 无明显局部任务灾难 | 10 个 task 的 final 配对差最小值 ≥ −1.0 pt |
| 6 | 身份与状态生命周期有效 | 单 commit、配置 hash 一致、IUSM 10 saves/9 restores、checksum 一致、RESET 无状态恢复 |

**状态枚举：**

- `PASS_200EP`：6 项全部通过；
- `NO-GO_200EP`：身份/状态有效，但至少一项核心条件失败；
- `INVALID_RUN`：缺 run、身份不一致、配置不一致，或 IUSM 生命周期审计失败；此时不得用性能数值作出 GO/NO-GO。

**额外报告（不作为 Gate B 硬条件）：** cur9、逐 seed per-task final matrix、A_last/A_inc 的 seed 标准差、历史 H6 200ep 差值。

## 5. 禁止事项

- 不因 Gate A 为正而把 Gate B 改判为 PASS；
- 不因 Gate B 为 NO-GO 而否定 Gate A 的 benchmark 观测；
- 不把 H6_eff 整体优势归因于 IUSM；
- 不启动 200ep 之外的额外机制、不调参、不扩展状态传递范围；
- 不覆盖 10ep / 30ep 证据。

## 6. 预期交付

6-run 完整结果、官方指标汇总、逐 seed 配对差值、逐任务最终准确率矩阵、optimizer state 生命周期审计、checksum 与配置身份审计、Gate A/B 分开裁决、PASS/NO-GO 结论；结果另建 GitHub evidence PR，不改写 #25/#26/#27/#28 的历史证据。
