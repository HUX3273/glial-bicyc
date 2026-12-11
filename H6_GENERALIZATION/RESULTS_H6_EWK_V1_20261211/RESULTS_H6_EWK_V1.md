# H6-EWK v1 — 30ep 协议矩阵结果

## 0. 结论先行

H6-EWK v1 已完成 24/24 个 30ep/task run，独立 fail-closed 审计为 `ok=true`，12 个候选与 12 个同 commit H6 控制全部通过，0 error。

结果没有达到 Brain 设定的三指标门槛：相对官方 B0，四个协议的 paper \(F_{last}\) 全部仍然更高（+0.680 / +0.290 / +0.430 / +1.913 pp）；\(A_{last}\)、\(A_{inc}\) 虽然仍高于 B0，但“准确率更高、paper \(F_{last}\) 更差”的模式没有被翻转。

相对同 commit H6，EWK 把 paper \(F_{last}\) 降低了 0.180–0.523 pp，但代价是 \(A_{last}\) 下降 0.563–0.827 pp、\(A_{inc}\) 下降 0.743–1.350 pp。更关键的是，task 0 的最终准确率相对 H6 仅为 +0.13 / −0.07 / +0.10 / −0.67 pp（P0/P1/P2/P3），早期任务保持缺口基本原样保留；EWK 没有验证“增强 task 1–4/1–9 的旧教师蒸馏即可修复 task 0”这一因果假设。

**机制上，EWK 已真实进入训练。** 每个候选 run 的 task 1–4（P3 为 1–9）实际使用 effective \(\lambda_{bi}=5.0\)，task 0 和 LEBT 边界之后恢复 H6 的 2.95；scheduled scale 与 runtime scale 逐任务一致，调度文件 `complete=true`。

## 1. 身份、环境与执行范围

| 项 | 值 |
|---|---|
| 分支 | `h6-generalization-ear-v1` |
| HEAD | `3307130775ad7b0309cc569c667485cdb33874f3` |
| 候选 profile | `H6_GENERALIZATION/profiles/h6_ewk_v1.json` |
| Profile SHA256 | `713e6c36c79d7a2a8363767219d80c495001436db27e78e2ce5aae83b3bdd451` |
| 官方 `src/approach/bicyc.py` | blob `b6b82e4308066d209fd40670d145b8052a4cec49` |
| 数据 | 官方 BiCyc CIFAR-100 train-val；train MD5 `16019d7e3df5f24257cddd939b257f8d`，test MD5 `f0ef6b0ae62326f3e7ffdfab6717acfc` |
| 训练预算 | 30ep/task，batch 256 |
| 协议 | P0 canonical T10、P1/P2 permutation T10、P3 canonical T20 |
| Seeds | 0 / 1 / 2 |
| GPU | 1 / 3 / 4 / 5；未使用 GPU 0、2 |
| 正式 root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ewk_v1_20261211` |
| 预检 root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ewk_v1_preflight` |

## 2. 预检与执行

pinned `jittor_env` 预检通过：

- `py_compile` 通过；EWK 5/5、RAS 9/9、RPB 6/6、TCR 6/6、Stage2R 33/33，合计 **59/59**。
- P0–P3 的 H6 与 H6-EWK 非训练 dry-run **8/8**，全部打印 `[FSCCL76] dry-run preflight OK`。
- 8 个 dry-run 的 `source_manifest.json` SHA256 全部一致：`a0ca3be6c32b6a9701adf764e50a6cba5a2b259fc9b6d012395b77a554c6c1d9`。
- 8 个 `official_source.json` 结构摘要全部一致：`5675241aa39bc25e22af7f924eb1a01f4c6da0dfceafa93280839987016c0341`；无 `ok=false`。
- H6 控制 run hash：T10 `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6`；P3 `db0016e23f461012e7fc254fb6bea3757a7a3b6afa27c01d2df7c0ca3fc095cd`。
- EWK 候选 run hash：T10 `b0d71fbf206a463d8748af1cf576fdf650f70fb4d8ba5893617f468ee1344c08`；P3 `cbad9323e1360fd29b5dcc450182d5bf6cacfe3569178ecb6444a864a86955d8`。
- H6 base config hash：`2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`。

预检记录：`PREFLIGHT_H6_EWK_V1.md`。正式矩阵 24/24 `COMPLETED`，`_orchestrator_status.json` `done=true`、`fails=[]`。

## 3. 主结果

论文口径：\(A_{last}\) 为 class-weighted final accuracy；\(A_{inc}\) 为 incremental cumulative class-weighted accuracy 的均值；\(F_{last}\) 为 paper-matched class-weighted forgetting，含最后任务零项。T10 的 \(F_{last}=F_{10}\)，T20 的 \(F_{last}=F_{20}\)。F9/F19 仅作 supplementary \(F_{old}\)，不能替代 paper \(F_{last}\)。

### 3.1 绝对均值（3 seeds）

| 协议 | 方法 | \(A_{last}\) | \(A_{inc}\) | paper \(F_{last}\) | \(F_{old}\)（F9/F19） |
|---|---|---:|---:|---:|---:|
| P0 | H6 控制 | 36.477 ± 0.240 | 46.520 ± 0.583 | 10.043 ± 0.413 | 11.159 |
| P0 | **H6-EWK** | **35.650 ± 0.290** | **45.170 ± 0.390** | **9.520 ± 0.306** | 10.578 |
| P0 | 官方 B0 | 33.460 ± 0.435 | 42.300 ± 0.620 | 8.840 ± 0.288 | 9.822 |
| P1 | H6 控制 | 35.790 ± 0.650 | 45.650 ± 0.118 | 9.860 ± 0.538 | 10.956 |
| P1 | **H6-EWK** | **35.137 ± 0.441** | **44.777 ± 0.195** | **9.640 ± 0.274** | 10.711 |
| P1 | 官方 B0 | 32.410 ± 0.626 | 41.760 ± 0.261 | 9.350 ± 0.370 | 10.389 |
| P2 | H6 控制 | 33.890 ± 0.971 | 44.777 ± 0.673 | 10.887 ± 0.345 | 12.096 |
| P2 | **H6-EWK** | **33.180 ± 0.866** | **43.780 ± 0.871** | **10.600 ± 0.030** | 11.778 |
| P2 | 官方 B0 | 30.850 ± 1.009 | 41.020 ± 0.415 | 10.170 ± 0.650 | 11.300 |
| P3 | H6 控制 | 22.157 ± 0.569 | 34.713 ± 0.917 | 12.557 ± 0.358 | 13.218 |
| P3 | **H6-EWK** | **21.593 ± 0.373** | **33.970 ± 0.810** | **12.377 ± 0.465** | 13.028 |
| P3 | 官方 B0 | 19.190 ± 0.351 | 29.653 ± 0.821 | 10.463 ± 0.588 | 11.014 |

### 3.2 配对差

相对官方 B0（候选 − B0）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | 三指标均值同时改善 | 逐 seed 三项同时改善 |
|---|---:|---:|---:|---|---:|
| P0 | +2.190 | +2.870 | +0.680 | 否 | 0/3 |
| P1 | +2.727 | +3.017 | +0.290 | 否 | 0/3 |
| P2 | +2.330 | +2.760 | +0.430 | 否 | 1/3 |
| P3 | +2.403 | +4.317 | +1.913 | 否 | 0/3 |

相对同 commit H6（候选 − H6）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | \(F_{last}\) 改善 seeds |
|---|---:|---:|---:|---:|
| P0 | -0.827 | -1.350 | -0.523 | 3/3 |
| P1 | -0.653 | -0.873 | -0.220 | 2/3 |
| P2 | -0.710 | -0.997 | -0.287 | 2/3 |
| P3 | -0.563 | -0.743 | -0.180 | 2/3 |

### 3.3 逐 seed 方向（候选 − H6）

| 协议 | \(\Delta A_{last}\) s0 / s1 / s2 | \(\Delta A_{inc}\) s0 / s1 / s2 | \(\Delta F_{last}\) s0 / s1 / s2 |
|---|---|---|---|
| P0 | -0.84 / -0.98 / -0.66 | -1.25 / -1.63 / -1.17 | -0.41 / -0.65 / -0.51 |
| P1 | -0.41 / -0.82 / -0.73 | -0.94 / -0.97 / -0.71 | -0.53 / -0.15 / +0.02 |
| P2 | -0.58 / -0.95 / -0.60 | -1.22 / -0.93 / -0.84 | -0.64 / +0.02 / -0.24 |
| P3 | -0.78 / -0.51 / -0.40 | -0.99 / -0.34 / -0.90 | -0.21 / +0.17 / -0.50 |

## 4. 逐任务表现与早期窗口

任务 0 的最终准确率（3 seed 均值，单位 pp）：

| 协议 | EWK | H6 | B0 | EWK−B0 | EWK−H6 |
|---|---:|---:|---:|---:|---:|
| P0 | 44.17 | 44.03 | 52.30 | -8.13 | +0.13 |
| P1 | 36.17 | 36.23 | 45.37 | -9.20 | -0.07 |
| P2 | 28.87 | 28.77 | 35.33 | -6.47 | +0.10 |
| P3 | 33.80 | 34.47 | 48.53 | -14.73 | -0.67 |

task 0–5 的 final accuracy 配对差（候选 − 参照，pp）：

| 协议 | vs B0：task 0–5 | vs H6：task 0–5 |
|---|---|---|
| P0 | -8.13 / -1.20 / +1.47 / +4.00 / +0.70 / +4.20 | +0.13 / -0.87 / -1.47 / -1.80 / -0.33 / -0.93 |
| P1 | -9.20 / -0.33 / +1.33 / +2.03 / +4.67 / +6.17 | -0.07 / -1.80 / -0.03 / -1.57 / -0.67 / -0.90 |
| P2 | -6.47 / -2.07 / +1.10 / +1.90 / +4.43 / +4.33 | +0.10 / -0.97 / -1.37 / -1.70 / -0.90 / +0.00 |
| P3 | -14.73 / -4.13 / +0.13 / -1.73 / -0.27 / -1.93 | -0.67 / +0.40 / +0.47 / -0.40 / -0.73 / +0.47 |

task 0–5 的 forgetting 配对差（候选 − 参照，pp；负值表示遗忘更少）：

| 协议 | vs B0：task 0–5 | vs H6：task 0–5 |
|---|---|---|
| P0 | +8.13 / +1.20 / -1.47 / -4.00 / -0.70 / +1.63 | -0.13 / -2.83 / -0.80 / +0.00 / -0.33 / -0.13 |
| P1 | +9.20 / +0.33 / -1.33 / -2.03 / -4.67 / +1.70 | +0.07 / -0.27 / -2.30 / +0.00 / +0.80 / +0.37 |
| P2 | +6.47 / +2.07 / -1.10 / -1.90 / -4.43 / +1.40 | -0.10 / -1.17 / -1.00 / +0.73 / +0.23 / -0.77 |
| P3 | +14.73 / +4.13 / -0.13 / +1.73 / +0.27 / +1.93 | +0.67 / -1.67 / -1.80 / -0.20 / +0.07 / -1.60 |

## 5. EWK 是否真正进入训练

审计读取每个候选 run 的 `audit/appr_policy/h6_early_kd_schedule.json` 和 `summary.json` 的 `early_kd_runtime`，并核对 `actual_attrs`。12/12 候选的 task 0 scale 严格为 1.0；task 1–LEBT_START−1 的 scale 为 `1.6949152542`、effective \(\lambda_{bi}=5.0\)；LEBT_START 及以后恢复 scale 1.0、effective \(\lambda_{bi}=2.95\)。

| 协议 | 活跃任务 | 窗口内 scale | 窗口内 effective λ | task 0 | LEBT 边界后 |
|---|---:|---:|---:|---:|---:|
| P0 T10 | 1–4 | 1.6949152542 | 5.0 | 1.0 / 2.95 | 1.0 / 2.95 |
| P1 T10 | 1–4 | 1.6949152542 | 5.0 | 1.0 / 2.95 | 1.0 / 2.95 |
| P2 T10 | 1–4 | 1.6949152542 | 5.0 | 1.0 / 2.95 | 1.0 / 2.95 |
| P3 T20 | 1–9 | 1.6949152542 | 5.0 | 1.0 / 2.95 | 1.0 / 2.95 |

P0 seed 0 的实际调度：

| task | scale | effective λ |
|---:|---:|---:|
| 0 | 1.000000 | 2.9500 |
| 1 | 1.694915 | 5.0000 |
| 2 | 1.694915 | 5.0000 |
| 3 | 1.694915 | 5.0000 |
| 4 | 1.694915 | 5.0000 |
| 5 | 1.000000 | 2.9500 |
| 6 | 1.000000 | 2.9500 |
| 7 | 1.000000 | 2.9500 |
| 8 | 1.000000 | 2.9500 |
| 9 | 1.000000 | 2.9500 |

P3 seed 0 的实际调度（仅列窗口边界）：

| task | scale | effective λ |
|---:|---:|---:|
| 0 | 1.000000 | 2.9500 |
| 1 | 1.694915 | 5.0000 |
| 8 | 1.694915 | 5.0000 |
| 9 | 1.694915 | 5.0000 |
| 10 | 1.000000 | 2.9500 |
| 19 | 1.000000 | 2.9500 |

所有候选的 `early_kd_runtime.passed=true`、`complete=true`；`h6_retention_schedule=off`、`h6_projection_budget_schedule=off`、`task_proj=0`，RAS/RPB/TCR 均未同时启用。

## 6. 控制、审计与身份

- 24/24 个正式 run `COMPLETED`；fail-closed 审计 `ok=true`，12 candidate + 12 control，`errors=0`。
- 12 个 H6 控制与 12 个 EWK 候选均来自同一 commit `3307130775ad7b0309cc569c667485cdb33874f3`；控制组 `candidate_env={}`，候选恰好包含两个 approved EWK keys。
- 所有 run 的 CIFAR-100 train/test MD5 与冻结值一致；source manifest、official source digest、profile SHA 与 H6 base hash 均通过。
- 官方 B0 复用已审计的 30ep 结果，未重训；P0 来自官方 B0 30ep，P1/P2/P3 来自 `runs_fsccl76/stage2_validation30_20261210`。

## 7. 裁决

H6-EWK v1 是 mechanism-active、但 performance-insufficient 的候选。早期窗口增强确实改变了有效 \(\lambda_{bi}\)，并把相对 H6 的 paper \(F_{last}\) 降低了 0.180–0.523 pp；但它同时损失了 0.563–0.827 pp 的 \(A_{last}\)，且四个协议的 paper \(F_{last}\) 仍全部高于 B0。三指标门槛在四个协议上全部不成立。

task 0 的结果进一步否定了本轮的因果假设：EWK 对 task 0 最终准确率相对 H6 的变化只有 +0.13 / −0.07 / +0.10 / −0.67 pp，EWK−B0 的 task 0 缺口仍为 −8.13 / −9.20 / −6.47 / −14.73 pp。增强 task 1–4（P3 为 1–9）的双向蒸馏没有转化为最早任务的保持。

因此：

1. 不将 H6-EWK v1 晋级 200ep。
2. 不启动 20 轮 autoresearch 或参数搜索。
3. 不扩展其他数据集。
4. 不把“EWK 降低了相对 H6 的遗忘”误写成“EWK 优于官方 B0”。

## 8. 交付物

- `RESULTS_H6_EWK_V1.md`（本文件）
- `PREFLIGHT_H6_EWK_V1.md`
- `aggregate.json`：候选/控制均值、paired vs H6/B0、逐任务差、schedule
- `audit_ewk_20261211.json`：fail-closed 审计，12 candidate + 12 control
- `runs.csv`：24 个同 commit run + 12 个 B0 reference
- `SHA256SUMS`

未执行：200ep、autoresearch、其他数据集、参数搜索、RAS/RPB/TCR 同时启用、官方 BiCyc 修改。
