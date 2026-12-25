# STAGE 1 — N-Lane 并行科研基础设施安全内核改造与单 Lane 非阻塞验证：实施报告

- 项目：`HUX3273/glial-bicyc`
- 实施分支：`executor/h6-stage1`（新建专用代码分支；已推送 GitHub）
- 基线 commit：`d19df2cb1acd4a80342fc9aed950032aa3ceb218`（`ar/C041-10ep` HEAD，含当前生产 harness `tools/autoresearch` 全部文件，lifecycle sha256 `f075f06e…`）
- 交付 commit（3 个独立 commit，按 1A→1B→1C 顺序）：
  - `6663eccc8f6e6708ab0472f380a884e22031bf58` — Stage 1A（Queue 事务与锁安全）
  - `c8899818b20e47a7b1615ce3e8e6f0a0b2a5c572` — Stage 1B（Lane 状态模型/迁移/错误隔离/队列 lane/注册表）
  - `5ba6b733aa535f8242e4a6813db513fb2afbd071` — Stage 1C（异步 Experiment 监督）
- 报告分支：`executor/h6-autoresearch`（`research/audits/stage1/` + `research/ITERATION_LOG.md`）
- 结论：**STAGE_1_PASS**（1A/1B/1C 全部通过；单 Lane 兼容验证通过；31 项测试全绿；生产零触碰）

## 0. 执行边界确认（VERIFIED）
- 未启用 Lane B（`stage_config.json` `lanes.enabled=["A"]`；`lanes.B.enabled=false`）。
- 未启动第二 Worker；未安装/切换 Worker Prompt VNext；未修改 WorkBuddy 自动化配置。
- 未启动任何正式 10ep/30ep/200ep GPU 实验；测试使用独立临时目录与假实验子进程（`python -c "time.sleep(...)"`），不访问生产队列/状态/服务器。
- 未修改生产 `autoresearch-lifecycle`（state/queue/live/event/memory/evidence）；未触碰 C040/C041；未重启/干预生产 Controller（PID 57120 全程 `RUNNING`；生产 `glial-bicyc` 分支 `ar/C041-10ep`、`git status` 干净）。
- 未改变当前科研/力工模型角色映射；未引入 Redis/Kafka/数据库。
- 未修改 Gate / canonical metrics / B0 / seed policy / 算法源码 / evaluator。

## 1. 交付物清单
| 文件 | 说明 |
|---|---|
| `tools/autoresearch/session_agent.py` | Stage 1A：OS 级跨进程锁（owner 元数据/审计）、统一队列锁域、generation 单调围栏、固定 TTL、提交原子性与崩溃恢复；Stage 1B：`lane_id` 字段与 `list/claim --lane` |
| `tools/autoresearch/lifecycle.py` | Stage 1B：lane helpers / `_migrate_lanes` / legacy 只读镜像 / lane-aware 主循环与所有单例字段迁移 / per-lane error / 共享研究注册表生成器 / heartbeat+ledger 更新；Stage 1C：异步实验启动/轮询/完成处理/恢复/取消（移除全部主线程 `proc.wait()`/`Popen`） |
| `tools/autoresearch/state_machine.py` | Stage 1B：`CURRENT_STATE.lanes` 投影、per-lane error 隔离与清理、全局 `controller_error` 与 lane error 分离、dashboard Lanes 段 |
| `tools/autoresearch/experiment_supervisor.py`（新增） | Stage 1C：`ExperimentSupervisor`（后台线程 `proc.wait()`、事件队列、`attach`、`cancel`/`cancel_all`、per-experiment fact 文件）、`NullGpuScheduler` 资源接口占位、`pid_alive` |
| `tools/autoresearch/stage_config.json` | 新增 `lanes` 配置块（enabled=["A"], max_active=2, registry_dir） |
| `tools/autoresearch/identity_pins.json` | 同步刷新 `session_agent.py`/`lifecycle.py`/`state_machine.py`/`stage_config.json`/`experiment_supervisor.py` pin；`check_identity_pins_tree() == True` |
| `tools/autoresearch_stage1_tests/` | 3 套测试 + 多进程 helper：`worker_proc.py`、`test_stage1a_queue.py`、`test_stage1b_lane_state.py`、`test_stage1c_async_experiment.py` |

最终文件 SHA256（normalized）：`session_agent.py 5e5e4b54…`、`lifecycle.py e9f95058…`、`state_machine.py f41585b1…`、`experiment_supervisor.py 08d68cab…`、`stage_config.json 4262b111…`、`identity_pins.json 13ffeab6…`。

## 2. Stage 1A 实施摘要（VERIFIED）
- **锁**：`_cross_process_lock`（`session_agent.py` L215）改为 OS 级跨进程锁（Windows `msvcrt.locking`，POSIX `fcntl.flock`），进程死亡由内核自动释放；不再按 300s 年龄强拆活锁；锁文件仅存 owner 元数据（pid、process_start_epoch、owner_token、purpose、acquired_epoch），释放前 `_release_lock_meta` 校验 owner_token（L302 附近）并记录 `locks_audit.jsonl`（acquire_timeout/contention_acquired/release_owner_mismatch/generation_regression_refused）。
- **统一锁域**：`claim_task`(L566)/`renew_lease`(L629)/`_reclaim_stale_unlocked`/`submit_output`(L843)/`prune_retired_worktrees`/`write_task`(L403)/`recover_task_state`(L390) 全部使用同一 `.queue.lock`；删除 `.task_<id>.lock` 使用（源码中 `_task_lock_path` 已移除）。
- **Generation fencing**：`_write_task_locked`（L300）写入前重读磁盘记录，拒绝 generation 回退（fail-closed + 审计事件）并支持 `expected_generation` CAS；`submit_output` 强制要求 `generation` 参数且必须在锁内与最新 task 匹配；`renew_lease` 支持 generation 校验；旧 token/generation 的提交/续租全部被拒。
- **固定 TTL**：`renew_lease` 改为 `expires = now + extend`（可选 `max_ttl_seconds` 上限），不再累加。
- **提交崩溃恢复**：`_recover_hanging_outputs_unlocked`（L353）扫描"output 存在但 task 非 done"：合法 output → 收敛为 `done`（`recovered_from_hanging_output=true`）；非法/身份不匹配 → 移入 `agents/tasks/.quarantine/` 后允许重试。`submit_output` 写 output 用临时文件 + `os.replace`，并在锁内再次校验 token/generation。
- **测试**：13 项全过（含真实多进程 1000 次 submit/reclaim 交错，480 submit-first / 520 reclaim-first，0 lost-update）。

## 3. Stage 1B 实施摘要（VERIFIED）
- **数据模型**：`state["lanes"] = {"A": {...}, "B": {...}}`；lane 字段：`lane_id, enabled, state, current_candidate, pending_postmortem, evolve_task_id, postmortem_task_id, postmortem_retry_after, last_failed_candidate, worker_wakeup_requested, worker_wakeup_requested_utc, error, active_experiment_ids`。Lane A 默认 enabled；Lane B 存在但 disabled。
- **单例字段迁移**：`_migrate_lanes`（`lifecycle.py` L385）把 8 个原顶层单例字段无损迁入 `lanes.A`，所有 candidate 补 `lane_id="A"`；幂等（对真实生产 state 脱敏副本连续迁移两次逐字节一致）；`_sync_legacy_lane_view`（L375）在 `save_state` 中派生顶层只读兼容镜像，**源码中已无对 8 个单例字段的直接赋值**（静态测试断言）。
- **调用链 lane 化**：主循环 `_step_lane`（L4228）按 `_lane_ids(state)` 遍历；`reconcile_startup`（L805）、`run_startup_recovery_audit`（L4138）、`pick_next_from_failure`（L3591）、`maybe_run_evolve`（L3516）、`maybe_run_postmortem`（L3338）、`run_stage10_verification`/`validate_step` 的失败/成功分支、`write_heartbeat`（L636）、`write_ledger`（L1010）全部按 lane 读写；候选创建带 `lane_id`。
- **错误隔离**：`lanes[lane].error = {candidate_id, stage, category, message, timestamp, evidence_ref}`；新候选创建/阶段开始清空该 lane 旧错误；`state_machine.refresh_candidate`（L752）与 `clear_lane_error`（L602）实现 per-lane 清理；全局 Controller 错误独立存 `controller_error`；顶层 `current_error` 仅为 lane A 镜像（兼容）。修复了 Stage 0 发现的 `current_error` 跨候选残留。
- **Live/Heartbeat/Ledger/Dashboard**：`CURRENT_STATE.lanes`（`state_machine._project_lanes` L577）、`render_dashboard` 增加 Lanes 表（L2081）；`heartbeat.json` 增加 `lanes`、`experiments`、`main_loop_iteration`、`main_loop_last_iter_utc`；`LEDGER.md` 增加 Lanes 行与候选 Lane 列。
- **队列 lane 隔离**：`write_task(..., lane_id=...)` 存 `lane_id`；`list_tasks/list_pending/claim_task` 支持 `lane_id` 过滤（无 lane 的 legacy task 视为 A）；CLI 支持 `list --lane` / `claim --lane`。
- **跨 lane 只读研究注册表**：`write_shared_research_registry`（L1967）生成 `shared_research_registry/registry_version.json` + 不可变 `lane_<ID>_<ver>.json`（含 lane_id、candidate_id/sha、parent、research_question、failure_model、core_math_mechanism、key_modules、stage、research_spec_sha256、candidate_card_sha256、falsified_directions、evidence_refs、recent_failed_candidates、open_directions、do_not_repeat）；内容指纹未变时幂等不新增版本；`prepare_task_refs`（L2022）把 `peer_registry{version,path,sha256}` 注入 task。
- **测试**：8 项全过（真实 state 副本迁移无损/幂等、Lane B 禁用无动作、静态无双写、per-lane error 隔离与清理、heartbeat/ledger/dashboard、registry 版本/不可变/SHA、lane 队列隔离+CLI、lane-aware 候选创建）。

## 4. Stage 1C 实施摘要（VERIFIED）
- **异步 Experiment 监督**：新增 `experiment_supervisor.py`；`ExperimentSupervisor.start()` 只做 `Popen`（`CREATE_NEW_PROCESS_GROUP` / `start_new_session`），`proc.wait()` 仅在后台 daemon 线程；完成事件经 `queue.Queue` 回传；`poll_events()` 非阻塞；`attach()` 用于重启后对仍存活进程的重新附着（按 pid 轮询）；`cancel/cancel_all` 终止进程树（Windows `taskkill /F /T /PID`，POSIX `killpg`）并确认死亡；per-experiment fact 写入 `autoresearch-lifecycle/experiments/<exp_id>.handle.json`。**Supervisor 不写 state.json/EVENT_LOG/CURRENT_STATE/memory/Gate**（静态测试断言）。
- **主循环非阻塞**：`lifecycle.py` 中 `proc.wait(` = 0、`Popen(` = 0（静态测试）；`_step_lane` 的 `stage10_running` 调 `_launch_stage10_experiment`（L2629，立即返回）；`stage30_running/stage200_running` 调 `validate_step`（L3720，launch 或检查 `retry_after_epoch` 后返回）；每轮主循环开头 `_poll_experiments`（L2792）排空完成事件、检查 deadline 超时并调用主线程完成处理器 `_finish_stage10_experiment`（L2663）/ `_finish_validation_experiment`（L3765）/ `_finalize_validation_success`（L3896）。`run_stage10_verification` 保留为兼容包装（非阻塞 launch）。
- **Experiment Handle**：持久化在 `state["experiments"][experiment_id]`，字段含 experiment_id、run_id、lane_id、candidate_id、candidate_sha、stage、attempt、protocols、seeds、budget(epochs)、pid、pgid、started_utc、deadline_epoch、log_path、result_path、state、resource_state/lease_id、code_sha、config_sha256、dataset_identity、baseline_identity、experiment_identity_hash；全局唯一 `EXP-<cid>-<stage>-<attempt>-<uuid8>`。lane 维护 `active_experiment_ids`，候选维护 `active_experiment_id`。
- **实验状态机**：`CREATED → RESOURCE_GRANTED → PROCESS_STARTED → PROCESS_EXITED → RESULT_VALIDATED → EVIDENCE_SYNCED → GATE_EVALUATED`（主线程推进），失败态 `INFRA_RETRYING / RESULT_INVALID / CANCELLED / QUARANTINED / TIMEOUT / PROCESS_LOST` 明确区分；进程退出/实验完成/Evidence 同步/Gate 通过互不混同。
- **Stop/取消**：主循环收到 `STOP_CONTROLLER`/SIGTERM 或 brain `stop_requested` 时调用 `_cancel_active_experiments_for_stop`（L4209）：取消全部活动实验、记录 `CANCELLED`/`cancel_confirmed_dead`/`cancelled_utc`，实测取消延迟 < 5s（远小于训练时长）。
- **崩溃恢复**：`_reconcile_experiment_handles`（L2855）在 `reconcile_startup` 中执行：pid 存活 → `attach` 重新附着且**不重复启动**；pid 已死且结果完整 → 消费结果（rc=0）；pid 已死无结果 → 按 infra retry 同候选（rc=-1，绝不转 `ALGORITHM_GATE_FAILED`）；无 pid/状态无法确定 → `QUARANTINED` 且候选置 `experiment_quarantined`（fail-closed 暂停），不盲目重启。
- **资源接口占位**：`NullGpuScheduler`（`request/release/check_disk_headroom`）已接入 `_start_experiment` 与完成释放路径；**Stage 1 不实施 GPU lease 真逻辑**，不删除生产 `.gpu_scheduler.lock`、不改变生产 GPU 分配。
- **单 Lane 兼容**：10ep 完成处理器用真实历史 10ep result fixture 验证 gate 评估仍走真实 `R.evaluate_gate`（VERIFIED）；rc=2/无 artifact 分类为 `EXPERIMENT_INCOMPLETE` 并进入 retry（不产生算法失败）；30ep/200ep 的 launch→finish 失败分类与 retry/backoff 路径通过测试；Evidence/Gate/decision 代码保持原逻辑（`_finalize_validation_success` 保留原 `sync_stage_evidence_blocking`、`_verified_evidence_gate`、`record_decision` 语义与重试上限 20）。
- **测试**：10 项全过。

## 5. 综合回归与验收（对应任务书 §8 / §13）
- Queue：全部事务测试通过（13/13）；多进程竞态/崩溃恢复/generation fencing/锁所有权均通过。
- State：旧 state migration 通过（真实 state 副本）；幂等；Lane A 单 lane 兼容；Lane B disabled；单例字段归属完成；error 不跨候选/跨 lane 污染。
- Controller：主循环非阻塞（静态 + 运行时 launch 耗时 <1s 且并发两个模拟实验）；stop 正常；restart/re-attach 正常；Experiment 身份不串线；唯一写者约束静态+运行时验证。
- Evidence/Gate：结果身份完整（`experiment_identity_hash` 等）；canonical metrics/Gate 代码未改（只读复用）；Evidence 与 candidate/experiment identity 绑定不变；无跨候选结果复用（目录与 identity 逻辑未改）。
- 旧版行为兼容：10ep 真实 fixture gate 评估通过；10ep/30ep/200ep 失败分类与 retry 语义保持；output schema、Evidence 组织、candidate lifecycle 未改。
- **生产零触碰**：`glial-bicyc` 仍 `ar/C041-10ep`、`git status` clean；Controller PID 57120 `RUNNING`/`IMPLEMENTING_CANDIDATE`、current C041；测试未读写生产 lifecycle/queue。

## 6. 已知边界 / 未验证事项（诚实标注）
- **UNKNOWN / Stage 3 范围**：真实 GPU lease（UUID/进程身份/两阶段确认/QUARANTINED 账本）与磁盘硬门槛阈值未实施（仅接口 + 模拟测试）。
- **UNKNOWN**：真实 WorkBuddy 不同 cwd 双 Worker 并发能力（Stage 2 实测）。
- **UNKNOWN**：生产环境 10ep/30ep/200ep 真实 SSH/远端 runner 在异步监督下的长跑与超时行为（Stage 4/5 影子验证；本阶段测试用本地假子进程与真实历史 result fixture）。
- **UNKNOWN**：sshd 在本地子进程被杀后对远端 runner 的 HUP 行为（Stage 4 故障注入）。
- 本阶段**未部署生产**，未启用 Lane B，未安装 VNext。
