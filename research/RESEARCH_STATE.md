# H6 Protocol-Generalization Research State

**Last verified:** 2026-12-14 19:20 (UTC+8)
**Workspace:** `D:\Desktop\H6 generalization`
**Repository:** `glial-bicyc`
**Only branch:** `executor/h6-autoresearch`
**Local HEAD:** see `git rev-parse HEAD` (R46–R121 committed; 130+ tracked files)
**Server working copy:** `/data/hxz/fsccl74_h6_autoresearch/repo` (runs on the instrumented tree, HEAD `71cefbd`)

**⚠️ 验收集合只有 P0 与 P3（R109）**：P4（T=5）是本 Executor 自加的诊断协议、从未预注册，已按指令从代码与全部实验安排中移除，相关运行按 PID 停止并将产物归档至 `runs/_ABANDONED_P4_protocol_20261214/`。历史轮次中的 P4 内容保留不改，但不再作为验收证据。

## 正式预算裁决（2026-12-14，两协议 200ep × 3 seeds）

| 协议 | A_last | A_inc | F_last | 三项均值 | 统计强度 |
|---|---:|---:|---:|---|---|
| P0 (T10) | +1.433 | +1.535 | −0.623 | 全过，3/3 / 3/3 / 2/3 | A_last、A_inc 显著；F 仅方向性（0.30×MDE） |
| P3 (T20) | +0.157 | +0.997 | −1.213 | 全过，3/3 / 3/3 / 3/3 | A_inc 5.35×MDE、**F 1.18×MDE 显著**；A_last 0.32×MDE |

**状态：`MEAN_CRITERION_FINAL_SUCCESS_ON_BOTH_PROTOCOLS`**（按预注册判据：每协议三项均值严格优于协议匹配官方 B0、三种子配对）。**必须同时声明的限制**：P3 的 `A_last`（+0.157）与 P0 的 `F_last`（−0.623）均在 3-seed 检测阈值以下，只能写作方向性结论；P3 的 F 显著边际为 +18%，再加一个反向 seed 即失效。

**R93 结构性恒等式（影响全部表述）**：`F_last ≡ P_w − A_last`（Eq.27 的 max 含 `j=K`，正部截断对 F_last 永不生效；六份核验矩阵上验证到 1e-14）。⇒ 三指标只有两个自由度；任何"F 更低"必须同时报 `P_w`，否则可被读作"学得少、忘得少"。

**协议差异的可解释来源**：F_last 对机制的敏感度 ∝ 可被保护的任务占比 `(K−onset)/K`（T10 50%、T20 75%）。因此 T20 的 F 边际是 T10 的 1.95× 且唯一达到显著——**T10 单协议评估会系统性低估该方法的遗忘控制**。

**⚠️ P4 协议已撤销（R109，按 Research Brain 指令）**：P4（5 任务 × 20 类）是本 Executor 自加的**诊断协议，从未预注册**，现从代码与全部实验安排中移除。据此：**验收集合只有 P0（T10）与 P3（T20）**。

原 R98 结论（P4 上冻结 `LEBT_START_TASK=5` 不可达、H6 与"仅 λ_bi=2.95"对照臂矩阵逐位相同）**保留为历史记录，但不再作为验收证据引用**。可保留的只是其结构性部分：**当 K ≤ 起始索引时该索引不可达，机制在该协议上不运行**——这是代码结构事实，不依赖 P4 是否被运行。

| 协议 | K | onset | 可保护占比 | 实测 F 边际 vs 官方 B0 |
|---|---:|---:|---:|---|
| P0 | 10 | 5 | 50% | −0.62 pp（低于 MDE） |
| P3 | 20 | 5 | 75% | **−1.21 pp（显著，3/3）** |

⇒ 现在只有**两个实测点（50% 与 75%）**支撑"F 边际随可保护占比单调改善"。此前用来提供"精确零点"的第三点（P4，0%）已随协议撤销而不再计入；该定律当前是**两点单调 + 结构性论证**，不是三点曲线。不得再以 P4 论证其零点。

**流水线逐位可复现（R97）**：相隔 11 天、不同入口（官方 harness 与本项目 `run_b0_official.py`）的官方 B0 30ep P0 s0 原始矩阵 `cmp` 完全相同（sha256 `c36bb193…`）⇒ **run-to-run 噪声为 0，全部不确定性即种子方差**，R87/R94 的 MDE 为最终阈值（A_last 1.31/0.48、A_inc 0.29/0.18、F_last 2.06/1.03 pp），重复同 seed 无法收窄区间。

## R121 阶梯执行、C28 裁决、归因审计与注册表修复（2026-12-14 19:20）

**1) C28 按 10ep 首级重跑完毕（P0，seed 0，双臂，带 `routed_per_task` 计数器的树 `71cefbd`）**

| 臂 | A_last | A_inc | F_last | Δ vs never |
|---|---:|---:|---:|---|
| `apg_onset=never` | 19.950 | 31.545 | 8.750 | — |
| `apg_onset=count;classes=20` | 20.080 | 31.571 | 8.400 | +0.130 / +0.026 / −0.350 |

**门语义被计数器证实**：`never` 臂每任务 `route_calls=170`（门每批都评估）但 `routed_batches` 恒 0、`routed_per_task` 十任务全 0 ⇒ 是真正的"零路由"对照，不是"没跑到"；`count/20` 臂 task 1 为 0、从 task 2 起 170/任务 ⇒ 门恰在"旧类数达 20"处打开（T10 上即第 2 个任务）。效应量远低于 3-seed MDE ⇒ **C28 = NULL**，与其它 APG 内部旋钮（刷新节奏、`k_norm`、old-k 覆盖、scope 拆分）全部为 null 的结论一致。早期直接跳到 200ep 的 C28 产物已归档 `runs/C28_APGONSET_20261214/_aborted_skipped_ladder_20261214/`。

**2) 阶梯审计：把"候选逐级"与"基线阶段匹配"分开**（`research/tools/check_ladder.py` 重写）

旧工具把两者混为一谈、对同一组重复打印、并把已撤销的 P4 计为违规。现在：候选必须 10→30→200；基线/控制只要求"候选所在的每个 (协议, 预算) 都有同阶段基线"；P4 默认排除。
- **候选缺 10ep 的组 15 个**（P0 8 / P3 7）。其中绝大多数是 30ep 单 seed 即判 null、从未进入 200ep 的旋钮；**唯一进入 200ep 的是 U20（`lebt_onset=count;classes=20`）**。已就地修复：U20 的 P0 × 3 seeds 10ep 首筛在 GPU7 运行（`runs/U20_LADDER10_20261214`）。
- **阶段匹配（修复后）**：P0 10ep 有官方 B0 + 对齐控制；P0 30ep 仅官方 B0；P0 200ep 有官方 B0（5 seeds）+ 对齐控制（3）；P3 10/30/200ep 官方 B0 齐备，P3 200ep 对齐控制运行中。

**3) 注册表修复：官方 200ep 基线此前在注册表里"不存在"**（`build_registry.py`）

官方 200ep 复现只写批次级 `phase_summary.json`（无 per-run `summary.json`），旧 ingest 把这些 run 记成 STARTED 且无指标 ⇒ 守卫报"P0 200ep 无官方基线"的假缺口，而验收基线正是它。现在从 phase 文件内嵌的完整矩阵用同一个 canonical evaluator 重算（不转录 harness 自己的汇总算术；矩阵为上三角未定义的下三角存储，未定义格填 0 且断言不被读取）。
**官方 B0 P0 200ep canonical（5 seeds）= A_last 52.066 / A_inc 64.464 / F_last 14.788。**

**4) 归因审计（`research/audits/ATTRIBUTION_AUDIT_P0_P3.md`）**

对齐控制 `B0-H6WEIGHT` 与**协议匹配**官方 B0 的 argparse namespace 逐字段对比，P0 与 P3 均 **60 字段相同**，仅 4 字段不同：`exp_name`、`results_path`（标签）、`lamb 5.0→1.0`、`lambda_bi 5.0→2.95`。`lamb` 在提供 `lambda_bi` 时惰性（`lambda_bi = lamb if lambda_bi is None else lambda_bi`，且 `self.lamb` 全树无第二读者）⇒ **唯一有效差异是 λ_bi 5.0→2.95**。这是验收归因所需的单因子控制，协议、预算、种子三重匹配。

**5) 200ep 形式表（canonical，同一评估器）**

| 臂 | 协议 | n | A_last | A_inc | F_last |
|---|---|---:|---:|---:|---:|
| 官方 B0 | P0 | 5 | 52.066 | 64.464 | 14.788 |
| 对齐控制（λ_bi=2.95） | P0 | 3 | 52.787 | 65.808 | 16.833 |
| H6-REF | P0 | 6 | 53.370 | 66.031 | 14.248 |
| **U20（LEBT 延迟到 20 旧类）** | P0 | 3 | 53.147 | 65.655 | **12.263** |
| 官方 B0 | P3 | 3 | 42.697 | 56.442 | 18.197 |
| H6-REF | P3 | 3 | 42.853 | 57.434 | 16.983 |

U20 vs 官方 B0（P0）：**+1.081 / +1.191 / −2.525**，三向全对，F 边际是 REF 的 4.7 倍；代价是 A_inc 比 REF 低 0.376、A_last 低 0.223（仍在官方之上）。U20 的 F 优势相对**对齐控制**为 −4.570 ⇒ 守恒来自机制而非 λ_bi。

## R122 逐任务缺口定位（200ep P0，U20 vs 官方 B0，3 seeds 配对）

均值判据已过，但"每个任务都更好"没有过，而且缺口的位置非常集中（工具 `research/tools/per_task_vs_baseline.py`，官方矩阵取自 `phase_summary.json`）：

| 任务 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ΔAccuracy (pp) | +8.20 | +5.80 | +4.00 | +1.13 | +2.20 | +0.27 | **−1.03** | **−2.20** | **−1.87** | **−3.87** |
| ΔForgetting (pp) | −8.20 | −2.47 | −4.43 | −1.67 | −1.97 | −0.97 | −1.20 | −2.30 | −3.30 | 0.00\u2020 |

\u2020 末任务不可能被遗忘（其最终精度即峰值），该项恒为 0，是所有方法共有的结构而非本方法的成绩。
**精度更优 6/10，遗忘更低 9/10，两者同时更优 6/10。** 均值 ΔA +1.263、ΔF −2.650 全部由前 6 个任务贡献；任务 6–9 的精度是**学到时就低**（末任务 9 的 dA = 最终精度 − 官方最终精度，无遗忘成分）⇒ 这是**塑性/峰值**缺口，不是保持缺口，与 R46 的 `ΔP_slope` 方向一致。

**由此得到的可检验预测**：把蒸馏剂量按"已存标签空间占比"衰减（C30）应当抬升任务 6–9 的峰值，代价是把一部分 F 盈余换成 A。当前 F 盈余 −2.53（≈4.7× REF 边际）给了这个交换充足的空间。

## R123 后段缺口来自传输项，不是蒸馏权重（决定性分解）

对齐控制与 H6/U20 的 `lambda_bi` 相同（2.95），差别只有传输开关 ⇒ 两者对同一官方基线的逐任务差，直接给出传输项的逐任务效应：

| 任务 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 对齐控制（无传输）ΔA | −2.93 | −0.37 | −1.07 | +1.00 | +0.50 | +1.20 | +1.33 | +1.97 | **+3.97** | **+3.43** |
| U20（有传输）ΔA | **+8.20** | +5.80 | +4.00 | +1.13 | +2.20 | +0.27 | −1.03 | −2.20 | −1.87 | **−3.87** |
| 传输的贡献 | **+11.13** | +6.17 | +5.07 | +0.13 | +1.70 | −0.93 | −2.37 | −4.17 | **−5.83** | **−7.30** |

末任务不存在遗忘项，所以任务 9 的 **−7.30 pp 纯粹是塑性代价**。结论：**传输是沿链单调递增的交换**——旧类少时买保持，旧类多时付塑性。因此**降低 `lambda_bi` 不是正确杠杆**（对齐控制已经在同一 `lambda_bi` 上，却把最后两个任务学得比官方好 3.4–4.0 pp）；该衰减的是**传输强度本身**。

据此新增 **C31**：`_current_operator` 里把 blend 乘上 `g(f)`，即 `P_eff = (1−b·g) I + b·g·P`（`--apg-frac-mode/--apg-frac-kappa`）。选 blend 而非 `beta`，因为 blend 是把算子朝单位阵插值——正是对齐控制所测的那条消融方向。κ=0 时 `g≡1`，钳位与分支退化为原算术，逐位同一。预测：任务 7–9 精度 +2~4 pp，任务 0–2 让出 1–3 pp 保持，F 边际缩小但仍为负。若任务 7–9 不动，则缺口确实在蒸馏权重、C30 才是正确分支。

## 候选裁决汇总（截至 R121）

| 候选 | 接口 | 结果 | 状态 |
|---|---|---|---|
| C13 尺度归一化蒸馏 | `--lossnorm c13` | 10ep P0 −0.11/−0.01/+0.07（噪声内） | NEEDS_REVISION（全局标量非 Mahalanobis） |
| C14 刷新时域归一 | `--apg-refresh-mode horizon` | 10ep 双协议 ≤0.1pp | 降级诊断 |
| APG k_norm | `--apg-k-norm 1` | 10ep、30ep 均 ≤0.10pp | 降级诊断 |
| C18 索引无关激活 | `--lebt-onset ready` | P0 F +2.12 vs B0（预测否证）；P3 F −0.70 | **DISCARD**（R91） |
| C21 固定保护类数激活 | `--lebt-onset count --lebt-onset-classes 50` | P0 逐位等于参照（实现验证成功）；P3 三项全差 | **DISCARD**（R95） |
| B0-H6WEIGHT 因子格 | `--arm B0-H6WEIGHT` | A_last 63%、A_inc 86% 来自 λ_bi；F 3/3 更差 | **控制组，已闭合** |
| 缺格 (λ_bi=5.0 + 传输) | `--lambda-bi 5.0` | 接口已实现，未运行 | 待排 |
| **C28 索引无关 APG 激活** | `--apg-onset count --apg-onset-classes 20` | 10ep P0 单 seed +0.13/+0.03/−0.35（门语义已由计数器证实） | **NULL**（R121）；10ep 首级已完成，不再进阶 |
| **U20 LEBT 延迟到 20 旧类** | `--lebt-onset count --lebt-onset-classes 20` | P0 200ep 三向 +1.081/+1.191/−2.525；10ep 首筛补跑中 | **主候选**；阶梯缺 10ep 正在补 |
| **C30 剂量随已存标签占比衰减** | `--lebt-frac-mode inv --lebt-frac-kappa 1` | 实现完成，κ=0 与参照逐位同一（待核）；10ep P0 首级已排队 | **新候选**（R122）；目标是任务 6–9 的峰值缺口 |
| **C31 传输强度随已存标签占比衰减** | `--apg-frac-mode cube --apg-frac-kappa 1` | 实现完成，10ep 首级待排 | **新候选**（R123）；选用 `cube` 形状（f=0.5 时仍 0.875、f=0.9 时 0.271），因为代价随已存均值数增长而在 64 维秩饱和处才陡升 |

## 唯一目标

修改 H6-RESET/H6_eff 内部数学机制，消除 task ID、任务数、类别划分、任务顺序与训练协议依赖；每个预注册协议分别严格超过协议匹配官方 BiCyc B0 的 `A_last/A_inc` 并降低 `F_last`。原始 H6 只作诊断参照，不是验收基线。

## 预注册协议（代码事实）

| ID | 任务数 × 每任务类数 | 官方类顺序 | 说明 |
|---|---|---|---|
| P0 | 10 × 10 | `dataset_config.py` canonical 100 类切片 | T10 / B0-Inc10 |
| P3 | 20 × 5 | 同一 canonical 顺序切片 | T20 / B0-Inc5 |
| ~~P4~~ | ~~5 × 20~~ | — | **已撤销（R109）**：从未预注册，代码与实验安排中已移除；产物归档 `runs/_ABANDONED_P4_protocol_20261214/` |

两个协议 flat order sha256 均为 `88fdb256f51cc112808cfccd27366a30619edd365cab0a582a93801dcddbd6e4`（H6 与官方 `73c9717` 两侧回读一致；`997a048a…` 已作为无依据常量被 R43 修正）。

## 已核验证据

- **Gate 0 通过**：H6-RESET 200ep seeds 0/1/2 原始矩阵 sha256 全部匹配；commit `e7b2946`、base config hash `2d93f81d…b287`、`bicyc_lebt_apg`、IUSM 关闭（audit events=0）、worktree clean。
- **官方 B0 200ep** seeds 0–4 原始矩阵 sha256 匹配；upstream `73c9717621cfdb9d47d2a07b74809b1c2156a046`，branch `full-budget-repro-v1@989ebd3a`，`approach=bicyc`。
- **数据身份同一**：train md5 `16019d7e…`、test md5 `f0ef6b0a…`，与 B0 preflight 完全一致。
- **canonical evaluator 与原文 Eq.(27) 逐项一致**（本次从 BiCyc 附录 A.3.2 逐字复核，含 `[·]_+` 截断与 `|C_i|` 加权）。

### T10 / 200ep（3 seeds）

| | A_last | A_inc | F_last |
|---|---:|---:|---:|
| H6-RESET | 53.317 ± 0.253 | 66.026 ± 0.108 | 14.290 ± 0.771 |
| Official B0（配对 0–2） | 51.883 ± 0.309 | 64.491 ± 0.052 | 14.913 ± 0.470 |
| paired mean Δ | +1.433 | +1.535 | −0.623 |

状态：**T10 VERIFIED_H6_REFERENCE / F_LAST_DIRECTIONAL_NOT_ROBUST**（F_last 三 seed 中 seed 0 反向，效应 ≈1.1× B0 自身 sd）。

## R46 新结论（塑性/保持分解）

三 seed 同向：H6 的收益**全部在保持**（ΔR_end +1.08/+1.60/+2.51），代价是塑性沿链衰减更快（ΔP_slope −0.43/−0.50/−0.58 pp/任务）、末任务精度更低（−0.40/−0.50/−2.80）。工具 `research/tools/decompose_matrix.py`。

**重要修正（23:19 新增）**：10ep 配对显示 P0 的 `ΔP_slope` 仅 +0.01/+0.24（几乎相同），而 `ΔR_end` 仍 +2.4。
⇒ **塑性交换只在长预算（200ep）显现，短预算看不到**。因此 10ep 不能用于裁决该假说，只能用 200ep 或 ≥30ep。

## 当前候选

| 候选 | 接口 | run config hash | 状态 |
|---|---|---|---|
| H6-RESET（参照） | `--lossnorm off --apg-k-norm 0` | `c97379ecb865…` | 冻结身份 |
| C13 | `--lossnorm c13` | `c506bbbdb2b7…` | NEEDS_REVISION（R10；全局标量与 Mahalanobis 原则不符） |
| APG k_norm | `--apg-k-norm 1` | `056b158c5992…` | 10ep 筛选中 |
| B0-H6WEIGHT（控制组） | `--arm B0-H6WEIGHT` | 官方路径 | **200ep × 3 seeds 运行中** |

**B0-H6WEIGHT 的归因边界（必须写进结论）**：`bicyc.py` 中 `lambda_bi = lamb if lambda_bi is None else lambda_bi`，且 `self.lamb` 全仓库无其他引用 ⇒ 同时给 `--lambda-bi` 时 `--lamb` **惰性**。该控制组真正隔离的唯一变量是 **`λ_bi: 5.0 → 2.95`**。

## 10ep 配对筛选（进行中，23:19 快照）

| P0 | A_last | A_inc | F_last | Δ vs B0 |
|---|---:|---:|---:|---|
| H6 s0 | 19.25 | 30.74 | 9.10 | +2.03 / +0.96 / −0.58 |
| B0 s0 | 17.22 | 29.78 | 9.68 | — |
| H6 s1 | 19.54 | 30.89 | 8.94 | +2.19 / +0.92 / −1.00 |
| B0 s1 | 17.35 | 29.97 | 9.94 | — |

P3 H6REF s0/s2 已完成（A_last 8.39/8.14），**P3 官方基线尚未完成** ⇒ P3 暂不可裁决。

## 阻塞与故障记录

- **GPU0 硬件故障**：`CUDA error: an illegal instruction was encountered`（用户手册亦标注 gpu0 不稳定）。受影响 run 已移入 `_aborted_gpu0_fault_20261213/`，队列迁移 GPU7。**不要再用 GPU0。**
- 首次 200ep 发射因远程算术未展开导致三作业同卡，已终止并归档 `_aborted_wrong_gpu_20261213/`。
- 服务器 GPU 4–7 属其他用户（sjc），可能被抢占；10ep 任务可容忍重跑，200ep 任务放在 GPU 1–3。

## 恢复顺序

读本文件 → `research/ITERATION_LOG.md`（含 R38–R47）→ `research/autoresearch/round46_plasticity_retention_split.json` → `research/literature_v2/SYNTHESIS_RE_READ.md` → `research/gate0/GATE0_REPORT.md` → 再查 GitHub HEAD 与服务器 run 目录。
