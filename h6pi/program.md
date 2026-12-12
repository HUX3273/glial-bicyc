# H6-PI · autoresearch program（50 轮，遵循 H6 Autoresearch Keep Policy）

> 本文件由 Executor 根据用户 2026-12-12 的指令编写并冻结；运行期不再修改。策略原文见用户消息中的 "H6 Autoresearch Keep Policy"。

## 1. 研究目标

改进 H6 的跨协议持续学习泛化：目标不是单一协议上的最好分数，而是在**所有预注册协议**上相对协议匹配的官方 BiCyc 的稳健改进。

## 2. 主指标（每个协议分别报告）

- A_last ↑（末阶段全体已见类准确率）
- A_inc ↑（各阶段 A_last 的平均）
- F_last ↓（**官方 F_last**：T10 为 F10、T20 为 F20，含末任务的零遗忘；不得用 F_old/F9 替代）

## 3. 协议（预注册）

| ID | 数据 | 任务结构 | 类别顺序 | 用途 |
|---|---|---|---|---|
| P0 | CIFAR-100 | T10，10×10 | canonical（iCaRL 顺序） | 筛选 + KEEP + CONFIRMED_KEEP + PROMOTE |
| P3 | CIFAR-100 | T20，20×5 | canonical | 筛选 + KEEP + CONFIRMED_KEEP + PROMOTE |
| P1 | CIFAR-100 | T10，10×10 | 置换 A（`RandomState(20261210)`） | KEEP + CONFIRMED_KEEP + PROMOTE |
| P2 | CIFAR-100 | T10，10×10 | 置换 B（`RandomState(20261211)`） | KEEP + CONFIRMED_KEEP + PROMOTE |

筛选轮（30ep）只跑 P0 与 P3（用户指令："至少同时保留 T10 与 T20"）；KEEP 起必须覆盖全部四个协议。类别顺序、数据、loader（`official_loader_v1`）、batch 256、评估定义与 FSCCL76 预注册一致，冻结不变。

## 4. 基线

- **H6 基线（永久对照）**：`H6_eff`（P0/P1/P2）与 `H6-EFF-PHASE20`（P3），即 `glia61.config.FROZEN_H6_EFF` 与 `bicyc_h6_phase20.PHASE20_PROFILE`；代码为分支 `h6pi-protocol-invariant` 上未启用任何候选开关的 H6 路径。
- **官方 BiCyc（B0）**：每个协议单独跑，`--approach bicyc`，λ_bi=5.0 等官方 argv，代码 `src/approach/bicyc.py` 零改动。
- 配对：同协议、同 seed、同预算、同代码提交。已有同路径 H6/B0 结果逐位可复现（见 `h6pi/README.md` 的冒烟证据），可直接复用，不重复运行。

## 5. 预算

- 筛选：30 epochs/task，3 个配对 seed（0/1/2）。
- KEEP / CONFIRMED_KEEP：200 epochs/task（论文预算），KEEP 3 seeds、CONFIRMED_KEEP 5 seeds。
- 10ep 仅用于冒烟与发现实现错误，不作科学结论。

## 6. 决策规则（每轮显式给出）

- **DISCARD**：run 无效/不完整；候选违反固定协议或评估约定；任一协议出现超过噪声容差的明显退化；结果由 seed 异常或实现 artifact 解释。
- **PROMISING**：3-seed 筛选出现正向信号；无协议出现不可接受的退化；证据不足以确认。不得替换已确认最优。
- **KEEP**：200ep 全预算 + 全部预注册协议 + 与同一 H6 基线配对 seed + 聚合改进超过噪声阈值 + 任一协议任一主指标无明显退化。
- **CONFIRMED_KEEP**：5 配对 seed + 200ep + 全部协议 + 可复现的聚合改进 + 无不可接受的协议特定退化 + 完整报告配对差、均值、标准差、置信区间。
- **PROMOTE**：每个预注册协议都超过其协议匹配的官方 BiCyc（A_last↑、A_inc↑、F_last↓），跨配对 seed 可复现，且没有任何协议靠牺牲另一协议获益。

## 7. 噪声标定

- 阈值 = max(0.2 pp, 1.5 × 重复运行标准差)。
- 重复运行：同一配置、同一 seed 的 H6 200ep 重复（P0 s0、P3 s0 各一次额外重复，已在基线波中）；得到可靠数据后重标定。

## 8. 硬性限制

- 不得使用任务位置、任务 ID、固定 epoch 位置或未来信息作为协议适应信号。
- 不得修改评估协议使候选通过；不得只优化一个协议或一个指标。
- 不得把 10ep/30ep 结果当作最终科学证据。
- 保留原始 H6 作为永久对照；保留每个协议各自的官方 BiCyc 基线。
- 不得仅因聚合分数更高而晋级候选。
- 官方 `src/approach/bicyc.py`、数据加载、评估、主循环、协议 JSON、`FROZEN_H6_EFF` 只读。
- 候选必须是 H6 现有机制的内部数学修正（机制 A 双向目标 / B LEBT 谱路由 / C 高斯统计搬运 / D APG 与主分类器），不得新增与 H6 无关的机制家族、外挂控制器、回放或旧样本。

## 9. 可编辑面与运行方式

- 分支：`h6pi-protocol-invariant`（专用，不合并主分支）。
- 可编辑：`src/approach/bicyc_lebt.py`、`bicyc_lebt_apg.py`、`bicyc_apg.py`、`lebt_controller.py`，以及 `src/approach/h6pi_*.py`（新文件）；所有候选必须 opt-in（环境变量/profile 键），默认路径逐位等于 H6。
- 运行：`python h6pi/schedule_wave.py --jobs <wave.json> --run-root <root> --log-dir <logs>`（服务器，`jittor_env`，先 `export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:$LD_LIBRARY_PATH`）。
- 离线诊断（不训练）：`h6pi/readout_lab.py`、`h6pi/transport_lab.py`。
- GPU：GPU0 仅 <2h 短任务；200ep 不上 GPU0；启动前检查显存占用。

## 10. 记录

- 每轮一个 wave 目录 + `wave_summary.json`；每轮在 `h6pi/ROUNDS.md` 记录：研究问题、机制假设、实际修改（文件/函数/公式/commit）、结果表、决策（DISCARD/PROMISING/KEEP/CONFIRMED_KEEP/PROMOTE）与证据、下一轮计划。
