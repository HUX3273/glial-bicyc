# FSCCL-74 Stage 2 · IUSM 30ep 配对验证

**裁决：`IUSM_INCREMENTAL_GATE = NO-GO_30EP`；独立结论 `BENCHMARK_REFERENCE_ADVANTAGE`（H6_eff/IUSM 整体相对官方 B0，观测性对照）。** 30ep 未复现 10ep 的弱阳性；按预注册规则停止 IUSM 当前实现，不做参数扫描。200ep 已由 Brain 单独授权，保留 H6-RESET 配对臂；授权 200ep 不等于把本条 IUSM Gate 改判为 PASS。

## 1. 核心结论

| 指标（official `acc_tag`） | H6-RESET | H6-IUSM | IUSM − RESET | 30ep 门槛 | 结果 |
|---|---:|---:|---:|---|---|
| A_last ↑ | 34.5033 | 34.5033 | **+0.0000** | 三 seed 均值必须提高 | **FAIL（持平）** |
| A_inc ↑ | 43.2467 | 43.3500 | **+0.1033** | 三 seed 均值必须提高 | PASS |
| Forget ↓ | 8.7433 | 8.8467 | **+0.1033（更差）** | 不得恶化 | **FAIL** |
| A_last paired seeds | — | — | s0 −0.18；s1 −0.14；s2 +0.32 | 至少 2/3 seed 提高 | **FAIL（1/3）** |
| 逐任务 final delta | — | — | 范围 −0.3667 ～ +0.4000 | 不得有明显局部灾难 | PASS（无 >1 pt 退化） |

5 项预注册门槛中 3 项失败：A_last 均值持平、Forget 变差、仅 1/3 seed 的 A_last 提高。A_inc 的 +0.1033 是唯一正向均值，但不足以改变裁决。

**这不是“混合结果”，而是明确 NO-GO。** 10ep 的 A_last +0.397、A_inc +0.210、Forget −0.187 没有在 30ep 延续；30ep 的 A_last 均值与 H6-RESET 完全相同，Forget 反而高 0.1033。最保守的解释是：10ep 的收益更可能来自短期优化惯性或筛选噪声，而不是可持续的跨任务功能记忆；仅凭 3 seeds 不能确定唯一原因。

作为官方参考，IUSM 仍高于官方 BiCyc B0 30ep：A_last +1.0433、A_inc +1.05，Forget 仅 +0.0067（基本持平）。这表示 H6_eff/IUSM 这一整套配置在本轮对照中表现高于官方 B0，但 IUSM 没有超过 H6-RESET，因此不能改变本轮相对于 H6 的 NO-GO；也不能把对官方 B0 的差值归因于 IUSM 的机制增益。

### 1.1 裁决对象拆分

| 裁决对象 | FSCCL-74 30ep 结果 | 解释 |
|---|---|---|
| IUSM 相对 H6-RESET 的独立增量 | `IUSM_INCREMENTAL_GATE = NO-GO_30EP` | A_last 均值持平、Forget 恶化、仅 1/3 seed 的 A_last 提高；机制 Gate 失败 |
| H6_eff/IUSM 整体相对官方 BiCyc B0 的 benchmark 表现 | `BENCHMARK_REFERENCE = BENCHMARK_REFERENCE_ADVANTAGE` | A_last +1.0433、A_inc +1.0500、Forget +0.0067；观测性优势成立，但 `strict_same_hyperparameters=false` |
| H6_eff 整体配置的长期表现 | `H6_EFF_LONG_TERM = PENDING_200EP` | 200ep 已授权；200ep 必须保留 RESET 配对臂，不能预判 GO |

这三项结论不矛盾。**不能把 H6_eff 整体高于官方 B0 的差值记在 IUSM 机制头上，也不能因为 IUSM Gate 失败就否定整套配置的 benchmark 进展。** 正式的机器可读拆分写入 `RESULTS/analysis_fsccl74_iusm_30ep_20261209/GATE.json` 的 `verdicts` 和 `benchmark_reference` 字段。

## 2. 六 run 正式结果

所有 run 均为 `COMPLETED`，commit `e7b2946509eefe699e0246096dbd840a49a40476`，stage `30ep`，10 tasks × 30 epochs，官方 CIFAR-100 B0-Inc10、strict exemplar-free、official `acc_tag`。

| Seed | Arm | A_last | A_inc | Forget |
|---|---:|---:|---:|---:|
| 0 | H6-RESET | 34.30 | 42.87 | 8.57 |
| 0 | H6-IUSM | 34.12 | 43.03 | 8.91 |
| 1 | H6-RESET | 35.04 | 44.12 | 9.08 |
| 1 | H6-IUSM | 34.90 | 44.09 | 9.19 |
| 2 | H6-RESET | 34.17 | 42.75 | 8.58 |
| 2 | H6-IUSM | 34.49 | 42.93 | 8.44 |

三 seed 均值：

| Arm | A_last | A_inc | Forget |
|---|---:|---:|---:|
| H6-RESET | 34.5033 | 43.2467 | 8.7433 |
| H6-IUSM | 34.5033 | 43.3500 | 8.8467 |
| Δ（IUSM − RESET） | **+0.0000** | **+0.1033** | **+0.1033（更差）** |

A_last 均值在数值上精确持平：未四舍五入的差值为 −7.1×10⁻¹⁵，按 0.0000 报告；门槛使用严格“高于”，因此不通过。IUSM 的 seed 间标准差略低（A_last 0.3186 vs RESET 0.3832），但均值没有提高，不能据此判为优势。

## 3. 逐任务最终准确率

| Task | RESET final | IUSM final | Δ final | Δ diag |
|---:|---:|---:|---:|---:|
| 0 | 54.70 | 54.43 | −0.27 | 0.00 |
| 1 | 23.57 | 23.20 | −0.37 | +0.13 |
| 2 | 33.27 | 32.93 | −0.33 | +0.83 |
| 3 | 23.47 | 23.27 | −0.20 | +0.43 |
| 4 | 45.00 | 45.40 | +0.40 | +0.17 |
| 5 | 25.43 | 25.70 | +0.27 | +0.03 |
| 6 | 39.63 | 39.63 | 0.00 | −0.37 |
| 7 | 33.37 | 33.37 | 0.00 | −0.43 |
| 8 | 37.70 | 37.97 | +0.27 | 0.00 |
| 9 | 28.90 | 29.13 | +0.23 | +0.23 |

逐任务没有超过 1 个百分点的局部灾难（最小值 −0.3667），但 trade-off 明显：task0–3 的 final 均下降，task4/5/8/9 上升，task6/7 持平；task6/7 的 diag 还分别下降 0.37/0.43。末端均值持平，不能解释为“整体更好”，只能解释为任务间正负抵消。

## 4. 官方 BiCyc B0 30ep 同种子对照

服务器归档中存在官方 BiCyc B0 30ep 三 seed 结果：`/data/hxz/official_repro/BiCyc_official30_v1/runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{0,1,2}`。`_meta/seed{0,1,2}.json` 明确记录 `protocol=official_bicyc_cifar10x10_budget_adaptation`、`nepochs=30`、train-val 验证、`official bicyc.eval()` 读出口径；代码 commit 为 `73c9717621cfdb9d47d2a07b74809b1c2156a046`。

| Arm | A_last | A_inc | Forget |
|---|---:|---:|---:|
| Official BiCyc B0 30ep | 33.4600 | 42.3000 | 8.8400 |
| H6-RESET 30ep | 34.5033 | 43.2467 | 8.7433 |
| H6-IUSM 30ep | 34.5033 | 43.3500 | 8.8467 |
| RESET − Official | **+1.0433** | **+0.9467** | **−0.0967（更好）** |
| IUSM − Official | **+1.0433** | **+1.0500** | **+0.0067（基本持平）** |

逐 seed：

| Seed | Official B0（A_last / A_inc / Forget） | H6-RESET | H6-IUSM |
|---:|---:|---:|---:|
| 0 | 33.12 / 41.64 / 8.52 | 34.30 / 42.87 / 8.57 | 34.12 / 43.03 / 8.91 |
| 1 | 33.95 / 42.87 / 8.92 | 35.04 / 44.12 / 9.08 | 34.90 / 44.09 / 9.19 |
| 2 | 33.31 / 42.39 / 9.08 | 34.17 / 42.75 / 8.58 | 34.49 / 42.93 / 8.44 |

逐任务 final 差值（H6 − Official）：

| Task | Official B0 | H6-RESET | H6-IUSM | RESET − Official | IUSM − Official |
|---:|---:|---:|---:|---:|---:|
| 0 | 52.30 | 54.70 | 54.43 | +2.40 | +2.13 |
| 1 | 21.30 | 23.57 | 23.20 | +2.27 | +1.90 |
| 2 | 32.17 | 33.27 | 32.93 | +1.10 | +0.77 |
| 3 | 23.07 | 23.47 | 23.27 | +0.40 | +0.20 |
| 4 | 45.20 | 45.00 | 45.40 | −0.20 | +0.20 |
| 5 | 25.73 | 25.43 | 25.70 | −0.30 | −0.03 |
| 6 | 38.63 | 39.63 | 39.63 | +1.00 | +1.00 |
| 7 | 32.33 | 33.37 | 33.37 | +1.03 | +1.03 |
| 8 | 35.27 | 37.70 | 37.97 | +2.43 | +2.70 |
| 9 | 28.60 | 28.90 | 29.13 | +0.30 | +0.53 |

解释：H6-RESET 在 8/10 任务上高于官方 B0，仅 task4/5 略低；H6-IUSM 在 9/10 任务上高于官方 B0，仅 task5 低 0.03，task4 反而 +0.20。IUSM 相对官方 B0 的总体优势是真实的观测结果；但它相对 H6-RESET 没有增益，所以这不是 IUSM 的机制收益，而是 H6_eff 这一整套配置相对官方 B0 配置的总体差异。

**协议边界：** 这是同数据、同任务顺序、同 30ep、同 official `acc_tag`、同 seeds 0/1/2 的官方参考对照，但不是同超参数消融。官方 B0 使用官方代码 `bicyc`、`lambda-bi=5.0`、`lambda-cycle=2.0`、`lr=0.1`、`lr-backbone=0.01`；H6_eff 使用 `lambda-bi=2.95`，并保留 H6 的 glia/LEBT 结构。因此不能把 +1.04 A_last 全部归因于 IUSM 或 H6 的某一项改动；只能确认 H6_eff/IUSM 这一支相对官方 B0 的总体观测结果更高。

**10ep 对照的边界：** 现有归档中官方 B0 10ep 只有 s0 一份 `acc_tag`，没有三 seed 官方 10ep 基座，因此不能做与 30ep 同规格的三 seed 官方对照；本节的官方对照只覆盖 30ep。10ep 的 PASS_10EP 仍只相对于 H6 基线，不升级为“超过官方 BiCyc”的结论。

## 5. 相对历史 H6 30ep

历史 H6 30ep 基线：`runs_fsccl61/stage1c/h6eff_30ep/per_seed_results.json`，三 seed 均值 34.5033 / 43.2467 / 8.7433。

本轮 H6-RESET 与历史 H6 30ep **逐 seed、逐指标、逐任务 final 完全相同**：全部最大绝对差为 0.0。三个 seed 的 final 向量也与历史逐项一致。因此：

- 历史对照不是“近似基线”，而是同一 H6_eff 行为的精确复现；这来自 config hash `2d93f81d692d...` 一致，以及 H6 核心 `bicyc.py` / `bicyc_apg.py` / `bicyc_lebt_apg.py` 在历史 commit `3f95d998...` 与当前 `e7b2946` 之间无 diff。
- IUSM 相对历史 H6 30ep 的差值与本轮配对差值相同：A_last **0.0000**、A_inc **+0.1033**、Forget **+0.1033（更差）**；A_last 只有 1/3 seed 高于历史 H6。
- 因此不存在“本轮 RESET 偏低导致虚假通过”的问题；本轮 RESET 就是历史 H6 30ep 的精确复现。

## 6. IUSM 生命周期与身份审计

| 项目 | 结果 |
|---|---|
| 每个 IUSM seed 的 save / restore | 10 次 save、9 次 restore；task0 `restore_skipped` |
| save 任务 / restore 任务 | save task0–9；restore task1–9，来源 task0–8 |
| backbone 参数 | 62 个 named parameters / 62 个 momentum tensor |
| optimizer 总参数 | 72；其余 10 个 criterion/distiller/adapter 参数未传递 |
| state 类型 | `torch.float32` 的 `momentum_buffer` |
| checksum | 所有 restore checksum 与对应 save 一致 |
| state 文件 | 所有 save 的 state 文件均存在 |
| 源身份 | 6 个 run 同一 commit；worktree clean；source manifest 134 files |
| 配置身份 | baseline `c97379ecb865...`；candidate `b5aa234e6b05...`；base `2d93f81d692d...` |

`requested_config.json` 仍被 Stage-1C 的 `apply_policy61()` 覆盖为空；权威配置在 `effective_config.json` / `env.json` / `runtime_identity.json` 中。IUSM 的 `GLIA_IUSM=1`、audit/state 路径在 `env.json` 和 `runtime_identity.json` 中可验证。该审计瑕疵与 10ep 相同，已保留，不修改 H6。

## 7. 执行事件（不计入正式结果）

- `failed_pre_relaunch/`：第一次 shell 启动时 `&&` 优先级导致只有 H6-RESET s0 获得 `ROOT` 环境；该未完成 run 已原样隔离，未计入正式结果。
- `failed_pre_gpu0_restart/`：H6-IUSM s2 原计划 GPU 0，因 0 号 GPU 有“不稳定、禁止 >1h 训练”约束，启动约 2 分钟后主动停止；随后在 GPU 1 以同一代码、配置和 seed 重启。正式 s2 是 GPU 1 的完整 run。
- 两段预启动证据均保留在 run root，不覆盖、不删除。

## 8. 裁决与下一步

**NO-GO_30EP。** 按预注册规则：

- 停止 IUSM 当前实现；
- 不启动 200ep；
- 不调参、不扩展状态传递范围；
- 保留全部原始证据与失败前证据；
- 10ep 的 PASS_10EP 仅保留为历史筛选结果，不表述为长期持续学习成功。

IUSM 的假设是“历史更新状态本身可以成为功能记忆”。30ep 的结果没有支持这个假设在 H6 上形成可复用的长期收益；更可能的是，10ep 的微弱正差在更长训练中消失，而跨任务保留的 momentum 对部分任务产生了负迁移。该解释是事后判断，不作为新机制的依据；若后续要重新开启这一方向，应由 Brain 明确授权并重新预注册，不应把本次 NO-GO 改写成调参机会。

相对于官方 BiCyc B0，H6-IUSM 的正差是 H6 基座优势的延续，不是 IUSM 相对 H6 的增量；因此官方对照也不能把本次 30ep 改判为 PASS。官方 B0 对照的证据文件为 `OFFICIAL_B0_30EP.csv`、`OFFICIAL_PER_TASK.csv`、`OFFICIAL_COMPARISON.csv` 和 `OFFICIAL_B0_30EP.json`。
