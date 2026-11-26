# 结果表审计（由 `scripts/audit_tables.py` 生成，勿手改）

审计对象：README §全部实验结果 里的两张主表 + 单 seed 归档表。
原则：**任何数字都必须能从 `evidence/` 的原始日志重算出来**；不能重算、或口径不可确认的，
不进主表。

## 检查项

| 编号 | 检查 | 失败意味着什么 |
|---|---|---|
| A1 | 每个 run 恰好 55 个评测点、形状为 (t+1) 三角 | 日志截断或解析错 |
| A2 | 目录名里的 seed / 预算与 `args-*.txt` 一致 | 证据被放错目录 |
| A3 | 不存在未申报的「逐位相同」run | 副本被当成独立实验 |
| A4 | `ecaf_metrics.tag` 与 `all_results.points` 逐格相同 | 两套实现口径漂移 |
| A5 | DPCR 日志里每行 block 均值复现打印的 `total`（≤0.01） | 日志切分/解析错 |
| A6 | 往轮文档里发布过的 7 个关键数字可复现（≤0.01） | 表格与文档不一致 |
| A7 | 进主表的每个方案 ≥2 个独立 seed | 单 seed 被当成可比较结果 |

## 本次运行结果

```
[A1] completeness / [A2] dir-name vs args
  PASS  A1 all runs have 55 triangular points
  PASS  A2 dir name matches args (seed, budget)
[A3] duplicate point vectors
  PASS  A3 no undocumented duplicate runs      (documented equivalences: 4)
[A4] two independent parsers agree
  PASS  A4 all_metrics.tag == all_results.points
[A5] DPCR log parsing reproduces the printed total
  PASS  A5 max |row_mean - printed total| <= 0.01   max=0.0050
        dpcr200_s1993.log  seed=1993 attempt=0 ep=200  AIA=62.31 Last=49.27
        dpcr200_s1993.log  seed=1993 attempt=1 ep=200  AIA=57.47 Last=43.07
        dpcr200_s1994.log  seed=1994 attempt=0 ep=200  AIA=64.36 Last=49.28
        dpcr200_s1994.log  seed=1994 attempt=1 ep=200  AIA=59.66 Last=44.57
        dpcr30_s1993.log   seed=1993 attempt=0 ep=30  AIA=52.66 Last=42.52
        dpcr30_s1994.log   seed=1994 attempt=0 ep=30  AIA=54.47 Last=43.30
[A6] published rows reproduce from raw_log
  PASS  A6 all 7 published rows match
[A7] seed policy of the main tables
  PASS  A7 every main-table arm has >= 2 seeds   []
        kept arms: 19（30ep 12 / 200ep 7）, demoted single-seed arms: 24
        [archive]  30ep A1hi                   λ=0.9, pool=8  (1 run)
        [archive]  30ep A2                     无限池  (1 run)
        [archive]  30ep C1b                    Ca 阈值 θ=0.2  (1 run)
        [archive]  30ep D1                     shared=0（floor_D 默认）  (1 run)
        [archive]  30ep D1 floor_D=0.35        剂量曲线  (1 run)
        [archive]  30ep D1 floor_D=0.55        剂量曲线  (1 run)
        [archive]  30ep D1 floor_D=0.75        剂量曲线  (1 run)
        [archive]  30ep ECAF-C                 仅捕获（负对照）  (1 run)
        [archive]  30ep ECAF-FC                Fisher + 捕获  (1 run)
        [archive]  30ep ECAF-FE                Fisher + engram  (1 run)
        [archive]  30ep ECAF-R A               A 路 −log π_c 支持域  (1 run)
        [archive]  30ep ECAF-R D               D 路 KL **替换** MSE  (1 run)
        [archive]  30ep ECAF-R dadd            MSE + 1.0×KL（加性）  (1 run)
        [archive]  30ep ECAF-R fix             仅修 covs_raw 坐标  (1 run)
        [archive]  30ep ECAF-R loweng          支持域 λ=0.05  (1 run)
        [archive]  30ep ECAF-R2 A              A: W2 分布 + 类间  (1 run)
        [archive]  30ep ECAF-R2 A + 审计         与 ECAF-R2 A 逐位相同  (1 run)
        [archive]  30ep ECAF-R2 A + 梯度探针       与 ECAF-R2 A 逐位相同  (1 run)
        [archive]  30ep ECAF-R2 D              D: MSE+KL，A: 原配对  (1 run)
        [archive]  30ep ECAF-fullA             饱和捕获 α=1（100×）  (1 run)
        [archive]  30ep EWC                    原生架构 baseline  (1 run)
        [archive]  30ep LwF                    原生架构 baseline  (1 run)
        [archive]  30ep NULL                   λ_ca=0，同路径对照  (1 run)
        [archive]  30ep 基线 + 搬运审计              ECAF 全关，仅开探针  (1 run)

AUDIT PASSED: all table numbers reproduce from evidence
```

## 哪些「逐位相同」是**正常**的（已登记，不是缺陷）

| 相等的两方 | 原因 |
|---|---|
| `ecafr_dadd_30_s1993` == `ecafr2_d_30_s1993` | 第 6 轮把第 5 轮的 `drel/dadd` 隐式优先级重写为显式 `ecafr2_dmode`，逐位相同正是等价性证明 |
| `probe_r2a` / `probe_r2b` == `ecafr2_a` | 审计/探针代码刻意设计为行为中性，逐位相同就是**验证目标** |
| `null_30_s1993` == `p0_30_s1993` | `λ_ca=0` 是真空转；两次运行文件名、时间、输出目录都不同 ⇒ 真重跑而非复制 |

## 哪些「相同」是**缺陷**（本轮按缺陷处理）

| 现象 | 判定 |
|---|---|
| 200ep `c1b_200_*` == `null_200_*`（55/55 点） | `glial_diag` 显示两者 `dM_n_changed_mean = 0`，即**两个不同机制在 200ep 都没改动掩码** ⇒ 同一有效配置，不能当两个臂；且 s1994 侧只有一份文件被复制到两个目录。四个目录全部剔出主表 |
| 30ep 的 NULL 与 C1b | 30ep 上两者**不同**（仅 1/55 相同），故 30ep 的 NULL 行保留、C1b 因单 seed 进归档 |

## DPCR 的加入方式

`evidence/dpcr/*.log` 是多轮启动追加的日志（200ep 文件里含 2 个完整 run，30ep 文件里含 3 个）。
解析时按 `Epoch e/N` 的**分母**判定预算、按 block 键 1..10 的增长切分 run，并对
完整 55 格矩阵去重（同一 run 会同时出现在两个文件里）。
切分后 `mean(blocks)` 与日志自己打印的 `total` 最大差 0.005（A5），
因此可以确认解析正确。200ep 得到**同 config、同 seed 的两次独立重跑**，两者差
AIA 6.90 / Last 6.21 —— 这是 DPCR 自身的重跑方差，已在 README 表 B 下显式标注。
