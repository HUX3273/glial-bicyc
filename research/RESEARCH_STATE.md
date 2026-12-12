# RESEARCH_STATE — 单一事实来源（上下文丢失后从这里恢复）

> 更新：2026-12-12 16:50 · 维护者：Autoresearch Executor · 本文件与原始 run 目录冲突时，以 run 目录的
> `run_record.json` + `acc_tag` 原始矩阵为准，并把冲突记录下来，不得静默覆盖。

## 1. 唯一研究目标（不可改变）

把 H6（BiCyc 的双向 A/D + LEBT 谱路由 + 高斯统计搬运 + Bayes 读出）改造成**任务协议无关**的持续学习方法，
使其在**每个预注册协议**上同时满足（唯一验收基线 = 协议匹配的官方 BiCyc）：

```
A_last(Cand) > A_last(B0)；A_inc(Cand) > A_inc(B0)；F_last(Cand) < F_last(B0)
```

原始 H6 **不是**性能门槛，仅作算法起点/机制诊断/消融参照。候选允许低于 H6。

## 2. 冻结规则（违反者结果不得用于 KEEP）

| 项 | 值 |
|---|---|
| 种子集合 | **固定 `[0,1,2]`**，任何阶段都不得更换、不得挑选 |
| 阶段 | `10ep → 30ep → 200ep`，每 task 的**总**预算；不得跳级 |
| 晋级 | Stage1(10ep) → Stage2(30ep) → Stage3(200ep × 3 seeds) |
| 指标 | 论文 A.3.2 Eq.(27)：`h6pi/official_metrics.py`（`official-eq27-v1`，evaluator hash 记录在每次输出里）|
| 基线 | 协议匹配 + 同预算 + 同 seed 的官方 BiCyc |
| 配对 | Cand s_i ↔ B0 s_i，逐 seed 报差值 |
| Aggregation | `h6pi/official_metrics.py` + `h6pi/ledger.py`；不得手改表 |

## 3. 当前状态

- **代码 commit**：`4f9c2c1`（C4 可靠性门控 + Eq.27 评估器 + ledger）——以 `git log -1` 为准。
- **当前阶段**：Stage 1（10ep），候选 C4 / C2；C1 已在 Stage 1 淘汰。
- **当前主线候选**：**C4** = `GLIA_H6_RELIABILITY_GATE=0.09`（把 H6 从未接线的逐类 Ca 门控接到可测的
  `S_c/tr(Σ_c)` 上），保持原有"LEBT 前 official、LEBT 后 raw"读出结构不变。
- **已淘汰**：C1（`raw_gate`+`a=0.09`，即 **全程 raw** + 门控）—— 10ep Stage 1 在 T10/T20 上 F_last 均劣于 B0。
  C2（全程 official）—— 10ep 未跑完。
- **未解决的核心问题**：在 10ep（每 task 仅 10 epoch，模型严重欠训练）下，任何"提升旧类置信度"的机制都会
  放大遗忘；而该类机制在 30ep/200ep 才显出收益（离线 30ep 反事实：gate a=0.09 三项全胜 B0）。
  → 需要一个**在短预算下不放大遗忘**的等价机制（C4 的设计意图）。

## 4. 官方指标审计结论（重要）

用 Eq.(27) 从原始矩阵重算 50 个已完成 run，与历史 logger 字段对比：

| 指标 | 历史 logger | 官方定义 | 差异 |
|---|---|---|---|
| `A_last` | 任务均值 | 类数加权末阶段均值 | 平衡协议下**相同** |
| `A_inc` | **对角线均值**（每任务出生时精度）| 各阶段已见任务加权精度的**阶段平均** | 历史值**系统性低 1–3pp**，且是不同量 |
| `F_last` | `max(A[:i+1,i]) − A[K-1,i]`，无 0 截断 | `max(0, max_{j≥i} A[j,i] − A[K-1,i])`，类数加权 | 历史值**低 0.3–0.5pp**；且峰值范围取错（只看 j≤i）|

→ **此后所有判定一律用 `official_metrics.py` 输出**；历史 logger 值作为对照保留，不覆盖。

## 5. 官方 BiCyc 基线缺口（23/36 格）

已索引 13 格（见 `research/BASELINE_REGISTRY.csv`）。缺口是 Stage1（10ep）与 P0/P1/P2 的 200ep，
以及全部 s1/s2 的部分组合。**补齐顺序**：先 P3+P0 的 10ep × s0/1/2，再 30ep × s0/1/2，再 200ep。

## 6. 下一轮明确任务

1. 等 C4 的 10ep（P3/P0, s0）与 C2 的 10ep（P3, s0）出结果；
2. 用 `official_metrics.py` 与 B0 同预算 s0 逐指标比；三项全胜才进 30ep；
3. 若 10ep 全胜 → 补 s1/s2 的 10ep（Cand+B0），通过后再进 30ep；
4. 若 C4 也失败 → 下一轮改"预备性稳定化"（在 LEBT 激活前的 official 阶段就抑制旧类置信度漂移），
   仍围绕同一目标：降低短预算下的协议敏感遗忘。

## 7. 禁止事项（摘自宪法）

不得跳级；不得换 seed；不得覆盖原始结果；不得用跨协议均值掩盖单协议失败；不得修改 B0 或评估口径。
