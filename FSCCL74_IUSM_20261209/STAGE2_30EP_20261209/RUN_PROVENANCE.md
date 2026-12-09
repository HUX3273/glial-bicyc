# FSCCL-74 Stage 2 · 30ep 执行溯源

本文件记录 30ep 配对验证的执行身份、启动/重启过程与证据位置；最终裁决与指标见同目录 `summary.md`。

## 执行身份

| 项目 | 值 |
|---|---|
| 分支 | `fsccl74-iusm-30ep` |
| HEAD | `e7b2946509eefe699e0246096dbd840a49a40476` |
| 与 10ep HEAD `76a4f5e` 的差异 | 仅 `fsccl74/run_iusm.py` 的 `summary["stage"]` 改为按 `--nepochs` 生成；机制文件 `src/approach/bicyc_iusm.py` 未改 |
| worktree | `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl74_dev` |
| run root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_30ep` |
| 分析目录 | `/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl74_iusm_30ep_20261209` |
| base config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| source manifest | `ae5bb09585d86bb17f338f9320c492110e66277225a5f40c9a46362ae9fe18e5`，134 files |

## 正式 run

| Arm | Seed | GPU | PID | Run ID |
|---|---:|---:|---:|---|
| H6-RESET | 0 | 3 | 37626 | `H6-RESET_s0_e7b2946509ee_c97379ecb865_fsccl74_30ep` |
| H6-RESET | 1 | 4 | 37629 | `H6-RESET_s1_e7b2946509ee_c97379ecb865_fsccl74_30ep` |
| H6-RESET | 2 | 5 | 37632 | `H6-RESET_s2_e7b2946509ee_c97379ecb865_fsccl74_30ep` |
| H6-IUSM | 0 | 6 | 37635 | `H6-IUSM_s0_e7b2946509ee_b5aa234e6b05_fsccl74_30ep` |
| H6-IUSM | 1 | 7 | 37638 | `H6-IUSM_s1_e7b2946509ee_b5aa234e6b05_fsccl74_30ep` |
| H6-IUSM | 2 | 1 | 16368 | `H6-IUSM_s2_e7b2946509ee_b5aa234e6b05_fsccl74_30ep` |

`H6-IUSM s2` 原计划使用 GPU 0，但服务器 0 号 GPU 有“不稳定、禁止 >1h 训练”的既有约束；启动约 2 分钟后主动停止，未完成目录移入 `failed_pre_gpu0_restart/`，随后在 GPU 1 以同一代码/配置/seed 重启。该次重启不计入正式结果，正式 s2 为 GPU 1 这次完整 run。

## 启动前失败（不计入正式结果）

- `failed_pre_relaunch/`：第一次使用单条 SSH 命令串多个 `nohup`，shell 的 `&&` 优先级导致只有 H6-RESET s0 获得 `ROOT` 环境并启动；该未完成 H6-RESET s0 目录和日志原样保留，随后停止。
- `failed_pre_gpu0_restart/`：H6-IUSM s2 在 GPU 0 的未完成启动，原因见上。

两次预启动失败均未产生可用 `acc_tag`，不纳入 6 个正式 run。

## 历史 H6 30ep 对照

- 路径：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6eff_30ep/per_seed_results.json`
- Seeds：0/1/2；config hash 与当前 H6_eff base 完全一致（`2d93f81d...`）。
- 历史 commit `3f95d998f43681a26ed92dc0bd05f5a129ec4090`，runtime commit `451b81165afbc469db7dcee750a2ecc75f3c91ad`。
- 历史 H6 核心 `src/approach/bicyc.py`、`bicyc_apg.py`、`bicyc_lebt_apg.py` 与当前 30ep 代码无 diff；仅 glia61 policy 模块与新增 IUSM 文件不同。
- 该对照用于“相对历史 H6 30ep”的独立报告，不替代本轮同 seed H6-RESET 配对门。

## 官方 BiCyC B0 30ep 参考

- 路径：`/data/hxz/official_repro/BiCyc_official30_v1/runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{0,1,2}`
- `_meta/seed{0,1,2}.json`：`protocol=official_bicyc_cifar10x10_budget_adaptation`，`nepochs=30`，train-val validation，`official bicyc.eval()`，代码 commit `73c9717621cfdb9d47d2a07b74809b1c2156a046`。
- 三个 seed 的 `acc_tag` 与 `_meta` 已归档在 `controls/official_b0_30ep/s{0,1,2}/`。
- 这是同数据、同任务/epoch、同 official `acc_tag`、同 seeds 的官方参考对照；但官方 B0 使用官方代码与官方超参（`lambda-bi=5.0` 等），H6/IUSM 使用 H6_eff（`lambda-bi=2.95`）与 glia/LEBT 结构，因此**不是同超参数消融**。
- 官方 B0 30ep 三 seed 均值：A_last 33.4600、A_inc 42.3000、Forget 8.8400；对照差值见 `summary.md` 与 `OFFICIAL_COMPARISON.csv`。
