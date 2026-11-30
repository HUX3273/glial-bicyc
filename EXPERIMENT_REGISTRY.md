# EXPERIMENT_REGISTRY — 实验、结果与出处

所有 run 走 `run_lebt_plugin.py`（LEBT 插件）或 `run_official_bicyc.py` / 官方 DPCR 入口。
**逐 run 主证据**：`evidence/runs/<run>/`（`raw_log-*.txt` 权威指标 + `args-*.txt` 真实配置
+ `stdout-*.txt` 全程输出）。DPCR 只有 `evidence/dpcr/<run>.log`（其框架不打印矩阵）。
所有数字可用 `scripts/verify_all_runs.py` 从包内证据重算（2026-11-26 复核：25/25 PASS）。

## 1. 200ep / 10 task（主预算）

| run | 配置 | A_inc | A_last | Forget | 证据目录 |
|---|---|---:|---:|---:|---|
| p0_200_s1993 | `GLIAL=off` | 61.885 | 47.910 | 22.75 | `evidence/runs/p0_200_s1993/` |
| p0_200_s1994 | `GLIAL=off` | 61.987 | 47.480 | 23.14 | `evidence/runs/p0_200_s1994/` |
| a1_200_s1993 | `GLIAL=A, λA=0.5` | 62.130 | 48.720 | 21.47 | `evidence/runs/a1_200_s1993/` |
| a1_200_s1994 | 同上 | 62.026 | 47.640 | 22.58 | `evidence/runs/a1_200_s1994/` |
| null_200_s1993 | `GLIAL=A, λA=0`（空转） | 62.164 | 49.730 | 20.48 | `evidence/runs/null_200_s1993/` |
| null_200_s1994 | 同上 | 61.961 | 47.670 | 22.61 | `evidence/runs/null_200_s1994/` |
| c1b_200_s1993 | `GLIAL=C, θ=0.2`（实测空转） | 62.164 | 49.730 | 20.48 | `evidence/runs/c1b_200_s1993/` |
| c1b_200_s1994 | 同上 | 61.961 | 47.670 | 22.61 | `evidence/runs/c1b_200_s1994/` |
| official_cf_lbi1_s1993 | 官方 `bicyc`, λbi=1 | 62.338 | 48.960 | 18.90 | `evidence/runs/official_cf_lbi1_s1993/` |
| official_cf_lbi1_s1994 | 同上 | 62.406 | 48.660 | 19.36 | `evidence/runs/official_cf_lbi1_s1994/` |
| official_cf_lbi5_s1993 | 官方 `bicyc`, λbi=5 | 60.457 | 48.050 | — | `evidence/runs/official_cf_lbi5_s1993/` |
| official_cf_lbi5_s1994 | 同上 | 60.938 | 47.630 | — | `evidence/runs/official_cf_lbi5_s1994/` |
| DPCR 200ep s1993 | 官方 DPCR，crop+flip | 57.466 | 43.070 | n/a | `evidence/dpcr/dpcr200_s1993.log` |
| DPCR 200ep s1994 | 同上 | 59.663 | 44.570 | n/a | `evidence/dpcr/dpcr200_s1994.log` |

## 2. 30ep / 10 task

| run | 配置 | A_inc | A_last | 证据目录 |
|---|---|---:|---:|---|
| p0_30_s1993 / s1994 | `GLIAL=off` | 55.122 / 54.796 | 41.530 / 40.870 | `evidence/runs/p0_30_s19*/` |
| a1_30_s1993 / s1994 | `GLIAL=A, λA=0.5` | 55.201 / 54.875 | 41.800 / 41.180 | `evidence/runs/a1_30_s19*/` |
| a1hi_30_s1993 | `λA=0.9, pool=8` | 55.107 | 41.340 | `evidence/runs/a1hi_30_s1993/` |
| a2_30_s1993 | `pool=1000`（无限） | 55.102 | 41.400 | `evidence/runs/a2_30_s1993/` |
| c1_30_s1993 / s1994 | `GLIAL=C, θ=0.5`（空转） | 55.230 / 54.937 | 41.620 / 41.160 | `evidence/runs/c1_30_s19*/` |
| c1b_30_s1993 | `θ=0.2` | 55.152 | 41.480 | `evidence/runs/c1b_30_s1993/` |
| official_30ep_lbi1_s1993 / s1994 | 官方 `bicyc` | 53.128 / 52.392 | 40.200 / 38.940 | `evidence/runs/official_30ep_lbi1_s19*/` |
| DPCR 30ep s1993 / s1994 | `DPCR_30ep` 变体 | 52.658 / 54.470 | 42.520 / 43.300 | `evidence/dpcr/dpcr30_s19*.log` |
| bl_ewc_30_s1993 | 官方 `ewc`（compat） | 24.489 | 9.590 | `evidence/runs/bl_ewc_30_s1993/`（不可比） |
| bl_lwf_30_s1993 | 官方 `lwf`（compat） | 28.006 | 14.860 | `evidence/runs/bl_lwf_30_s1993/`（不可比） |

## 2.5 修复后新增（2026-11-26 11:00 起，代码 `97e5c91c`）

| run | 配置 | A_inc | A_last | Forget | cur9 | task0 | 证据目录 |
|---|---|---:|---:|---:|---:|---:|---|
| null_30_s1993 | `shared=1, GLIA=A, λA=0`（修复后真空转） | 55.122 | 41.530 | 20.32 | 53.00 | 37.10 | `evidence/runs/null_30_s1993/` |
| d1_30_s1993 | `shared=0`，旧空间独立掩码 `M_D(ca_old/core/bridge)` | 55.047 | 41.470 | 20.42 | 52.60 | 38.20 | `evidence/runs/d1_30_s1993/` |
| p0_30_s1993（参照） | `shared=1, GLIA=off` | 55.122 | 41.530 | 20.32 | 53.00 | 37.10 | `evidence/runs/p0_30_s1993/` |

**修复后真空转与 P0 在 10 个任务、55 个评估点上逐位相同（max|diff| = 0.0）**，
这同时是"修好坐标系"与"P0 结果不受影响"的双重证据。
D1 相对 P0：task0 **+1.10**、A_last −0.06、cur9 −0.40 —— 未达 Brain 的 +2pt 门槛。

**`floor_D` 剂量扫描（同 D1，只改 `GLIA_LEBT_FLOOR_D`；30ep / seed 1993）**

| run | floor_D | A_inc | A_last | Forget | cur9 | task0 | 证据 |
|---|---:|---:|---:|---:|---:|---:|---|
| d1fd000_30_s1993 | 0.00 | 54.826 | 41.570 | 18.90 | 49.80 | 41.90 | `evidence/runs/d1fd000_30_s1993/` |
| d1fd000_30_s1994 | 0.00 | 54.769 | 41.390 | 17.98 | 47.40 | 45.80 | `evidence/runs/d1fd000_30_s1994/` |
| d1fd005_30_s1993 | 0.05 | 55.025 | 41.870 | 19.12 | 51.70 | 41.20 | `evidence/runs/d1fd005_30_s1993/` |
| d1fd005_30_s1994 | 0.05 | 54.853 | 41.420 | 18.52 | 48.40 | 44.70 | `evidence/runs/d1fd005_30_s1994/` |
| d1_30_s1993 | 0.15 | 55.047 | 41.470 | 20.42 | 52.60 | 38.20 | `evidence/runs/d1_30_s1993/` |
| d1fd035_30_s1993 | 0.35 | 54.660 | 41.000 | 23.21 | 55.10 | 30.80 | `evidence/runs/d1fd035_30_s1993/` |
| d1fd055_30_s1993 | 0.55 | 54.054 | 40.110 | 26.01 | 57.60 | 27.60 | `evidence/runs/d1fd055_30_s1993/` |
| d1fd075_30_s1993 | 0.75 | 52.417 | 36.990 | 31.57 | 60.20 | 13.90 | `evidence/runs/d1fd075_30_s1993/` |

严格单调：`floor_D` ↑ ⇒ 可塑性 ↑、保留 ↓。`0.00/0.05` 已双 seed 复核：

| 候选 | Δtask0 | ΔA_last | Δcur9 | 判定 |
|---|---:|---:|---:|---|
| **0.05** | **+4.25** | **+0.45** | **−0.05** | **PASS → 200ep 双 seed 已启动（`d1fd005_200_s{1993,1994}`）** |
| 0.00 | +5.15 | +0.28 | −1.50 | cur9 越线，保留为备选 |

### 2.6 200ep 双 seed 确认（`floor_D=0.05`）

| run | A_inc | A_last | Forget | cur9 | task0 | 证据 |
|---|---:|---:|---:|---:|---:|---|
| d1fd005_200_s1993 | 62.119 | 49.570 | 19.44 | 56.50 | 42.50 | `evidence/runs/d1fd005_200_s1993/` |
| d1fd005_200_s1994 | 61.883 | 47.740 | 22.21 | 60.30 | 36.70 | `evidence/runs/d1fd005_200_s1994/` |
| **均值** | **62.001** | **48.655** | **20.83** | **58.40** | **39.60** | — |
| P0（参照） | 61.936 | 47.695 | 22.75 | 60.00 | 34.30 | `evidence/runs/p0_200_s*` |
| 官方 BiCyC λbi=1 | 62.372 | 48.810 | 19.13 | 55.80 | 54.75 | `evidence/runs/official_cf_lbi1_s*` |

`--save-models` 的 checkpoint **不可用**（官方入口存的是孤儿 LLL_Net），详见 `CHECKPOINT_AUDIT.md`。

> 证据取得方式：两个 run 结束后经 SFTP 从服务器拉取 `raw_log`/`args`/`stdout`，再归档到
> `evidence/runs/<run>/`；拉取脚本含服务器凭据读取逻辑，**不随仓库分发**（本地运维脚本）。


## 2.7 第 4 轮 ECAF（30ep / 10 task / CIFAR-100 B0-Inc10）

基线沿用第 3 轮 D1：`GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05`，ECAF 开关见 `ECAF_DESIGN.md §6`。
证据：`evidence/ecaf/<run>/` + `evidence/ecaf/diag/<run>.jsonl`；离线重算 `scripts/ecaf_metrics.py`。

| run | 配置 | A_inc | A_last | Forget | cur9 | task0 | 证据目录 |
|---|---|---:|---:|---:|---:|---:|---|
| ecaf_full_30_s1993 | Fisher + 捕获 + engram | 53.976 | 40.220 | 16.711 | 45.00 | 42.90 | `evidence/ecaf/ecaf_full_30_s1993/` |
| ecaf_full_30_s1994 | 同上 | 53.974 | 40.030 | 16.322 | 41.40 | 43.70 | `evidence/ecaf/ecaf_full_30_s1994/` |
| **ecaf_full 均值** | — | **53.975** | **40.125** | **16.517** | **43.20** | **43.30** | — |
| ecaf_f_30_s1993 | 仅 Fisher D 算子 | 54.074 | 40.160 | 16.856 | 45.20 | 43.30 | `evidence/ecaf/ecaf_f_30_s1993/` |
| ecaf_f_30_s1994 | 同上 | 53.963 | 39.890 | 16.489 | 41.20 | 44.20 | `evidence/ecaf/ecaf_f_30_s1994/` |
| **ecaf_f 均值** | — | **54.019** | **40.025** | **16.673** | **43.20** | **43.75** | — |
| ecaf_fc_30_s1993 | Fisher + 捕获 | 54.041 | 40.310 | 16.778 | 46.00 | 43.20 | `evidence/ecaf/ecaf_fc_30_s1993/` |
| ecaf_fe_30_s1993 | Fisher + engram | 53.997 | 40.150 | 16.833 | 45.20 | 43.70 | `evidence/ecaf/ecaf_fe_30_s1993/` |
| ecaf_c_30_s1993 | 捕获开、Fisher 关（负对照） | 54.847 | 41.450 | 19.433 | 51.10 | 40.20 | `evidence/ecaf/ecaf_c_30_s1993/` |
| ecaf_sham_30_s1993 | **剂量匹配**：方差 top-K_F | 54.479 | 41.420 | 19.856 | 55.10 | 40.20 | `evidence/ecaf/ecaf_sham_30_s1993/` |
| ecaf_sham_30_s1994 | 同上 | 54.206 | 41.030 | 18.833 | 51.60 | 40.60 | `evidence/ecaf/ecaf_sham_30_s1994/` |
| **ecaf_sham 均值** | — | **54.343** | **41.225** | **19.345** | **53.35** | **40.40** | — |
| ecaf_fullA_30_s1993 | 饱和捕获（α=1，增益 100×） | 53.777 | 39.930 | 17.011 | 43.50 | 43.00 | `evidence/ecaf/ecaf_fullA_30_s1993/` |
| d1fd005_30_s1993（参照） | D1 基线 | 55.025 | 41.870 | 19.122 | 51.70 | 41.20 | `evidence/runs/d1fd005_30_s1993/` |
| d1fd005_30_s1994（参照） | D1 基线 | 54.853 | 41.420 | 18.522 | 48.40 | 44.70 | `evidence/runs/d1fd005_30_s1994/` |

**噪声地板**：`ecaf_c` 与 `fd005` 只差 trace 0.02 的掩码扰动（0.1%），A_last 差 0.42
⇒ 30ep 单 seed 下 |ΔA_last| < 0.5 不可解释。

**代码身份**：`lebt_controller.py` v1 `cc0f4499…`（前 7 臂）/ v2 `de60e8a8…`（fullA）；
`bicyc_lebt.py` `37964f58…`；官方 `bicyc.py` `354a3180…` 未改。


## 2.8 第 5 轮 ECAF-R（30ep / 10 task / CIFAR-100 B0-Inc10）

基线：`GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05`；ECAF-R 开关见 `ECAFR_DESIGN.md §6`。
证据：`evidence/ecafr/<run>/` + `evidence/ecafr/diag/<run>.jsonl`；重算 `scripts/ecaf_metrics.py`。

| run | 配置 | A_inc | A_last | Forget | cur9 | task0 |
|---|---|---:|---:|---:|---:|---:|
| ecafr_fix_30_s1993 | 只开坐标修复 | 54.820 | 41.510 | 19.033 | 50.70 | 42.50 |
| ecafr_d_30_s1993 | D 路 KL **替换** MSE | 48.101 | 28.530 | 40.444 | 59.50 | 13.20 |
| ecafr_a_30_s1993 | A 路支持域 λ=0.5 | 41.402 | 24.200 | 50.189 | 61.60 | 0.00 |
| ecafr_full_30_s1993 | 完整（D1 掩码） | 37.419 | 20.710 | 57.689 | 65.80 | 0.00 |
| ecafr_full_30_s1994 | 完整（第二 seed） | 37.586 | 20.380 | 56.822 | 62.80 | 0.00 |
| ecafr_dadd_30_s1993 | **MSE + 1.0×KL（加性）** | 54.662 | 41.470 | 18.700 | 50.30 | 43.00 |
| ecafr_loweng_30_s1993 | 支持域 λ=0.05 | 54.722 | 41.360 | 19.956 | 52.30 | 40.90 |
| ecafr_fullF_30_s1993 | 完整 + Fisher 掩码 | 崩于任务 8（cholesky） | — | — | — | — |
| fd005_30_s1993（参照） | D1 基线 | 55.025 | 41.870 | 19.122 | 51.70 | 41.20 |

判读：坐标修复安全且 task0 +1.30；替换式关系/支持域全部摧毁保留（task0 → 0）；
加性关系安全且 task0 +1.80；支持域降权无效应。噪声地板 0.5 A_last。


## 2.9 第 6 轮 ECAF-R2（30ep / 10 task / CIFAR-100 B0-Inc10）

基线 `GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05`；开关 `GLIA_ECAFR2*`，见 `ECAFR2_DESIGN.md`。
证据 `evidence/ecafr2/<run>/` + `evidence/ecafr2/diag/<run>.jsonl`；重算 `scripts/ecaf_metrics.py`。

| run | 配置 | A_inc | A_last | Forget | cur9 | task0 |
|---|---|---:|---:|---:|---:|---:|
| ecafr2_d_30_s1993 | D: MSE+KL，A: 原配对 | 54.662 | 41.470 | 18.700 | 50.30 | 43.00 |
| ecafr2_a_30_s1993 | D: MSE，A: W2 分布+类间 | 51.742 | 32.870 | 33.022 | 56.40 | 10.60 |
| ecafr2_full_30_s1993 | 完整 R2 | 51.736 | 33.050 | 32.411 | 56.20 | 12.30 |
| ecafr2_full_30_s1994 | 完整 R2，第二 seed | 52.014 | 34.700 | 29.533 | 54.50 | 19.10 |
| probe_base_30_s1993 | 基线 + 搬运审计 | 55.011 | 41.880 | 19.189 | 51.30 | 41.00 |
| probe_r2a_30_s1993 | = ecafr2_a + 审计 | 51.742 | 32.870 | 33.022 | 56.40 | 10.60 |
| probe_r2b_30_s1993 | = ecafr2_a + 梯度比探针 | 51.742 | 32.870 | 33.022 | 56.40 | 10.60 |
| fd005_30_s1993（参照） | D1 基线 | 55.025 | 41.870 | 19.122 | 51.70 | 41.20 |

判读：D 路加性关系安全（与第 5 轮 `dadd` 逐位一致）；A 路分布保持仍摧毁保留（task0 10.60），
但**不是位置错**（`hit_old=1.000`）也不是**权重错**（`|g_dist|/|g_pair|=1.34`），
而是**旧类之间塌陷**（`sep_all` 0.99→0.25，基线 0.99→0.54），合并回归 `A_t≈25.0+38.6·sep_all`、`r=0.957`。
三版代码（v3 主臂 / v4 审计 / v5 探针）在 `ecafr2_a` 配方上五项指标**逐位相同**。


## 2.10 第 7 轮 ECAF-R3（30ep / 10 task / CIFAR-100 B0-Inc10）

基线 `GLIA_LEBT_SHARED=0 GLIA_LEBT_FLOOR_D=0.05`；开关 `GLIA_ECAFR3*`，见 `ECAFR3_DESIGN.md`。
**`covs_raw` 同步本轮起无条件生效**，因此新增 `r3_base_*` 作为同批基线，旧 D1 行不可直接比。
证据 `evidence/ecafr3/<run>/` + `diag/`；重算 `scripts/ecaf_metrics.py`、`--r7` 报表。

| run | 配置 | A_inc | A_last | Forget | cur9 | task0 |
|---|---|---:|---:|---:|---:|---:|
| r3_base_30_s1993 | ECAF 全关（新坐标语义） | 54.827 | 41.550 | 19.111 | 51.40 | 42.40 |
| r3_base_30_s1994 | 同上 | 54.809 | 41.520 | 18.567 | 49.00 | 46.30 |
| **r3_base 均值** | — | **54.818** | **41.535** | **18.839** | **50.20** | **44.35** |
| r3_pair_30_s1993 | 持久 pairwise，等权 | 54.856 | 41.140 | 19.556 | 51.10 | 41.90 |
| r3_pair_30_s1994 | 同上 | 54.762 | 41.380 | 18.600 | 48.40 | 47.00 |
| **r3_pair 均值** | — | **54.809** | **41.260** | **19.078** | **49.75** | **44.45** |
| r3_cap_30_s1993 | + 成对捕获加权 | 54.900 | 41.370 | 19.456 | 51.10 | 42.80 |
| r3_cap_30_s1994 | 同上 | 54.780 | 41.250 | 18.678 | 48.40 | 46.20 |
| **r3_cap 均值** | — | **54.840** | **41.310** | **19.067** | **49.75** | **44.50** |
| r3_full_30_s1993 | + 捕获 + R5 D 加性 | 54.599 | 41.070 | 18.856 | 50.40 | 42.80 |
| r3_full_30_s1994 | 同上 | 54.670 | 41.190 | 18.256 | 47.50 | 46.30 |
| **r3_full 均值** | — | **54.635** | **41.130** | **18.556** | **48.95** | **44.55** |

判读：三个 R3 臂相对同批 base 的 `A_last` 差 −0.225 ~ −0.405（噪声地板 0.5），方向一致为负；
一号判据 `sep_all` 仍在滑（pair 0.975→0.464，full 0.975→0.378），**成对捕获无增量**，
**D 加性项与 `sep_all` 显著负相关**（0.464→0.378）。

## 3. 已完成的分析性证据

| 项 | 结果 | 文件 |
|---|---|---|
| 因果链（梯度级） | shared=0: Δ∇L=0.0113；shared=1: 0 | `evidence/b_causal_result.json` |
| 掩码语义确认 | `M` 越大越允许传输 | `FINAL_REPORT §3.1` |
| ΔM 审计 | 17 个 run 的逐 task JSONL | `evidence/glial_diag/*.jsonl` |
| 机制单元测试 | 13/13 PASS（对交付版 `43465cf4` 重跑） | `evidence/glial_mask_unit_test.txt` |
| **ECAF/ECAF-R/R2 不变量测试** | **91/91 PASS** | `scripts/test_ecaf_ops.py` |
| **ECAF-R3 不变量测试** | **31/31 PASS**（关系量四性质、共同仿射不变、成对捕获四语义、J\* 不被覆盖、秩亏检测） | `scripts/test_ecafr3_ops.py` |
| **ECAF 逐任务审计** | K_F 7→15、捕获增益、算子 trace | `evidence/ecaf/diag/*.jsonl`、`ECAF_AUDIT.md` |
| 预算反转 | 30ep +2.199/+1.630；200ep −0.436/−1.115 | `FINAL_REPORT §2` |
| 逐 task 遗忘曲线 | task0 差 −6.05（30ep）/ −20.45（200ep） | `tables/main_results.csv` |
| 空转偏移 | 30ep 均值 +0.124/+0.190；200ep 逐 seed +0.279/+1.82、−0.026/+0.19（均值 +0.127/+1.005） | 同上 |
| 指标重算 + 双源核对 | 25 run / 1375 点全 PASS | `VERIFICATION.md`、`evidence/verification.json` |
| 代码身份 | 88 文件清单，交付副本逐字节相同 | `evidence/code/server_src_md5.txt` |

## 4. 记录缺口（必须承认）

1. **无 checkpoint**：所有 run 都没有 `task{t}_state.pt`。`EXPERIMENT_RECORD_SPEC §2.9`
   在 2026-11-25 已改为强制，但本轮启动早于该改动生效。
   影响：双评估器审计（raw_gate vs official）无法在历史 run 上执行。
2. **EWC/LwF 只有单 seed**，且 30ep 与论文 200ep 不可比。
3. **C 在 200ep 下 `C_n_match=0`**（θ=0.2），因此 200ep 的 C 结论是"未激活"，不是"无效"。
4. `a1hi` / `a2` / `c1b_30` 只有单 seed。
5. **DPCR 无 Forget/task0**：其日志只打印每任务均值，无 task×task 矩阵。

## 5. R1-FULL — 官方 BiCyC 与 T05 全预算配对复现（prepared / not yet run）

| 项目 | 冻结内容 |
|---|---|
| 分支 | full-budget-repro-v1 |
| 协议 | research/FULL_BUDGET_REPRO/PROTOCOL.md |
| 官方配置 | research/FULL_BUDGET_REPRO/official_config.json |
| T05 配置 | research/FULL_BUDGET_REPRO/t05_config.json |
| 启动入口 | scripts/full_budget/launch_full_budget.sh |
| 预算 | 10 tasks；backbone 200 ep/task；adapter 100 ep/task（t>0） |
| seeds | 0,1,2,3,4，官方与 T05 配对 |
| 数据 | CIFAR-100 upstream split，10% validation；4,500 train images/task；17 batches/epoch |
| 顺序 | OFFICIAL 五 seed 全部验收后才运行 T05 五 seed |
| 完整性 | src tree SHA、关键源码 MD5/Git blob SHA、CIFAR train/test MD5、runtime/GPU preflight；T05 阶段要求与 OFFICIAL preflight 完全一致 |
| 状态 | **prepared；无训练 run 已执行** |
| 输出 | /data/hxz/official_repro/full_budget_repro_v1/ |

注意：上游 shell 的 SEED 循环未传入 --seed，本轮显式传入 0–4，修正重复 seed 0 的启动缺陷。T05 的 APG horizon 从实际 loader 重新计算为 3,400 updates/task；不沿用 30ep/5,000-image 的旧 horizon。T05 的 GLIA_GLIAL=off，结果只代表当前性能配置，不代表自主星形胶质反馈机制。
