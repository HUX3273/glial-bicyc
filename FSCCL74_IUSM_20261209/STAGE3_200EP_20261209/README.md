# FSCCL-74 Stage 3 · 200ep 全预算配对验证

**Gate A（H6_eff/IUSM 整体 vs 官方 BiCyC B0）：`BENCHMARK_ADVANTAGE`**  
**Gate B（IUSM vs 同 seed H6-RESET）：`NO-GO_200EP`**  
**H6_eff 长期配置：`PENDING_BRAIN_DECISION`**

## 1. 结论摘要

| 指标（3 seeds） | Official B0（5 seeds） | H6-RESET | H6-IUSM | IUSM−Official | IUSM−RESET |
|---|---:|---:|---:|---:|---:|
| A_last ↑ | 52.066 | 53.317 | 53.423 | +1.357 | +0.107 |
| A_inc ↑ | 66.854 | 67.593 | 67.593 | +0.739 | −1.42×10⁻¹⁴ |
| Forget(F9) ↓ | 16.431 | 15.863 | 15.744 | −0.687 | −0.119 |
| cur9 ↑ | 60.680 | 59.067 | 59.267 | −1.413 | +0.200 |

- **Gate A 成立但不归因 IUSM**：H6-IUSM 与 H6-RESET 都高于官方 B0；整体配置优势不能算作 IUSM 的因果贡献。
- **Gate B 严格判 NO-GO**：A_last 均值 +0.107、Forget −0.119，2/3 seed A_last 提高，但预注册要求 A_inc 均值严格 > 0；实测为 `−1.42×10⁻¹⁴`（数值上精确持平），因此不是 PASS。
- **不是全面退化**：A_last 与 Forget 同向改善，最小逐任务 Δ 为 −0.300；应保留完整矩阵交由 Brain 裁决，不能自行改判为通过。
- **30ep 不改判**：`IUSM_INCREMENTAL_GATE = NO-GO_30EP` 保持；30ep 的 `BENCHMARK_REFERENCE_ADVANTAGE` 作为独立 benchmark 结论保留。

## 2. 跨阶段官方 BiCyC B0 参照

| Stage | 官方 B0（A_last / A_inc / Forget） | H6-RESET | H6-IUSM | IUSM−Official | 逐任务高于官方 |
|---|---|---:|---:|---:|---:|
| 30ep（seeds 0/1/2，F10） | 33.460 / 42.300 / 8.840 | 34.503 / 43.247 / 8.743 | 34.503 / 43.350 / 8.847 | +1.043 / +1.050 / +0.007 | 9/10（task5 −0.03） |
| 200ep（official 5 seeds，F9） | 52.066 / 66.854 / 16.431 | 53.317 / 67.593 / 15.863 | 53.423 / 67.593 / 15.744 | +1.357 / +0.739 / −0.687 | 8/10（task7 −1.34、task9 −1.41） |
| 200ep 同 seed 子集（official 0/1/2，F9） | 51.883 / 66.797 / 16.570 | 53.317 / 67.593 / 15.863 | 53.423 / 67.593 / 15.744 | +1.540 / +0.796 / −0.826 | 仅汇总，未单列 |

- 30ep 的官方对照是 **同 seeds 0/1/2、同 30ep、同 official `acc_tag`**；但官方用官方代码/超参，H6_eff 用 `lambda-bi=2.95` 且含 glia/LEBT，仍不是同超参消融。
- 200ep 的官方归档是 **5 seeds**，候选只有 3 seeds；主比较用 5-seed 均值，另列官方 seeds 0/1/2 子集，不能声称严格五 seed 配对。`PER_TASK.csv` 的逐任务 official 列是 official5，不是 0/1/2 子集；8/10 是相对 official5 的逐任务计数。
- 30ep 的 `Forget` 是 **F10 vs F10**（8.840 vs 8.847），200ep 官方参考是 **F9**（16.431）；跨 epoch 比较只能看方向，不能把 30ep 的“基本持平”直接外推到 200ep。
- 30ep 的 `IUSM_INCREMENTAL_GATE = NO-GO_30EP` 保持不变；上表只证明 H6_eff/IUSM 这一整套配置在官方 B0 前的观测优势，不证明 IUSM 机制。

## 3. 六 run

| Arm | Seeds | Epochs | 正式 run 数 | 状态 |
|---|---:|---:|---:|---|
| H6-RESET | 0/1/2 | 200 | 3 | COMPLETED |
| H6-IUSM | 0/1/2 | 200 | 3 | COMPLETED |

同一 commit `e7b2946509eefe699e0246096dbd840a49a40476`；同一 source manifest `ae5bb09585d86bb17f338f9320c492110e66277225a5f40c9a46362ae9fe18e5`（134 files）；RESET/IUSM config hash 分别为 `c97379...`、`b5aa23...`。IUSM 每 seed 10 saves / 9 restores，62 个 backbone momentum buffer，save/restore checksum 全部匹配；RESET 无 state dir、无 restore。

H6-IUSM s2 正式身份是 `..._rerun2`（PID 26925）：训练前发生一次重复启动日志碰撞和一次缺 `PYTHONPATH`/`LD_LIBRARY_PATH` 的 import 失败，均未进入正式结果；失败证据保留在 `failed_pre_duplicate_launch/` 与 `failed_pre_import_env/`。详细身份见 `RUN_PROVENANCE.md`。

## 4. 口径边界

1. **Forget F9 vs F10**：官方 200ep JSON 的 `Forget=16.431` 是 F9（排除末端当前 task 9）；runner `summary.json` 的 `14.170` 是 F10。Gate A 统一 F9 vs F9；Gate B 同时报告 F9/F10，方向一致。30ep 官方对照是 F10 vs F10，不能直接搬到 200ep。
2. **官方 5 seeds vs 候选 3 seeds**：不是严格五 seed配对；报告同时给出官方 0/1/2 子集，`A_last=51.883`、`A_inc=66.797`、`Forget(F9)=16.570`。
3. **`strict_same_hyperparameters=false`**：官方使用 `lambda-bi=5.0`、`lr=0.1`、`lr-backbone=0.01`；H6_eff 使用 `lambda-bi=2.95` 且含 glia/LEBT。Gate A 是同数据/同任务/同 200ep/同 `acc_tag` 的观测性对照，不是同超参消融。
4. **`cur9` 不占优**：官方 `60.680`，IUSM `59.267`，低 1.413；不能宣称全面占优。`cur9` 只报告，不作为 Gate A 硬条件。
5. **历史 H6 200ep**：`A_last=53.3067`、`A_inc=67.9867`、`Forget(F9)=16.311`、`cur9=63.800`；IUSM 相对历史 H6 的 A_inc 为 `−0.393`、cur9 为 `−4.533`，说明本轮 H6_eff 也不是在所有维度都优于历史 H6。

## 5. 证据目录

```text
STAGE3_200EP_20261209/
├── README.md
├── RUN_PROVENANCE.md
├── COMMANDS.md
├── FORGET_METRIC_AUDIT.md
├── GATE_PREREGISTRATION.md / .json / .SHA256
├── SHA256SUMS                                  # 全目录清单（本文档、代码、证据）
├── controls/
│   ├── official_b0_200ep/official5_paired_baseline.json
│   └── historical_h6_200ep/s{0,1,2}_acc_tag.txt
├── code/
│   ├── launch_iusm_200ep.sh
│   ├── preflight_200ep.py
│   ├── aggregate_iusm_200ep.py
│   ├── render_200ep_report.py
│   ├── audit_200ep_metadata.py
│   └── watch_aggregate_200ep.sh
└── RESULTS/
    ├── SHA256SUMS
    ├── RUN_20261209/
    │   ├── fsccl74_iusm_200ep_artifacts.tgz       # 六 run 非模型证据 + 失败证据
    │   └── fsccl74_iusm_200ep_analysis.tgz        # 聚合/渲染产物
    └── analysis_fsccl74_iusm_200ep_20261209/
        ├── summary.md
        ├── GATE.json / summary.json
        ├── PER_SEED.csv / PER_SEED_TASK.csv / PAIRED_DELTA.csv / PER_TASK.csv
        ├── OFFICIAL_COMPARISON.csv / HISTORICAL_H6_COMPARISON.csv
        ├── ACC_TAG_MANIFEST.csv / IUSM_SAVE_RESTORE.csv / STATE_CHECKSUMS.csv
        ├── RESET_STATE_AUDIT.csv / RUN_MANIFEST.csv / PIDS_FORMAL.csv / CONFIG_AUDIT.csv
        ├── CONFIG_AUDIT/                            # 每 run 的 requested/effective/args 快照
        └── fig_metrics.png / fig_per_task.png / fig_paired_delta.png / fig_stability_plasticity.png
```

`requested_config.json` 六 run 均为 `{}`（3 bytes，Stage-1C `apply_policy61()` 覆盖）；完整训练参数在 `args-*.txt`，环境覆盖在 `effective_config.json`，两者均保存于 `CONFIG_AUDIT/`。不能把空 requested 解释为“无配置”。

## 6. 服务器路径

- Run root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep`
- Analysis：`/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl74_iusm_200ep_20261209`
- Official 200ep：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/official5_paired_baseline.json`
- Historical H6：`/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/gate_h6_200ep_s{0,1,2}`

## 7. 裁决

`Gate A = BENCHMARK_ADVANTAGE` 只说明 H6_eff/IUSM 整体在 200ep 观测上高于官方 B0；`Gate B = NO-GO_200EP` 是 IUSM 机制增量未通过严格预注册门槛。两者必须分开引用。是否把 H6_eff/IUSM 作为后续主线配置，由 Brain 依据完整证据裁决；Executor 不自行改判。


