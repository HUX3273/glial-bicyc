# H6-EAPG v1 — 30ep 协议矩阵结果

## 0. 结论先行

H6-EAPG v1 已完成 24/24 个 30ep/task run，独立 fail-closed 审计为 `ok=true`，12 个候选与 12 个同 commit H6 控制全部通过，0 error。

按协议计，均值三指标同时改善的有 **0/4**（无）；逐 seed 三项同时改善的有 **0/4**（无）。

结果没有达到 Brain 设定的三指标门槛：相对官方 B0，H6-EAPG 的 paper \(F_{last}\) 并未在四个协议上同时低于 B0，或准确率优势未能同时保住。提前启用 APG 路由确实改变了训练路径，但没有把 H6 的“准确率更高、paper \(F_{last}\) 更差”转成三项同时改善。

**机制上，EAPG 已真实进入训练。** 12/12 候选的 task 0 没有 APG 主动路由；P0 seed 0 的 task 1–9 均出现主动路由（每任务 510 次），P3 seed 0 的 task 1–19 均出现主动路由（每任务 240 次）。task 0 的 `active_route_calls=0`，说明提前边界没有污染首个任务。

## 1. 身份、环境与执行范围

| 项 | 值 |
|---|---|
| 分支 | `h6-generalization-eapg-v1` |
| HEAD | `f20bdb34ef834051bf74d0a482c91803f1c705f9` |
| 候选 profile | `H6_GENERALIZATION/profiles/h6_eapg_v1.json` |
| Profile SHA256 | `9a0a3e597046c539b7daab992a08abc75d5683e02a7158182483c86f95b4e5f4` |
| Class-order SHA P0/P3 | `997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e` |
| Class-order SHA P1 | `f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4` |
| Class-order SHA P2 | `3fa848d6b7d4fa05ae03031b5cc3e64f69734af92f5c5090f8b5940c582d7297` |
| 官方 `src/approach/bicyc.py` | blob `b6b82e4308066d209fd40670d145b8052a4cec49` |
| 数据 | 官方 BiCyc CIFAR-100 train-val；train MD5 `16019d7e3df5f24257cddd939b257f8d`，test MD5 `f0ef6b0ae62326f3e7ffdfab6717acfc` |
| 训练预算 | 30ep/task，batch 256 |
| 协议 | P0 canonical T10、P1/P2 permutation T10、P3 canonical T20 |
| Seeds | 0 / 1 / 2 |
| GPU | 1 / 3 / 4 / 5；未使用 GPU 0、2 |
| 正式 root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_eapg_v1_20261211` |
| 预检 root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_eapg_v1_preflight` |

## 2. 预检与执行

pinned `jittor_env` 预检通过：

- `py_compile` 通过；EAPG 4/4、EWK 5/5、RAS 9/9、RPB 6/6、TCR 6/6、Stage2R 33/33，合计 **63/63**。
- P0–P3 的 H6 与 H6-EAPG 非训练 dry-run **8/8**，全部打印 `[FSCCL76] dry-run preflight OK`。
- 8 个 dry-run 的 `source_manifest.json` SHA256 全部一致：`fde685a4c02bd9aa08213e2a8aef2bb874d9bcbfef47764924b627a12c282226`。
- 8 个 `official_source.json` 结构摘要全部一致：`595acb287dbad59828d363fdd0c7b40aab2b90e6f39c75dd13cbe4a51dc4cab4`；无 `ok=false`。
- H6 控制 run hash：T10 `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6`；P3 `db0016e23f461012e7fc254fb6bea3757a7a3b6afa27c01d2df7c0ca3fc095cd`。
- EAPG 候选 run hash：T10 `91d715f5b15aff959ecc414ff633606e013c9f0e0cc9d2500ba9daabf7459b3a`；P3 `ffa8ed63ec7f1e009b9d294859b0ccbc3662a657eef77960b8a86c56b77b8594`。
- H6 base config hash：`2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`；PHASE20 hash：`a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4`。

预检记录：`PREFLIGHT_H6_EAPG_V1.md`。正式矩阵 24/24 `COMPLETED`，`_orchestrator_status.json` `done=true`、`fails=[]`。

## 3. 主结果

论文口径：\(A_{last}\) 为 class-weighted final accuracy；\(A_{inc}\) 为 incremental cumulative class-weighted accuracy 的均值；\(F_{last}\) 为 paper-matched class-weighted forgetting，含最后任务零项。T10 的 \(F_{last}=F_{10}\)，T20 的 \(F_{last}=F_{20}\)。F9/F19 仅作 supplementary \(F_{old}\)，不能替代 paper \(F_{last}\)。

### 3.1 绝对均值（3 seeds）

| 协议 | 方法 | \(A_{last}\) | \(A_{inc}\) | paper \(F_{last}\) | \(F_{old}\)（F9/F19） |
|---|---|---:|---:|---:|---:|
| P0 | H6 控制 | 36.477 ± 0.240 | 46.520 ± 0.583 | 10.043 ± 0.413 | 11.159 |
| P0 | **H6-EAPG** | **36.320 ± 0.229** | **46.020 ± 0.483** | **9.700 ± 0.320** | 10.778 |
| P0 | 官方 B0 | 33.460 ± 0.435 | 42.300 ± 0.620 | 8.840 ± 0.288 | 9.822 |
| P1 | H6 控制 | 35.790 ± 0.650 | 45.650 ± 0.118 | 9.860 ± 0.538 | 10.956 |
| P1 | **H6-EAPG** | **35.703 ± 0.540** | **45.110 ± 0.217** | **9.407 ± 0.324** | 10.452 |
| P1 | 官方 B0 | 32.410 ± 0.626 | 41.760 ± 0.261 | 9.350 ± 0.370 | 10.389 |
| P2 | H6 控制 | 33.890 ± 0.971 | 44.777 ± 0.673 | 10.887 ± 0.345 | 12.096 |
| P2 | **H6-EAPG** | **33.753 ± 0.773** | **44.193 ± 0.665** | **10.440 ± 0.254** | 11.600 |
| P2 | 官方 B0 | 30.850 ± 1.009 | 41.020 ± 0.415 | 10.170 ± 0.650 | 11.300 |
| P3 | H6 控制 | 22.157 ± 0.569 | 34.713 ± 0.917 | 12.557 ± 0.358 | 13.218 |
| P3 | **H6-EAPG** | **22.067 ± 0.398** | **34.230 ± 0.806** | **12.163 ± 0.408** | 12.804 |
| P3 | 官方 B0 | 19.190 ± 0.351 | 29.653 ± 0.821 | 10.463 ± 0.588 | 11.014 |

### 3.2 配对差

相对官方 B0（候选 − B0）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | 三指标均值同时改善 | 逐 seed 三项同时改善 |
|---|---:|---:|---:|---|---:|
| P0 | +2.860 | +3.720 | +0.860 | 否 | 0/3 |
| P1 | +3.293 | +3.350 | +0.057 | 否 | 1/3 |
| P2 | +2.903 | +3.173 | +0.270 | 否 | 1/3 |
| P3 | +2.877 | +4.577 | +1.700 | 否 | 0/3 |

相对同 commit H6（候选 − H6）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | \(F_{last}\) 改善 seeds |
|---|---:|---:|---:|---:|
| P0 | -0.157 | -0.500 | -0.343 | 3/3 |
| P1 | -0.087 | -0.540 | -0.453 | 3/3 |
| P2 | -0.137 | -0.583 | -0.447 | 3/3 |
| P3 | -0.090 | -0.483 | -0.393 | 3/3 |

### 3.3 逐 seed 方向（候选 − H6）

| 协议 | \(\Delta A_{last}\) s0 / s1 / s2 | \(\Delta A_{inc}\) s0 / s1 / s2 | \(\Delta F_{last}\) s0 / s1 / s2 |
|---|---|---|---|
| P0 | -0.14 / -0.22 / -0.11 | -0.49 / -0.68 / -0.33 | -0.35 / -0.46 / -0.22 |
| P1 | +0.04 / -0.17 / -0.13 | -0.66 / -0.51 / -0.45 | -0.70 / -0.34 / -0.32 |
| P2 | +0.11 / -0.15 / -0.37 | -0.58 / -0.55 / -0.62 | -0.69 / -0.40 / -0.25 |
| P3 | -0.28 / -0.04 / +0.05 | -0.64 / -0.31 / -0.50 | -0.36 / -0.27 / -0.55 |

## 4. 逐任务表现与 task 0

任务 0 的最终准确率（3 seed 均值，单位 pp）：

| 协议 | EAPG | H6 | B0 | EAPG−B0 | EAPG−H6 |
|---|---:|---:|---:|---:|---:|
| P0 | 44.00 | 44.03 | 52.30 | -8.30 | -0.03 |
| P1 | 36.70 | 36.23 | 45.37 | -8.67 | +0.47 |
| P2 | 29.07 | 28.77 | 35.33 | -6.27 | +0.30 |
| P3 | 35.73 | 34.47 | 48.53 | -12.80 | +1.27 |

task 0–5 的 final accuracy 配对差（候选 − 参照，pp）：

| 协议 | vs B0：task 0–5 | vs H6：task 0–5 |
|---|---|---|
| P0 | -8.30 / -0.53 / +2.17 / +5.23 / +1.43 / +4.60 | -0.03 / -0.20 / -0.77 / -0.57 / +0.40 / -0.53 |
| P1 | -8.67 / +1.10 / +2.03 / +3.10 / +4.77 / +6.93 | +0.47 / -0.37 / +0.67 / -0.50 / -0.57 / -0.13 |
| P2 | -6.27 / -0.87 / +2.43 / +2.73 / +5.00 / +4.13 | +0.30 / +0.23 / -0.03 / -0.87 / -0.33 / -0.20 |
| P3 | -12.80 / -4.47 / -0.47 / -1.20 / +0.87 / -2.53 | +1.27 / +0.07 / -0.13 / +0.13 / +0.40 / -0.13 |

task 0–5 的 forgetting 配对差（候选 − 参照，pp；负值表示遗忘更少）：

| 协议 | vs B0：task 0–5 | vs H6：task 0–5 |
|---|---|---|
| P0 | +8.30 / +3.30 / -0.70 / -4.33 / -1.07 / +2.03 | +0.03 / -0.73 / -0.03 / -0.33 / -0.70 / +0.27 |
| P1 | +8.67 / +0.33 / -0.80 / -2.93 / -5.43 / +0.87 | -0.47 / -0.27 / -1.77 / -0.90 / +0.03 / -0.47 |
| P2 | +6.27 / +2.47 / -1.40 / -3.40 / -4.90 / +1.63 | -0.30 / -0.77 / -1.30 / -0.77 / -0.23 / -0.53 |
| P3 | +12.80 / +5.73 / +1.13 / +0.73 / -1.00 / +3.40 | -1.27 / -0.07 / -0.53 / -1.20 / -1.20 / -0.13 |

## 5. EAPG 是否真正提前路由

审计读取每个候选 run 的 `audit/early_apg_runtime.json` 和 `summary.json` 的 `early_apg_runtime`，并核对 `actual_attrs`。12/12 候选的 `effective_apg_start_task=1`；task 0 的 `active_route_calls=0`；task 1 到 T−1 的每个任务都有正的主动路由计数。

| 协议 | 基座 APG start | 有效 APG start | 主动路由任务 | seed 0 task 0 active |
|---|---:|---:|---|---:|
| P0 | 6 | 1 | 1–9 | 0 |
| P1 | 6 | 1 | 1–9 | 0 |
| P2 | 6 | 1 | 1–9 | 0 |
| P3 | 12 | 1 | 1–19 | 0 |

P0 seed 0 的逐任务主动路由计数：

| task | route_calls | active_route_calls |
|---:|---:|---:|
| 0 | 2100 | 0 |
| 1 | 510 | 510 |
| 2 | 510 | 510 |
| 3 | 510 | 510 |
| 4 | 510 | 510 |
| 5 | 510 | 510 |
| 6 | 510 | 510 |
| 7 | 510 | 510 |
| 8 | 510 | 510 |
| 9 | 510 | 510 |

P3 seed 0 的边界任务主动路由计数：

| task | route_calls | active_route_calls |
|---:|---:|---:|
| 0 | 1050 | 0 |
| 1 | 240 | 240 |
| 2 | 240 | 240 |
| 9 | 240 | 240 |
| 10 | 240 | 240 |
| 18 | 240 | 240 |
| 19 | 240 | 240 |

所有候选的 `early_apg_runtime.passed=true`；APG operator、old-projector rank/strength、mix、blend、beta、refresh、top-k、LEBT 系数与所有 task scale 均保持冻结值；`h6_retention_schedule=off`、`h6_projection_budget_schedule=off`、`h6_early_kd_schedule=off`、`task_proj=0`，RAS/RPB/EWK/TCR 均未同时启用。

## 6. 控制、审计与身份

- 24/24 个正式 run `COMPLETED`；fail-closed 审计 `ok=true`，12 candidate + 12 control，`errors=0`。
- 12 个 H6 控制与 12 个 EAPG 候选均来自同一 commit `f20bdb34ef834051bf74d0a482c91803f1c705f9`；控制组 `candidate_env={}`，候选恰好包含一个 approved key `GLIA_H6_EARLY_APG_START_TASK=1`。
- 所有 run 的 CIFAR-100 train/test MD5 与冻结值一致；source manifest、official source digest、profile SHA 与 H6 base hash 均通过。
- 官方 B0 复用已审计的 30ep 结果，未重训；P0 来自官方 B0 30ep，P1/P2/P3 来自 `runs_fsccl76/stage2_validation30_20261210`。

## 7. 裁决

H6-EAPG v1 是 mechanism-active、但 performance-insufficient 的候选。提前 APG 路由确实改变了塑料/CE 特征梯度，但没有把 H6 相对 B0 的保持缺口转化为三指标同时改善。

因此：

1. 不将 H6-EAPG v1 晋级 200ep。
2. 不启动 20 轮 autoresearch 或参数搜索。
3. 不扩展其他数据集。
4. 不把“EAPG 改变了路由”误写成“EAPG 优于官方 B0”。

## 8. 交付物

- `RESULTS_H6_EAPG_V1.md`（本文件）
- `PREFLIGHT_H6_EAPG_V1.md`
- `aggregate.json`：候选/控制均值、paired vs H6/B0、逐任务差、APG route 调度
- `audit_eapg_20261211.json`：fail-closed 审计，12 candidate + 12 control
- `runs.csv`：24 个同 commit run + 12 个 B0 reference
- `SHA256SUMS`

未执行：200ep、autoresearch、其他数据集、参数搜索、RAS/RPB/EWK/TCR 同时启用、官方 BiCyc 修改。
