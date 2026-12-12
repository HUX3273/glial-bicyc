# RESEARCH_STATE — 单一事实来源（上下文丢失后从这里恢复）

> 更新：2026-12-12 20:45 · 维护者：Autoresearch Executor · 本文件与原始 run 目录冲突时，以 run 目录的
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
| 种子集合 | **固定 `[0,1,2]`**，不得更换/挑选；Stage 1 预注册用 seed 0 筛查（对所有候选一致）|
| 阶段 | `10ep → 30ep → 200ep`，每 task 的**总**预算；不得跳级 |
| 指标 | 论文 A.3.2 Eq.(27)：`h6pi/official_metrics.py`（`official-eq27-v1`）从原始矩阵重算 |
| 基线 | 协议匹配 + 同预算 + 同 seed 的官方 BiCyc |
| 工具 | `compare_run.py`、`stage_report.py`、`audit_inventory.py`、`sweep_official.py`、`pipeline.py` |

## 3. 当前状态（一句话）

**Stage 2 已通过**：候选 **C6** 在 30ep × 3 seeds × 四协议上三项官方指标全部优于协议匹配 BiCyc；
**Stage 3（200ep × 3 seeds × 四协议）正在由 `pipeline.py` 无人值守运行**，16 个作业已入链。

- **代码**：`cf2717e`（含 `pipeline.py`）；候选开关自 `f39a28e` 起未变。
- **主线候选 C6** = `GLIA_H6_RELIABILITY_GATE=0.09` + `GLIA_H6_RELIABILITY_MODE=demean`:
  `g_c = clamp(1 − 0.09·(r_c − r̄), 0.5, 2)`，`r_c = S_c/tr(Σ_c)`，`S_c` = H6 已维护的累积搬运平方位移，
  `r̄` = 同一边界全部类的均值（**均值保持：不加整体偏置**）。只作用于 LEBT 激活后的主读出，
  保留原有 official→raw 切换；两个开关都为 0 时默认路径逐位不变。
  修的是 H6 中 `class_ca_states` 这条**从未被写入**的死门控（`ca_protect_gate ≡ 1`）。
- **Stage 2 结果（Eq.27，逐 seed 配对，30ep）**：

| 协议 | ΔA_last 均值 | ΔA_inc 均值 | ΔF_last 均值 | 裁决 | A_last 正号种子 |
|---|---:|---:|---:|---|---|
| P0 | +1.42 | +1.51 | −3.12 | PASS | 3/3 |
| P1 | +0.54 | +1.13 | −4.03 | PASS | 2/3 |
| P2 | +1.64 | +1.24 | −3.90 | PASS | 3/3 |
| P3 | +2.65 | +1.64 | −2.47 | PASS | 3/3 |

- **状态**：Stage 2 PASS → Stage 3 授权已行使（无需再请示）。
- **被取代**：C5（`MODE=absolute`）Stage 2 FAIL（P1 均值 A_last −0.61），状态 NEEDS_REVISION；
  C7（官方头全程）Stage 1 FAIL（P3 F_last +0.10），DISCARD；C1 DISCARD；
  R05/R12/R21/R13/R16/R17/R19/R22/R15 全部为跳级 30ep，仅作机制证据。

## 4. 核心科学事实（论文骨架，全部 [已测]）

1. **官方口径下 H6 从未赢过 F_last**：四协议 × 两预算 × 全部 seed，`ΔF_last` 恒为 +0.9~+3.8；
   200ep 时 `A_last` 优势归零（s1 −0.24）。
2. **衰减律**：按类年龄对齐，H6 出生时高 +3.6~+5.1 pp，但每边界多掉 **0.8~1.7 pp**，
   交叉点 age 5–10 ⇒ 净优势 ≈ `+4 − k·age`，同时解释 T10 打平 / T20 转负 / 200ep 最负。
3. **F_last 可被套利**：`F = peak − final`，压低出生准确率就能白赚 F（官方头全程：出生 −6、F −4.3，
   但 A_last 也降）。凡 F 改善必须同时报"年龄 0 准确率"与保留比。
4. **搬运漂移可测**：类 0 跨 18 边界累计 38.7 = 21.7 倍类半径；单边界 87–98% 是共模，平方位移共模占 48%。
5. **机制族的固有代价**：按漂移做的读出校正是"把置信度从新类搬给旧类"的再分配器，
   `F_last` 稳定改善但 `A_last` 净号由类别顺序决定（P1/s0：task0 +17.7、task9 −25.9）。

## 5. 基线覆盖

| 协议 | 10ep | 30ep | 200ep |
|---|---|---|---|
| P0 | s0 ✔ | s0 33.12/45.90/8.58；s1 33.95/46.70/8.94；s2 33.31/45.96/9.08 ✔ | s0/s1/s2 运行中（`FIN_20261212`）|
| P1 | s0 16.65/29.04/9.75 ✔ | s0/s1/s2 ✔ | s0 运行中，s1/s2 在链中 |
| P2 | s0 16.72/30.55/9.81 ✔ | s0/s1/s2 ✔ | s0 运行中，s1/s2 在链中 |
| P3 | s0 ✔ | s0/s1/s2 ✔ | 42.46 / 43.10 / 42.53 ✔ |

## 6. 下一轮明确任务（按顺序）

1. `pipeline.py` 跑完 16 个 200ep 作业（4 基线 + 12 候选），用 `stage_report.py --budget 200` 出 KEEP 判定；
2. KEEP 的附加条件（本轮预注册）：**P1 三 seed 方向一致**——因为 P1/s0 在 30ep 上曾回退 −2.07，
   若 200ep 重现该双稳态，则判 NEEDS_REVISION 而不是 KEEP；
3. 若 Stage 3 也过，则进入"独立复现"（PROMOTE 前置），并开始写正文与图表；
4. 若 Stage 3 在 P1 上失败，下一轮唯一机制修改：把 `g_c` 的再分配总量做**上界约束**
   （限制 Σ log g 的绝对值），仍走 10ep 前置门——不要换机制族。

## 7. 工程约束（血泪）

- **GPU0/1/2 会触发 `CUDA error: an illegal instruction`（Xid 类）**：已造成 5 次 run 失败。
  **长跑只允许 GPU3–GPU7**。
- `schedule_wave.py` 一次只可靠启动"当前空闲 GPU 数"个作业，**多出的不会排队** ⇒ 长链用 `pipeline.py`。
- wave JSON 必须放在仓库外（`/data/hxz/runs_h6pi_waves/`），否则 dirty-tree 保护会拒绝启动。
- 历史基线目录 `runs_fsccl76/stage2_validation30_20261210` 里 **B0 与 H6 共用同一个 tag**，
  按 tag 选基线会选错方法——必须 tag + method 双条件（`stage_report.py` 已修）。

## 8. 禁止事项

不得跳级；不得换 seed；不得覆盖原始结果；不得用跨协议均值掩盖单协议失败；不得修改 B0 或评估口径；
不得用历史 logger 字段做判定。
