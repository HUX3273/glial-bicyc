# H6-RPB v1 — 30ep 协议矩阵结果

## 0. 结论先行

H6-RPB v1 已完成 24/24 个 30ep/task run，独立 fail-closed 审计为 `ok=true`，12 个候选与 12 个同 commit H6 控制全部通过，0 error。

结果没有达到 Brain 设定的三指标门槛：

- 相对官方 B0，四个协议的 \(A_{last}\)、\(A_{inc}\) 全部更高，但 paper \(F_{last}\) 全部更差（+1.150 / +0.470 / +0.680 / +2.173 pp）。
- 相对同 commit H6，P0/P1/P2 的 \(A_{last}\) 仅高 +0.050～+0.080 pp、\(F_{last}\) 仅低 0.037～0.053 pp；差异小于 seed 间标准差，且逐 seed 方向不一致。
- P3 反而出现 \(A_{last}\) −0.030 pp、\(F_{last}\) +0.080 pp，T20 上没有复现 T10 的微弱正效应。

因此 H6-RPB v1 是“T10 上接近零的弱正效应、P3 上接近零的弱负效应”，不是跨协议泛化改进。**不晋级 200ep，不进入 autoresearch，不做参数搜索。**

## 1. 身份、环境与执行范围

| 项 | 值 |
|---|---|
| 分支 | `h6-generalization-rpb-v1` |
| HEAD | `03ec442496e31d315d1c0a63b3f239254c3bbb16` |
| 候选 profile | `H6_GENERALIZATION/profiles/h6_rpb_v1.json` |
| Profile SHA256 | `a6ce5d84cb55835769c79aba0b9bd17d08de504d41df2a6cea0215f479565788` |
| 官方 `src/approach/bicyc.py` | blob `b6b82e4308066d209fd40670d145b8052a4cec49`，与父提交逐字节一致 |
| 数据 | 官方 BiCyc CIFAR-100 train-val；train MD5 `16019d7e3df5f24257cddd939b257f8d`，test MD5 `f0ef6b0ae62326f3e7ffdfab6717acfc` |
| 训练预算 | 30ep/task，batch 256 |
| 协议 | P0 原始 T10、P1/P2 permutation T10、P3 canonical T20 |
| Seeds | 0 / 1 / 2 |
| GPU | 1 / 3 / 4 / 5；未使用 GPU 0、2 |
| 正式 root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_rpb_v1_20261211` |
| 预检 root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_rpb_v1_preflight` |

预检在 pinned `jittor_env` 中通过：

- `py_compile` 通过。
- `test_h6_projection_budget.py` 6/6。
- `test_h6_retention_schedule.py` 9/9。
- `test_h6_task_conditioned_projection.py` 6/6。
- `FSCCL76.test_stage2r_forgetting_audit` 33/33。
- 合计 54/54。
- P0–P3 的 H6 与 H6-RPB 非训练 dry-run 8/8，全部打印 `[FSCCL76] dry-run preflight OK`。
- 8 个 dry-run 的 `source_manifest.json` SHA 前缀一致 `10bdf1f3e8ff3da3…`，`official_source.json` digest 前缀一致 `495e53260e3c14d3…`。

正式矩阵 24/24 `COMPLETED`；`_orchestrator_status.json` 为 `done=true`、`fails=[]`；`/tmp/rpb_matrix_outer.log` 末尾为 `RPB_MATRIX_DONE`。

## 2. 主结果

论文口径：\(A_{last}\) 为 class-weighted final accuracy；\(A_{inc}\) 为 incremental cumulative class-weighted accuracy 的均值；\(F_{last}\) 为 paper-matched class-weighted forgetting，含最后任务零项。T10 的 \(F_{last}=F_{10}\)，T20 的 \(F_{last}=F_{20}\)。F9/F19 仅作 supplementary \(F_{old}\)，不能替代 paper \(F_{last}\)。

### 2.1 绝对均值（3 seeds）

| 协议 | 方法 | \(A_{last}\) | \(A_{inc}\) | \(F_{last}\) | \(F_{old}\) |
|---|---|---:|---:|---:|---:|
| P0 原始 T10 | H6 控制 | 36.477 | 46.520 | 10.043 | 11.159 |
| P0 原始 T10 | **H6-RPB** | **36.537 ± 0.075** | **46.527 ± 0.516** | **9.990 ± 0.444** | 11.100 |
| P0 原始 T10 | 官方 B0 | 33.460 | 42.300 | 8.840 | — |
| P1 置换 T10 | H6 控制 | 35.790 | 45.650 | 9.860 | 10.956 |
| P1 置换 T10 | **H6-RPB** | **35.840 ± 0.551** | **45.660 ± 0.114** | **9.820 ± 0.442** | 10.911 |
| P1 置换 T10 | 官方 B0 | 32.410 | 41.760 | 9.350 | — |
| P2 置换 T10 | H6 控制 | 33.890 | 44.777 | 10.887 | 12.096 |
| P2 置换 T10 | **H6-RPB** | **33.970 ± 1.057** | **44.820 ± 0.696** | **10.850 ± 0.372** | 12.056 |
| P2 置换 T10 | 官方 B0 | 30.850 | 41.020 | 10.170 | — |
| P3 canonical T20 | H6 控制 | 22.157 | 34.713 | 12.557 | 13.218 |
| P3 canonical T20 | **H6-RPB** | **22.127 ± 0.496** | **34.763 ± 0.894** | **12.637 ± 0.463** | 13.302 |
| P3 canonical T20 | 官方 B0 | 19.190 | 29.653 | 10.463 | — |

### 2.2 配对差

相对 H6（候选 − H6）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | \(F_{last}\) 改善 seeds |
|---|---:|---:|---:|---:|
| P0 | +0.060 | +0.007 | −0.053 | 2/3 |
| P1 | +0.050 | +0.010 | −0.040 | 2/3 |
| P2 | +0.080 | +0.043 | −0.037 | 1/3 |
| P3 | −0.030 | +0.050 | +0.080 | 1/3 |

相对官方 B0（候选 − B0）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | 三指标均值同时改善 |
|---|---:|---:|---:|---|
| P0 | +3.077 | +4.227 | **+1.150** | 否 |
| P1 | +3.430 | +3.900 | **+0.470** | 否 |
| P2 | +3.120 | +3.800 | **+0.680** | 否 |
| P3 | +2.937 | +5.110 | **+2.173** | 否 |

三个指标均以 3/3 seeds 方向一致地超过 B0 的只有 \(A_{last}\) 和 \(A_{inc}\)；\(F_{last}\) 在四个协议的 3/3 seeds 上都更差。`target_check` 的 `all_three_mean_better` 在四个协议上全部为 `false`，`seed_all_three=0`。

### 2.3 逐 seed 方向

候选 − H6，单位为 pp：

| 协议 | \(\Delta A_{last}\) s0 / s1 / s2 | \(\Delta A_{inc}\) s0 / s1 / s2 | \(\Delta F_{last}\) s0 / s1 / s2 |
|---|---|---|---|
| P0 | +0.26 / −0.02 / −0.06 | +0.10 / −0.05 / −0.03 | −0.16 / −0.03 / +0.03 |
| P1 | +0.17 / −0.09 / +0.07 | +0.01 / −0.01 / +0.03 | −0.16 / +0.08 / −0.04 |
| P2 | −0.02 / +0.09 / +0.17 | +0.01 / +0.10 / +0.02 | +0.03 / +0.01 / −0.15 |
| P3 | −0.15 / +0.10 / −0.04 | +0.03 / +0.01 / +0.11 | +0.18 / −0.09 / +0.15 |

这张表比均值表更能说明问题：T10 的正效应只有 1–2/3 seeds，P3 的 \(A_{last}\) 只有 1/3 seeds 为正、\(F_{last}\) 有 2/3 seeds 变差。所有差异都落在 seed 波动范围内，不能支持“RPB 稳定改善 H6”。

## 3. 逐任务表现

- P0/P1/P2 的 APG-active 区间为 task 6–9；P3 为 task 12–19。
- P0 的逐任务 final accuracy 差（候选 − H6）为：−0.03, +0.07, −0.13, +0.13, 0.00, +0.10, −0.03, **+0.43**, +0.17, −0.10。
- P1 为：−0.10, +0.03, +0.03, +0.07, +0.27, +0.10, −0.03, **+0.23**, −0.07, −0.03。
- P2 为：+0.13, +0.10, +0.03, **−0.40**, +0.17, +0.17, +0.17, −0.10, +0.30, +0.23。
- P3 为：−0.07, −0.07, −0.13, −0.07, −0.27, +0.33, +0.07, +0.07, −0.13, +0.20, −0.33, −0.07, +0.07, −0.07, 0.00, −0.13, 0.00, 0.00, +0.27, −0.27。

P0/P1 的较大正值出现在部分 APG-active task（P0 task 7 为 +0.43，P1 task 7 为 +0.23），但同一区间也有负值；P2 在 task 3 出现 −0.40 pp，P3 的 active 区间内没有随 rank 扩张出现单调增益。P3 的 active task 12–19 逐任务遗忘差为：0.00, +0.53, +0.13, +0.47, 0.00, +0.07, −0.07, 0.00；其中 4 个任务变差、1 个任务改善、3 个持平。扩大 rank 并没有在 T20 后半程形成稳定的旧类保护。

## 4. RPB 是否真正进入训练

审计读取每个 run 的 `audit/appr_policy/h6_projection_budget_schedule.json`，并核对 `projection_budget_runtime`。12/12 候选的 schedule 完整，APG-active rank、strength、SVD basis rank 和 trace 全部匹配冻结预期。

P0 seed 0 的实际调度：

| task | scheduled rank | strength | basis_rank | effective trace |
|---:|---:|---:|---:|---:|
| 6 | 16 | 0.5000 | 16 | 8.0 |
| 7 | 19 | 0.4211 | 19 | 8.0 |
| 8 | 21 | 0.3810 | 21 | 8.0 |
| 9 | 24 | 0.3333 | 24 | 8.0 |

P3 seed 0 的实际调度：

| task | rank | strength | basis_rank | effective trace |
|---:|---:|---:|---:|---:|
| 12 | 32 | 0.2500 | 32 | 8.0 |
| 13 | 35 | 0.2286 | 35 | 8.0 |
| 14 | 37 | 0.2162 | 37 | 8.0 |
| 15 | 40 | 0.2000 | 40 | 8.0 |
| 16 | 43 | 0.1860 | 43 | 8.0 |
| 17 | 45 | 0.1778 | 45 | 8.0 |
| 18 | 48 | 0.1667 | 48 | 8.0 |
| 19 | 51 | 0.1569 | 51 | 8.0 |

每个 active task 的 `basis_rank` 等于 scheduled rank，`λ_t × rank(Q_t) = 8.0`；在 `old_mix=0.75` 不变时，名义混合 trace 为 6.0。说明 RPB 公式真实进入训练，不是只写配置。

## 5. 控制与审计

- 12 个 H6 控制与 12 个 H6-RPB 候选全部 `COMPLETED`，审计 `ok=true`，`errors=[]`。
- P1/P2/P3 的 9 个 H6 控制与 Stage2 历史 H6（`ee9a32b2f103`）逐 seed 的 `A_last/A_inc/F_last/F_old` 差异均为 0.0（10 位小数），说明同一 commit 的 H6 基线路径没有被 RPB 代码影响。
- P0 的 3 个同 commit H6 控制为 `36.20/46.00/9.80`、`36.63/47.15/10.52`、`36.60/46.41/9.81`，与 RAS 轮 `0f12790` 的 P0 控制逐 seed 完全一致。
- 候选 `run_config_hash`：T10 为 `21425abb3b128bfc4dd24fca7933576f3c42f2b96d5f04c3d0174acc30b85efa`，P3 为 `2c73bdb2e1f7d0eb2006c4c505c3e866072801f84b6dfac89cd18333294edb57`。
- H6 控制 `run_config_hash`：T10 为 `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6`，P3 为 `db0016e23f461012e7fc254fb6bea3757a7a3b6afa27c01d2df7c0ca3fc095cd`。
- 官方 B0 复用已审计的 30ep 结果，未重训；P0 B0 来自 `runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{0,1,2}`，P1/P2/P3 B0 来自 `runs_fsccl76/stage2_validation30_20261210`。

## 6. 裁决

H6-RPB v1 的数学性质得到工程验证：按 old/new 比例扩张 rank、同时把每方向强度降到 `8/k`，确实执行了，且总 trace 保持 8.0。但性能结果只支持一个很弱的结论：

- 在 T10 上，RPB 对 H6 有约 +0.05～+0.08 pp 的 \(A_{last}\) 和约 −0.04～−0.05 pp 的 \(F_{last}\)，方向与假设一致，但幅度小于 seed 噪声，且只有 1–2/3 seeds 同向。
- 在 P3/T20 上，RPB 的 \(A_{last}\) 下降 0.03 pp，\(F_{last}\) 上升 0.08 pp；扩大 rank 没有解决 T20 的遗忘。
- 相对官方 B0，四个协议仍是“准确率更高、paper \(F_{last}\) 更差”。三指标同时改善的目标没有成立。

因此：

1. 不将 H6-RPB v1 晋级 200ep。
2. 不启动 20 轮 autoresearch。
3. 不扩展其他数据集，不做 RPB 参数搜索。
4. 若继续 H6 内部改造，需要解释 P3 的反向结果，并重新审视“保持 trace、扩大 rank”这一假设；不能把本轮 T10 的微弱均值差当作泛化证据。

## 7. 交付物

- `RESULTS_H6_RPB_V1.md`（本文件）
- `PREFLIGHT_H6_RPB_V1.md`
- `aggregate.json`：候选/控制均值、paired vs H6/B0、逐任务差、schedule
- `audit_rpb_20261211.json`：fail-closed 审计，12 candidate + 12 control，`ok=true`，0 error
- `runs.csv`：24 个同 commit run + 12 个 B0 reference
- `SHA256SUMS`

未执行：200ep、autoresearch、其他数据集、参数搜索、RAS/TCR 同时启用、官方 BiCyc 修改。
