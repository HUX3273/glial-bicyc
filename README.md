> **2026-12-05 status（最新）：** `release/global` 200ep 为 **4/10**；`protect035_200c/s0` 200ep 为 **7/10**；FSCCL Stage A 探针已通过惰性 control，200ep 诊断仍在运行。数字、失败归因与下一步 gate 见 **[STATUS_2026-12-05.md](STATUS_2026-12-05.md)**。
>
> **当前执行状态（2026-11-30）：R1-FULL 全预算可比性复现包已准备。**
>
> - **当前唯一执行分支：** full-budget-repro-v1
> - **必读协议：** research/FULL_BUDGET_REPRO/PROTOCOL.md
> - **固定配置：** research/FULL_BUDGET_REPRO/official_config.json 与 t05_config.json
> - **唯一启动入口：** scripts/full_budget/launch_full_budget.sh
> - **正式训练前必须执行：** `PREFLIGHT_ONLY=1 bash scripts/full_budget/launch_full_budget.sh`，完成真实源码、数据、Python/CUDA/GPU 预检；不启动训练。
> - **执行顺序：** 官方 BiCyC 200 epoch/task × 5 seeds，全部验证通过后，才运行 T05 同预算 × 同 seeds。
> - **唯一允许的设备调整：** PYTHON_BIN、LD_LIBRARY_PATH、CIFAR100_ROOT、GPU_IDS。不要修改 src、配置或启动逻辑。
> - 上游 shell 的 seed 循环漏传 --seed；本包明确传入 0–4，避免把同一个 seed 0 重复五次。
> - 启动器锁定整个 src/ 源码树、CIFAR 文件 MD5、运行环境和阶段间 preflight；任何不一致都会停止。
> - **下方 ECAF-R3/ECAF-R2 内容是历史档案，不是当前实验的启动说明。** 当前执行不要使用旧 runner 或旧配置。
>
> ---
>
> **本仓库是每轮交付的唯一真源。** Brain 直接读这里的文件，不再需要 zip。
>
> - 当前快照：2026-11-26 23:10（第 6 轮：**ECAF-R2** 修冻结 D 的输入 Jacobian + 类条件分布 W2；目标在降、保留更差；新增搬运审计定位到「旧类之间塌陷」）
> - 实际运行代码：`src/`（官方 BiCyC 81 个 `.py` 未改 + 5 个新增实现 + 2 个 runner/test），逐字节副本在 `code_diff/`
> - 逐 run 证据：`evidence/runs/`（第 3 轮）、`evidence/ecaf/`（第 4 轮）、`evidence/ecafr/`（第 5 轮）、`evidence/ecafr2/`（第 6 轮）；诊断各自带 `diag/*.jsonl`
> - 全库规模：**63 run / 3391 个评测点**；**进主表的只有双 seed 臂**（30ep 12 臂 / 24 run，200ep 7 臂 / 14 run），**24 个单 seed 臂降级到报告末尾的归档表**，不参与任何比较
> - 表格审计：`python scripts/audit_tables.py`（7 项检查，全部通过；结果见 `TABLE_AUDIT.md`）
> - 离线自检：`python scripts/all_results.py`（**两张预算表，全部数字从 raw_log / DPCR 日志重算**）、`python scripts/audit_tables.py`（表格数据审计）、`python scripts/verify_all_runs.py`（第 3 轮 36 run / 1980 点）、`python scripts/ecaf_metrics.py`（第 4+5+6 轮 27 run / 1400+ 点，不含冒烟）、`python scripts/test_ecaf_ops.py`（91 项不变量，需 torch，CPU 即可）
> - 历史提交即往轮交付；`FINAL_REPORT.md` 每次覆盖为最新结论，旧版本见 git history。

# glial-bicyc · 胶质持续学习机制 · 交付包

周期：2026-11-26（12h 迭代）
代码真源：`src/`（官方 BiCyC **81** 个 .py 零改动 + 5 个新增实现 + 2 个 runner/test = 88，见 `evidence/code/server_src_md5.txt`）

## 先读什么

| 顺序 | 文件 | 内容 |
|---|---|---|
| 0 | `HANDOFF.md` | **Brain 本轮阅读与裁决清单**（必读顺序、要认账的三条结论、4 个待裁决问题） |
| 0.3 | `ECAFR2_RESULTS.md` | **第 6 轮主结果**：Jacobian 修复、W2 分布传递、`sep_all/hit_old` 审计、零空间退化性 |
| 0.32 | `ECAFR2_DESIGN.md` | ECAF-R2 规格→代码映射、自动温度、冻结语义 |
| 0.35 | `ECAFR_RESULTS.md` | **第 5 轮主结果**：替换式为何崩、加性为何安全、根因量化 |
| 0.38 | `ECAFR_DESIGN.md` | ECAF-R 规格→代码、后验温度与 D 冻结的判断 |
| 0.4 | `ECAF_RESULTS.md` | **第 4 轮主结果**：判别结构 vs 剂量匹配对照、捕获层为何没开、逐层失效诊断 |
| 0.45 | `ECAF_DESIGN.md` | ECAF 规格→代码映射、数学边界、5 处执行偏差 |
| 0.5 | `ECAF_AUDIT.md` | 逐任务 Fisher K / 捕获 / 算子 trace 审计（由证据生成） |
| 0.5 | `VERIFICATION.md` | **可信度锚点**：25 run/1375 点双源重算、代码身份、DPCR 复算 |
| 1 | `FINAL_REPORT.md` | **主报告**：结论、两张表、预算反转的机制、A/C 判定 |
| 2 | `CODE_FIX_ROUTING.md` | **路由坐标系缺陷**：根因、修复、15 项控制器测试、三路逐位冒烟 |
| 2b | `CHECKPOINT_AUDIT.md` | 官方 `--save-models` 存的是孤儿网络（BN 全零 + 复评 10.1%），双评估器为何一直做不了 |
| 3 | `MECHANISM_ROUND2.md` | A/C 的实现细节、13 项测试、ΔM 审计、空转偏移（根因已更正） |
| 4 | `TABLES.md` | 表格定义、可比性标注、数据出处 |
| 5 | `CODE_DIFF.md` | 代码改动清单与已修 bug |
| 6 | `DECISION_LOG.md` | 19 条决策与进行中事项 |

## 核心结论（三句话）

1. **A（资格—资源捕获）：停止剂量扫描**。在修复前的路径上，A1 相对空转臂
   30ep −0.045/+0.100、200ep +0.016/−0.520，没有转化出稳定收益；捕获/竞争/掩码变化都真实发生，
   所以不是"没接上"，而是"接上了也没用"。**C：未有效验证，不是无效**——30ep 单 seed 有激活但无正收益，
   200ep 两 seed `C_n_match=0`；按 Brain 裁决暂停降 θ，未来需先用真实投影重叠分布标定阈值。
2. **空转偏移不是浮点问题，是坐标系覆盖**：`shared=1` 时 `P_D.copy_(P_A)` 把 U_new 基矩阵
   写进 U_old 基路由器。修复后 `GLIA=A, λA=0` 与 `off` **3/3 逐位相同**（`CODE_FIX_ROUTING.md`）。
   A/C 的旧数字因此只作指示性；P0/ours 主表不受影响。
3. **预算反转（P0 基线）**：LEBT 插件 30ep 领先 +2.20/+1.63，200ep 落后 −0.44/−1.12。
   机制是"可塑性 +4.2、遗忘 +3.6、最老任务保留 −20.5"。**下一轮该修保留路径，不是继续调掩码。**

4. **单参数修复**：`shared=0 + floor_D=0.05` 在 200ep 双 seed 上把 A_last 从 47.695 提到
   **48.655**（官方 48.810，差距 −1.12 → **−0.16**），Forget 22.75 → 20.83，task0 34.30 → 39.60；
   代价是 cur9 −1.60。见 `FINAL_REPORT §9.4`。

## 全部实验结果（由 `scripts/all_results.py` 从 `evidence/**/raw_log` 重算，勿手改）

> 指标定义（FACIL task-agnostic，与 `ecaf_metrics.py` 同一份公式）：
> `A_inc` = 各任务结束时在已见任务上的平均准确率再对任务取均值；`A_last` = 最后一个任务的该值；
> `Forget` = 各旧任务 `max_{t>=u} a[t,u] − a[9,u]` 的均值；`cur9` = 末任务自身准确率；`task0` = 首个任务末次准确率。
> **只有双 seed 臂进主表**（均值行 + 逐 seed 明细），单 seed 臂一律降级到「C. 单 seed 臂」归档区，不参与比较；点数不足 55 或配置不可区分的 run 直接剔除并注明理由。
> DPCR 由 `evidence/dpcr/*.log` 解析（多轮启动追加日志，按 `Epoch e/N` 与 block 增长切分）。

<!-- RESULTS-TABLES:BEGIN -->
### A. 30 ep / 10 task

| 轮次 | 方案 | 配置 | A_inc | A_last | Forget | cur9 | task0 | runs |
|---|---|---|---:|---:|---:|---:|---:|---:|
| R0 | DPCR | 官方 DPCR 复现（同 config，10×10 task） | 53.56 | **42.91** | 12.11 | 43.00 | 38.90 | 2 |
| R3 | A1 | eligibility-capture | 55.04 | **41.49** | 19.14 | 49.30 | 40.10 | 2 |
| R3 | C1 | Ca 阈值 θ=0.5 | 55.08 | **41.39** | 19.36 | 50.10 | 39.80 | 2 |
| R3 | D1 floor_D=0.00 | 剂量曲线 | 54.80 | **41.48** | 18.44 | 48.60 | 43.85 | 2 |
| R3 | D1 floor_D=0.05 | 剂量曲线；第 4–6 轮基线 | 54.94 | **41.64** | 18.82 | 50.05 | 42.95 | 2 |
| R3 | P0B3 | shared=1 谱掩码 | 54.96 | **41.20** | 19.90 | 50.10 | 38.70 | 2 |
| R3 | 官方 BiCyC | λ_bi=1（30ep 同协议） | 52.76 | **39.57** | 15.26 | 40.95 | 44.75 | 2 |
| R4 | ECAF full | Fisher + 捕获 + engram | 53.98 | **40.13** | 16.52 | 43.20 | 43.30 | 2 |
| R4 | ECAF-F | 仅 Fisher D 算子 | 54.02 | **40.02** | 16.67 | 43.20 | 43.75 | 2 |
| R4 | ECAF-sham | **同剂量**方差 top-K 对照 | 54.34 | **41.22** | 19.34 | 53.35 | 40.40 | 2 |
| R5 | ECAF-R full | D 关系 + A 支持域 | 37.50 | **20.54** | 57.26 | 64.30 | 0.00 | 2 |
| R6 | ECAF-R2 full | 修 Jacobian + 分布稳态 | 51.88 | **33.87** | 30.97 | 55.35 | 15.70 | 2 |
| R7 | R3-Capture | pairwise + 成对捕获加权 | 54.84 | **41.31** | 19.07 | 49.75 | 44.50 | 2 |
| R7 | R3-Full | pairwise + 捕获 + R5 D 加性 | 54.63 | **41.13** | 18.56 | 48.95 | 44.55 | 2 |
| R7 | R3-Pair | 持久 pairwise 关系，等权 | 54.81 | **41.26** | 19.08 | 49.75 | 44.45 | 2 |
| R7 | R3-base | ECAF 全关（新 covs_raw 语义） | 54.82 | **41.53** | 18.84 | 50.20 | 44.35 | 2 |

**逐 seed 明细**（不用池化均值代替单 seed 数字）

| 轮次 | 方案 | 配置 | seed | A_inc | A_last | Forget | cur9 | task0 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| R0 | DPCR | 官方 DPCR 复现（同 config，10×10 task） | 1993 | 52.66 | 42.52 | 12.02 | 44.70 | 39.20 |
| R0 | DPCR | 官方 DPCR 复现（同 config，10×10 task） | 1994 | 54.47 | 43.30 | 12.19 | 41.30 | 38.60 |
| R3 | A1 | eligibility-capture | 1993 | 55.20 | 41.80 | 19.57 | 51.90 | 39.20 |
| R3 | A1 | eligibility-capture | 1994 | 54.88 | 41.18 | 18.72 | 46.70 | 41.00 |
| R3 | C1 | Ca 阈值 θ=0.5 | 1993 | 55.23 | 41.62 | 19.90 | 52.20 | 38.70 |
| R3 | C1 | Ca 阈值 θ=0.5 | 1994 | 54.94 | 41.16 | 18.82 | 48.00 | 40.90 |
| R3 | D1 floor_D=0.00 | 剂量曲线 | 1993 | 54.83 | 41.57 | 18.90 | 49.80 | 41.90 |
| R3 | D1 floor_D=0.00 | 剂量曲线 | 1994 | 54.77 | 41.39 | 17.98 | 47.40 | 45.80 |
| R3 | D1 floor_D=0.05 | 剂量曲线；第 4–6 轮基线 | 1993 | 55.02 | 41.87 | 19.12 | 51.70 | 41.20 |
| R3 | D1 floor_D=0.05 | 剂量曲线；第 4–6 轮基线 | 1994 | 54.85 | 41.42 | 18.52 | 48.40 | 44.70 |
| R3 | P0B3 | shared=1 谱掩码 | 1993 | 55.12 | 41.53 | 20.32 | 53.00 | 37.10 |
| R3 | P0B3 | shared=1 谱掩码 | 1994 | 54.80 | 40.87 | 19.48 | 47.20 | 40.30 |
| R3 | 官方 BiCyC | λ_bi=1（30ep 同协议） | 1993 | 53.13 | 40.20 | 15.39 | 42.80 | 44.40 |
| R3 | 官方 BiCyC | λ_bi=1（30ep 同协议） | 1994 | 52.39 | 38.94 | 15.12 | 39.10 | 45.10 |
| R4 | ECAF full | Fisher + 捕获 + engram | 1993 | 53.98 | 40.22 | 16.71 | 45.00 | 42.90 |
| R4 | ECAF full | Fisher + 捕获 + engram | 1994 | 53.97 | 40.03 | 16.32 | 41.40 | 43.70 |
| R4 | ECAF-F | 仅 Fisher D 算子 | 1993 | 54.07 | 40.16 | 16.86 | 45.20 | 43.30 |
| R4 | ECAF-F | 仅 Fisher D 算子 | 1994 | 53.96 | 39.89 | 16.49 | 41.20 | 44.20 |
| R4 | ECAF-sham | **同剂量**方差 top-K 对照 | 1993 | 54.48 | 41.42 | 19.86 | 55.10 | 40.20 |
| R4 | ECAF-sham | **同剂量**方差 top-K 对照 | 1994 | 54.21 | 41.03 | 18.83 | 51.60 | 40.60 |
| R5 | ECAF-R full | D 关系 + A 支持域 | 1993 | 37.42 | 20.71 | 57.69 | 65.80 | 0.00 |
| R5 | ECAF-R full | D 关系 + A 支持域 | 1994 | 37.59 | 20.38 | 56.82 | 62.80 | 0.00 |
| R6 | ECAF-R2 full | 修 Jacobian + 分布稳态 | 1993 | 51.74 | 33.05 | 32.41 | 56.20 | 12.30 |
| R6 | ECAF-R2 full | 修 Jacobian + 分布稳态 | 1994 | 52.01 | 34.70 | 29.53 | 54.50 | 19.10 |
| R7 | R3-Capture | pairwise + 成对捕获加权 | 1993 | 54.90 | 41.37 | 19.46 | 51.10 | 42.80 |
| R7 | R3-Capture | pairwise + 成对捕获加权 | 1994 | 54.78 | 41.25 | 18.68 | 48.40 | 46.20 |
| R7 | R3-Full | pairwise + 捕获 + R5 D 加性 | 1993 | 54.60 | 41.07 | 18.86 | 50.40 | 42.80 |
| R7 | R3-Full | pairwise + 捕获 + R5 D 加性 | 1994 | 54.67 | 41.19 | 18.26 | 47.50 | 46.30 |
| R7 | R3-Pair | 持久 pairwise 关系，等权 | 1993 | 54.86 | 41.14 | 19.56 | 51.10 | 41.90 |
| R7 | R3-Pair | 持久 pairwise 关系，等权 | 1994 | 54.76 | 41.38 | 18.60 | 48.40 | 47.00 |
| R7 | R3-base | ECAF 全关（新 covs_raw 语义） | 1993 | 54.83 | 41.55 | 19.11 | 51.40 | 42.40 |
| R7 | R3-base | ECAF 全关（新 covs_raw 语义） | 1994 | 54.81 | 41.52 | 18.57 | 49.00 | 46.30 |

### B. 200 ep / 10 task

| 轮次 | 方案 | 配置 | A_inc | A_last | Forget | cur9 | task0 | runs |
|---|---|---|---:|---:|---:|---:|---:|---:|
| R0 | DPCR | 官方 DPCR 复现（同 config，10×10 task） | 63.34 | **49.27** | 13.86 | 50.10 | 54.50 | 2 |
| R0 | DPCR（第 2 次） | 官方 DPCR 复现（同 config，10×10 task） | 58.56 | **43.82** | 13.09 | 45.50 | 46.15 | 2 |
| R3 | A1 | eligibility-capture | 62.08 | **48.18** | 22.02 | 58.80 | 37.25 | 2 |
| R3 | D1 floor_D=0.05 | 长预算 | 62.00 | **48.66** | 20.83 | 58.40 | 39.60 | 2 |
| R3 | P0B3 | shared=1 谱掩码 | 61.94 | **47.69** | 22.75 | 60.00 | 34.30 | 2 |
| R3 | 官方 BiCyC | λ_bi=1 | 62.37 | **48.81** | 19.13 | 55.80 | 54.75 | 2 |
| R3 | 官方 BiCyC | λ_bi=5 | 60.70 | **47.84** | 16.47 | 54.25 | 56.15 | 2 |

**逐 seed 明细**（不用池化均值代替单 seed 数字）

| 轮次 | 方案 | 配置 | seed | A_inc | A_last | Forget | cur9 | task0 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| R0 | DPCR | 官方 DPCR 复现（同 config，10×10 task） | 1993 | 62.31 | 49.27 | 13.43 | 53.90 | 60.70 |
| R0 | DPCR | 官方 DPCR 复现（同 config，10×10 task） | 1994 | 64.36 | 49.28 | 14.28 | 46.30 | 48.30 |
| R0 | DPCR（第 2 次） | 官方 DPCR 复现（同 config，10×10 task） | 1993 | 57.47 | 43.07 | 13.69 | 46.70 | 50.60 |
| R0 | DPCR（第 2 次） | 官方 DPCR 复现（同 config，10×10 task） | 1994 | 59.66 | 44.57 | 12.49 | 44.30 | 41.70 |
| R3 | A1 | eligibility-capture | 1993 | 62.13 | 48.72 | 21.47 | 58.90 | 36.40 |
| R3 | A1 | eligibility-capture | 1994 | 62.03 | 47.64 | 22.58 | 58.70 | 38.10 |
| R3 | D1 floor_D=0.05 | 长预算 | 1993 | 62.12 | 49.57 | 19.44 | 56.50 | 42.50 |
| R3 | D1 floor_D=0.05 | 长预算 | 1994 | 61.88 | 47.74 | 22.21 | 60.30 | 36.70 |
| R3 | P0B3 | shared=1 谱掩码 | 1993 | 61.88 | 47.91 | 22.36 | 58.60 | 35.00 |
| R3 | P0B3 | shared=1 谱掩码 | 1994 | 61.99 | 47.48 | 23.14 | 61.40 | 33.60 |
| R3 | 官方 BiCyC | λ_bi=1 | 1993 | 62.34 | 48.96 | 18.90 | 55.80 | 54.80 |
| R3 | 官方 BiCyC | λ_bi=1 | 1994 | 62.41 | 48.66 | 19.36 | 55.80 | 54.70 |
| R3 | 官方 BiCyC | λ_bi=5 | 1993 | 60.46 | 48.05 | 16.07 | 55.80 | 55.80 |
| R3 | 官方 BiCyC | λ_bi=5 | 1994 | 60.94 | 47.63 | 16.88 | 52.70 | 56.50 |

**DPCR 的口径与离散度**

- 30ep：2 次运行（每 seed 一次，无重跑）。
- 200ep：4 次运行（DPCR、DPCR（第 2 次））。同 config、同 seed 的重跑差：AIA 6.90、Last 6.21。

> DPCR 200ep 的两个 attempt 是**同一 config、同一 seed 的两次独立重跑**（日志按 `Epoch e/N` 与 block 增长切分，见 `TABLE_AUDIT.md` A5）。同一 seed 的重跑差 **AIA 6.90 / Last 6.21**，大于我们与官方之间 0.2–0.6 的差距 ⇒ 200ep 上「是否反超 DPCR」在当前证据下**不可分辨**；只有 D1 相对 P0B3、以及相对官方 BiCyC 的差（同种子、同协议、同代码路径）可判读。

### C. 单 seed 臂（不进主表；列出仅为存档，不能用于比较）

| 轮次 | 方案 | 配置 | seed | A_inc | A_last | Forget | cur9 | task0 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| R3 | A1hi | λ=0.9, pool=8 | 1993 | 55.11 | 41.34 | 20.02 | 51.10 | 38.80 |
| R3 | A2 | 无限池 | 1993 | 55.10 | 41.40 | 20.17 | 51.30 | 38.60 |
| R3 | C1b | Ca 阈值 θ=0.2 | 1993 | 55.15 | 41.48 | 20.18 | 52.10 | 38.90 |
| R3 | D1 | shared=0（floor_D 默认） | 1993 | 55.05 | 41.47 | 20.42 | 52.60 | 38.20 |
| R3 | D1 floor_D=0.35 | 剂量曲线 | 1993 | 54.66 | 41.00 | 23.21 | 55.10 | 30.80 |
| R3 | D1 floor_D=0.55 | 剂量曲线 | 1993 | 54.05 | 40.11 | 26.01 | 57.60 | 27.60 |
| R3 | D1 floor_D=0.75 | 剂量曲线 | 1993 | 52.42 | 36.99 | 31.57 | 60.20 | 13.90 |
| R3 | EWC | 原生架构 baseline | 1993 | 24.49 | 9.59 | 67.40 | 64.10 | 0.00 |
| R3 | LwF | 原生架构 baseline | 1993 | 28.01 | 14.86 | 52.32 | 50.40 | 0.00 |
| R3 | NULL | λ_ca=0，同路径对照 | 1993 | 55.12 | 41.53 | 20.32 | 53.00 | 37.10 |
| R4 | ECAF-C | 仅捕获（负对照） | 1993 | 54.85 | 41.45 | 19.43 | 51.10 | 40.20 |
| R4 | ECAF-FC | Fisher + 捕获 | 1993 | 54.04 | 40.31 | 16.78 | 46.00 | 43.20 |
| R4 | ECAF-FE | Fisher + engram | 1993 | 54.00 | 40.15 | 16.83 | 45.20 | 43.70 |
| R4 | ECAF-fullA | 饱和捕获 α=1（100×） | 1993 | 53.78 | 39.93 | 17.01 | 43.50 | 43.00 |
| R5 | ECAF-R A | A 路 −log π_c 支持域 | 1993 | 41.40 | 24.20 | 50.19 | 61.60 | 0.00 |
| R5 | ECAF-R D | D 路 KL **替换** MSE | 1993 | 48.10 | 28.53 | 40.44 | 59.50 | 13.20 |
| R5 | ECAF-R dadd | MSE + 1.0×KL（加性） | 1993 | 54.66 | 41.47 | 18.70 | 50.30 | 43.00 |
| R5 | ECAF-R fix | 仅修 covs_raw 坐标 | 1993 | 54.82 | 41.51 | 19.03 | 50.70 | 42.50 |
| R5 | ECAF-R loweng | 支持域 λ=0.05 | 1993 | 54.72 | 41.36 | 19.96 | 52.30 | 40.90 |
| R6 | ECAF-R2 A | A: W2 分布 + 类间 | 1993 | 51.74 | 32.87 | 33.02 | 56.40 | 10.60 |
| R6 | ECAF-R2 A + 审计 | 与 ECAF-R2 A 逐位相同 | 1993 | 51.74 | 32.87 | 33.02 | 56.40 | 10.60 |
| R6 | ECAF-R2 A + 梯度探针 | 与 ECAF-R2 A 逐位相同 | 1993 | 51.74 | 32.87 | 33.02 | 56.40 | 10.60 |
| R6 | ECAF-R2 D | D: MSE+KL，A: 原配对 | 1993 | 54.66 | 41.47 | 18.70 | 50.30 | 43.00 |
| R6 | 基线 + 搬运审计 | ECAF 全关，仅开探针 | 1993 | 55.01 | 41.88 | 19.19 | 51.30 | 41.00 |
| R7 | R3-base（带搬运审计） | 同 base，仅开探针 | 1993 | 54.82 | 41.51 | 19.03 | 50.70 | 42.50 |

**剔除项（证据缺陷，不是口径选择）**

- `c1b_200_s1993`（配置不可区分）：与 `null_200_s1993` 55/55 点相同；diag 显示两者 `dM` 均为 0（都未改动掩码）
- `c1b_200_s1994`（配置不可区分）：与 `null_200_s1994` 共用同一个 raw_log 文件（md5 相同）
- `null_200_s1993`（配置不可区分）：与 `c1b_200_s1993` 55/55 点相同：两者在 200ep 都是空转（`dM`=0）
- `null_200_s1994`（配置不可区分）：与 `c1b_200_s1994` 共用同一个 raw_log 文件（md5 相同）
- `ecafr_fullF_30_s1993`（不完整）：任务 8 崩于 cholesky，只有 36/55 个点

<!-- RESULTS-TABLES:END -->

## 目录

```
FINAL_REPORT.md              主报告
MECHANISM_ROUND2.md          A/C 实现与判定（含空转陷阱）
TABLES.md                    表格定义与可比性
CODE_DIFF.md                 代码改动
BASELINE_SELECTION.md        BiCyC 论文 Table 1 的基线可行性
BASELINE_CODE_LOCK.md        md5 冻结清单
MECHANISM_EVIDENCE.md        机制证据（因果链、Tag×Pool 模拟）
DECISION_LOG.md              决策记录
HYPOTHESIS_REGISTRY.md       18 条假设的证据状态
EXPERIMENT_REGISTRY.md       全部 run 的配置与结果
VERIFICATION.md              ★ 自校验报告（先读）
tables/main_results.csv      ★ 主结果表（机器可读，可离线重算）
tables/dpcr_reference.csv    DPCR 的 A_inc/A_last（Forget 不可得，留空）
evidence/runs/<run>/         25 个 run 的 raw_log + args + stdout（逐 run 证据）
evidence/glial_diag/         17 个 run 的逐 task ΔM 审计（JSONL）
evidence/dpcr/               4 个 DPCR 原始日志
evidence/code/               服务器 88 个 .py 的 md5 清单
evidence/verification.json   指标重算的机器可读结果
code_diff/                   插件、兼容层、crop+flip 补丁、runner（9 文件）
scripts/                     复现与校验工具（verify_all_runs / verify_code_identity /
                             audit_diag / make_dpcr_table / forget_analysis / budget_reversal /
                             analyze_d1）+ launch_*.sh（本轮全部启动命令与 GLIA_* 配置）
SHA256SUMS                   完整性校验
```

## 复现（离线可跑，不需要服务器）

```bash
python scripts/verify_all_runs.py                    # 36 run/1980 点双源核对 + 表重算
python scripts/verify_code_identity.py               # 交付代码 == 服务器运行代码
python scripts/make_dpcr_table.py                    # DPCR 复算（顺带重建参考表）
python scripts/check_free_names.py src/approach/*.py # 无未定义符号（曾两次崩机的根因）
python scripts/test_glial_mask.py                    # 13 项机制单元测试（需 torch）
python scripts/audit_diag.py                         # ΔM 审计表重算
python scripts/analyze_d1.py evidence/runs/d1fd005_30_s1993 evidence/runs/p0_30_s1993  # D1 判定
```

前五条纯离线；`test_glial_mask.py` 需要 torch。

## 路径约定

文中出现的 `src/approach/xxx.py` 是**仓库路径**（服务器与本地仓库），包内的逐字节副本在
`code_diff/`；`evidence/runs/<run>/` 是每个 run 的 `raw_log`+`args`+`stdout`。
`scripts/collect_v2.py`、`make_tables.py`、`compare_arms.py` 是服务器侧原始脚本（含绝对路径），
离线复核请用 `verify_all_runs.py`。

## 必须知道的两个坑

1. **raw_log 的 key 是 `(评估轮次, 被评估任务)`**，与直觉相反。A_inc/A_last 恰好在
   `u≤t` 切片上等价于标准定义，但 **forgetting 必须按 `for u: max_t acc[t,u] − acc[T−1,u]` 算**。
2. **任何经由 `glial_step` 的改动都会自带 +0.1~1.8pt 的确定性偏移**。
   机制实验必须以空转臂为基线，不能用 P0。
