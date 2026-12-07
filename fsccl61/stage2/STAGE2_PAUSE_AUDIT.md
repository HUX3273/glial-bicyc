# FSCCL-61 Stage 2 暂停与隔离审计

- 日期：2026-12-07 15:05 CST
- 裁决来源：Brain 复核意见——R41–R60 映射不是 M01–M20 的权威定义。
- 裁决：Stage 2 暂停；Gate 0（Stage 1F）通过状态保留；10ep 授权不撤销，
  但必须用权威定义重新实现后才恢复运行。

## 1. 立即执行结果

| 项目 | 结果 |
|---|---|
| 本地后台调度任务 | 已终止 |
| 服务器 launcher / 7 个 worker 进程 | 已全部终止，无残留 |
| 正在跑的训练进程 | 已 TERM 后 KILL 清除；只匹配 `stage2_10ep` 批次的进程 |
| 队列 | 59 项原样移至 `_queue/queue.PAUSED_INVALID_STAGE2_MAPPING`，未删除 |
| GPU | GPU1–7 显存归零（GPU4 的 1484 MiB 为其他用户任务） |
| GPU0 | 全程未使用 |
| 运行目录 | 21 个全部保留，未删除、未覆盖 |

## 2. 被隔离批次状态

- 总目录数：21（原计划 80）
- `COMPLETED`：14（M01–M07 各 seed 0/1）
- `STARTED`（被中断）：7
- 排队未启动：59
- `failure.json`：0
- 聚合/晋级裁决：**0 次**，未调用 selector，未筛选任何 30ep 候选

标记方式（非破坏性，只新增文件）：
- 批次根：`INVALID_STAGE2_MAPPING.json`
- 每个 run 目录：`INVALID_STAGE2_MAPPING.json`（含 pause 时的 record status）
- 暂停证据：`_queue/ps_before_stop.txt`
- 暂停标记：`_queue/PAUSED`

## 3. 可以用与不可以用

**可以**：把这些 run 当作工程适配实验，用于检查 runner、动作日志完整性、
动作中心映射、7 维动作接口、断点续跑与聚合器 wiring。

**不可以**：
- 不得作为 Stage 2 正式结果；
- 不得执行任何正式晋级裁决；
- 不得据此筛选 30ep 或 200ep 候选；
- 不得把 R41–R60 的策略名当作 M01–M20 的机制名交付。

## 4. 恢复条件

1. 以 `AUTHORITATIVE_MECHANISMS.md` 中的 20 项定义为唯一依据；
2. 每项补齐六项可审计规格（状态表示、记忆结构、学习关系、检索、
   更新影响、关键区别）并冻结；
3. 20 个机制独立实现、独立机制行为测试，证明计算路径真实存在；
4. 重新执行已授权的 10ep 筛选：20 机制 × seed 0/1 × 候选/配对 SHUF，
   H6_eff 与全部阈值不变，不提前晋级 30ep/200ep。


## 5. Brain 后续推进记录（Stage 2A）

更新日期：2026-12-07

- R41–R60 → M01–M20 的错误映射仍永久作废；原 21 个 run 目录及 59 个队列任务继续保留为 INVALID_STAGE2_MAPPING，不参与任何筛选。
- 权威 M01–M20 已按各自计算路径实现为独立 learner/memory/retrieval/action policy；M01–M20 由独立 builder 构造，不再复用旧 R41–R60 adapter。
- Transition61 v2、feature-space proxy Jacobian/KD-gradient sketches、四层 sampled optimizer updates、per-class batch summaries、完整 7D action 和严格 transition audit 已接入真实训练路径。
- M01–M20 的 CPU 行为测试和全量独立构造测试已加入 CI；本文件不代表 CI 已通过或正式实验已授权。
- 旧暂停批次仍不可用于 Stage 2 正式结果。

**当前状态：Stage 2A 实现完成，等待 Brain 对最终 HEAD、CI 结果、runtime hook/identity、selector 对接和无训练 smoke 进行独立终审。终审通过前不启动新的 GPU 10ep 批次。**


## 6. Stage 2 执行入口隔离

- 原 `M01.json`–`M20.json` 中的 `GLIA_FSCCL61_SOURCE_RULE=R41...R60`、旧 layer-action 标记已全部删除；现在只包含机制 ID、LR、EPS 和 grad_every。
- `launch.sh` 与 `worker.sh` 现在必须同时获得 `FSCCL61_STAGE2_AUTHORIZED=1`、Brain 审核的精确 commit SHA、干净仓库路径和全新 run root 才能启动。
- 新 launcher 不复用旧 `stage2_10ep` 目录；Executor 必须指定隔离的新 run root。
- worker 检查 canonical `transitions61.jsonl`；候选失败时对应 SHUF 不再无限重排队。
- Stage 2 仍未获 GPU 启动授权；本节只是防止旧映射或旧队列被误启动。


## 7. Brain 独立终审完成 — 10ep only

更新日期：2026-12-07

- Stage 2A 独立实现与运行时审计通过。
- GitHub Actions Run #169：60 passed、14 subtests passed；compileall、launcher/worker `bash -n` 通过。
- `FROZEN_H6_EFF`、`selector61.py`、H6_eff和筛选阈值未改变。
- 20项机制builder、运行时identity/action smoke、Transition61 v3、严格配置与启动器门控均通过。
- **已单独授权新的 M01–M20 × seed 0/1 candidate + dose-matched SHUF 的 10ep 筛选。**
- 授权细则与Executor命令见 `STAGE2A_BRAIN_RELEASE.md`。
- 原 INVALID_STAGE2_MAPPING 80-run批次仍永久无效。
- 30ep与200ep均未授权，必须由Brain根据前一阶段结果另行审核。
