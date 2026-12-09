# FSCCL-74 Stage 3 · 200ep 运行身份与证据来源

**执行日期：** 2026-12-09（UTC+8）  
**正式 run root：** `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep`  
**代码目录：** `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev`

## 1. 正式身份

| 项 | 值 |
|---|---|
| Branch | `fsccl74-iusm-30ep` |
| HEAD / formal commit | `e7b2946509eefe699e0246096dbd840a49a40476` |
| Working tree | clean |
| Base config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| H6-RESET config hash | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` |
| H6-IUSM config hash | `b5aa234e6b051474e2efc50797964a34142aad946645e7934e979e13556675db` |
| Source manifest | `ae5bb09585d86bb17f338f9320c492110e66277225a5f40c9a46362ae9fe18e5`，134 files |
| CIFAR-100 train md5 | `16019d7e3df5f24257cddd939b257f8d` |
| CIFAR-100 test md5 | `f0ef6b0ae62326f3e7ffdfab6717acfc` |
| Python / torch / CUDA | Python 3.10.20；torch 1.12.1+cu102；CUDA 10.2 |
| GPUs | 8 × RTX 2080 Ti，11019 MiB each |

## 2. 六个正式 run

| Arm | Seed | GPU | PID | Formal tag | Run ID | Created → Completed (UTC) |
|---|---:|---:|---:|---|---|---|
| H6-RESET | 0 | 1 | 9864 | `fsccl74_200ep` | `H6-RESET_s0_e7b2946509ee_c97379ecb865_fsccl74_200ep` | 07:04:12 → 09:54:54 |
| H6-IUSM | 0 | 3 | 9867 | `fsccl74_200ep` | `H6-IUSM_s0_e7b2946509ee_b5aa234e6b05_fsccl74_200ep` | 07:04:12 → 09:46:28 |
| H6-RESET | 1 | 4 | 9870 | `fsccl74_200ep` | `H6-RESET_s1_e7b2946509ee_c97379ecb865_fsccl74_200ep` | 07:04:12 → 09:45:09 |
| H6-IUSM | 1 | 5 | 9873 | `fsccl74_200ep` | `H6-IUSM_s1_e7b2946509ee_b5aa234e6b05_fsccl74_200ep` | 07:04:12 → 10:25:31 |
| H6-RESET | 2 | 6 | 9876 | `fsccl74_200ep` | `H6-RESET_s2_e7b2946509ee_c97379ecb865_fsccl74_200ep` | 07:04:12 → 09:55:04 |
| H6-IUSM | 2 | 7 | 26925 | `fsccl74_200ep_rerun2` | `H6-IUSM_s2_e7b2946509ee_b5aa234e6b05_fsccl74_200ep_rerun2` | 07:05:18 → 09:51:58 |

所有六个 run 最终状态均为 `COMPLETED`；`RUN_MANIFEST.csv` 保存了每 run 的 summary SHA、acc_tag SHA、config hash、source manifest 和完成时间。

## 3. 资源调度与排除

- GPU 0 按项目规则排除（10.108.12.142 的 0 号 GPU 不稳定，禁止 >1 小时训练）。
- GPU 2 被外部进程占用约 9206 MiB，未使用。
- 正式 run 使用 GPU 1/3/4/5/6/7；每个进程约 2816 MiB，训练期间 GPU 利用率约 95%。
- 六 run 并行，未改变 batch size、LR、scheduler 或任务顺序。

## 4. H6-IUSM s2 的正式 rerun2 例外

H6-IUSM s2 不是与其余五臂完全同 tag；正式身份为 `H6-IUSM_s2_e7b2946509ee_b5aa234e6b05_fsccl74_200ep_rerun2`。两次失败均发生在训练开始前，未产生正式 `summary.json` / `acc_tag`：

1. **重复启动 / 日志碰撞**：启动脚本产生了 IUSM s2 的两个 PID（9879、9882）；9882 因 run_id 已存在立即失败，二者共用日志路径，导致日志被覆盖。已停止 9879，未完成目录归档到 `failed_pre_duplicate_launch/H6-IUSM_s2_e7b2946509ee_b5aa234e6b05_fsccl74_200ep_failed_pre_log_collision`；同时保留 `H6-IUSM_s2_duplicate_launch.log` 和 `H6-IUSM_s2_formal_attempt_log_collided.log`。
2. **手动重启缺少运行环境**：第一次手动重启用 `fsccl74_200ep_rerun`，未导出 `PYTHONPATH=src:fsccl61/pipeline` 与 `LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib`，Pillow 报 `GLIBCXX_3.4.29 not found`，未进入训练；目录归档到 `failed_pre_import_env/H6-IUSM_s2_e7b2946509ee_b5aa234e6b05_fsccl74_200ep_rerun_failed_pre_import_env`，日志保留为 `failed_pre_import_env/H6-IUSM_s2_rerun.log`。
3. 随后用 `tag=fsccl74_200ep_rerun2`、PID 26925、GPU 7 正式启动；commit/config/arm/seed 与其余五臂相同，source manifest 相同。报告不得静默把它与普通 tag 合并。

`logs/pids.txt` 保留旧的 IUSM s2 记录（9879、9882）；正式 PID 清单以 `PIDS_FORMAL.csv` 为准，不用旧 `pids.txt` 作为正式映射。

## 5. 配置审计

`requested_config.json` 在六个正式 run 中均为 `{}`（3 bytes），原因是 Stage-1C `apply_policy61()` 覆写了该文件；这不是本轮 200ep 代码改动。权威配置以每个 run 的 `args-*.txt`（完整训练参数）+ `effective_config.json`（环境覆盖）+ `env.json` + `config_hash.json` 为准。`CONFIG_AUDIT/` 保存每 run 的四个配置快照和 SHA；`CONFIG_AUDIT.csv` 汇总。不得把空的 `requested_config.json` 解释为“无配置”。

`PIDS_FORMAL.csv` 与 `RUN_MANIFEST.csv` 是正式身份依据；原始 PID 在训练结束后不再存活，但 run_record/argv/completed_utc 保留了证据。

## 6. 参考来源

官方 200ep：`runs_fsccl61/stage1c/official5_paired_baseline.json`，5 seeds，official full-budget，`nepochs=200`，`use_test_as_val=false`，official `bicyc.eval()`；代码 commit `989ebd3a969c9f5d9394de8e67151cc3b4d04f82`，上游 `73c9717621cfdb9d47d2a07b74809b1c2156a046`。未重跑。

历史 H6 200ep：`runs_autoresearch/gate_h6_200ep_s{0,1,2}/*/results/acc_tag-*.txt`；另存 `results/autoresearch/gate_h6_200ep_s{0,1,2}.json` 作为原始日志口径差异审计，正式比较使用 `acc_tag` 矩阵。

## 7. 与 30ep / PR 的关系

- 10ep evidence：PR #25；10ep code：PR #26。
- 30ep runner：PR #27；30ep evidence：PR #28（head `cd52581`）。
- 30ep 的 `IUSM_INCREMENTAL_GATE = NO-GO_30EP` 保持不变；30ep benchmark 对照（F10 vs F10）已作为独立 `BENCHMARK_REFERENCE_ADVANTAGE` 记录。
- 200ep 使用同一 commit/config，不覆盖 10ep/30ep 证据；200ep 报告另建 evidence PR。
