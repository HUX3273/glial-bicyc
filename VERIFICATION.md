# VERIFICATION — 本交付包的自校验报告

生成时间：2026-11-26。目的：让审稿人不接触服务器、只解压本包，就能把每一个数字追到
原始 `raw_log` 并重算出来；同时证明包内的代码就是跑出这些数字的代码。

---

## 0. 结论（4 条，全部 PASS）

| # | 检验 | 规模 | 结果 |
|---|---|---|---|
| 1 | 指标双源一致（`raw_log` JSON vs stdout `>>> Test on task`） | **36 run × 55 点 = 1980 点** | 最大差 **3e-06 pt**（EWC/LwF 为 0） |
| 2 | `tables/main_results.csv` 可由包内证据重算 | **22 行 × 5 指标** | 全部 **< 5e-4**，22/22 PASS |
| 3 | 交付代码 == 服务器运行代码 | **两代** `.py` 清单（v2: 88 文件；v3: 89 文件） | 当前副本 10/10、归档的修复前控制器 1/1 逐字节相同；本地 `src/` 88/89 相同，1 处为 upstream 快照（见 §3） |
| 4 | DPCR 数字可由包内 log 重算 | 4 个 log | 200ep 57.466/43.07、59.663/44.57；30ep 52.658/42.52、54.470/43.30 — 与报告一致 |

复现命令（离线，无需服务器）：

```bash
python scripts/verify_all_runs.py        # 检验 1+2
python scripts/verify_code_identity.py   # 检验 3
python scripts/make_dpcr_table.py        # 检验 4（同时重建 tables/dpcr_reference.csv）
```

---

## 1. 指标定义与逐 run 重算

`raw_log` 的 key 是 `(评估轮次 t, 被评估任务 u)`，`group=test`、`name=acc_tag` 为权威值。
设 `d[t,u]` 为第 t 轮结束时在任务 u 上的准确率（每任务 10 类，10 任务，共 55 个点）：

| 指标 | 定义 | 说明 |
|---|---|---|
| `A_inc` | `mean_t( mean_{u<=t} d[t,u] )` | FACIL task-agnostic average incremental accuracy |
| `A_last` | `mean_{u<=9} d[9,u]` | 末轮平均 |
| `Forget` | `mean_{u<=8}( max_{t>=u} d[t,u] − d[9,u] )` | 逐任务遗忘的均值 |
| `cur9` | `d[9,9]` | 末轮当前任务（可塑性） |
| `task0_end` | `d[9,0]` | 最老任务最终保留（稳定性） |

| run | 点数 | 双源最大差 | A_inc | A_last |
|---|---:|---:|---:|---:|
| p0_200_s1993 | 55 | 3e-06 | 61.8846 | 47.91 |
| p0_200_s1994 | 55 | 3e-06 | 61.9868 | 47.48 |
| a1_200_s1993 | 55 | 3e-06 | 62.1299 | 48.72 |
| a1_200_s1994 | 55 | 3e-06 | 62.0260 | 47.64 |
| null_200_s1993 | 55 | 3e-06 | 62.1640 | 49.73 |
| null_200_s1994 | 55 | 3e-06 | 61.9606 | 47.67 |
| c1b_200_s1993 | 55 | 3e-06 | 62.1640 | 49.73 |
| c1b_200_s1994 | 55 | 3e-06 | 61.9606 | 47.67 |
| p0_30_s1993 | 55 | 3e-06 | 55.1217 | 41.53 |
| p0_30_s1994 | 55 | 3e-06 | 54.7961 | 40.87 |
| a1_30_s1993 | 55 | 3e-06 | 55.2013 | 41.80 |
| a1_30_s1994 | 55 | 3e-06 | 54.8754 | 41.18 |
| a1hi_30_s1993 | 55 | 3e-06 | 55.1073 | 41.34 |
| a2_30_s1993 | 55 | 3e-06 | 55.1015 | 41.40 |
| c1_30_s1993 | 55 | 3e-06 | 55.2295 | 41.62 |
| c1_30_s1994 | 55 | 3e-06 | 54.9372 | 41.16 |
| c1b_30_s1993 | 55 | 3e-06 | 55.1520 | 41.48 |
| official_cf_lbi1_s1993 | 55 | 3e-06 | 62.3380 | 48.96 |
| official_cf_lbi1_s1994 | 55 | 3e-06 | 62.4063 | 48.66 |
| official_cf_lbi5_s1993 | 55 | 3e-06 | 60.4572 | 48.05 |
| official_cf_lbi5_s1994 | 55 | 3e-06 | 60.9383 | 47.63 |
| official_30ep_lbi1_s1993 | 55 | 3e-06 | 53.1280 | 40.20 |
| official_30ep_lbi1_s1994 | 55 | 3e-06 | 52.3920 | 38.94 |
| bl_ewc_30_s1993 | 55 | 0 | 24.4886 | 9.59 |
| bl_lwf_30_s1993 | 55 | 0 | 28.0056 | 14.86 |
| d1_30_s1993（修复后） | 55 | 3e-06 | 55.0470 | 41.47 |
| null_30_s1993（修复后） | 55 | 3e-06 | 55.1220 | 41.53 |
| d1fd000_30_s1993 / s1994 | 55 | 3e-06 | 54.8260 / 54.7690 | 41.57 / 41.39 |
| d1fd005_30_s1993 / s1994 | 55 | 3e-06 | 55.0250 / 54.8530 | 41.87 / 41.42 |
| d1fd035 / 055 / 075（s1993） | 55 | 3e-06 | 54.660 / 54.054 / 52.417 | 41.00 / 40.11 / 36.99 |
| d1fd005_200_s1993 / s1994 | 55 | 3e-06 | 62.1190 / 61.8830 | 49.57 / 47.74 |

**两个独立复核（都改变了解释）**：

1. `null_200` 与 `c1b_200` 在**修复前**代码上逐点相同（62.1640/49.73、61.9606/47.67）
   —— 当时被读成"确定性浮点偏移"。真因见 `CODE_FIX_ROUTING.md`：`shared=1` 时把
   `P_A`（U_new 基）拷进 `P_D`（U_old 基）。这些数字是**bug 路径**上的观测。
2. **修复后**，`null_30_s1993` 与 `p0_30_s1993` 在 **55/55 个点上逐位相同（max|diff|=0）**
   —— 空转偏移归零，且 P0 结果不受修复影响。

机器可读明细：`evidence/verification.json`（逐 run 的点数、双源差、5 个指标、
逐行 CSV 对照与失败列表）。

---

## 2. 证据范围（本次补全）

第一次打包只带了 4 个 run 的 `raw_log`，其余数字无法在包内追溯。本版补齐：

| 内容 | 路径 | 数量 |
|---|---|---|
| 逐 run 主证据（`raw_log` + `args` + `stdout`） | `evidence/runs/<run>/` | 36 run × 3 文件 |
| 逐 task ΔM 审计 | `evidence/glial_diag/*.jsonl` | 17 |
| DPCR 原始日志 | `evidence/dpcr/*.log` | 4 |
| 因果链（梯度级反事实） | `evidence/b_causal.py` + `b_causal_result.json` | 2 |
| Tag×Pool 模拟 | `evidence/tag_pool_sim.py` + `.json` + `.stdout` | 3 |
| 服务器源码 md5 全清单 | `evidence/code/server_src_md5.txt` | 88 行 |
| 机制单元测试输出 | `evidence/glial_mask_unit_test.txt` | 13 PASS |
| 指标重算结果 | `evidence/verification.json` | 1 |

包内可离线运行（不需要服务器 / GPU）：

| 脚本 | 作用 |
|---|---|
| `scripts/verify_all_runs.py` | 25 run × 55 点双源核对 + 重算 `main_results.csv` |
| `scripts/verify_code_identity.py` | 交付副本 vs 服务器 88 文件清单 |
| `scripts/audit_diag.py` | 重算 §4 的 ΔM 审计表 |
| `scripts/make_dpcr_table.py` | 从 DPCR 日志重算参考表 |
| `scripts/forget_analysis.py` | 重算 Forget / 逐任务遗忘曲线 |
| `scripts/budget_reversal.py` | 逐任务当前准确率与 task0 保留轨迹 |

`args-*.txt` 是每次 run 的真实 CLI 配置（框架自动落盘），不是事后回忆。

---

## 3. 代码身份

**两代代码，两份清单**（都是服务器上 `find src -name "*.py" ... | xargs md5sum` 的原样输出）：

| 代号 | 清单 | 文件数 | 聚合指纹 | 产出 |
|---|---|---:|---|---|
| v2 | `evidence/code/server_src_md5_v2_results.txt` | 88 | `373427ce` | 30ep/200ep 的 P0、A/C 全部表格 |
| v3 | `evidence/code/server_src_md5.txt` | 89 | `c877b20b` | 修复后：`null_30`、`D1` 及后续 |

两代**只差两个文件**：`lebt_controller.py`（`3668a1e2` → `97e5c91c`）与新增的
`test_controller_routing.py`。`verify_code_identity.py` 会验证这条"只差两处"的断言。

| 文件 | 服务器（跑数用） | 包内副本 | 本地 `src/` |
|---|---|---|---|
| `approach/bicyc.py`（官方） | `354a3180` | `code_diff/bicyc.py` 同 | 同 |
| `approach/bicyc_lebt.py`（插件） | `e6c07499` | `code_diff/` 同 | 同 |
| `approach/lebt_controller.py` | **`97e5c91c`**（v3，修复版） | `code_diff/lebt_controller.py` 同 | 同 |
| （归档）修复前控制器 | `3668a1e2`（v2，跑出 A/C 表） | `code_diff/before_fix/lebt_controller_3668a1e2.py` | — |
| `approach/glial_mask.py` | `43465cf4` | `code_diff/` 同 | 同 |
| `approach/ewc_compat.py` | `bf5f0c3b` | `code_diff/` 同 | 同 |
| `approach/lwf_compat.py` | `95d551c6` | `code_diff/` 同 | 同 |
| `datasets/data_loader.py` | `20246166`（crop+flip 补丁） | `code_diff/data_loader_cf.py` 同 | **`f3d5806b`（upstream 原样，含 TrivialAugmentWide）** |
| `approach/test_glial_mask.py` | `dd14c02e` | `code_diff/` 同 | 同 |
| `approach/test_controller_routing.py`（新增） | `6f82ba9d` | `code_diff/` 同 | 同 |
| `run_official_bicyc.py` | `62860882` | `code_diff/` 同 | 同 |

唯一允许的差异是 `data_loader.py`：本地保留 upstream 快照用于基线锁校验，服务器跑的是
crop+flip 协议补丁（删 `TrivialAugmentWide` 三行）。两者都在 `BASELINE_CODE_LOCK.md`
登记，不是漂移。`verify_code_identity.py` 会把任何其他差异判为 FAIL。

> 修正记录（本轮自查发现）：`code_diff/glial_mask.py` 初次打包的是本地 `3aa56fce`
> ——一个**跑过但只加了审计字段、从未参与任何 run** 的后继版本；服务器实际运行的是
> `43465cf4`。现已改为交付 `43465cf4`，并在服务器上用该文件重跑 13 项单元测试
> （`RESULT: ALL PASS`）。17 个 `glial_diag/*.jsonl` 均不含后继版本才有的 `dC_nz_mean`
> 字段，可反证所有 run 用的都是 `43465cf4`。

---

## 4. DPCR 数字

DPCR（Cha et al., NeurIPS 2021）只打印每任务的运行均值 `CNN: {'total': x}`，
**不打印 task×task 矩阵**，因此只能恢复两个指标：

- `A_inc = mean(10 个 total)`
- `A_last = 第 10 个 total`
- `Forget` / `task0_end`：**不可得**，表中留空，不臆造。

| 预算 | seed | A_inc | A_last | 日志 |
|---|---|---:|---:|---|
| 200ep | 1993 | 57.466 | 43.07 | `evidence/dpcr/dpcr200_s1993.log` |
| 200ep | 1994 | 59.663 | 44.57 | `evidence/dpcr/dpcr200_s1994.log` |
| 30ep | 1993 | 52.658 | 42.52 | `evidence/dpcr/dpcr30_s1993.log` |
| 30ep | 1994 | 54.470 | 43.30 | `evidence/dpcr/dpcr30_s1994.log` |

均值：200ep `58.5645 / 43.82`，30ep `53.564 / 42.91`。
报告写 `58.565` 是 58.5645 的三位小数四舍五入；Python 的 `round` 用银行家舍入会得
`58.564`，两者指同一个数，不是两个结果。

> 注意：`/data/hxz/official_repro/dpcr_unified200_*.log`（26.16/27.30）是早期一次
> 协议未对齐的尝试，**未进任何表**，也未随包交付。进表的只有 `dpcr200_*` 与 `dpcr30_*`。

---

## 5. 不能验证的部分（如实列出）

| 项 | 原因 | 影响 |
|---|---|---|
| 双评估器审计（raw_gate vs 官方 evaluator） | 所有 run 均未保存 `task{t}_state.pt`；`EXPERIMENT_RECORD_SPEC §2.9` 在本轮启动后才强制 | 历史 run 无法补做；下一轮必须存 checkpoint（约 +18GB） |
| Forget 的 DPCR 版本 | DPCR 不打印矩阵 | 表中留空 |
| EWC / LwF 的 seed 稳定性 | 只有单 seed，且 30ep 严重欠拟合 | 不进主表，只作"能跑通"的证据 |
| C 在 200ep 是否有效 | `C_n_match=0`（θ=0.2 仍未激活） | 结论只能是"未激活"，不是"无效" |
| `a1hi` / `a2` / `c1b_30` | 单 seed | 只作剂量趋势参考 |
| **环境变量不落盘** | 官方 `args-*.txt` 只记 CLI，不记 `GLIA_*`；本轮配置来源是启动脚本 | 包内附 `scripts/launch_*.sh` 作为配置凭据；下一版插件应在启动时把 `GLIA_*` dump 进结果目录 |
| D1 / floor_D 扫描 | 单 seed（seed 1993），按 Brain 的分阶段规则 | 只作筛选，不进对比表 |
