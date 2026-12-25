# Stage 0 Addendum A1 — Controller 同步阻塞、队列事务与单例字段补审

- 时间：2026-12-25 15:19–15:30 (GMT+8)
- 触发：Research Brain 对 Stage 0 报告的复核意见（五项补充要求）
- 性质：**只读补审**；未修改任何代码/配置/队列/状态/服务器进程；C040 未被触碰
- 关联基线：`executor/h6-autoresearch` commit `6e95bed4683c77daf9b2990b875270a7988528f6`（Stage 0 主报告 + 现行 Prompt 副本 + ITERATION_LOG 追加）
- 本附页新增/更正的事实：① 确认 Controller 主循环**同步阻塞**（Brain 指出之最重要遗漏）；② 补全队列锁/崩溃窗口的精确代码路径；③ 更正服务器训练环境版本并核实 CUDA UUID 查询能力；④ 给出 `state.json` 45 个顶层字段的 lane 归属分类全集；⑤ 给出跨 lane 只读研究注册表 schema 草案。

---

## A1.1 Controller 主循环同步阻塞 —— CONFIRMED（VERIFIED）

### 证据（`tools/autoresearch/lifecycle.py`，3852 行，sha256 `f075f06e…`）

1. **主循环单候选单线程分发**（L3722–3805）：
   - L3723 `cid = state.get("current_candidate")` —— 单例，只处理一个候选；
   - L3766 `run_stage10_verification(state, cand)`（`st == "stage10_running"`）；
   - L3787 `validate_loop(state, cand, "30ep")`、L3789 `validate_loop(state, cand, "200ep")`；
   - L3749 `run_agent_candidate`（session 模式下只写队列任务后立即返回，非阻塞）；
   - L3755 `poll_agent_waiting` / L3729 `maybe_run_evolve`（每次只做一次读文件判断后返回，非阻塞，空闲 sleep 2s）。
2. **10ep 阻塞点**：
   - `run_stage10_verification` L2167 → L2192 `_execute_10ep_measurement(cid, sha, log_path, max_timeout)`；
   - `_execute_10ep_measurement` L2145–2164：L2152 `Popen([PY, h6_verify.py, "--stage", "10ep"])`；**L2156 `rc = proc.wait(timeout=timeout)`**；
   - L2188 `max_timeout = int(C.CFG["stages"]["10ep"]["job_timeout_seconds"] (3600) ) + 1800 = 5400s`。
   - 即：**单次 10ep 最多把主循环卡住 90 分钟**（实测 10ep 约 20–35 分钟）。
3. **30ep / 200ep 阻塞点（无超时）**：
   - `validate_loop` L3142 → L3175 `out = run_validation(state, cand, stage)`；
   - `run_validation` L3035–3095：L3050 `Popen([PY, stage_validate.py, ...])`；**L3052 `rc = proc.wait()` —— 无 timeout**；
   - `stage_validate.py` L127 `ssh_run_stream(..., timeout=8*24*3600)`（8 天）；
   - 即：30ep（约 45–50 分钟）或 200ep（数小时）期间主循环完全停在 `proc.wait()`。
4. **阻塞期间主循环不能做的事（代码证据）**：
   - `STOP_CONTROLLER` 文件 / SIGTERM / SIGINT：只在主循环 L3650–3651 `_consume_stop_file()` / `_STOP_EVENT.is_set()` 检查；`_signal_stop_handler` L3447 仅 `_STOP_EVENT.set()`。**在 `proc.wait()` 期间优雅停机不会被处理**，要等 stage 子进程返回（10ep 最多 90 分钟；30/200ep 无上限）。
   - `brain_control.json`（hold/stop）L3674–3690 只在主循环检查 → 同样延迟。
   - 另一个 lane 的任务/候选/实验无法推进（主循环只有一条线）。
   - `maybe_run_evolve` 等待 Worker 的轮询暂停（若此时另一候选处于 `agent_waiting`，其提交要等 stage 结束才被 Controller 读到；Worker 侧仍可提交，只是 Controller 延迟消费）。
   - 60s `audit_event_ledger` 周期检查暂停（L3663–3673 在主循环内）。
   - `save_state` 只在子进程返回后发生；但**心跳不断**：`_heartbeat_loop` 是独立 daemon 线程（L753、L3564 启动），每 30s 调 `write_heartbeat(state)`（用内存 state）并唤醒独立 publisher 线程（L197），所以外部 `heartbeat.json`/`autoresearch-live` 仍显示存活与 `RUNNING_10EP`——**但状态机是冻结的**。
5. **其他主线程阻塞调用（非 stage 但同属同步阻塞面）**：
   - `sync_worktree()`（`h6_common.py` L319–340）：`git push` timeout 2400s、`ssh` 600s；
   - `sync_stage_evidence()` / `evidence_sync._git`（timeout 180–300s，重试）；`_push_and_verify` fetch timeout 180s；
   - `_sync_memory_to_github()` 的 `RM.sync_memory_branch` → `_push_and_verify`；
   - `resume_stage10_sync_pending` L2568 `time.sleep(_evidence_retry_sleep())`（默认 10s，可配）；
   - `_sleep_interruptible`（L781，可被 `_STOP_EVENT` 打断，仅用于短 backoff）。
6. **结论（对 Brain 第 1 点的回答）**：**是，Controller 是同步阻塞的**。即使 Stage 3 删除 Runner 的整 stage 全局 flock 并实现 GPU UUID lease，单线程主循环也无法同时监督两个 Experiment；**必须先改成"单 Controller 主循环 + 异步 Experiment 监督"**（见 A1.1.1 设计约束）。

### A1.1.1 目标执行模型（约束草案，供 Stage 1/3 任务书采用）

```
唯一 Controller 主线程（唯一 state/event/memory/Gate 写者）
   ├─ 主循环（~1-2s）：heartbeat / stop / brain_control / ledger audit / memory watchdog
   │     └─ 轮询所有 lane 的候选状态机 + 轮询 experiment_handles（非阻塞 poll）
   ├─ 异步 Experiment 监督（不写 state；只回报事实）
   │     ├─ 为每个 stage 启动后台子进程 h6_verify.py / stage_validate.py（或一个常驻 supervisor 线程/进程）
   │     ├─ 记录 handle：experiment_id, lane_id, candidate_id, stage, pid, started_utc, deadline_epoch, log_path
   │     ├─ 通过线程安全队列/完成文件把 (exit code, result path) 交回主线程
   │     └─ 主线程在锁内应用结果（写 state/events/Gate/Evidence）
   ├─ 主线程收到 STOP/brain stop：向所有 experiment handle 发送停止（杀本地子进程 + 通知远端清理），
   │     在 ≤ 轮询周期内响应，不再等 stage 结束
   └─ 崩溃恢复：startup 时扫描 experiment_handles（state 中持久化）与日志/结果文件：
         已有完整 result → 直接消费；无 result 且进程死 → 按 infra 失败重试同候选；进程活 → 重新附着轮询
```

关键约束（不可绕过）：
- **唯一写者仍是 Controller 主线程**：监督线程/子进程不得写 `state.json`/`EVENT_LOG`/`CURRENT_STATE`/memory/Gate；只通过返回值/完成文件/队列把事实交回主线程。
- `proc.wait()` 不得再出现在主线程路径；改为 `Popen` + 主循环 `poll()`（参考现有 `poll_agent_waiting` 的非阻塞模式）。
- `experiment_handles` 必须持久化进 `state.json`（含 `lane_id`, `candidate_id`, `stage`, `pid`, `log_path`, `started_utc`, `deadline_epoch`, `state`），使重启可恢复；`reconcile_startup` 必须扫描它（当前 `reconcile_startup` 只把 `stage10_running` 改成 `stage10_verify_retry` 重跑，见 L641–647，这是阻塞模型下的简化，异步模型要改为"附着已有 handle 或确认无存活进程后重跑"）。
- 超时/取消：主线程轮询时检查 `deadline_epoch`，超时则终止子进程（并通知远端 killpg + 释放/隔离 GPU lease）。
- 10ep/30ep/200ep 各自的超时/重试策略保持现有 `infra_policy`/`agent_policy` 语义。

---

## A1.2 队列锁与提交事务（补充精确路径，支持 Brain 第 2 点）

### 现网代码事实（`tools/autoresearch/session_agent.py`，786 行，sha256 `d789a92e…`）
- `_cross_process_lock` L74–111：`os.open(path, O_CREAT|O_EXCL|O_WRONLY, 0o600)`（L85）写入 PID；`FileExistsError` 时 `age = now - mtime`，**`age > LOCK_STALE_SECONDS(300)` 直接 `path.unlink()`**（L94–99）；finally 无条件 `path.unlink()`（L107–111，未核对锁是否仍属于本进程）。
- `claim_task` L276–335：`with _cross_process_lock(.queue.lock)` → `_reclaim_stale_unlocked`（L279）→ `list_pending`（L136–154，`sorted(d.glob("*.json"))` 字典序，取 `[0]`）→ 设 `claimed`/`claim_token`/`generation+1`/`lease`（L288–297）→ 建 worktree → `_atomic_write`（L334）。
- `renew_lease` L338–354：token 校验后 `rec["lease_expires_epoch"] = max(now, old) + extend`（L350）→ **租约可累加变长**（多次续约后过期时间不断后移，reclaim 更难触发）；应在固定 TTL 语义下改为 `now + ttl`（或设置上限）。
- `_reclaim_stale_unlocked` L169–193（queue lock 内）：过期 → `status=pending`, `claim_token=None`, `generation+=1`, 旧 worktree 进 `retired_worktrees`。
- `submit_output` L545–603：`with _cross_process_lock(.task_<id>.lock)`（L552，**与 queue lock 不同**）→ `rec=_load`（L554）→ token 校验（L559–561）→ generation 校验（L564–565）→ 过期自动续期（L567–571）→ `normalize_task_output` + `_validate_for_task` → `open(out_path, "x")`（L595）→ `rec["status"]="done"`（L599）→ `_atomic_write`（L602）。
- `preflight_task` L607–695：只读；`claim_is_current` L357–368 校验 token+gen+lease；`tree_ok`/`forbidden_hits` 检查。
- `write_task` L121–133：Controller 单 writer 建新 task（唯一 uuid 文件名，无锁）。

### 两个独立缺陷（均已确认）
1. **跨锁 lost-update**（Brain 描述完全成立）：`submit_output` 在 `.task_<id>.lock` 内读 `rec`（gen=1, claimed）；与此同时 `claim_task` 在 `.queue.lock` 内 `_reclaim_stale_unlocked` 看到 lease 过期 → 写 `pending, gen=2, token=None`；随后旧 Worker 的 `submit_output` 继续执行：它不再重读文件，直接用内存里的 `rec` 写 `done, gen=1` → **覆盖 reclaim 结果**（generation 回退、新 claim 被抹掉）。触发条件：submit 恰好跨过 lease 到期 + 另一个 Worker 正在 claim 触发 reclaim。单 lane 下 lease 7200s 远大于会话时长故罕见；双 lane 下 reclaim 频率↑、并发↑。
2. **提交崩溃窗口（J27）**：`open(out_path, "x")` 成功（L595）后、`_atomic_write(task)`（L602）前崩溃 → `.output.json` 存在但 task 仍 `claimed`。lease 到期后 reclaim → `pending, gen+1`；下一 Worker claim 后调 `submit_output` → `out_path.exists()` 返回 `["output already submitted for …"]`（L578–579）→ 永远无法完成；`read_output` 却非空（Controller 的 `maybe_run_evolve` 会读到并消费 output，但 task 状态仍停在 pending/claimed，`SA.task_status` 与 `status` 命令不一致）。需恢复事务：在 claim/startup 时若发现 `output` 存在且 schema 合法且 `claim_token/generation` 对应 → 直接把 task 置 `done`；若 output 非法 → 移到 `.quarantine/` 后允许重试。

### 目标事务语义（Stage 1 必须项，对应 Brain 验收 1）
- **单一锁域**：所有 task JSON 的读-改-写（claim/renew/reclaim/submit/preflight 的写路径、以及未来的 lane 操作）统一在**同一把全局 queue lock** 内完成（第一版牺牲队列并发换正确性）；若将来要分 lane 锁，必须保证同一 task 只属一个 lane 且 lock 键唯一，不允许两把锁保护同一文件。
- **锁实现**：用 OS 级跨进程锁（Windows `msvcrt.locking`/`LockFileEx`；Linux `fcntl.flock`）或保留 lockfile 但必须：① 写入 `{pid, process_start_epoch, owner_token}`；② 获取前检查 stale 时先 `C.pid_alive(pid)` 且比对 `process_start_epoch`（PID 复用防护），仅当进程确实死亡才允许强拆；③ `finally` 释放前读锁文件校验 `owner_token` 属于自己，绝不 unlink 他人锁；④ 锁获取/释放均记录审计事件。
- **generation 单调**：写 task 时若 `new_generation < old_generation` 拒绝写入并记录审计事件（fencing invariant）；`submit_output` 在锁内重读 task 并再次核对 `claim_token + generation + lease`；reclaim 后旧 token 的任何写都被拒。
- **提交原子序列与恢复**：在同一锁内完成 `校验 → 写 output（临时名 + os.replace 或 x 创建）→ 标记 done → 释放`；启动/claim/reclaim 时扫描"output 存在但 task 非 done"的悬挂记录并按合法/非法分别收敛（合法→补标 done；非法→隔离并重试）。同时修 `renew_lease` 的累加语义为固定 TTL。
- **必测用例**：并发 submit/reclaim 交错 1000 次无 generation 回退；持锁 >300s 第二进程不得双持有；finally 不误删他人锁；output 写后崩溃重启自动收敛；两 lane 并发 claim 互不抢。

---

## A1.3 环境事实更正 + GPU 设备核验能力（支持 Brain 第 3 点）

### 更正（VERIFIED，2026-12-25 15:20）
- Stage 0 报告 F 节写的 "torch 1.3.0" 来自服务器默认 `/usr/bin/python3`（系统 python）。
- **实际训练解释器 `/home/hxz/miniconda3/envs/jittor_env/bin/python`：`torch 1.12.1+cu102`，`jittor 1.3.8.1`**（`remote_runner.SERVER["python"]` 与 `h6_common.SERVER["python"]` 都指向该解释器）。
- 报告其余 GPU 事实（8×RTX2080Ti、Driver 450.57、CUDA 11.0、UUID 列表、/data 96%）不受影响。

### CUDA UUID 查询能力核实（VERIFIED）
- `torch._C._CudaDeviceProperties` 在 torch 1.12.1 的可用属性：`['is_integrated', 'is_multi_gpu_board', 'major', 'minor', 'multi_processor_count', 'name', 'total_memory']` —— **没有 `uuid` 属性**；`torch.cuda.get_device_properties(0).uuid` 在此环境不可用（Brain 的担忧成立）。
- `pynvml` 在 jittor_env 未安装（`find_spec('pynvml')` → False）。
- 可用替代（均无需新装包）：
  1. `nvidia-smi --query-gpu=index,uuid --format=csv,noheader`（已验证可用，输出如 `0, GPU-ba67faad-…`）；
  2. `nvidia-smi --query-compute-apps=pid,gpu_uuid --format=csv,noheader`（已验证可用，实测输出 `33120, …/python, 3161 MiB, GPU-fc1acd5b-…`）→ **可按 PID 查实际占用 GPU UUID**，作为两阶段确认的独立证据；
  3. `/usr/lib/x86_64-linux-gnu/libnvidia-ml.so.450.57` 存在 → 如需可用 ctypes 调 NVML（`nvmlDeviceGetUUID` 等）但需自行封装，优先级低于 nvidia-smi。
- 建议两阶段确认协议（Stage 3）：Controller 发放 `lease{lease_id, gpu_uuid=GPU-xxx}` → Runner 以 `CUDA_VISIBLE_DEVICES=GPU-xxx` 启动（CUDA 11.0 支持 UUID 形式；若需兼容可回退 `CUDA_VISIBLE_DEVICES=<index>` + 立即校验）→ 启动后 10–60s 内轮询 `nvidia-smi --query-compute-apps=pid,gpu_uuid` 确认训练 PID 的 `gpu_uuid == lease.gpu_uuid`（必要时辅以 `ps -o pid,pgid,lstart` 核对进程身份）→ 不一致则 killpg + 标记 `QUARANTINED`。

### GPU Lease 唯一写入者协议（回应 Brain 第 3 点）
- **Controller = 唯一写入者**：`gpu_leases.json`（放本地 `autoresearch-lifecycle/`，与 state 同目录，原子写 + 版本号）；只有 Controller 主线程可把 lease 状态改为 GRANTED / IN_USE / RELEASING / RELEASED / EXPIRED / QUARANTINED。
- **Runner = 只读事实报告者**：在服务器 `ar_runs/<sha12>/<stage>/<proto>_s<seed>/attempt<N>/` 写 `lease_report.json`（append/原子替换均可，内容为事实：`lease_id, gpu_uuid_requested, gpu_uuid_observed, pid, pgid, start_epoch, cmdline_hash, phase(STARTING|RUNNING|EXITED), exit_code, updated_utc`），并周期更新心跳；**Runner 永远不写 lease 状态、不得自行把 lease 标记 RELEASED**。
- Controller 通过 ssh 读取 report + `nvidia-smi --query-compute-apps` + `ps` 核验后决定状态迁移；释放前必须确认进程组已退出且该 PID 不再出现在 `query-compute-apps`；无法确认 → `QUARANTINED`（不自动复用）。
- Controller 重启：从 `gpu_leases.json` + 服务器 report/进程表重新核对（re-attach 或标 EXPIRED/QUARANTINED）。
- 磁盘硬门槛（Brain 第 3 点）：发放 lease 前 ssh 检查 `/data` 可用空间，低于阈值（建议 ≥100GB 或按 stage 估算 `200ep` 需更大，需实测后定）→ 拒绝/延迟分配，不进入训练。

---

## A1.4 `state.json` 单例字段全集与 lane 归属分类（回应 Brain 第 4 段要求）

实测当前 `state.json` 45 个顶层字段（2026-12-25 15:19，1,251,011 bytes），`candidates.C040` 46 个字段（候选级本身已在 `candidates` map 内）。

### A. 全局（保持全局，Controller 级/全研究共享）
`schema`, `schema_version`, `policy_version`, `gate_policy_version`, `created_at`, `updated_at`, `state_version`, `controller`, `controller_state`, `pid`, `controller_process_start_time`, `session_id`, `status`, `pause_reason`, `shutdown_reason`, `blocked_reason`, `stop_reason`, `hold_reason`, `consecutive_errors`, `consecutive_launch_failures`, `last_heartbeat`, `last_applied_event_seq`, `last_successful_event_seq`, `recovery_audit`, `resume_from_run_id`, `predecessor_run_id`, `deployment`, `control_note`, `seed_policy`, `memory_sync`, `foundation_sha`, `foundation_checkpoint`, `best_checkpoint`, `development_parent`, `pareto_archive`, `accepted`, `candidates`（全局 map；候选对象自带 per-candidate 字段）, `evidence_archive`（按 candidate keyed）, `next_index`（全局唯一分配器）, `baseline_measurement`。

### B. 必须改为 per-lane（当前是单例；代码引用计数为 `lifecycle.py` 内出现次数）
| 字段 | 当前出现 | 现状/风险 | 迁移到 |
|---|---|---|---|
| `current_candidate` | 20 处；6 次赋值 | 主循环 L3723 只读它；双 lane 必须每 lane 各自一个 | `lanes[lane].current_candidate`（顶层保留 A 的只读兼容别名或删除） |
| `pending_postmortem` | 11 处；8 次赋值 | 失败候选等待 postmortem；双 lane 会互覆盖 | `lanes[lane].pending_postmortem` |
| `evolve_task_id` | 8 处；5 次赋值 | 融合任务等待；同上 | `lanes[lane].evolve_task_id` |
| `postmortem_task_id` | 4 处；2 次赋值 | 非融合模式 postmortem 任务 | `lanes[lane].postmortem_task_id` |
| `postmortem_retry_after` | 3 处；2 次赋值 | 同上 | `lanes[lane].postmortem_retry_after` |
| `last_failed_candidate` | 6 处；3 次赋值 | `pick_next_from_failure` L2969 读它 | `lanes[lane].last_failed_candidate` |
| `worker_wakeup_requested` / `worker_wakeup_requested_utc` | 5 处；3+1 次赋值 | live 提示；双 lane 需按 lane 显示 | `lanes[lane].worker_wakeup_requested(_utc)` |
| （新增）`lane_state` | — | 当前无；需为每 lane 记录 IDLE/RESEARCHING/…/POSTMORTEM/NEXT_CANDIDATE | `lanes[lane].state` |
| （新增）`lane_paused` / 每 lane 错误 | — | 当前 `status=PAUSED_*` 全局；`current_error` 单例残留（C040 带 C039 错） | `lanes[lane].paused`, `lanes[lane].error{candidate_id,stage,message,utc}` |
| （新增）`experiment_handle` | — | 异步监督所需（A1.1.1） | `lanes[lane].experiment_handle`（或全局 `experiments` map 按 experiment_id） |
| `brain_control`（文件 `brain_control.json`） | — | 现为全局 hold/stop（整机）；建议保留全局，可选 per-lane `hold_lanes` | 文件保持 + 可选扩展 |

### C. 候选级（已在 `candidates[cid]`，无需搬到 lane，但**调度循环/恢复逻辑必须按 lane 迭代**）
候选内已有 per-candidate 状态字段：`status`（`stage10_running`/`stage10_verify_retry`/`stage10_sync_pending`/`stage10_failed`/`stage30_running`/`stage30_failed`/`stage200_running`/`stage200_failed`/`accepted`/`agent_*` 等）、`stage_status`、`verify_attempts`、`infra_retry_count`、`agent_task_id`、`agent_session_id`、`postmortem_task_id`、`postmortem_done`、`retry_after_epoch`、`trials`、`stage10_summary`/`stage30_summary`/`stage200_summary`、`failure_context` 等 46 字段。
**但下列单例假设代码必须改为按 lane 遍历**（VERIFIED 行号）：
- 主循环 L3722–3805（只取 `state["current_candidate"]`）；
- `reconcile_startup` L619–667（L624 读 `current_candidate`，L641 `stage10_running` 直接改 retry）；
- `run_startup_recovery_audit` L3470–3516（L3417 单 `evolve_task_id`）；
- `maybe_run_evolve` L2895 / `maybe_run_postmortem` L2721 / `maybe_run_postmortem` 内 `postmortem_task_id`；
- `write_heartbeat` L486（`current_candidate` 单值）；
- `state_machine.sync_from_legacy` L416–511、`_project_candidate` L513–561（单 `current_candidate`/`current_stage`/`cells`；`current_error` 单值）；
- `write_ledger` / dashboard 渲染（单候选视图）；
- `validate_loop` / `run_validation` / `run_stage10_verification`（按 candidate 参数工作，但被主循环同步阻塞，需异步化，见 A1.1）；
- `live/LIVE/CURRENT_STATE.json` 结构：需 `lanes.{A,B}` 子视图 + 全局 `controller_status`，`current_error` 移入每 lane。
- `brain_control`：全局 hold/stop 可保留；若需单 lane 暂停，新增 `hold_lanes` 字段（Stage 1 可先不做）。
- `candidate archive`（`pareto_archive`/`best_checkpoint`/`development_parent`）：全局共享（选择父本时需跨 lane 可见）；`accepted` 全局唯一；保留。

### D. 兼容迁移
`migrate_state`：若无 `lanes` → 建 `lanes={"A": {从顶层 current_candidate/pending_postmortem/evolve_task_id/postmortem_task_id/postmortem_retry_after/last_failed_candidate/worker_wakeup_requested(_utc) 拷贝}, "B": 空初始}` + `active_lanes=["A"]`；顶层旧字段保留只读镜像一个版本周期（或写兼容别名），新代码只读写 `lanes[lane]`。

---

## A1.5 跨 lane 只读研究注册表（回应 Brain 第 5 点，schema 草案）

由 Controller 在主循环/事件驱动下生成（唯一 writer），放 `autoresearch-lifecycle/shared_research_registry/`（同时作为 `memory_snapshots` 同级只读产物打进每次任务 `_ctx` 的 `peer_registry_path` + `peer_registry_sha256`）：

```
shared_research_registry/
  registry_version.json          # {"version": int, "generated_utc": str, "controller_run_id": str,
                                 #  "lanes": ["A","B"], "lane_snapshots": {"A": "lane_A_<ver>.json", "B": "..."},
                                 #  "sha256": {"lane_A_<ver>.json": "...", ...}}
  lane_A_<ver>.json              # 单 lane 快照（不可变，按 version 命名，Worker 只读固定版本）
  lane_B_<ver>.json
```

单 lane 快照字段（只含可公开的科研状态，不含 claim_token/内部密钥）：
```
{
  "lane_id": "A",
  "snapshot_version": 17,
  "generated_utc": "...",
  "current_candidate": {
    "candidate_id": "C041", "candidate_sha": "...", "parent_candidate": "C015",
    "direction": "...", "research_question": "...", "failure_model": "...",
    "core_math_mechanism": "...", "key_modules": ["src/approach/..."],
    "stage": "10ep", "stage_status": "...",
    "research_spec_sha256": "...", "candidate_card_sha256": "...",
    "falsified_directions": ["..."],
    "evidence_refs": {"stage10_evidence_commit": "...", "gate_verdict": "..."}
  },
  "recent_failed_candidates": [ {"candidate_id": "...", "direction": "...", "failure_model": "...", "verdict": "..."} ],
  "open_directions": ["..."],
  "do_not_repeat": ["..."]
}
```
- Worker 读取方式：`_ctx["peer_registry"] = {"path": ..., "sha256": ..., "version": N}`，只能 `Read` 该固定版本文件；**禁止读/写另一 lane 的 worktree、evidence 目录、`_ctx`/`_out` 或 live 可变文件**。
- Controller 在 Worker 提交候选设计后做"研究独立性/相似性检查"：比较 `research_question/failure_model/core_math_mechanism/key_modules` 与另一 lane 的当前/最近候选（只做重复性告警/拒绝，不替 Worker 定方向）。
- 与现有 `memory_snapshots` 的关系：`memory_snapshots` 继续承载研究记忆（Layer 1/2/3）；本 registry 是"跨 lane 当前在研状态"的只读视图，二者都由 Controller 生成并带 SHA 校验。

---

## A1.6 对 Stage 1 任务书的调整建议（配合 Brain 的 6 条不可绕过验收）

按 Brain 指示，不启动任何实现；仅列 Stage 1 详细任务书应包含的边界（供 Brain 打磨任务书时引用）：
1. **先修队列事务**（Brain 验收 1）：统一锁域 + OS 锁/owner 校验 + generation 单调 + submit 锁内复核 + output/done 崩溃恢复 + `renew_lease` 固定 TTL；配 1000 次并发交错/崩溃/强拆测试。**在 queue 事务测试全绿前不进入 lane 状态迁移。**
2. **单例字段边界**（验收 2）：按 A1.4 全表迁移 `lanes{A,B}`，`migrate_state` 兼容旧 state；所有单例假设点（主循环/reconcile/startup audit/heartbeat/live 视图/ledger）改按 lane 遍历；`current_error` 移入 per-lane；新增 `lanes.enabled=["A"]` 开关（默认单 lane）。
3. **Controller 异步 Experiment 监督**（验收 3）：按 A1.1.1 设计（主线程不再 `proc.wait()`；experiment handles 持久化；poll 轮询；stop 响应 ≤ 轮询周期；崩溃 re-attach）；必须先在 Stage 1 完成**设计评审 + 单 lane 异步化回归**（仍单 lane 运行，但主循环不再被 stage 阻塞），Stage 3 再与 GPU lease 结合。
4. **GPU lease 协议**（验收 4）：Controller 唯一 writer；Runner 只报事实；nvidia-smi `query-compute-apps` 两阶段核对（不依赖 torch uuid）；释放前进程确认；QUARANTINED；Controller 重启对账；`/data` 磁盘硬门槛。
5. **双 Worker 顶层模型与隔离**（验收 5）：顶层模型由用户/ Brain 决定（Brain 倾向两个顶层 Worker 直接用高能力科研模型如 Kimi K3.1 Pro，而非子代理）；Stage 2 需实测 WorkBuddy 不同 cwd 自动化并发能力（或 headless worker 备选）；共享注册表按 A1.5。
6. **隔离测试环境**（验收 6）：全部单 lane 回归与双 lane 故障注入在独立测试目录/沙箱 `--root` + 假 GPU/模拟 runner 上进行；不触碰生产 `autoresearch-lifecycle`、不碰 C040/C041 正式实验。

---

## A1.7 本轮只读性
- 未修改 `glial-bicyc` 仓库（`git status --porcelain` 空）、未修改 state/queue/prompt/自动化/服务器任何文件或进程；仅新增本附页文档并上传 GitHub。
- 服务器侧仅执行 `nvidia-smi` 查询与 `CUDA_VISIBLE_DEVICES=''` 的 Python 属性查询（未初始化 CUDA、未启动训练）。
