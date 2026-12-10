# FSCCL-76 Stage 2R · Forgetting 完整性与 P0 身份补充审计

**状态：** `STAGE2R-R1_PASS`（离线审计，30ep 证据完整重算通过，P0 复用身份 8/8 通过，只读性覆盖全部 125 个被读输入；200ep 未启动）  
**日期：** 2026-12-10（UTC+8）  
**执行分支：** `fsccl76-h6-generalization-audit`  
**基线 HEAD：** `a91662cb4bafdfeeff7ca744056c52918a383d59`  
**本轮审计脚本 commit：** 见 §10；运行证据 HEAD 仍为 Stage 2 的 `ee9a32b`  
**授权范围：** 仅离线审计、指标重算、脚本与文档；未启动任何训练，未修改任何历史 run 文件。

---

## 0. 结论摘要

1. **A_last / A_inc / F9 / F10 / F19 / F20 全部可从原始 `acc_tag` 重算，18/18 run 的 `recomputed − summary` 差值为 0.00e+00 pp。**
2. **H6 的 30ep 遗忘代价不是均匀分布的**：绝大部分集中在最早期任务，尤其 task 0（三个协议分别为 +9.13 / +6.57 / +14.07 pp，9/9 配对 seed 均为正）；中段任务（task 3–4）H6 反而遗忘更少（−2.0 ~ −5.5 pp）。净效应才是 +0.57 / +0.80 / +2.20 pp 的 F_old 恶化。
3. **P3 的 10ep→30ep 差距没有实质收敛**：ΔF19 从 +2.33 变为 +2.13，ΔF20 从 +2.21 变为 +2.02；两臂绝对遗忘都下降约 1.1–1.4 pp，差距只缩小约 0.2 pp。这只能作为描述性证据，不能写成“遗忘随预算增加自然收敛”。
4. **P0 历史结果身份全部通过**：Official B0 seeds 0–4、H6-RESET seeds 0–2 共 8 个 seed 均为 `REUSE_VERIFIED`；H6 seed 3/4 仍为未运行。
5. **发现一处历史口径不一致**：Official B0 的 `Forget` 字段是 **F9（仅旧任务）**，H6-RESET 的 `Forget` 字段是 **F10（含最后任务，除以 T）**。两者相差 T/(T−1)=1.111 倍，跨臂直接比较会被系统性放大 11.1%。本报告不再使用未归一化的 `Forget`。
6. 200ep 仍未授权、未启动；本轮不构成 Gate 裁决。
7. **Stage 2R-R1（审计完整性加固）已完成**：只读性快照从 118 个文件扩到 125 个（覆盖此前漏登记的 Official phase_summary、两处 CIFAR 数据文件、H6 冻结 profile、H6 runner），H6 数据身份改为按该 run 自身元数据追溯而非沿用 B0 路径；重跑后 **所有科学指标逐位不变**（数值 diff = 0），8/8 P0 仍为 `REUSE_VERIFIED`。详见 §11。

---

## 1. 输入与身份

| 项目 | 值 |
|---|---|
| 30ep run root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl76/stage2_validation30_20261210` |
| 10ep smoke root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl76/stage1_smoke_r3_20261210` |
| Official B0 root | `/data/hxz/official_repro/full_budget_repro_v1/official` |
| Official preflight | `/data/hxz/official_repro/full_budget_repro_v1/preflight.json` |
| Official baseline | `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/official5_paired_baseline.json` |
| H6-RESET root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep` |
| 指标容差 | `1e-6 pp` |

冻结身份（逐 run 校验，见 `stage2r_forgetting_audit.json` → `validation_runs[].checks`）：

- B0 base hash：`72a78fab...d25944c2`
- H6 P1/P2 base hash：`2d93f81d...9a1b287`
- H6 P3 base hash：`a6b4d217...9b577f4`
- P1/P2/P3 class order SHA：`f6d9351e...` / `3fa848d6...` / `997a048a...`

---

## 2. Stage 2R-A：18 run 完整性

| 检查项 | 结果 |
|---|---|
| 期望 run 数 / 找到 / 有效 | 18 / 18 / **18** |
| acc_tag 存在且可读 | 18/18 |
| acc_tag 维度（P1/P2 10×10，P3 20×20） | 18/18 |
| 上三角为零（因果矩阵） | 18/18 |
| acc_tag SHA256 与 summary 一致 | 18/18 |
| base_config_hash 与协议身份一致 | 18/18 |
| class order SHA 与协议清单一致 | 18/18 |
| epoch budget = 30 | 18/18 |
| repo dirty = false | 18/18 |
| task audit 行数 = 2×T 且无 errors | 18/18 |
| `failure.json` 不存在 | 18/18 |
| H6 P3 `task_proj_runtime.passed=true`、`task_proj=0.0`、分支未触发 | 6/6（P3 三个 seed × 收尾审计） |

无 `INVALID_OR_INCOMPLETE_EVIDENCE`，无静默跳过。

---

## 3. Stage 2R-B：从原始 acc_tag 重算

18 个 run 的 `max|recomputed − summary|` 全部为 **0.00e+00 pp**（原始矩阵以 6 位小数写入，重算与 summary 完全一致，连浮点尾差都没有）。

| Protocol | Method | seed | A_last | A_inc | F_old | F_last |
|---|---|---:|---:|---:|---:|---:|
| P1 | B0 | 0 | 31.810 | 41.490 | 10.756 | 9.680 |
| P1 | B0 | 1 | 32.360 | 41.780 | 10.467 | 9.420 |
| P1 | B0 | 2 | 33.060 | 42.010 | 9.944 | 8.950 |
| P1 | H6 | 0 | 35.040 | 45.520 | 11.644 | 10.480 |
| P1 | H6 | 1 | 36.170 | 45.750 | 10.644 | 9.580 |
| P1 | H6 | 2 | 36.160 | 45.680 | 10.578 | 9.520 |
| P2 | B0 | 0 | 29.690 | 40.600 | 12.122 | 10.910 |
| P2 | B0 | 1 | 31.340 | 41.030 | 10.767 | 9.690 |
| P2 | B0 | 2 | 31.520 | 41.430 | 11.011 | 9.910 |
| P2 | H6 | 0 | 32.770 | 44.010 | 12.489 | 11.240 |
| P2 | H6 | 1 | 34.500 | 45.050 | 11.722 | 10.550 |
| P2 | H6 | 2 | 34.400 | 45.270 | 12.078 | 10.870 |
| P3 | B0 | 0 | 19.090 | 30.040 | 11.526 | 10.950 |
| P3 | B0 | 1 | 19.580 | 30.210 | 11.189 | 10.630 |
| P3 | B0 | 2 | 18.900 | 28.710 | 10.326 | 9.810 |
| P3 | H6 | 0 | 22.790 | 35.760 | 13.653 | 12.970 |
| P3 | H6 | 1 | 21.990 | 34.330 | 12.989 | 12.340 |
| P3 | H6 | 2 | 21.690 | 34.050 | 13.011 | 12.360 |

同时交叉校验：重算结果与 `FSCCL76/audit.py::matrix_metrics` 的独立实现逐项一致（差 ≤1e-12），且每 run 的 `forget_task` / `mean_final` 与 summary 中同名数组逐元素一致。

### 3.1 定义口径

- `best_i = max(a[k,i], k ≤ i)`，`final_i = a[T-1,i]`，`forget_i = best_i − final_i`
- `F9/F19 = mean(forget_i, i < T−1)`（仅旧任务）
- `F10/F20 = mean(forget_i, i ≤ T−1)`（最后任务恒为 0）
- 单位统一为百分点（pp）。

---

## 4. Stage 2R-C：逐任务配对遗忘

分组边界在查看任何结果之前按 task index 固定：

- T=10：early `[0,1,2]`、mid `[3,4,5]`、late_old `[6,7,8]`、last `[9]`
- T=20：early `[0..5]`、mid `[6..12]`、late_old `[13..18]`、last `[19]`

`ΔF = forget_i(H6) − forget_i(B0)`，正值代表 H6 遗忘更多。

### 4.1 逐任务汇总（H6−B0，3 seeds 配对）

**P1 (T=10)**

| task | mean ΔF | std ΔF | +seeds | −seeds | worst seed ΔF | mean Δfinal |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | +9.133 | 1.531 | 3 | 0 | +10.300 | -9.133 |
| 1 | +0.600 | 0.608 | 3 | 0 | +1.300 | +1.467 |
| 2 | +0.967 | 2.026 | 2 | 1 | +2.600 | +1.367 |
| 3 | -2.033 | 1.102 | 0 | 3 | -0.900 | +3.600 |
| 4 | -5.467 | 1.234 | 0 | 3 | -4.100 | +5.333 |
| 5 | +1.333 | 1.834 | 2 | 1 | +3.400 | +7.067 |
| 6 | -0.133 | 1.721 | 2 | 1 | +1.100 | +4.967 |
| 7 | +1.067 | 0.929 | 2 | 0 | +1.700 | +6.833 |
| 8 | -0.367 | 0.907 | 1 | 2 | +0.600 | +8.400 |
| 9 | +0.000 | 0.000 | 0 | 0 | +0.000 | +3.900 |

**P2 (T=10)**

| task | mean ΔF | std ΔF | +seeds | −seeds | worst seed ΔF | mean Δfinal |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | +6.567 | 0.493 | 3 | 0 | +6.900 | -6.567 |
| 1 | +3.233 | 0.850 | 3 | 0 | +4.100 | -1.100 |
| 2 | -0.100 | 2.193 | 2 | 1 | +1.800 | +2.467 |
| 3 | -2.633 | 2.359 | 0 | 3 | -0.400 | +3.600 |
| 4 | -4.667 | 1.484 | 0 | 3 | -3.400 | +5.333 |
| 5 | +2.167 | 1.701 | 3 | 0 | +4.100 | +4.333 |
| 6 | +1.167 | 0.666 | 3 | 0 | +1.600 | +4.300 |
| 7 | +1.933 | 1.266 | 3 | 0 | +2.900 | +7.200 |
| 8 | -0.500 | 1.000 | 1 | 2 | +0.500 | +4.233 |
| 9 | +0.000 | 0.000 | 0 | 0 | +0.000 | +6.600 |

**P3 (T=20)**

| task | mean ΔF | std ΔF | +seeds | −seeds | worst seed ΔF | mean Δfinal |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | +14.067 | 2.603 | 3 | 0 | +16.600 | -14.067 |
| 1 | +5.800 | 0.529 | 3 | 0 | +6.400 | -4.533 |
| 2 | +1.667 | 1.447 | 2 | 0 | +2.600 | -0.333 |
| 3 | +1.933 | 0.611 | 3 | 0 | +2.600 | -1.333 |
| 4 | +0.200 | 1.039 | 2 | 1 | +0.800 | +0.467 |
| 5 | +3.533 | 2.838 | 3 | 0 | +6.600 | -2.400 |
| 6 | -2.067 | 3.331 | 1 | 2 | +0.600 | +2.400 |
| 7 | +0.000 | 2.750 | 2 | 1 | +2.400 | +0.400 |
| 8 | -0.600 | 1.217 | 1 | 2 | +0.800 | +1.667 |
| 9 | -2.467 | 2.248 | 0 | 2 | +0.000 | +2.933 |
| 10 | +4.133 | 2.914 | 3 | 0 | +7.400 | +2.867 |
| 11 | +4.067 | 1.922 | 3 | 0 | +5.800 | +3.200 |
| 12 | +2.600 | 2.506 | 3 | 0 | +5.200 | +4.067 |
| 13 | +2.333 | 0.416 | 3 | 0 | +2.800 | +10.333 |
| 14 | +0.400 | 1.249 | 2 | 1 | +1.400 | +8.800 |
| 15 | +3.600 | 1.908 | 3 | 0 | +5.400 | +5.933 |
| 16 | +1.933 | 2.194 | 3 | 0 | +4.400 | +9.800 |
| 17 | -0.133 | 1.617 | 2 | 1 | +0.800 | +8.600 |
| 18 | +0.867 | 1.858 | 2 | 1 | +2.400 | +8.933 |
| 19 | +0.000 | 0.000 | 0 | 0 | +0.000 | +11.600 |

### 4.2 任务阶段分组

| Protocol | 分组 | task indices | mean ΔF |
|---|---|---|---:|
| P1 | early | [0, 1, 2] | +3.567 |
| P1 | mid | [3, 4, 5] | -2.056 |
| P1 | late_old | [6, 7, 8] | +0.189 |
| P1 | last | [9] | +0.000 |
| P1 | all_old | [0, 1, 2, 3, 4, 5, 6, 7, 8] | +0.567 |
| P2 | early | [0, 1, 2] | +3.233 |
| P2 | mid | [3, 4, 5] | -1.711 |
| P2 | late_old | [6, 7, 8] | +0.867 |
| P2 | last | [9] | +0.000 |
| P2 | all_old | [0, 1, 2, 3, 4, 5, 6, 7, 8] | +0.796 |
| P3 | early | [0, 1, 2, 3, 4, 5] | +4.533 |
| P3 | mid | [6, 7, 8, 9, 10, 11, 12] | +0.810 |
| P3 | late_old | [13, 14, 15, 16, 17, 18] | +1.500 |
| P3 | last | [19] | +0.000 |
| P3 | all_old | [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18] | +2.204 |

### 4.3 结构事实（只描述，不解释机制）

1. **task 0 单独贡献了几乎全部净代价**：P1 +9.13、P2 +6.57、P3 +14.07 pp，且 9/9 配对 seed 全为正，std 仅 0.49–2.60。
2. **中段 task 3–4 方向相反**：P1 −2.03 / −5.47，P2 −2.63 / −4.67，9/9 为负。即 H6 在训练第 4–5 个任务时，对更早任务的保留优于 B0。
3. **首任务 diag 完全一致**：9 个配对里 `a[0,0]` 两臂逐位相同（P1 s0 均为 80.00、P2 s0 均为 71.00、P3 s0 均为 89.60 等），因此 task 0 的 ΔF 与 Δfinal 恰好互为相反数（+9.133 / −9.133）。这与“H6 的 LEBT/APG 从 task 5/6 才启用，首任务训练路径两臂相同”的既有实现事实一致，也说明 task 0 上的差异是**保持能力**差异，不是**习得能力**差异。
4. **末端任务恒为 0**：按定义 `forget_{T−1}=0`，表中 P1 task 9、P3 task 19 均为 0.000，H6 在末端任务上的收益体现在 Δfinal（P1 +3.90、P2 +6.60、P3 +11.60）。
5. **后半段旧任务（late_old）小幅为正**：+0.19 / +0.87 / +1.50，是净代价的次要来源。

> 解释边界：以上只说明遗忘代价在任务维度上的分布与跨 seed 稳定性。它不支持任何“已定位损伤机制”的结论，也不构成本轮引入门控、保护系数或 task-specific 修正的理由。

---

## 5. Stage 2R-D：P3 10ep 与 30ep 的差距

**这两个预算来自独立训练 run，不是同一训练过程的中途 checkpoint。** 下表仅为“同 seed、不同训练预算”的横向描述。

| 指标 | B0 10ep | B0 30ep | H6 10ep | H6 30ep | Δ(10ep) | Δ(30ep) | Δ 的变化 |
|---|---:|---:|---:|---:|---:|---:|---:|
| F19 | 12.705 | 11.526 | 15.032 | 13.653 | +2.326 | +2.126 | −0.200 |
| F20 | 12.070 | 10.950 | 14.280 | 12.970 | +2.210 | +2.020 | −0.190 |
| A_last | 7.060 | 19.090 | 8.390 | 22.790 | +1.330 | +3.700 | +2.370 |
| A_inc | 19.130 | 30.040 | 22.670 | 35.760 | +3.540 | +5.720 | +2.180 |

可描述的结论：

- 两臂绝对遗忘都随预算从 10ep 到 30ep 下降 1.1–1.4 pp，方向一致；
- 但 H6−B0 的遗忘差距只从 +2.33/+2.21 变到 +2.13/+2.02，缩小约 0.19–0.20 pp，**远小于两臂各自的绝对下降幅度**，因此不能称为收敛；
- 同一区间内塑性差距反而扩大（ΔA_last +1.33 → +3.70，ΔA_inc +3.54 → +5.72）。
- P1/P2 没有 10ep 对照，本报告不对其做任何预算趋势推断。

---

## 6. Stage 2R-E：P0 历史结果复用身份

### 6.1 Official B0（canonical T=10，`official_loader_v1`，200ep）

| seed | 状态 | A_last | A_inc | F9（重算） | F10（重算） | summary 记录的 `Forget` | acc_tag SHA256 |
|---:|---|---:|---:|---:|---:|---:|---|
| 0 | `REUSE_VERIFIED` | 52.100 | 67.090 | 16.656 | 14.990 | 16.655556（=F9） | `6105af8e6577788c…` |
| 1 | `REUSE_VERIFIED` | 52.020 | 66.430 | 16.011 | 14.410 | 16.011111（=F9） | `a12b8f8aff7644db…` |
| 2 | `REUSE_VERIFIED` | 51.530 | 66.870 | 17.044 | 15.340 | 17.044445（=F9） | `d7df4fb33fdf0085…` |
| 3 | `REUSE_VERIFIED` | 51.990 | 67.190 | 16.889 | 15.200 | 16.888889（=F9） | `7977ce482d843792…` |
| 4 | `REUSE_VERIFIED` | 52.690 | 66.690 | 15.556 | 14.000 | 15.555556（=F9） | `57fd03b13d809533…` |
| **mean** | — | **52.066** | **66.854** | **16.431** | **14.788** | — | — |

逐项证据（5/5 seed 全部一致）：

| 证据项 | 值 |
|---|---|
| 代码 commit（`preflight.json` → `repository.commit`，dirty=false） | `989ebd3a969c9f5d9394de8e67151cc3b4d04f82` |
| upstream commit | `73c9717621cfdb9d47d2a07b74809b1c2156a046` |
| `src` git tree SHA（`_metadata/seed*.json` → `code._src_tree`） | `1cd31939d51b4733f4c7b15c71537ae6e3eabd86` |
| `src/approach/bicyc.py` blob | `b6b82e4308066d209fd40670d145b8052a4cec49` |
| `src/main_incremental.py` blob | `7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2` |
| `src/datasets/data_loader.py` blob | `9e189e571028d0711ded9e7fc6a48e5f109273b1` |
| `src/datasets/dataset_config.py` blob | `93982ecf518d202f07b480012c4626b53b213ba7` |
| `src/approach/models/resnet18.py` blob | `0be05d150fca538f79a13246f970e67c6971af6c` |
| `src/utils.py` blob | `a1ce737a39d7417bf76be05928c1fb529f38ddad` |
| `src/approach/__init__.py` blob | `bfc334c7f2c34407c4a70b208ac0f483a1786619` |
| 数据 MD5（official 数据根 `/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100`，与 FSCCL-76 数据根逐位相同） | train `16019d7e3df5f24257cddd939b257f8d` / test `f0ef6b0ae62326f3e7ffdfab6717acfc` |
| `official_loader_v1` 增强 | `RandomCrop(32,padding=4)` → `RandomHorizontalFlip()` → `TrivialAugmentWide(BILINEAR)` → `ToTensor()` → `Normalize((0.5071,0.4867,0.4408),(0.2675,0.2565,0.2761))` |
| canonical class order SHA（从 `dataset_config.py` 的 `cifar100_icarl.class_order` 解析） | `997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e` |
| 训练预算 / batch | 200 ep/task / 256 |
| 关键 args | `--approach bicyc --classifier bayes --S 64 --lamb 5.0 --lambda-bi 5.0 --lambda-cycle 2.0 --lambda-pair 0.05 --lr 0.1 --weight-decay 0.0005 --normalize --rotation --distillation projected_bi --pair-preserve` |
| 聚合证据 SHA | `official5_paired_baseline.json` `72a78fab…d25944c2`；`phase_summary.json` `bc1b7fff…177d86` |
| 指标重算差 | `A_last` ≤5.9e-7、`A_inc` ≤5.1e-7、`Forget(F9)` ≤5e-7，全部 ≤1e-6 |

### 6.2 H6-RESET（FSCCL-74 Stage 3，200ep）

| seed | 状态 | A_last | A_inc | F9（重算） | F10（重算） | summary 记录的 `Forget` | acc_tag SHA256 | summary SHA256 |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 0 | `REUSE_VERIFIED` | 53.030 | 68.210 | 16.867 | 15.180 | 15.180（=F10） | `a4311480ec240a1a…` | `b0ef9ed7d2d37cf8…` |
| 1 | `REUSE_VERIFIED` | 53.410 | 67.190 | 15.311 | 13.780 | 13.780（=F10） | `36dfa80539ce60d4…` | `9dc8cf74c3d3606c…` |
| 2 | `REUSE_VERIFIED` | 53.510 | 67.380 | 15.411 | 13.870 | 13.870（=F10） | `c0da60b0f04d61c6…` | `ab391443066d472f…` |
| **mean** | — | **53.317** | **67.593** | **15.863** | **14.277** | — | — | — |

逐项证据（3/3 seed 全部一致）：

| 证据项 | 值 |
|---|---|
| 代码 commit（`run_record.json`，dirty=false） | `e7b2946509eefe699e0246096dbd840a49a40476` |
| base config hash（summary / `config_hash.json` / 重算） | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| run config hash | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` |
| 27 项 effective config | 与 `protocol/H6_EFF_PROFILE.json` 逐字段一致（`LEBT_START=5`、`APG_START=6`、`scales=1.0×10`、`APG_BLEND=0.10`、`APG_OLD_PROJ=0.5`、`APG_OLD_MIX=0.75`、`LAMBDA_BI=2.95`、`VAR=lebt`、`GLIAL=off`、`IUSM=0`） |
| arm / IUSM | `H6-RESET`，`iusm_enabled=false`，`iusm_audit.events=0` |
| loader / dataset_config 文件 SHA256（来自 `source_manifest.json`） | `60263fd8…5be550` / `bbde4200…f37501`，与当前源码逐位一致 |
| `official_loader_v1` 增强 | 同上，与 B0 完全相同 |
| canonical class order SHA | `997a048a…` |
| 训练预算 / batch | 200 ep/task（`run_record.argv` 与 `args-*.txt` 双证，且交叉核验一致）/ 256（`args-*.txt` 明确给出，`run_record.argv` 未给该参数、不构成冲突） |
| 数据身份（R1 新增，按本 run 追溯） | root `/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100`（由 `source_manifest` pin 住的 `fsccl74/run_iusm.py` DATA 默认值解析）；train MD5 `16019d7e…`、test MD5 `f0ef6b0a…` 均实测匹配 |
| 指标重算差 | `A_last`、`A_inc`、`Forget` 均为 **0.0** |

### 6.3 一处必须记录的历史口径差异

- Official B0 的 `Forget` = 仅旧任务的均值（**F9**）；
- H6-RESET 的 `Forget` = 全部任务均值、最后任务计 0（**F10**）。

两者相差 T/(T−1)=1.111。若直接比较 16.656 与 15.180，会得到“H6 遗忘更少 1.48 pp”的错误印象；统一到 F9 后为 **16.431 vs 15.863（H6 低 0.57 pp）**。这一归一化由本轮重算首次建立，之后所有 P0 对照必须使用 F9。

> 这解释了一个表面矛盾：30ep 的 P1/P2/P3 上 H6 的 F_old 都更高，但 200ep 的 P0 canonical T10 上 H6 的 F9 更低（15.863 < 16.431）。两者预算不同、协议不同（P1/P2 是置换顺序，P3 是 T=20），**不能据此推断“遗忘会随预算消失”**。P0 在 30ep 上没有对应 run，因此不存在同协议同预算的对照。

### 6.4 P0 尚缺工作

| arm | seed | 状态 |
|---|---|---|
| H6 | 3 | 未运行，待 Brain 在 Stage 3 明确授权 |
| H6 | 4 | 未运行，待 Brain 在 Stage 3 明确授权 |

本轮未训练、未补跑、未用其他 seed 替代。

---

## 7. Stage 2R-F：统计汇总与 Gate 重申

### 7.1 主表

| Protocol | Method | A_last | A_inc | F_old | F_last |
|---|---|---:|---:|---:|---:|
| P1 T=10 | B0 | 32.410 | 41.760 | 10.389 | 9.350 |
| P1 T=10 | H6 | 35.790 | 45.650 | 10.956 | 9.860 |
| P2 T=10 | B0 | 30.850 | 41.020 | 11.300 | 10.170 |
| P2 T=10 | H6 | 33.890 | 44.777 | 12.096 | 10.887 |
| P3 T=20 | B0 | 19.190 | 29.653 | 11.014 | 10.463 |
| P3 T=20 | H6 | 22.157 | 34.713 | 13.218 | 12.557 |

| Protocol | seed | ΔA_last | ΔA_inc | ΔF_old | ΔF_last |
|---|---:|---:|---:|---:|---:|
| P1 | 0 | +3.230 | +4.030 | +0.889 | +0.800 |
| P1 | 1 | +3.810 | +3.970 | +0.178 | +0.160 |
| P1 | 2 | +3.100 | +3.670 | +0.633 | +0.570 |
| P1 | **mean** | **+3.380** | **+3.890** | **+0.567** | **+0.510** |
| P2 | 0 | +3.080 | +3.410 | +0.367 | +0.330 |
| P2 | 1 | +3.160 | +4.020 | +0.956 | +0.860 |
| P2 | 2 | +2.880 | +3.840 | +1.067 | +0.960 |
| P2 | **mean** | **+3.040** | **+3.757** | **+0.796** | **+0.717** |
| P3 | 0 | +3.700 | +5.720 | +2.126 | +2.020 |
| P3 | 1 | +2.410 | +4.120 | +1.800 | +1.710 |
| P3 | 2 | +2.790 | +5.340 | +2.684 | +2.550 |
| P3 | **mean** | **+2.967** | **+5.060** | **+2.204** | **+2.093** |

### 7.2 Gate 重申（30ep 不构成裁决）

任务书 §7.2 的 Gate A/B/C 只在 **200ep 正式矩阵（5 个 paired seed）** 上裁决。本轮 30ep 不授予任何协议的 Gate 状态。下面仅说明“如果现在按 Gate 口径读 30ep 数据会得到什么”，用于界定证据边界：

| Gate 条款 | 30ep 实际情况 | 是否满足 |
|---|---|---|
| Gate A-1：mean ΔA_last > 0 | P1 +3.380、P2 +3.040、P3 +2.967（3/3 seed 均为正） | 是 |
| Gate A-2：mean ΔA_inc > 0 | P1 +3.890、P2 +3.757、P3 +5.060（3/3 seed 均为正） | 是 |
| Gate A-3：mean ΔF_old ≤ +0.10 pp | P1 +0.567、P2 +0.796、P3 +2.204 | **否** |
| Gate A-4：mean ΔF_last ≤ +0.10 pp | P1 +0.510、P2 +0.717、P3 +2.093 | **否** |
| Gate B：5 seeds 中 ≥4/5 不恶化（F_old） | 仅有 3 seeds，且 F_old **0/3 不恶化**（全部为正） | **否且不足** |
| Gate C：逐任务 mean Δ ≥ −1.0 pp | task 0 的 mean Δfinal：P1 −9.13、P2 −6.57、P3 −14.07 | **否**（若按逐任务 Δfinal 口径） |

结论：**30ep 的 H6 表现为“塑性显著为正、稳定性为负、且稳定性代价高度集中于首任务”**。这既不能宣称通过泛化 Gate，也不构成修改 H6 的理由。

需要明确的反向线索：P0 的 200ep canonical T10 上，H6 的 F9（15.863）反而低于 B0（16.431）。这与 30ep 的 P1/P2（H6 遗忘更高）方向相反。但两者预算不同、类别顺序不同（P0 canonical vs P1/P2 置换顺序）、且 P0 没有 30ep 对照，**因此不能据此预测 200ep 上 F_old 会转正**。这条线索只能说明：稳定性结论对“预算 × 协议”敏感，必须由 200ep 正式矩阵裁决。

### 7.3 七个必答问题

1. **F9/F10/F19/F20 是否全部重算通过？**
   是。18/18 run 全部从原始 `acc_tag` 重算，与 summary 的差值 0.00e+00 pp；同时与独立实现 `matrix_metrics` 交叉一致（≤1e-12）。

2. **30ep 的 Forget 代价在 P1/P2/P3 是否仍然成立？**
   成立，且三个协议方向一致：ΔF_old = +0.567 / +0.796 / +2.204 pp，ΔF_last = +0.510 / +0.717 / +2.093 pp，9/9 配对 seed 全为正。代价幅度随任务数增加（P3 最大）。

3. **代价主要来自哪些任务？**
   来自**最早期的任务，尤其 task 0**：+9.13 / +6.57 / +14.07 pp（9/9 为正，std 0.49–2.60）。中段 task 3–4 方向相反（H6 遗忘更少 2.0–5.5 pp），后半旧任务小幅为正（+0.19 / +0.87 / +1.50）。首任务 diag 两臂逐位相同，所以 task 0 的差异纯粹是保持能力差异，不是习得差异。

4. **P3 的 10ep→30ep 是否有可描述的差距缩小？**
   只有约 0.2 pp 的名义变化（ΔF19 +2.326 → +2.126，ΔF20 +2.210 → +2.020），而两臂绝对遗忘各自下降 1.1–1.4 pp。**不能称为收敛**；同期塑性差距反而扩大（ΔA_last +1.33 → +3.70）。且两者是独立 run，不是同一训练过程的 checkpoint。

5. **P0 历史 B0/H6 哪些 seed 可以正式复用？**
   Official B0 seeds 0–4 全部 `REUSE_VERIFIED`；H6-RESET seeds 0–2 全部 `REUSE_VERIFIED`。共 8 个 seed 可复用，全部通过代码 blob、数据 MD5、loader 增强、class order、预算、batch、acc_tag SHA、summary SHA、effective config 的逐项核验。

6. **当前是否满足 200ep 启动前置条件？**
   **不满足。** 缺两项：(a) Brain 对 Stage 2R 证据包的复核；(b) Stage 3 任务书的正式签发。另需注意 30ep 的 F_old/Gate C 结果对 200ep 的 Gate 预期构成风险，但这属于 Brain 的裁决范围，不是 Executor 的调参理由。

7. **仍缺少哪些原始证据？**
   - P0 H6 seed 3 / seed 4 的 200ep run（未运行、未授权）；
   - P1/P2 的 10ep 对照（未运行，故 P1/P2 无预算趋势证据）；
   - P3 10ep 只有 seed 0（seed 1/2 无 10ep）；
   - 30ep 只有 3 个 paired seed（Gate B 要求 5 个）。
   除此之外，18 个 30ep run 与 8 个 P0 历史 seed 的原始证据均完整、可复核、未被修改。

---

## 8. 测试与只读性

`FSCCL76/test_stage2r_forgetting_audit.py` 共 **28 个 CPU 单测**（R0 的 17 个 + R1 的 11 个），覆盖任务书 §9 与 R1 §7 的全部要求，在服务器 `jittor_env` 上全绿：

| 类别 | 覆盖内容 |
|---|---|
| 指标定义 | F9/F10/F19/F20 定义；手工构造 T=10 与 T=20 矩阵逐值核对；最后任务零遗忘；best 取 k≤i 的上三角最大值；`forget` 与 `A_last/A_inc` 的一致性 |
| 拒绝行为 | acc_tag 缺失 → 拒绝；维度错误 → 拒绝；SHA 与 summary 不符 → 拒绝；base_config_hash 不符 → 拒绝；class order 不符 → 拒绝；task audit 行数/errors 异常 → 拒绝 |
| 完整性 | 18 run 齐全时全部 VALID；缺 run 时计入 `failed` 且不静默跳过 |
| P0（R0） | 证据缺失 → `MISSING_SOURCE_EVIDENCE`；单 seed 失败不影响其他 seed 的独立判定；只读性（读前读后 SHA 一致）；`Forget` 定义分类器（F9 vs F10） |
| P0 正向（R1） | 合成证据完整时 Official/H6 均 `REUSE_VERIFIED`（证明加固没有把合法证据误判） |
| P0 fail-closed（R1） | H6 数据 MD5 不符 → `REUSE_REJECTED`；H6 数据路径缺失 → `MISSING_SOURCE_EVIDENCE`；args 文件缺失 → 不再 `REUSE_VERIFIED`；run_record 与 args 的 batch 冲突 → `REUSE_REJECTED`；Official phase_summary 缺失 → 不再 `REUSE_VERIFIED` |
| 快照覆盖（R1） | H6 profile / 两处 CIFAR 数据 / runner 必须登记在 `EvidenceSnapshot`；30ep run 的 summary、identity、acc_tag、task_index_audit 全部登记；数据文件在审计中途被改动 → 只读性检查必须失败 |

只读性证明（R1 口径）：审计对 **125 个**被读取的证据文件在读取前后各做一次 SHA256 快照，`changed=[]`、`inputs_unchanged=true`、`n_missing_at_read=0`。完整清单见 `stage2r_forgetting_audit.json` → `input_readonly.files`。原始 run 目录（18 个 30ep run、smoke、official、H6-RESET）在本轮前后文件 SHA256 完全一致。

审计过程中触发的三次判据修正（均只改审计侧，未触碰任何原始证据）：

1. 官方 baseline 的 `Forget` 是 F9 而非 F10 → 改为比对 `F_old`，并新增 `_forget_definition()` 逐 seed 分类；
2. `config_hash.json` 实际结构为 `{"config_hash":…, "effective_config":…}`，原先按 `base_config_hash` 取值恒为 None → 改为双键回退；
3. 任务分组在 T=20 下 mid 段边界错误（原 `third=t//3` 只覆盖 `[6..11]`）→ 改为 `early_end=t//3`、`mid_end=(2*t)//3`，并补空组 None 保护。

---

## 9. 工程约束遵守

| 约束 | 状态 |
|---|---|
| 不修改 H6 数学代码 | 未修改（`src/` 无 diff） |
| 不修改官方 BiCyc | 未修改 |
| 不修改 loader | 未修改 |
| 不修改 P1/P2/P3 类别排列 | 未修改，全部从既有协议 JSON 读取 |
| 不修改/覆盖历史 run 文件、summary、acc_tag | 未修改（SHA 前后一致） |
| 不启动任何训练 | 未启动 |
| 不放宽指标容差或身份要求 | 容差固定 1e-6 pp |
| 新增代码独立于训练入口 | 是（`stage2r_forgetting_audit.py` 不被任何 runner import） |
| 不改写 Stage 2 报告 | `STAGE2_VALIDATION_30EP.md` 本轮零改动 |

---

## 10. 复现与交付

```bash
# 在 fsccl76_h6_audit worktree，jittor_env 下
export LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib:$LD_LIBRARY_PATH
python FSCCL76/test_stage2r_forgetting_audit.py -v

python FSCCL76/stage2r_forgetting_audit.py \
  --run-root      /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl76/stage2_validation30_20261210 \
  --smoke-root    /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl76/stage1_smoke_r3_20261210 \
  --official-root /data/hxz/official_repro/full_budget_repro_v1/official \
  --official-preflight /data/hxz/official_repro/full_budget_repro_v1/preflight.json \
  --official-baseline  /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/official5_paired_baseline.json \
  --h6-root       /data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep \
  --out           /tmp/fs76_stage2r_audit.json
cp /tmp/fs76_stage2r_audit.json FSCCL76/stage2r_forgetting_audit.json
```

审计输出确定性：脚本不使用随机数与时间依赖计算，重复运行只有 `generated_utc` 变化。

| 文件 | SHA256 |
|---|---|
| `FSCCL76/stage2r_forgetting_audit.py` | `69c0a6bc5c2421b1041812728c347ca444ca41f49607c03924fea7186558ebde` |
| `FSCCL76/test_stage2r_forgetting_audit.py` | `9944db628e3261429910004ddeb1b7324f8b23cfc531219c3262e1e3a971ac56` |
| `FSCCL76/stage2r_forgetting_audit.json` | `d544f03aca11253c35dd3c5903ff22bd9c210961b4ba19a202d2b0ba83957b56` |
| `FSCCL76/stage2r_r1_vs_r0_diff.json` | `dc4805fb208111319a887d304176fce16200c32bcc635655abae7c840f0fb983`（R0→R1 数值差异记录：`n_diffs=0`） |
| `FSCCL76/STAGE2R_FORGETTING_AND_P0_AUDIT.md` | 见 `SHA256SUMS`（自引用不入表） |

审计 JSON 顶层结构：`audit / generated_utc / tolerance_pp / run_root / smoke_root / completeness / validation_runs / aggregate / per_task / smoke_runs / budget_gap / p0 / input_readonly`。

---

## 11. Stage 2R-R1：审计完整性加固

Brain 复核指出「`inputs_unchanged=true` 只覆盖已登记文件」，本轮按此修订。**只改审计代码，不改任何科学定义、不改历史证据、不训练。**

### 11.1 只读性覆盖：118 → 125

| 新增登记项 | 此前状态 | 现在 |
|---|---|---|
| Official B0 的 CIFAR `train` / `test` | 只算 MD5，未登记 | 读前登记 + 前后 SHA 对比 |
| Official B0 的 `phase_summary.json` | 只算 SHA，未登记，且缺失也可通过 | 必需证据 + SHA256 比对固定值 |
| H6 的 `protocol/H6_EFF_PROFILE.json` | 读取但未登记 | 必需证据 + 登记 |
| H6 的 `src/datasets/{data_loader,dataset_config}.py` | 读取但未登记 | 登记（与 Official 同路径，去重后仍计一次） |
| H6 的 `fsccl74/run_iusm.py`（runner） | 未读取 | 登记 + 与 source_manifest 的 SHA 比对 |
| H6 的 CIFAR `train` / `test` | 完全未检查 | 登记 + MD5 实算 |

登记总数 **125**，`n_missing_at_read = 0`，`changed = []`。完整文件清单见 JSON `input_readonly.files`，按来源分为：30ep run 证据 72、H6-RESET 证据 24、Official B0 证据 13、10ep smoke 证据 8、本地 pinned 源码 2、冻结 profile 1、H6 runner 1、数据文件 4。

### 11.2 FAIL-CLOSED 规则

此前「缺文件就跳过该项检查」的路径全部改为「缺文件即该项为 `null` → 状态 `MISSING_SOURCE_EVIDENCE`」：

- Official B0：`metadata / preflight / baseline / phase_summary` 四个必需文件任一缺失 → 直接 `MISSING_SOURCE_EVIDENCE`，不再进入后续比对；
- H6：`run_record / summary / effective_config / config_hash / env / source_manifest / profile` 任一缺失 → 直接 `MISSING_SOURCE_EVIDENCE`；
- H6 `args-*.txt` 必须恰好一份；缺失时 `args_file_present=false`，不再静默跳过 batch size 检查；
- 数据文件缺失 → `data_md5:* = null` → `MISSING_SOURCE_EVIDENCE`；存在但 MD5 不符 → `false` → `REUSE_REJECTED`。

### 11.3 H6 数据身份：按本 run 追溯，不沿用 B0

解析顺序（每一层都写进 `data_root_traced` 的 provenance）：

1. `run_record.argv` 的 `--data-root`；
2. `args-*.txt` 中的 `data_root` / `data_path`；
3. 该 run `source_manifest.json` 所 pin 的 `fsccl74/run_iusm.py` 里的 `DATA` 默认常量（先校验 runner 文件 SHA256 与 manifest 一致，再解析）。

三个 seed 的实际结论一致：

```
data_root_traced = pinned fsccl74/run_iusm.py DATA default (sha256 eed37f333355…)
data_root        = /data/hxz/official_repro/BiCyc_official30_v1/data/cifar100
data_md5:train   = 16019d7e3df5f24257cddd939b257f8d  ✓
data_md5:test    = f0ef6b0ae62326f3e7ffdfab6717acfc  ✓
```

注意这与 Official B0 的数据根 **不是同一个目录**（B0 为 `/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100`）。本轮是分别实算两处 MD5 后得到相同值，而不是假定同源。

### 11.4 训练参数交叉核验

| 检查 | 结果 |
|---|---|
| `args_file_present`（恰好一份） | 3/3 通过 |
| `train_batch_size = 256` | 3/3 通过 |
| `train_nepochs = 200` | 3/3 通过 |
| `batch_size_cross_check`（run_record argv 未给出 → 不构成冲突） | 3/3 通过，`{"run_record_argv": null, "args_file": 256}` |
| `nepochs_cross_check` | 3/3 通过，`{"run_record_argv": "200", "args_file": 200}` |
| `nepochs_record`（run_record argv 独立证据） | 3/3 通过 |

即 200ep/task 仍由「run_record argv + args dump」双证据支持；batch 256 由 args dump 明确给出，且与 run_record 不冲突。

### 11.5 重跑结果：科学指标零变化

| 项目 | R0 | R1 |
|---|---|---|
| 18 run 完整性 | 18/18 VALID | 18/18 VALID |
| 指标 `max_abs_diff_pp` | 0.0 | 0.0 |
| 聚合 / 逐任务 / 预算差距 / P0 重算数值 | — | **逐字段 diff = 0**（`stage2r_r1_vs_r0_diff.json`：`n_diffs=0`） |
| P0 Official B0 seeds 0–4 | 5×`REUSE_VERIFIED` | 5×`REUSE_VERIFIED` |
| P0 H6 seeds 0–2 | 3×`REUSE_VERIFIED` | 3×`REUSE_VERIFIED` |
| P0 审计条目数 | B0 26 / H6 22 | B0 32 / H6 35 |
| 单测 | 17/17 | 28/28 |

新增条目全部为证据类（`*_present`、`phase_summary_sha256`、`data_md5:*`、`args_file_present`、`*_cross_check`、`data_root_traced`），不含任何指标改动。P0 的 8 个 seed 均重新计算、重新判定，未预设为通过。

### 11.6 本轮仍然存在的边界

- 只读性证明覆盖的是「审计读取的 125 个文件」，不覆盖审计从未读取的目录内容（例如 run 目录下的 checkpoint）；后者不在 P0 复用判据内。
- `data_root_traced` 的第 3 层依赖仓库内的 `fsccl74/run_iusm.py` 与 run 的 `source_manifest.json` 一致；若未来仓库该文件被改动，审计会因 SHA 不符而拒绝追溯，而不是继续解析。
- 这些改动不改变 §3–§7 的任何科学结论，也不改变 200ep 的授权状态。

**当前状态：Stage 2R-R1 完成，等待 Brain 复核；Stage 3（200ep）未授权、未启动。**

---

### 附录 A：逐 seed 逐任务明细

**P1 seed 0**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 80.00 | 43.60 | 36.400 | 80.00 | 36.20 | 43.800 | +7.400 |
| 1 | 44.20 | 20.80 | 23.400 | 47.00 | 23.40 | 23.600 | +0.200 |
| 2 | 39.90 | 28.30 | 11.600 | 42.20 | 28.00 | 14.200 | +2.600 |
| 3 | 47.00 | 38.50 | 8.500 | 48.60 | 42.20 | 6.400 | -2.100 |
| 4 | 29.50 | 23.90 | 5.600 | 29.30 | 27.80 | 1.500 | -4.100 |
| 5 | 34.30 | 29.80 | 4.500 | 43.80 | 35.90 | 7.900 | +3.400 |
| 6 | 41.60 | 38.30 | 3.300 | 46.60 | 42.20 | 4.400 | +1.100 |
| 7 | 29.10 | 26.50 | 2.600 | 37.20 | 34.60 | 2.600 | +0.000 |
| 8 | 34.00 | 33.10 | 0.900 | 42.20 | 41.80 | 0.400 | -0.500 |
| 9 | 35.30 | 35.30 | 0.000 | 38.30 | 38.30 | 0.000 | +0.000 |

**P1 seed 1**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 80.30 | 46.40 | 33.900 | 80.30 | 36.70 | 43.600 | +9.700 |
| 1 | 42.10 | 24.50 | 17.600 | 43.80 | 25.90 | 17.900 | +0.300 |
| 2 | 41.20 | 28.70 | 12.500 | 43.80 | 29.70 | 14.100 | +1.600 |
| 3 | 45.50 | 37.30 | 8.200 | 46.70 | 41.60 | 5.100 | -3.100 |
| 4 | 29.70 | 23.20 | 6.500 | 30.00 | 29.30 | 0.700 | -5.800 |
| 5 | 34.70 | 27.70 | 7.000 | 44.10 | 36.40 | 7.700 | +0.700 |
| 6 | 43.20 | 38.70 | 4.500 | 48.00 | 45.60 | 2.400 | -2.100 |
| 7 | 32.20 | 29.50 | 2.700 | 40.50 | 36.30 | 4.200 | +1.500 |
| 8 | 34.80 | 33.50 | 1.300 | 42.10 | 42.00 | 0.100 | -1.200 |
| 9 | 34.10 | 34.10 | 0.000 | 38.20 | 38.20 | 0.000 | +0.000 |

**P1 seed 2**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 81.60 | 46.10 | 35.500 | 81.60 | 35.80 | 45.800 | +10.300 |
| 1 | 42.60 | 24.90 | 17.700 | 44.30 | 25.30 | 19.000 | +1.300 |
| 2 | 41.20 | 28.00 | 13.200 | 43.30 | 31.40 | 11.900 | -1.300 |
| 3 | 45.70 | 38.40 | 7.300 | 47.60 | 41.20 | 6.400 | -0.900 |
| 4 | 30.70 | 24.10 | 6.600 | 30.20 | 30.10 | 0.100 | -6.500 |
| 5 | 34.40 | 30.50 | 3.900 | 40.70 | 36.90 | 3.800 | -0.100 |
| 6 | 42.20 | 38.10 | 4.100 | 46.90 | 42.20 | 4.700 | +0.600 |
| 7 | 31.40 | 29.50 | 1.900 | 38.70 | 35.10 | 3.600 | +1.700 |
| 8 | 35.90 | 36.60 | -0.700 | 44.50 | 44.60 | -0.100 | +0.600 |
| 9 | 34.40 | 34.40 | 0.000 | 39.00 | 39.00 | 0.000 | +0.000 |

**P2 seed 0**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 71.00 | 34.30 | 36.700 | 71.00 | 28.30 | 42.700 | +6.000 |
| 1 | 59.40 | 40.90 | 18.500 | 61.50 | 39.80 | 21.700 | +3.200 |
| 2 | 39.80 | 25.10 | 14.700 | 41.80 | 29.60 | 12.200 | -2.500 |
| 3 | 37.40 | 24.20 | 13.200 | 39.00 | 30.90 | 8.100 | -5.100 |
| 4 | 35.40 | 23.20 | 12.200 | 36.10 | 28.20 | 7.900 | -4.300 |
| 5 | 27.60 | 19.80 | 7.800 | 34.00 | 24.70 | 9.300 | +1.500 |
| 6 | 34.90 | 32.30 | 2.600 | 37.30 | 33.10 | 4.200 | +1.600 |
| 7 | 30.60 | 28.30 | 2.300 | 39.00 | 34.30 | 4.700 | +2.400 |
| 8 | 34.50 | 33.40 | 1.100 | 38.70 | 37.10 | 1.600 | +0.500 |
| 9 | 35.40 | 35.40 | 0.000 | 41.70 | 41.70 | 0.000 | +0.000 |

**P2 seed 1**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 70.30 | 36.50 | 33.800 | 70.30 | 29.60 | 40.700 | +6.900 |
| 1 | 60.10 | 42.80 | 17.300 | 62.40 | 42.70 | 19.700 | +2.400 |
| 2 | 43.00 | 30.90 | 12.100 | 45.70 | 31.80 | 13.900 | +1.800 |
| 3 | 40.90 | 31.50 | 9.400 | 40.70 | 31.70 | 9.000 | -0.400 |
| 4 | 35.40 | 25.60 | 9.800 | 36.70 | 30.30 | 6.400 | -3.400 |
| 5 | 28.90 | 21.10 | 7.800 | 34.30 | 25.60 | 8.700 | +0.900 |
| 6 | 33.30 | 29.90 | 3.400 | 40.80 | 37.00 | 3.800 | +0.400 |
| 7 | 27.10 | 25.00 | 2.100 | 37.20 | 34.60 | 2.600 | +0.500 |
| 8 | 35.80 | 34.60 | 1.200 | 38.80 | 38.10 | 0.700 | -0.500 |
| 9 | 35.50 | 35.50 | 0.000 | 43.60 | 43.60 | 0.000 | +0.000 |

**P2 seed 2**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 72.40 | 35.20 | 37.200 | 72.40 | 28.40 | 44.000 | +6.800 |
| 1 | 61.40 | 45.60 | 15.800 | 63.40 | 43.50 | 19.900 | +4.100 |
| 2 | 40.50 | 29.90 | 10.600 | 42.90 | 31.90 | 11.000 | +0.400 |
| 3 | 38.10 | 27.40 | 10.700 | 39.60 | 31.30 | 8.300 | -2.400 |
| 4 | 37.50 | 27.30 | 10.200 | 37.50 | 33.60 | 3.900 | -6.300 |
| 5 | 28.00 | 21.90 | 6.100 | 35.70 | 25.50 | 10.200 | +4.100 |
| 6 | 35.90 | 32.50 | 3.400 | 42.40 | 37.50 | 4.900 | +1.500 |
| 7 | 29.80 | 27.50 | 2.300 | 38.70 | 33.50 | 5.200 | +2.900 |
| 8 | 34.80 | 32.00 | 2.800 | 38.80 | 37.50 | 1.300 | -1.500 |
| 9 | 35.90 | 35.90 | 0.000 | 41.30 | 41.30 | 0.000 | +0.000 |

**P3 seed 0**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 89.60 | 49.40 | 40.200 | 89.60 | 38.00 | 51.600 | +11.400 |
| 1 | 47.00 | 17.80 | 29.200 | 48.80 | 13.20 | 35.600 | +6.400 |
| 2 | 34.00 | 9.60 | 24.400 | 36.00 | 9.20 | 26.800 | +2.400 |
| 3 | 33.80 | 16.00 | 17.800 | 33.40 | 14.20 | 19.200 | +1.400 |
| 4 | 30.80 | 16.00 | 14.800 | 32.00 | 16.40 | 15.600 | +0.800 |
| 5 | 34.20 | 24.40 | 9.800 | 34.20 | 23.40 | 10.800 | +1.000 |
| 6 | 22.40 | 13.00 | 9.400 | 23.80 | 15.40 | 8.400 | -1.000 |
| 7 | 23.40 | 10.40 | 13.000 | 24.60 | 9.20 | 15.400 | +2.400 |
| 8 | 37.60 | 25.00 | 12.600 | 38.20 | 27.00 | 11.200 | -1.400 |
| 9 | 45.40 | 34.40 | 11.000 | 44.80 | 36.80 | 8.000 | -3.000 |
| 10 | 33.00 | 18.60 | 14.400 | 40.40 | 24.20 | 16.200 | +1.800 |
| 11 | 10.20 | 6.60 | 3.600 | 19.60 | 10.20 | 9.400 | +5.800 |
| 12 | 26.80 | 23.20 | 3.600 | 33.00 | 24.20 | 8.800 | +5.200 |
| 13 | 15.80 | 10.40 | 5.400 | 28.80 | 21.20 | 7.600 | +2.200 |
| 14 | 24.40 | 21.60 | 2.800 | 34.80 | 30.60 | 4.200 | +1.400 |
| 15 | 24.00 | 20.40 | 3.600 | 34.40 | 27.00 | 7.400 | +3.800 |
| 16 | 23.60 | 21.80 | 1.800 | 37.40 | 35.40 | 2.000 | +0.200 |
| 17 | 9.00 | 8.60 | 0.400 | 20.40 | 19.20 | 1.200 | +0.800 |
| 18 | 17.00 | 15.80 | 1.200 | 29.60 | 29.60 | 0.000 | -1.200 |
| 19 | 18.80 | 18.80 | 0.000 | 31.40 | 31.40 | 0.000 | +0.000 |

**P3 seed 1**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 91.60 | 50.60 | 41.000 | 91.60 | 36.40 | 55.200 | +14.200 |
| 1 | 43.20 | 15.60 | 27.600 | 43.80 | 10.60 | 33.200 | +5.600 |
| 2 | 33.60 | 6.80 | 26.800 | 35.00 | 5.60 | 29.400 | +2.600 |
| 3 | 31.00 | 13.60 | 17.400 | 32.40 | 12.40 | 20.000 | +2.600 |
| 4 | 32.20 | 13.60 | 18.600 | 32.00 | 12.60 | 19.400 | +0.800 |
| 5 | 34.00 | 22.40 | 11.600 | 34.20 | 19.60 | 14.600 | +3.000 |
| 6 | 24.00 | 13.00 | 11.000 | 22.40 | 17.20 | 5.200 | -5.800 |
| 7 | 24.00 | 10.60 | 13.400 | 23.80 | 9.80 | 14.000 | +0.600 |
| 8 | 34.00 | 25.00 | 9.000 | 35.20 | 27.40 | 7.800 | -1.200 |
| 9 | 41.00 | 32.00 | 9.000 | 41.00 | 36.40 | 4.600 | -4.400 |
| 10 | 37.40 | 26.00 | 11.400 | 44.80 | 30.20 | 14.600 | +3.200 |
| 11 | 9.00 | 4.20 | 4.800 | 14.60 | 7.80 | 6.800 | +2.000 |
| 12 | 25.40 | 19.40 | 6.000 | 31.60 | 25.40 | 6.200 | +0.200 |
| 13 | 16.80 | 13.80 | 3.000 | 27.60 | 22.60 | 5.000 | +2.000 |
| 14 | 25.00 | 21.40 | 3.600 | 34.60 | 32.00 | 2.600 | -1.000 |
| 15 | 24.20 | 23.60 | 0.600 | 32.60 | 26.60 | 6.000 | +5.400 |
| 16 | 19.80 | 20.40 | -0.600 | 29.60 | 29.00 | 0.600 | +1.200 |
| 17 | 14.80 | 14.80 | 0.000 | 20.80 | 20.00 | 0.800 | +0.800 |
| 18 | 23.00 | 24.60 | -1.600 | 30.40 | 29.60 | 0.800 | +2.400 |
| 19 | 20.20 | 20.20 | 0.000 | 28.60 | 28.60 | 0.000 | +0.000 |

**P3 seed 2**

| task | B0 best | B0 final | B0 F | H6 best | H6 final | H6 F | ΔF |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 90.80 | 45.60 | 45.200 | 90.80 | 29.00 | 61.800 | +16.600 |
| 1 | 43.20 | 17.20 | 26.000 | 44.60 | 13.20 | 31.400 | +5.400 |
| 2 | 33.80 | 9.00 | 24.800 | 34.40 | 9.60 | 24.800 | -0.000 |
| 3 | 28.60 | 15.40 | 13.200 | 29.40 | 14.40 | 15.000 | +1.800 |
| 4 | 24.80 | 10.00 | 14.800 | 25.80 | 12.00 | 13.800 | -1.000 |
| 5 | 32.20 | 26.20 | 6.000 | 35.40 | 22.80 | 12.600 | +6.600 |
| 6 | 21.00 | 15.00 | 6.000 | 22.20 | 15.60 | 6.600 | +0.600 |
| 7 | 20.00 | 6.80 | 13.200 | 20.20 | 10.00 | 10.200 | -3.000 |
| 8 | 37.80 | 25.60 | 12.200 | 39.20 | 26.20 | 13.000 | +0.800 |
| 9 | 41.00 | 34.00 | 7.000 | 43.00 | 36.00 | 7.000 | +0.000 |
| 10 | 35.00 | 21.80 | 13.200 | 41.20 | 20.60 | 20.600 | +7.400 |
| 11 | 10.40 | 7.40 | 3.000 | 17.20 | 9.80 | 7.400 | +4.400 |
| 12 | 24.60 | 21.60 | 3.000 | 32.20 | 26.80 | 5.400 | +2.400 |
| 13 | 13.60 | 10.40 | 3.200 | 27.80 | 21.80 | 6.000 | +2.800 |
| 14 | 25.20 | 20.40 | 4.800 | 32.80 | 27.20 | 5.600 | +0.800 |
| 15 | 23.80 | 19.80 | 4.000 | 33.60 | 28.00 | 5.600 | +1.600 |
| 16 | 20.80 | 24.20 | -3.400 | 32.40 | 31.40 | 1.000 | +4.400 |
| 17 | 15.00 | 14.00 | 1.000 | 23.00 | 24.00 | -1.000 | -2.000 |
| 18 | 17.80 | 18.80 | -1.000 | 27.20 | 26.80 | 0.400 | +1.400 |
| 19 | 14.80 | 14.80 | 0.000 | 28.60 | 28.60 | 0.000 | +0.000 |

---

## Stage2R-R1 hardening addendum (offline code review)

After the original R0 report, Brain found incomplete input-snapshot coverage and fail-open P0/H6 identity checks. The audit implementation has now been hardened without changing or rerunning any training:

- Every file read for the audit is registered before reading, including CIFAR train/test data, official metadata/preflight/baseline/phase_summary, H6 profile, H6 run_record/summary/effective/config/env/source_manifest/args/acc_tag, the pinned H6 runner, official loader/dataset_config, and every 10ep/30ep run's summary/identity/acc_tag/task audit.
- H6 data root is traced from that H6 run's own metadata/argv/args or the source-pinned runner default; it is never borrowed from official B0. H6 train/test MD5 must match the canonical CIFAR files.
- H6 requires exactly one args dump. Both run_record.argv and args dump must independently specify epochs=200 and batch_size=256, and both sources must agree. Missing argv values are not treated as agreement.
- Official B0 requires phase_summary.json and its pinned SHA256.
- The local official loader and dataset_config blobs used to interpret transforms/class order must match the upstream official BiCyc blobs.
- A missing input makes the read-only snapshot incomplete. A changed or newly appearing input is reported.
- The command exits success only when all 18 validation runs are valid, all 5 official B0 and 3 H6-RESET P0 reuses are REUSE_VERIFIED, and the input snapshot has zero missing/changed files.

**R1 CPU unit tests: 33/33 passed** in the available local CPU environment, including synthetic missing-input, changed-data, wrong-data-MD5, missing-args, argv/args conflict, local-source-drift, phase_summary-missing, and P0-completeness cases. This is not the full server-evidence audit: Executor must run the R1 command in the H6-Generalization taskbook against the archived server roots and preserve its JSON output. No training was launched by R1.

