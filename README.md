> **本仓库是每轮交付的唯一真源。** Brain 直接读这里的文件，不再需要 zip。
>
> - 当前快照：2026-11-26 23:10（第 6 轮：**ECAF-R2** 修冻结 D 的输入 Jacobian + 类条件分布 W2；目标在降、保留更差；新增搬运审计定位到「旧类之间塌陷」）
> - 实际运行代码：`src/`（官方 BiCyC 81 个 `.py` 未改 + 5 个新增实现 + 2 个 runner/test），逐字节副本在 `code_diff/`
> - 逐 run 证据：`evidence/runs/`（第 3 轮）、`evidence/ecaf/`（第 4 轮）、`evidence/ecafr/`（第 5 轮）、`evidence/ecafr2/`（第 6 轮）；诊断各自带 `diag/*.jsonl`
> - 离线自检：`python scripts/verify_all_runs.py`（36 run / 1980 点）、`python scripts/ecaf_metrics.py`（第 4+5+6 轮 26 run / 1356 点，不含冒烟）、`python scripts/test_ecaf_ops.py`（ECAF/ECAF-R/R2 91 项不变量，需 torch，CPU 即可）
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
