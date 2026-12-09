# FSCCL-74 Stage 3 · IUSM 200ep 全预算配对验证

**Gate A（H6_eff/IUSM 整体 vs 官方 BiCyC B0）：`BENCHMARK_ADVANTAGE`**  
**Gate B（IUSM vs 同 seed H6-RESET 的独立增量）：`NO-GO_200EP`**  
**范围：** CIFAR-100 B0-Inc10，strict exemplar-free，10 tasks × 200 epochs，seeds 0/1/2，official `acc_tag`；6 个正式 run。  
**原则：** Gate A 是整套配置的观测性 benchmark 判断；Gate B 是 IUSM 的配对机制判断。两者互不覆盖，也不把整体优势归因于 IUSM。

## 1. 两个 Gate 的结论

| 裁决对象 | 结果 | 解释 |
|---|---|---|
| H6_eff/IUSM 整体相对官方 B0 | `BENCHMARK_ADVANTAGE` | 三 seed 候选 vs 官方五 seed 归档；`strict_same_hyperparameters=false` |
| IUSM 相对 H6-RESET | `NO-GO_200EP` | 同 seed/同 commit/同配置族配对；只检验 62 个 backbone momentum buffer 的增量 |
| H6_eff 长期配置 | `PENDING_BRAIN_DECISION` | 本报告只给出 200ep 的两条独立结论，不把 Gate A 正结果改写成 IUSM 机制 PASS |

## 2. 三套参考与六 run 汇总

| Arm | A_last ↑ | A_inc ↑ | Forget ↓ | cur9 ↑ |
|---|---:|---:|---:|---:|
| Official BiCyC B0 200ep（5 seeds） | 52.066 | 66.854 | 16.431 | 60.680 |
| Official B0（seeds 0/1/2 子集） | 51.883 | 66.797 | 16.570 | 60.300 |
| Historical H6 200ep（3 seeds） | 53.307 | 67.987 | 16.311 | 63.800 |
| H6-RESET（3 seeds） | 53.317 | 67.593 | 15.863 | 59.067 |
| H6-IUSM（3 seeds） | 53.423 | 67.593 | 15.744 | 59.267 |

### 2.1 Gate A 差值

| 指标 | IUSM − Official5 | RESET − Official5 | IUSM − Historical H6 | RESET − Historical H6 |
|---|---:|---:|---:|---:|
| A_last | 1.357 | 1.251 | 0.117 | 0.010 |
| A_inc | 0.739 | 0.739 | -0.393 | -0.393 |
| Forget | -0.687 | -0.568 | -0.567 | -0.448 |
| cur9 | -1.413 | -1.613 | -4.533 | -4.733 |

Gate A 的判定使用 A_last、A_inc、Forget；cur9 只报告。官方 B0 是 5 seeds，不是与候选严格五 seed 配对；`strict_same_hyperparameters=false`，因为官方使用 `lambda-bi=5.0`，H6_eff 使用 `lambda-bi=2.95`，且 H6 含 glia/LEBT 结构。

### 2.2 Forget 口径审计

| 来源 | F9（9-task，官方 200ep 口径） | F10（10-task，runner 汇总口径） |
|---|---:|---:|
| Official B0 200ep JSON | 16.431 | 14.788 |
| H6-RESET 200ep | 15.863 | 14.277 |
| H6-IUSM 200ep | 15.744 | 14.170 |
| Historical H6 200ep | 16.311 | 14.680 |

**关键修正：** 官方 200ep 归档 `official5_paired_baseline.json` 的 `Forget` 是 F9（排除末端当前任务，16.431）；runner 的 `summary.json` 是 F10（14.170）。Gate A 必须用 candidate F9 对 official F9。历史 H6 任务书的 `14.690` 是 F10，不能直接与官方 F9 比较；本表历史 H6 同时给出 F9 `16.311` 和 F10 `14.680`。30ep 官方对照是 F10 vs F10（8.840 vs 8.8467），因此 30ep 的“基本持平”不能直接搬用到 200ep 的 F9 对照。

## 3. Gate B：IUSM 配对增量

| 预注册条件 | 观测 | 通过 |
|---|---:|---|
| A_last 三 seed 均值提高 | Δ = 0.107 | True |
| A_inc 三 seed 均值提高 | Δ = -0.000 | False |
| Forget 不恶化 | Δ = -0.119 | True |
| ≥2/3 seed 的 A_last 提高 | 2/3 | True |
| 无明显局部灾难 | min per-task Δ = -0.300 | True |
| 身份 / 状态生命周期 | identity=True；state=True | True |

### 3.1 逐 seed 配对差值

| Seed | RESET A_last | IUSM A_last | Δ A_last | RESET A_inc | IUSM A_inc | Δ A_inc | Δ Forget | Δ cur9 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 53.030 | 53.200 | 0.170 | 68.210 | 68.190 | -0.020 | -0.211 | 0.000 |
| 1 | 53.410 | 53.660 | 0.250 | 67.190 | 67.200 | 0.010 | -0.267 | -0.200 |
| 2 | 53.510 | 53.410 | -0.100 | 67.380 | 67.390 | 0.010 | 0.122 | 0.800 |

## 4. 逐任务最终准确率

| Task | Official5 final | Historical H6 final | RESET final | IUSM final | IUSM−Official5 | IUSM−Historical | IUSM−RESET |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 58.820 | 59.333 | 62.700 | 62.400 | 3.580 | 3.067 | -0.300 |
| 1 | 38.160 | 39.600 | 41.433 | 41.233 | 3.073 | 1.633 | -0.200 |
| 2 | 52.260 | 51.467 | 54.100 | 54.033 | 1.773 | 2.567 | -0.067 |
| 3 | 41.640 | 44.400 | 43.433 | 43.733 | 2.093 | -0.667 | 0.300 |
| 4 | 57.440 | 60.500 | 60.033 | 60.033 | 2.593 | -0.467 | 0.000 |
| 5 | 45.400 | 46.067 | 46.300 | 46.700 | 1.300 | 0.633 | 0.400 |
| 6 | 56.300 | 57.533 | 57.100 | 57.200 | 0.900 | -0.333 | 0.100 |
| 7 | 53.140 | 52.500 | 51.467 | 51.800 | -1.340 | -0.700 | 0.333 |
| 8 | 56.820 | 57.867 | 57.533 | 57.833 | 1.013 | -0.033 | 0.300 |
| 9 | 60.680 | 63.800 | 59.067 | 59.267 | -1.413 | -4.533 | 0.200 |

## 5. 状态与身份审计

| 项 | 结果 |
|---|---|
| 单 commit | True (`e7b29465`) |
| 配置 hash 一致 | True |
| 单一 source manifest | True（134 files = True） |
| IUSM 生命周期 | True（每 seed 10 saves / 9 restores；62 params/tensors；checksum 全部匹配） |
| RESET 负控制 | True（无 IUSM audit、无 state dir、无 restore） |
| 综合 state_ok | True |

## 6. 协议边界与审计备注

1. 官方 B0 使用官方代码和官方超参，H6_eff/IUSM 使用 `lambda-bi=2.95` 且含 glia/LEBT；Gate A 是同数据/同任务/同 200ep/同 official `acc_tag` 的观测性对照，不是同超参消融。
2. 官方 B0 是 5 seeds（0–4）；候选是 3 seeds（0/1/2）。本报告同时给出官方 5-seed 均值与官方 0/1/2 子集，不能声称严格五 seed 配对。
3. 任务书 §1.2 的官方 A_inc `64.464` 与 §8 的 `66.854` 冲突；服务器归档 `official5_paired_baseline.json` 的权威值是 `66.854`，本报告采用归档值并保留任务书矛盾。
4. 历史 H6 200ep 的 `acc_tag` 有两种 Forget 口径：F10 `14.6800`（任务书 `14.690` 的来源）与 F9 `16.3111`（与官方 200ep JSON 同口径）。本报告的官方对照用 F9；历史 H6 的排名/差值也应以 F9 对齐。A_last `53.3067`、A_inc `67.9867`、cur9 `63.8000` 不变；任务书 A_last `53.310` 与精确值差 `0.0033`。
5. `results/autoresearch/gate_h6_200ep_s*.json` 的 A_inc/Forget 与官方 `acc_tag` 矩阵重算不一致；Gate B/历史对照以 `acc_tag` 矩阵为准，原始 JSON 仅作为口径差异审计对象。
6. H6-IUSM s2 的正式 run identity 是 `fsccl74_200ep_rerun2`：此前有一次重复启动（共用日志）和一次缺 `PYTHONPATH`/`LD_LIBRARY_PATH` 的 import 失败，二者均未进入训练并保留在 `failed_pre_duplicate_launch/`、`failed_pre_import_env/`。正式 s2 与其余五臂同 commit/config/arm/seed。
7. 六个正式 run 使用 GPU 1/3/4/5/6/7；GPU 0 按项目规则排除，GPU 2 被外部进程占用约 9.2 GB，未使用。
8. 200ep 预注册见 `GATE_PREREGISTRATION.md` / `.json` / `.SHA256`；本报告不预判 200ep 之外的新机制。

## 7. 结论

**Gate A = `BENCHMARK_ADVANTAGE`。** H6_eff/IUSM 整体相对官方 B0 的观测差值为 A_last `1.357`、A_inc `0.739`、Forget `-0.687`；这不等于 IUSM 机制有效。

**Gate B = `NO-GO_200EP`。** IUSM−RESET 的三 seed 均值为 A_last `0.107`、A_inc `-0.000`、Forget(F9) `-0.119`；A_last 提高 seed 数为 `2/3`。A_inc 的均值为 `-1.42e-14`（数值上为 0，严格 `> 0` 不成立），因此不是 PASS；但也不是所有指标都退化：A_last 与 Forget 同向改善，局部任务最小差 `-0.300`。这是一次“接近但未通过”的混合 Gate B，必须保留完整矩阵交由 Brain 裁决，不能自行改判。

最终是否把 H6_eff/IUSM 作为后续主线配置、是否继续 200ep 之外的验证，由 Brain 依据本报告和原始证据裁决；Executor 不自行改判 Gate B，也不把 Gate A 的 benchmark 优势归因于 IUSM。
