# H6-PI · 50 轮 autoresearch 记录

> 契约见 `h6pi/program.md`（用户 2026-12-12 指令 + H6 Autoresearch Keep Policy）。每轮记录：研究问题 / 机制假设 / 实际修改 / 结果 / 决策 / 下一轮。
> 基线：H6（`H6_eff` / `H6-EFF-PHASE20`）与协议匹配的官方 BiCyc（B0）。主指标 A_last↑、A_inc↑、F_last↓（官方 F_last）。

## 第 0 阶段：基线与诊断（不计入 50 轮）

| 项 | 内容 | 状态 |
|---|---|---|
| B0-200 | 200ep 基线：P3 B0 seeds 0–4、P0 H6 seeds 0–4、P0 B0 s0、P0/P3 H6 s0 重复 | 运行中（GPU1–7，`runs_h6pi/base200_20261212`） |
| B0-30 | 30ep 快照：P0/P3 × H6/B0 seed 0 | 运行中（GPU0，`runs_h6pi/snap30_20261212`） |
| D1 读出实验室 | 同一模型状态下比较 official / raw / raw+logdet / rawcov / selfnorm / QDA 的完整 T×T 矩阵 | P3 H6 s0 30ep 运行中 |
| D2 搬运实验室 | 搬运后旧类统计量 vs 最终骨干下真实统计量（oracle），按类龄分层；routed vs unrouted | P3 H6 s0 30ep 运行中 |
| D3 算子统计 | LEBT P_A/P_D/M_A/M_D 在 T10 vs T20 同类数下的统计 | 待做（快照齐后） |
| D4 噪声标定 | 200ep H6 同 seed 重复（P0 s0、P3 s0） | 随 B0-200 完成 |

## 第 1 阶段：筛选轮（30ep，P0+P3，seeds 0/1/2，与 H6 配对）

### R01 — 去掉原型搬运路径上的 LEBT 谱路由（C1）

- **研究问题**：H6 在 `_adapt_routed` 中把搬运 adapter 既训练又应用为路由形式 A_g(x) = x + (A(x) − x)P_A。协议变长（T20）时，旧类高斯要经过更多次这样的路由搬运。谱路由是否在搬运路径上引入了随边界次数累积的系统偏差？
- **机制假设**（数学）：P_A = U_new·diag(M_A)·U_newᵀ，M_A = floor_A + (1 − floor_A)·ca_new，floor_A = 0.15。搬运后的旧类均值为 μ' = μ + (A(μ) − μ)P_A：旧类特征真实位移 (A(μ) − μ) 在"非固化"模式上的分量被压缩到 15%。真实漂移在各向异性的特征空间里并不只落在当前任务超图基的固化模式上，因此 μ' 系统性地滞后于真实漂移；该偏差在每个边界复一次，T20 的路由搬运次数是 T10 的两倍，偏差累积更大 → 旧类 F_last 更大。去掉路由后，adapter 在当前任务支持域上直接拟合完整的 old→new 映射（与 AdaGauss/LDC 的传输一致），不再丢弃分量。
- **实际修改**：`src/approach/bicyc_lebt.py::_adapt_routed`，新增 opt-in `GLIA_H6_TRANSPORT_ROUTING=routed|unrouted`（默认 routed = 冻结 H6）。unrouted 时 `A_g = adapter`（训练与 pushforward 均为普通 MLP）。commit `a13a506`。
- **与历史失败方案的区别**：RAS/RPB/EWK/EAPG 只改标量预算（λ_bi、APG 秩/强度、启动任务），TCR 改 APG 分配，TEMA 改教师；都没有触碰"搬运是否经过谱路由"。ECAFR3 在 A 输出上加成对关系损失；本轮不新增任何损失，只移除一个现有组件。
- **预期**：搬运均值误差下降（由 D2 验证），F_last 下降；若路由原本起到正则作用，A_last 可能略降。
- **结果**：待填（seed 0 先行：P0 s0、P3 s0，GPU0，`runs_h6pi/R01_20261212`）。
- **决策**：待填。

### 候选家族（后续轮次，按诊断结果排序）

| 家族 | 机制（研究对象） | 候选 | 状态 |
|---|---|---|---|
| D 读出 | 主分类器（raw Mahalanobis + Ca gate；LEBT 激活时切换） | 统一读出（无任务序号切换）；scale-consistent / self-normalized / QDA / logdet 变体 | 代码已 opt-in（`GLIA_H6_READOUT`，commit `393e4dd`）；等 D1 |
| C 搬运 | 高斯统计搬运 | R01 unrouted；后续按 D2 结果（均值 vs 协方差、类龄）决定 | R01 运行中 |
| B 路由 | LEBT 谱路由 | B1 类数驱动激活（去任务序号）；B2 类均匀慢迹（替代 per-task EMA τ=0.5） | 代码已 opt-in（commit `a13a506`） |
| A 双向 | distill_bidirectional 两侧尺度 | 按已见类占比缩放；两侧相对尺度 | 待定 |

> 规则提醒：每轮只改一个核心数学环节；不得用任务序号/任务 ID/固定 epoch/未来信息；不得新增与 H6 无关的机制家族。
