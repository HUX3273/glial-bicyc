# H6-TCR v1 — 30ep 配对矩阵执行结果

**Status:** `EXECUTED / MIXED-NEUTRAL`。12/12 run 完成且身份审计通过；本轮不是 Gate，不授权 200ep。
**Code:** `31ea69839e9e6513783240a7da7ce1df14e27f76`（clean）
**Profile:** `H6_GENERALIZATION/profiles/h6_tcr_v1.json`，SHA256 `4e3a5cea6f45abb40cf5f1eb620e080c2ae5a51c3bb50c54dfa863d67afd8ee9`
**Run root:** `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tcr_v1_20261210`

## 0. 结论摘要

1. **12/12 候选 run 全部完成**，`run_record.status=COMPLETED`，`task_proj_runtime.passed=true`，commit/profile/类别顺序/数据 MD5 全部一致，repo clean。
2. **同基线路径对照（P1/P2/P3，Stage2 `ee9a32b`，TCR 关闭）上，H6-TCR v1 基本是 null result。** 静态 diff 显示训练路径的改动全部位于 `GLIA_H6_TCR` 分支之后；TCR 关闭时 `_current_operator` 的 `has_global` 分支与旧实现代数等价。
   - `A_last`：P1 −0.01、P2 −0.13、P3 −0.01 pp；P1/P2 三个 seed 全部为负，P3 1/3 为正。
   - `A_inc`：−0.11 / −0.18 / −0.06 pp。
   - `F_last`：−0.10 / −0.06 / −0.05 pp（负值表示遗忘略降，3/3 seeds 方向一致，但幅度均小于 0.2pp）。
   - 没有达到“三项指标同时优于 H6”的目标，也没有出现可解释的实质增益。
3. **P0 不能作为 TCR 的证据。** P0 的 H6 30ep 控制来自 FSCCL-61 stage1c 的 cross-build：前 5 个任务的 diag 逐位相同（delta 0.00），但从 task 5 开始分叉（task0 在 row 5 为 60.53 vs 53.17）。TCR 的 APG 路由要到 task 6 才启用，task 5 没有可用路径；因此 P0 的 `task0 −10.67pp`、`A_last +1.88pp` 不能归因于 TCR，只能作为描述性记录。
4. **投影诊断显示机制确实在运行**：T10 每个旧任务 basis rank=8，T20 rank=4；风险值集中在 0.70–0.88，λ 范围约 0.38–1.0；λ=1.0 饱和计数 P0 3/44、P1 4/44、P2 10/44、P3 37/189。诊断路径和 runtime 断言均通过。
5. **Stage2R-R1 服务器复审有一个必须裁决的失败项**：18/18 30ep run VALID、125 个输入文件快照前后一致、Official B0 5/5 `REUSE_VERIFIED`；H6 为 **0/3 `REUSE_REJECTED`**，唯一失败项是 `batch_size_cross_check`（`run_record.argv` 没有 `--batch-size`，args dump 为 256）。这不是指标错误，是复用身份规则的 fail-closed 分支与历史 argv 记录不全的冲突。

## 1. 执行与身份

| 项目 | 值 |
|---|---|
| 协议 | P0 canonical T10；P1 permutation A T10；P2 permutation B T10；P3 canonical T20 |
| 预算 | 30 ep/task，batch 256 |
| seeds | 0 / 1 / 2 |
| GPU | 1 / 3 / 4 / 5 / 6 / 7（GPU 0、2 排除） |
| 数据 | train `16019d7e3df5f24257cddd939b257f8d`；test `f0ef6b0ae62326f3e7ffdfab6717acfc` |
| 类别顺序 SHA | P0/P3 `997a048a…`；P1 `f6d9351e…`；P2 `3fa848d6…` |
| 测试 | Stage2R-R1 33/33；TCR 6/6；GLIA61 8/8；合计 47/47 |
| 运行签名 | 12/12 `task_proj_runtime.passed=true`；`task_proj_calls = T` |

逐 run 身份、acc_tag SHA、run_config_hash 见 `runs.csv`。

## 2. 主结果（3 seeds，mean ± std）

| 协议 | 臂 | A_last | A_inc | F_last (F10/F20) | F_old (F9/F19) |
|---|---|---|---:|---:|---:|---:|
| P0 | **H6-TCR** | **36.38 ± 0.24** | **46.38 ± 0.58** | 10.00 ± 0.38 | 11.11 ± 0.42 |
| P0 | H6* | 34.50 ± 0.47 | 43.25 ± 0.76 | 8.74 ± 0.29 | 9.71 ± 0.32 |
| P0 | B0* | 33.46 ± 0.43 | 42.30 ± 0.62 | 8.84 ± 0.29 | 9.82 ± 0.32 |
| P1 | **H6-TCR** | 35.78 ± 0.64 | 45.54 ± 0.11 | 9.76 ± 0.55 | 10.85 ± 0.61 |
| P1 | H6 | 35.79 ± 0.65 | 45.65 ± 0.12 | 9.86 ± 0.54 | 10.96 ± 0.60 |
| P1 | B0 | 32.41 ± 0.63 | 41.76 ± 0.26 | 9.35 ± 0.37 | 10.39 ± 0.41 |
| P2 | **H6-TCR** | 33.76 ± 0.93 | 44.59 ± 0.69 | 10.83 ± 0.29 | 12.03 ± 0.32 |
| P2 | H6 | 33.89 ± 0.97 | 44.78 ± 0.67 | 10.89 ± 0.35 | 12.10 ± 0.38 |
| P2 | B0 | 30.85 ± 1.01 | 41.02 ± 0.42 | 10.17 ± 0.65 | 11.30 ± 0.72 |
| P3 | **H6-TCR** | 22.15 ± 0.52 | 34.65 ± 0.85 | 12.50 ± 0.34 | 13.16 ± 0.35 |
| P3 | H6 | 22.16 ± 0.57 | 34.71 ± 0.92 | 12.56 ± 0.36 | 13.22 ± 0.38 |
| P3 | B0 | 19.19 ± 0.35 | 29.65 ± 0.82 | 10.46 ± 0.59 | 11.01 ± 0.62 |

\* P0 的 H6/B0 是 30ep 历史控制：H6 来自 FSCCL-61 stage1c `h6eff_30ep`，B0 来自官方 30ep 控制（commit `73c9717…`）。P1–P3 控制来自 Stage2 `ee9a32b` 的 30ep 矩阵，TCR 关闭；`ee9a32b..31ea698` 的训练路径 diff 全部在 `is_tcr` 守卫内，基线分支逐项保持等价。

**口径**：`A_inc = mean(diag)`；`F_last = mean(diag − final)`（含末任务，T10 即 F10、T20 即 F20）；`F_old` 去掉末任务（F9/F19）。不把“后续重新评估的旧任务最大值”当作 best。

## 3. 配对差值 vs H6（3 seeds，mean ± std，正方向 seed 数）

| 协议 | ΔA_last | ΔA_inc | ΔF_last | ΔF_old | 备注 |
|---|---:|---:|---:|---:|---|
| P0* | +1.88 ± 0.36 (3/3) | +3.13 ± 0.29 (3/3) | +1.25 ± 0.08 (3/3) | +1.39 ± 0.09 (3/3) | cross-build，不可归因 |
| P1 | −0.01 ± 0.02 (0/3) | −0.11 ± 0.02 (0/3) | −0.10 ± 0.02 (0/3) | −0.11 ± 0.02 (0/3) | null，遗忘略降 |
| P2 | −0.13 ± 0.07 (0/3) | −0.18 ± 0.05 (0/3) | −0.06 ± 0.07 (0/3) | −0.06 ± 0.08 (0/3) | null，遗忘略降 |
| P3 | −0.01 ± 0.06 (1/3) | −0.06 ± 0.08 (1/3) | −0.05 ± 0.03 (0/3) | −0.06 ± 0.03 (0/3) | null，遗忘略降 |

对 B0 的配对差值（P1/P2/P3）为 `ΔA_last +2.91~+3.37`、`ΔA_inc +3.57~+5.00`、`ΔF +0.41~+2.15`，即 TCR 仍显著优于官方 B0；但这来自 H6 底座，不是 TCR 的新增贡献。

## 4. 逐任务 final 差值（TCR − H6，3 seeds 均值）

- **P1**：`+0.10, −0.13, +0.40, −0.07, −0.03, +0.27, −0.10, +0.23, −0.47, −0.33`
- **P2**：`−0.03, −0.13, +0.27, −0.33, +0.03, +0.37, +0.03, −0.80, −0.03, −0.63`
- **P3**：`0.00, +0.07, −0.20, −0.20, −0.07, +0.27, −0.07, +0.07, −0.00, +0.27, +0.13, −0.20, +0.33, 0.00, +0.20, −0.33, −0.20, +0.07, −0.07, −0.20`
- **P0（描述性，不可归因）**：`−10.67, −2.60, +1.63, +5.23, +1.30, +5.30, +0.93, +5.50, +2.53, +9.60`

P0 的 task0 轨迹在 row 0–4 与 H6 控制逐位一致（`84.27, 77.17, 72.87, 69.30, 64.60`），row 5 首次分叉（`53.17` vs `60.53`）。TCR 的 APG CE 路由最早在 task 6 生效，task 5 没有可用路径，因此这个分叉说明 P0 控制本身在 task 5 就与候选不是同一行为，不能用它解释 TCR。

## 5. 投影诊断

- **T10**：每个旧任务一个 basis，rank=8；边界为 10 类一段（`[0,10] … [80,90]`）。
- **T20**：每个旧任务 rank=4，边界为真实的 5 类一段；task 19 时有 19 个旧任务。
- **风险**：T10 约 0.78–0.88，T20 约 0.64–0.85；分布压缩，softmax 后 λ 仍有 0.38–1.0 的跨度。
- **λ 饱和**：P0 `3/44`、P1 `4/44`、P2 `10/44`、P3 `37/189` 达到 1.0。P2/P3 的饱和比例更高，说明投影预算在部分旧任务上已经顶格。
- **运行断言**：`task_proj_calls = T`，`operator_task_p_uses > 0`，`05_final_config` 五阶段一致；12/12 通过。

## 6. 解释与限制

1. **干预窗口很窄**：APG 从 task 6（T10）/ task 12（T20）才接入 CE 特征路由。T10 只有最后 4 个任务边界、T20 只有最后 8 个边界能受到 TCR 影响；前 6/12 个任务的学习轨迹与 H6 完全相同。这决定了任何端点效应都只能是“后段重分配”的间接结果。
2. **随机置换下风险近似平坦**：P1/P2 的类相似度分布没有 canonical 超类结构，softmax 权重差别小，算子接近 H6 的全局投影；因此 null 是机制可预期的，不是运行失败。
3. **P0 的 cross-build 控制不干净**：前 5 个任务 diag 一致说明数据、初始化和前段训练相同；task 5 分叉说明控制与候选在该边界已经不是同一行为。候选侧 task 5 只有 `_task_p` 的构建（probe 在 task 2–4 已运行且未改变轨迹），APG 路由要到 task 6 才生效，adapter 路径也只在 naive 臂使用 `_current_operator`；因此这个分叉只能来自控制与候选的非 TCR 差异。P0 的 +1.9 A_last / −10.7 task0 只能作为“值得用同基线控制复核的结构信号”，不能写成 TCR 结论。
4. **P0 200ep 锚点不可比**：H6 200ep `A_last 53.32 / F_last 14.28`，B0 `52.07 / 14.79`；30ep 候选 `36.38 / 10.00`。预算和协议不同，不做差值解释。
5. **30ep 不是 Gate**：本轮不判定 Gate A/B/C，也不能外推到 200ep。

## 7. 建议（待 Brain 裁决）

1. **不进入 200ep，不启动 autoresearch。**
2. **只做一次 H6 内部参数调整**，不要换机制家族：建议 `GLIA_APG_TASK_MIX` 0.5 → 0.75（提高 task-conditioned 投影占比，保持 `TASK_BASE=0.75`、`K=8`、`TEMP=0.1` 不变），然后重跑同一 12-run 矩阵。理由：当前 0.5 的混合把一半算子留在 H6 全局投影上，实测效应只有 0.1pp；这是最小可归因的强度调整。
3. **P0 若要解释，需一个同基线 P0 H6 30ep 控制**（3 runs，TCR 关闭、同一 commit）。这与“不重跑旧控制”冲突，必须由 Brain 明确授权；否则 P0 永远只能标 `descriptive`。
4. **R1 H6 复用状态需要裁决**：是恢复“argv 沉默不算冲突”的 R1 语义（args dump 已记录 256），还是保留严格双源规则并把 3 个 H6 P0 标为 `MISSING_SOURCE_EVIDENCE`。两种都不影响已重算的 30ep 指标，但影响 P0 身份表述。

## 8. 产物

- `aggregate.json`：逐协议、逐 seed、逐任务、配对差值、诊断汇总。
- `runs.csv`：12 个 run 的身份、指标、acc_tag SHA、class-order SHA、profile SHA、commit、dirty、runtime 状态、数据 MD5。
- 服务器原始 run 目录：`/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tcr_v1_20261210/`（含 `audit/task_projection_diagnostics.jsonl`、`summary.json`、`acc_tag`）。
- Stage2R-R1 审计 JSON：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl76/stage2r_r1_audit_20261210.json`。
