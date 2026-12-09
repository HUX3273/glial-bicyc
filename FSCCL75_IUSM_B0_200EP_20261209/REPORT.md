# FSCCL-75 Stage 2 回执：B0-native IUSM 200ep 正式因果验证

执行日期：2026-12-10（CST）  
执行区间：2026-12-09 21:00 — 2026-12-10 03:48  
正式代码：`a22c77b2c7915e0619f66820247ee5028043d55d`  
正式矩阵：5 seeds × 2 arms = 10 runs，全部 `COMPLETED`

## 0. 裁决

| Gate | 结果 | 依据 |
|---|---|---|
| Gate 0：RESET 是否复现官方 B0 | **PASS** | 5/5 seeds 的 acc_tag SHA256 与官方逐字节一致；A_last、A_inc、F9、逐任务 final 差值全部为 0 |
| Gate 1：IUSM 是否真正优于 RESET | **FAIL** | A_last Δ = −0.020 pp；F9 Δ = +0.087 pp；方向正确的 seed 数分别为 A_last 2/5、A_inc 3/5、F9 1/5 |
| Gate 2：IUSM 是否优于官方 B0 | **FAIL** | A_last Δ = −0.020 pp；A_inc Δ = +0.058 pp；F9 Δ = +0.087 pp |

**正式裁决：`IUSM_INCREMENTAL_GATE = NO-GO_200EP`，`BENCHMARK_ADVANTAGE = NO-GO`。**

这不是“接近通过”。IUSM 相对 RESET 的 A_last 略低、F9 略差，只有 A_inc 有很小的正向均值；没有任何一个 seed 同时满足三项改善，也没有达到 Gate 1 要求的 4/5 方向一致。200ep 正式结果没有复现 10ep smoke 的方向性信号。

## 1. 执行身份与矩阵完整性

- 正式 run root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl75/iusm_b0_200ep`
- 正式代码 worktree：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl75_formal_a22c77b`
- HEAD：`a22c77b2c7915e0619f66820247ee5028043d55d`
- tree：`d4309919e056a3589766b4170dc0fa1785beb854`
- parent：`13ca74081f96d4ad5dff4dabd67396591bff3471`
- 工作树状态：clean；运行期间未改动代码、配置或数据
- 分支字段：`HEAD`（detached worktree）。这是为了在不移动证据分支 `fsccl75-iusm-b0-20261209`（HEAD `969c206`）的前提下，把正式 run 精确固定在 `a22c77b`；commit/tree 身份是硬校验，branch 不是。
- 正式代码与官方 `bicyc.py`：
  - blob `b6b82e4308066d209fd40670d145b8052a4cec49`
  - SHA256 `55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2`
  - 与官方 `989ebd3a969c9f5d9394de8e67151cc3b4d04f82` 的 diff 为空
- 代码身份审计：`identity_ok=true`，`worktree_clean=true`，`official_bicyc_diff_empty=true`

矩阵核验：

- 恰好 10 个正式 run 目录；恰好 10 个 `summary.json`；无多余 run 目录
- 10 个 run_id 全局唯一
- 每个 seed 恰好一对 `B0-RESET` / `B0-IUSM`
- 10 个 `run_record.status` 全部为 `COMPLETED`
- 10 个 commit 全部为 `a22c77b`；10 个 tree 全部为 `d4309919`
- 10 个 official config SHA256 全部为 `5e9512e6d769d4651b0791f7fa3feea8792f3ec19956bd6592056a79bbbcff32`
- 10 个 base protocol hash 全部为 `91587566e4ecf91e8a2126d22a4cb37bf926eee2906bb6d6edc5fa9c148da63b`
- 10 个 source manifest SHA256 全部为 `9fe1dc46b112a00c5a1cc4de15cd30c790bba64f3c4835afb6a2be80893910cd`
- 数据 md5：
  - train `16019d7e3df5f24257cddd939b257f8d`
  - test `f0ef6b0ae62326f3e7ffdfab6717acfc`
- 训练配置 `use_test_as_val=false`；`protocol_checks.use_test_as_val=true` 是协议检查通过标志，二者不是冲突字段
- 官方五 seed 的 22 项协议检查一致，`protocol_differences={}`；动态差异仅 `seed` 和 `exp_name`
- 10 个 run 的非动态 argv 完全相同；动态字段仅为 `--seed`、`--exp-name`、`--results-path`、`--approach`，以及两臂的 `iusm_enabled`
- 没有复用 smoke 的两个 summary；formal root 与 smoke root（`.../runs_fsccl75/iusm_b0`）分离
- 没有按中间指标停止、挑选 seed 或调参；10 个 run 启动后统一等待至完成

### 1.1 GPU 分配与环境

两臂允许使用不同 GPU；每个 run 的 GPU 已写入 summary 和 run record。实际分配如下：

| seed | B0-RESET GPU | B0-IUSM GPU |
|---|---:|---:|
| 0 | 1 | 3 |
| 1 | 3 | 1 |
| 2 | 4 | 5 |
| 3 | 5 | 4 |
| 4 | 6 | 7 |

环境：`lthpc`，8× RTX 2080 Ti（11GB），驱动 `450.57`，CUDA `11.0`，torch `1.12.1+cu102`，cuDNN `7605`，Python `3.10.20`，conda env `jittor_env`。GPU0 未用于长训练；GPU2 当时被外部进程占用约 9.2GB，未使用。

### 1.2 一个必须显式记录的命名瑕疵

`a22c77b` 的 `run_iusm_b0.py` 把 `exp_name` 硬编码为：

```text
B0_SMOKE_{nepochs}EP_s{seed}_{arm}
```

因此 10 个正式 run 的 args 里出现了 `B0_SMOKE_200EP_s0_B0-RESET` 这类字符串。它是 **显示名常量**，不是 smoke 结果，也不参与训练、评估或指标计算。正式身份由以下字段确定：

- formal root：`.../runs_fsccl75/iusm_b0_200ep`
- run_id / tag：`..._fsccl75_formal200ep`
- `nepochs=200`、`stage=200ep`
- 正式 run 目录内没有 smoke 的 summary 或 acc_tag

本轮没有为了改名而修改 `a22c77b` 或重跑；如果 Brain 认为正式 `exp_name` 必须完全去掉 `SMOKE`，那需要一次代码修正和正式重跑，不能用后处理伪造 args。这里保留原始证据并明确标注。

### 1.3 工程测试

在正式 worktree `fsccl75_formal_a22c77b`（HEAD `a22c77b`）上，用与正式 run 相同的 runtime 环境重跑 B0 工程测试：

- 命令：`LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib PYTHONPATH=$PWD/src:$PWD/fsccl61/pipeline python -m unittest discover -s fsccl75/tests -p 'test_*.py' -v`
- 结果：**14 tests, OK, 1.048s**
- `test_b0_identity`（4 项）：官方 `bicyc.py` SHA256/blob/diff 完全匹配；新模块 AST 只有 `__init__`、`get_optimizer`、`train_backbone` 三个方法；只从 `approach.bicyc` 导入 `Appr`，不导入 H6；`eval` 与 `train_loop` 未被覆盖。
- `test_iusm_b0`（10 项）：task0 不 restore 且记录 `restore_skipped`；capture/restore momentum 逐 tensor 相等；shape、dtype、参数名集合、篡改 state 四类错误全部按预期抛出；`get_optimizer` 先调用官方实现再 restore；`train_backbone` 先调用官方实现再 capture；真实 B0 Appr 的 backbone 参数映射与跨 task restore 通过。
- 第一次直接调用 unittest 时未设置 `LD_LIBRARY_PATH`，在 import PIL 时遇到系统 `GLIBCXX_3.4.29` 缺失；这不是代码失败。设置正式 run 的 runtime 库路径后同一条测试命令全绿。测试日志见 `tests/FSCCl75_B0_TESTS.log`。

## 2. Gate 0：RESET 对官方 B0 的复现

**PASS，且是字节级复现，不是阈值内近似。**

| seed | 官方 acc_tag SHA256 | B0-RESET acc_tag SHA256 | 一致 |
|---|---|---|---:|
| 0 | `6105af8e6577...` | `6105af8e6577...` | 是 |
| 1 | `a12b8f8aff76...` | `a12b8f8aff76...` | 是 |
| 2 | `d7df4fb33fdf...` | `d7df4fb33fdf...` | 是 |
| 3 | `7977ce482d84...` | `7977ce482d84...` | 是 |
| 4 | `57fd03b13d80...` | `57fd03b13d80...` | 是 |

对应地：

- RESET 的 A_last、A_inc、F9 五 seed 均值与官方完全一致
- 每个 seed 的逐任务 final accuracy 与官方差值全部为 0
- Gate 0 的三个均值偏差条件和逐任务 ≤0.50pp 条件都以 0 偏差通过

这说明 B0-native runner 没有改变官方训练/评估路径。正式矩阵的 RESET 基线是可信的。

## 3. 三组对照的均值与标准差

以下均为 5 seed 的 mean ± sample sd（单位 pp）；F10 只作补充报告。

| Arm | A_last | A_inc | Forget F9 | Forget F10 |
|---|---:|---:|---:|---:|
| Official B0 | 52.066 ± 0.414 | 66.854 ± 0.306 | 16.431 ± 0.628 | 14.788 ± 0.565 |
| B0-RESET | 52.066 ± 0.414 | 66.854 ± 0.306 | 16.431 ± 0.628 | 14.788 ± 0.565 |
| B0-IUSM | 52.046 ± 0.343 | 66.912 ± 0.368 | 16.518 ± 0.644 | 14.866 ± 0.580 |
| **IUSM − RESET** | **−0.020** | **+0.058** | **+0.087** | **+0.078** |

RESET 与 Official B0 完全重合，所以 IUSM − RESET 和 IUSM − Official B0 的均值相同。

## 4. Gate 1：IUSM 相对 RESET 的配对结果

### 4.1 五 seed 逐项对照

| seed | RESET A_last | IUSM A_last | Δ A_last | RESET A_inc | IUSM A_inc | Δ A_inc | RESET F9 | IUSM F9 | Δ F9 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 52.1000 | 52.0900 | −0.0100 | 67.0900 | 67.2100 | +0.1200 | 16.6556 | 16.8000 | +0.1444 |
| 1 | 52.0200 | 52.0600 | +0.0400 | 66.4300 | 66.4000 | −0.0300 | 16.0111 | 15.9333 | −0.0778 |
| 2 | 51.5300 | 51.5800 | +0.0500 | 66.8700 | 66.9800 | +0.1100 | 17.0444 | 17.1111 | +0.0667 |
| 3 | 51.9900 | 51.9600 | −0.0300 | 67.1900 | 67.2800 | +0.0900 | 16.8889 | 17.0222 | +0.1333 |
| 4 | 52.6900 | 52.5400 | −0.1500 | 66.6900 | 66.6900 | 0.0000 | 15.5556 | 15.7222 | +0.1667 |

- 方向正确计数：A_last **2/5**；A_inc **3/5**（seed 4 为 0，不计正向）；F9 **1/5**
- 没有任何一个 seed 同时满足 A_last ↑、A_inc ↑、F9 ↓
- 最差 task-level final accuracy 均值 delta：**−0.20 pp**（task 1），未触发 −1.0pp 下限
- 最差单 seed 单 task delta：**−0.60 pp**，同样未触发 −1.0pp 下限

因此 Gate 1 失败的原因是三项主指标的方向和一致性，不是 task-level 破坏，也不是生命周期审计。

### 4.2 逐任务 final accuracy（5 seed 均值）

Official 与 RESET 逐任务完全相同；下表只对比 IUSM。

| task | Official = RESET | IUSM | IUSM − RESET |
|---|---:|---:|---:|
| 0 | 58.82 | 58.68 | −0.14 |
| 1 | 38.16 | 37.96 | −0.20 |
| 2 | 52.26 | 52.40 | +0.14 |
| 3 | 41.64 | 41.64 | 0.00 |
| 4 | 57.44 | 57.48 | +0.04 |
| 5 | 45.40 | 45.36 | −0.04 |
| 6 | 56.30 | 56.18 | −0.12 |
| 7 | 53.14 | 53.16 | +0.02 |
| 8 | 56.82 | 57.02 | +0.20 |
| 9 | 60.68 | 60.58 | −0.10 |

逐任务差值在 ±0.20pp 内，说明 IUSM 不是“显著破坏”，但同样不是“持续改善”。10 个 task 中 5 个为负、1 个为零、4 个为正，增益没有形成跨任务趋势。

## 5. Gate 2：IUSM 相对官方 B0

| 指标 | 要求 | 实际 | 结果 |
|---|---|---:|---|
| A_last | > 0 | −0.020 | FAIL |
| A_inc | > 0 | +0.058 | 通过单项 |
| Forget F9 | < 0 | +0.087 | FAIL |

F10 补充：IUSM 14.866 vs 官方 14.788，差 +0.078；没有补偿性收益。F10 不替代 F9，也没有混用不同预算。

**Gate 2 不通过。**

## 6. IUSM 生命周期与状态审计

5 个 IUSM run 全部通过：

- 每次 run：10 次 save（task 0–9），9 次 restore（task 1–9），1 次 `restore_skipped`（task 0，原因 `no_previous_state`）
- 每次保存/恢复：62 个 backbone 参数；optimizer 总参数 72、backbone 参数 62
- 参数名集合固定为 ResNet18 backbone 的 62 个参数；没有 classifier、adapter、distiller 或其他非 backbone 状态进入 state
- 9 次 restore 的 `state_checksum` 与对应 save 的 checksum 全部一致；`restored_checksum` 与 `state_checksum` 全部一致
- 每个 state 文件的 SHA256 与审计记录一致；每个 run 的 state 总量约 448.2MB
- 所有 save 的 `all_state_params_positive=true`
- RESET 的 IUSM audit 为空（0 events），确认没有隐式状态传递

审计明细：`verification/IUSM_LIFECYCLE.json`、`runs/*/iusm_audit.jsonl`、`runs/*/STATE_FILES.sha256`。

## 7. 科学结论

1. **B0 基线复现是干净的。** RESET 五 seed 与官方五 seed 字节级一致，说明正式矩阵不是“另一个训练器”的近似复现；Gate 0 的强通过使 IUSM 的因果比较有可信底座。
2. **B0-native IUSM 在 200ep 没有产生独立增益。** A_inc 的 +0.058pp 是唯一正向均值，但 A_last −0.020pp、F9 +0.087pp；三个主指标不一致，方向计数远低于 4/5。按 Brain 预先规定的 Gate 1，结论是 `NO-GO_200EP`。
3. **10ep smoke 的方向性信号没有复现。** 10ep 的三指标都略优于 RESET，但那个结果在 200ep 配对矩阵中消失。它应被视为短预算、单 seed 的噪声级信号，而不是机制证据。
4. **H6 没有被这次结果救回。** FSCCL-74 的 H6-IUSM 30ep/200ep 已经是否为定的 IUSM 增量；FSCCL-75 在官方 B0 本体上再次得到否证。H6 仍只能作为辅助参照，不是本轮的性能门槛。
5. **不进入门控、momentum 调参或损伤预测器。** 按 Brain 的预设规则，Gate 1 失败时应接受 B0-native IUSM 的因果结论，而不是用新机制去挽救一个未通过的假设。下一步若继续，应先回答“为什么跨任务 momentum 恢复在 B0 上不产生可重复收益”，再设计新的预注册干预；本轮不开展机制改造。

## 8. 证据文件

服务器：

- 正式 run root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl75/iusm_b0_200ep`
- 聚合：`/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl75_formal200ep_20261209/aggregate`
  - `RUN_MATRIX.csv`
  - `PAIRED_IUSM_VS_RESET.csv`
  - `PAIRED_RESET_VS_OFFICIAL.csv`
  - `PAIRED_IUSM_VS_OFFICIAL.csv`
  - `PER_TASK_FINAL.csv`
  - `PER_TASK_FINAL_BY_SEED.csv`
  - `SUMMARY.json`
  - `GATES.json`
  - `MATRIX_INTEGRITY.json`
  - `fig_metrics.png`、`fig_paired_delta.png`、`fig_per_task_final.png`、`fig_per_task_delta.png`、`fig_stability_plasticity.png`
- 独立核验：`.../analysis_fsccl75_formal200ep_20261209/verification`
  - `RUN_IDENTITY.csv`
  - `IUSM_LIFECYCLE.json`
  - `MATRIX_CHECK.json`
- 证据包：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev/FSCCL75_IUSM_B0_200EP_20261209`
  - `REPORT.md`
  - `GATE0_REPRO.json`：五个 seed 的 official/reset acc_tag SHA256 与 byte-identical 判定
  - `RUN_SUMMARY.csv`：10 个 run 的 arm/seed/GPU/commit/tree/config hash/acc_tag SHA/指标
  - `MANIFEST.sha256`：169 个文件，`sha256sum -c` 通过
- 代码/配置/环境：`.../analysis_fsccl75_formal200ep_20261209/code_audit`、`config`、`ENVIRONMENT.json`、`GPU_ASSIGNMENT.csv`、`LAUNCH_MANIFEST.txt`

每个正式 run 目录保留：

`run_record.json`、`requested_config.json`、`effective_config.json`、`config_hash.json`、`env.json`、`runtime_identity.json`、`summary.json`、原始 `acc_tag`、args、raw log、`iusm_audit.jsonl`，以及 `STATE_FILES.sha256`。IUSM state 文件本体（约 448MB/run）保留在服务器，不进入 Git；其 SHA256 清单在证据包中。

Git：

- 正式实现提交 `a22c77b2c7915e0619f66820247ee5028043d55d`
- 证据分支 `fsccl75-iusm-b0-20261209`
- 本轮结果证据提交见最终回执（在 `FSCCL75_IUSM_B0_200EP_20261209/` 下提交）
