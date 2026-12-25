# STAGE 1C — 异步 Experiment 监督设计说明（Experiment Handle / 状态机 / 单写者 / 恢复 / 资源接口）

- 项目：`HUX3273/glial-bicyc`
- 代码分支：`executor/h6-stage1`，基线 `d19df2cb1acd4a80342fc9aed950032aa3ceb218`
- 对应 commit：`5ba6b733aa535f8242e4a6813db513fb2afbd071`（Stage 1C）
- 相关文件（SHA256）：
  - `tools/autoresearch/lifecycle.py` — `e9f950589c3131d99901c06179bf5fde0c48d940aff240c0f7eca1ee5e6f9b2c`（224,251 B，4574 行）
  - `tools/autoresearch/experiment_supervisor.py`（新增）— `08d68cab90e3ca6e80de36afe192ba3d3eb7cdc6b3cd657693219724f61f4f9f`（9,897 B，262 行）
  - `tools/autoresearch/state_machine.py` — `f41585b1c7aef429457042bb99e900cf9b183c385db9b4240f7e1061c3fc30fb`
- 标注约定：**[VERIFIED]** = 本阶段测试/静态检查/运行时实测已证实；**[INFERRED]** = 由代码结构/既有语义推导、未单独注入验证；**[UNKNOWN]** = 本阶段未验证、留待后续 Stage；**[BLOCKED]** = 受边界约束未执行。

---

## 1. 设计目标与硬约束

Stage 1C 要解决的核心问题是 Addendum A1 确认的 Controller 同步阻塞：基线 `lifecycle.py` 在 10ep（`proc.wait(5400)`）与 30ep/200ep（`run_validation` 内 `proc.wait()` 无超时）期间把主循环卡死，无法响应 stop、无法并行监督多个 Experiment、崩溃后无持久身份可恢复。

设计硬约束（全部来自 Stage 1 任务书与 Brain 裁定）：

1. **单一写者不变**：`state.json`、`events.jsonl`、`live/LIVE/EVENT_LOG.jsonl`、`CURRENT_STATE.json`、研究记忆、Gate 决策仍只由 Controller 主线程写。Supervisor 只负责"生/等/杀/记事实"。
2. **主循环永不阻塞在实验进程上**：`lifecycle.py` 内不得出现 `proc.wait(` 与 `Popen(`（静态断言）；单步 `_step_lane` 只做启动或状态检查，立即返回。
3. **身份持久化**：每个正式实验有全局唯一 `experiment_id` 与持久 Handle（含代码 SHA、配置/数据集/基线身份、协议、seeds、epochs、pid、deadline），跨 Controller 重启可恢复且不重复启动、不串线。
4. **失败语义分层**：进程退出 ≠ 实验成功 ≠ 结果合法 ≠ Evidence 同步 ≠ Gate 通过；基础设施失败（崩溃/超时/无结果）只能进入 `INFRA_RETRYING` 重试同候选，绝不转成 `ALGORITHM_GATE_FAILED`。
5. **状态未知时 fail-closed**：无法确认进程状态的 Handle 进入 `QUARANTINED` 并暂停该候选，不盲目重启。
6. **单 Lane 兼容**：`lanes.enabled=["A"]`；10ep/30ep/200ep 的 Gate、Evidence、decision、canonical metrics 逻辑保持原样，仅把"等待"改为异步监督。

---

## 2. 组件与数据流

```
Controller main thread (sole writer: state.json / EVENT_LOG / CURRENT_STATE / memory / Gate)
│
├─ main loop (lifecycle.py L4435+)
│   ├─ write_heartbeat(state)  ← 含 lanes / experiments / main_loop_iteration
│   ├─ stop checks (STOP_CONTROLLER / SIGTERM / brain stop) ──► _cancel_active_experiments_for_stop(state)
│   ├─ state["main_loop_iteration"] += 1
│   ├─ _poll_experiments(state)                        (L2792)
│   │     ├─ sup.poll_events()  (非阻塞 queue.get_nowait)
│   │     ├─ deadline 超时 → sup.cancel(eid) → 合成 rc=124/timed_out 事件
│   │     └─ 逐事件 → _finish_stage10_experiment / _finish_validation_experiment
│   │                 → _finalize_validation_success → _deactivate_experiment → release → save_state
│   └─ for lane in _lane_ids(state): _step_lane(state, lane)   (L4228)
│         ├─ stage10_running  → _launch_stage10_experiment(state, cand)  (L2629)
│         ├─ stage30_running  → validate_step(state, cand, "30ep")       (L3720)
│         └─ stage200_running → validate_step(state, cand, "200ep")
│               └─ _start_experiment(state, cand, stage, policy, attempt) (L2561)
│                     ├─ 生成 EXP-<cid>-<stage>-<attempt>-<uuid8>
│                     ├─ _experiment_identity_fields(cand, stage)  (L2528)
│                     ├─ _resource_scheduler().request(...)  → RESOURCE_GRANTED
│                     ├─ _supervisor().start(spec)           → Popen + daemon watcher
│                     └─ state["experiments"][eid] = rec; cand["active_experiment_id"]; lane["active_experiment_ids"]
│
└─ ExperimentSupervisor (experiment_supervisor.py, background only)
      ├─ start(spec)  L117 : Popen(stdout=log, CREATE_NEW_PROCESS_GROUP / start_new_session)
      │                       写 experiments/<eid>.handle.json (tmp+os.replace)
      │                       启动 daemon thread _watch_proc(eid, proc)
      ├─ _watch_proc  L153 : proc.wait()  → queue.put({"event":"exited", rc, ...})
      ├─ attach(handle) L162: 重启后按 pid 轮询 _watch_pid (0.5s) → queue.put(exited, rc=None, attached=True)
      ├─ poll_events() L187: 排空 queue，返回列表
      ├─ is_alive(eid) L196
      └─ cancel(eid)/cancel_all L206/L256: Windows taskkill /F /T /PID；POSIX killpg；确认死亡
```

- Supervisor **不写** `state.json`、`EVENT_LOG`、`CURRENT_STATE`、memory、Gate（静态测试 `test_static_no_blocking_wait_in_lifecycle` 断言 supervisor 正文不含 `save_state`/`live_event`/`EVENT_LOG`/`record_decision`/`state.json`）。**[VERIFIED]**
- 进程退出事件只进入内存 `queue.Queue`；即使 Controller 在事件消费前崩溃，Handle 已先持久化到 `state.json` 与 `experiments/<eid>.handle.json`，重启后由 `_reconcile_experiment_handles` 依据 pid/结果文件恢复语义。**[VERIFIED]**

---

## 3. Experiment Handle 持久化模型

### 3.1 唯一 ID

`experiment_id = "EXP-%s-%s-%d-%s" % (candidate_id, stage, attempt, uuid4().hex[:8])`（`_start_experiment` L2570）。候选、阶段、尝试次数 + 随机后缀保证跨重启/重试全局唯一，不会出现"同候选同阶段第二次尝试复用旧 ID"。

### 3.2 Handle 字段（`state["experiments"][experiment_id]`）

| 字段 | 类型 | 写入时机 | 说明 |
|---|---|---|---|
| `experiment_id` | str | 创建 | 全局唯一 ID |
| `run_id` | str | 创建 | 创建该实验的 Controller run_id |
| `lane_id` | str | 创建 | `"A"`（Stage 1 仅 A 启用） |
| `candidate_id` | str | 创建 | 候选 ID |
| `candidate_sha` | str | 创建 | 候选代码 commit SHA |
| `stage` | str | 创建 | `10ep` / `30ep` / `200ep` |
| `attempt` | int | 创建 | 同候选同阶段尝试序号 |
| `protocols` | list | 创建 | `["P0","P3"]` |
| `seeds` | list[int] | 创建 | 由 `R.seed_policy_for_stage(stage, CFG)` 解析 |
| `epochs` | int | 创建 | 来自 `stage_config.json` 对应阶段 |
| `code_sha` | str | 创建 | 同 `candidate_sha`（身份字段） |
| `config_sha256` | str | 创建 | 期望实验身份 `file_hashes.stage_config` |
| `dataset_identity` | str | 创建 | 期望实验身份 `file_hashes.dataset_config` |
| `baseline_identity` | str | 创建 | 期望实验身份 `file_hashes.b0_reference` |
| `experiment_identity_hash` | str | 创建 | `_expected_experiment_identity(...).identity_hash` |
| `pid` / `pgid` | int | 启动后 | 子进程 PID / 进程组（POSIX）或进程组（Windows） |
| `started_utc` / `started_epoch` | str/float | 启动后 | 实际 Popen 时间 |
| `created_epoch` | float | 创建 | Handle 创建时间 |
| `deadline_epoch` | float | 创建 | `now + timeout_s`；10ep = `job_timeout_seconds(3600)+1800`；30/200ep = `max(24h, job_timeout_seconds+1800)` |
| `log_path` | str | 创建 | `reports/verify_10ep_<cid>.log` 或 `reports/validation_<cid>_<stage>.log` |
| `result_path` | str | 创建 | `verify/<sha12>/result.json` 或 `validation/<cid>/<stage>/result.json` |
| `state` | str | 状态机推进 | 见 §4 |
| `resource_state` | str | 创建/请求 | `CREATED` → `RESOURCE_GRANTED`（或 `RESOURCE_DENIED`） |
| `lease_id` | str/null | 请求 | Stage 1 为 `null`（NullGpuScheduler） |
| `resource_detail` | str | 请求 | `stage1_null_gpu_scheduler` |
| `finished_utc` / `rc` | str/int | 退出事件 | 完成事实 |
| `reattached_utc` | str | 恢复 | 重启后重新附着时间 |
| `timeout_confirmed_dead` | bool | 超时取消 | deadline 触发时进程树是否确认死亡 |
| `cancel_confirmed_dead` / `cancelled_utc` | bool/str | stop 取消 | stop 路径取消事实 |
| `spawn_error` / `resource_error` | str | 异常 | 启动/资源失败诊断 |

> 注：`_experiment_identity_fields` 在 `_expected_experiment_identity` 异常时返回空身份（fail-safe，不阻塞创建），此时后续 Gate/Evidence 的既有身份校验逻辑仍会独立拦截（原逻辑未改）。

### 3.3 与候选/Lane 的关联

- 候选：`cand["active_experiment_id"] = eid`；实验终止（完成/取消/隔离）时由 `_deactivate_experiment`（L2547）移除。
- Lane：`lanes[lane_id]["active_experiment_ids"]` 为排序去重列表；`_deactivate_experiment` 同步移除。
- 事实文件：`autoresearch-lifecycle/experiments/<eid>.handle.json`（Supervisor 写，tmp + `os.replace`，仅作执行事实留档；权威状态仍是 `state.json`）。

---

## 4. 实验状态机

### 4.1 正常路径

```
CREATED ──► RESOURCE_GRANTED ──► PROCESS_STARTED ──► PROCESS_EXITED ──► RESULT_VALIDATED ──► EVIDENCE_SYNCED ──► GATE_EVALUATED
   │              │                    │                   │                    │                   │
   │              │                    │                   │                    │                   └─(30/200ep 成功: _finalize_validation_success 内完成 Evidence+Gate)
   │              │                    │                   │                    └─(10ep: R.evaluate_gate 通过 → archive/complete → GATE_EVALUATED)
   │              │                    │                   └─(rc!=0 / 无 artifact / artifact 非法 → RESULT_INVALID 或 INFRA_RETRYING)
   │              │                    └─(spawn 异常 → PROCESS_LOST)
   │              └─(request 异常 → RESOURCE_DENIED + PROCESS_LOST)
   └─(每步由主线程推进并 save_state)
```

说明（如实标注实现落点）：
- 主线程在 `_poll_experiments` 中把事件对应 Handle 从 `PROCESS_STARTED` 推进到 `PROCESS_EXITED`，然后调用完成处理器；完成处理器内部完成 Gate 评估、Evidence 同步与 decision 记录（复用原 `_finish_stage10_experiment` / `_finalize_validation_success` 逻辑，**未改** Gate/Evidence/canonical metrics 代码）。
- 10ep 成功路径：`_finish_stage10_experiment` 末尾置 `exp_rec["state"] = "GATE_EVALUATED"`（L2782）；若候选进入 `stage30_running`/`stage10_failed`/`stage10_sync_pending`/`accepted`，`_poll_experiments` 保持 `GATE_EVALUATED`，否则置 `RESULT_INVALID`（L2833–2838）。
- 30ep/200ep 成功路径：`_finalize_validation_success` 完成后由 `_poll_experiments` 调用 `_deactivate_experiment(state, cand, rec, terminal_state=rec.get("state"))`；`_finalize_validation_success` 内部完成 `sync_stage_evidence_blocking`、`_verified_evidence_gate`、`record_decision`（原逻辑与重试上限 20 保留）。`RESULT_VALIDATED`/`EVIDENCE_SYNCED` 作为语义阶段存在于完成处理器流程，落盘终态统一记为 `GATE_EVALUATED`（终态集合与恢复判定以此为准）。**[VERIFIED by code inspection + tests]**

### 4.2 失败/终止态

| 状态 | 触发 | 候选/队列后续 | 是否自动重启实验 |
|---|---|---|---|
| `INFRA_RETRYING` | 10ep/30ep/200ep 进程退出 rc≠0、超时（`timed_out=True`）、无结果或结果身份不匹配 | 候选保持 `stage10_verify_retry`（或 `stage30_running`/`stage200_running`）+ `retry_after_epoch` 退避；`stage_status=EXPERIMENT_INCOMPLETE` 等分类；`infra_retry_count++` | 是，按退避重试**同候选**，新 `experiment_id` |
| `RESULT_INVALID` | 10ep 事件后候选状态不在成功集合；或 30/200ep Gate verdict 非 `STAGE_PASSED`/`ALGORITHM_GATE_FAILED`；或 Handle 找不到候选 | 候选进入既有重试/失败路径；`stage_status` 记录分类 | 是（按既有策略） |
| `CANCELLED` | stop（STOP_CONTROLLER/SIGTERM/brain stop）或退出事件带 `cancelled` | 候选保留 `active_experiment_id` 已移除；`cancel_confirmed_dead` 记录 | 否（需人工/下次启动恢复） |
| `TIMEOUT` | 语义上的超时终态（当前实现超时事件以 `rc=124, timed_out=True` 进入 `INFRA_RETRYING` 路径并 `timeout_confirmed_dead` 记录；终态集合保留 `TIMEOUT` 供恢复判定识别） | 同 INFRA_RETRYING | 是（退避重试） |
| `QUARANTINED` | 恢复时 Handle 无 pid / 候选缺失 / 阶段未知；进程状态无法确定 | 候选置 `experiment_quarantined`，`_step_lane` 将 Controller 置 `PAUSED_EXPERIMENT_QUARANTINED`；lane error 记录 `QUARANTINED` | **否**（fail-closed，人工介入） |
| `PROCESS_LOST` | Popen/资源请求异常 | 立即走失败处理器（rc=-1），按 infra retry | 是（同候选退避重试） |

**关键不变量**：`rc=2`（如远端实验未完成）或 `rc=0` 但无合法 artifact 只会被分类为 `EXPERIMENT_INCOMPLETE`/`INFRA_RETRYING`，测试断言 `stage_status != "ALGORITHM_GATE_FAILED"`。**[VERIFIED `test_10ep_finish_compat_with_real_fixture`、`test_30ep_200ep_validation_step_and_finish`]**

---

## 5. Supervisor 线程模型与单写者边界

### 5.1 线程与事件协议

- `start(spec)`（`experiment_supervisor.py` L117）：打开日志文件（append）→ `subprocess.Popen(cmd, cwd=repo, stdin=DEVNULL, stdout=log, stderr=STDOUT, creationflags=NO_WINDOW|CREATE_NEW_PROCESS_GROUP / start_new_session)` → 记录 `pid/pgid/started_epoch/state=PROCESS_STARTED` → 原子写 fact 文件 → 启动 daemon 线程 `_watch_proc`。**`start()` 自身不做任何等待**（测试实测两次启动总耗时 < 1s）。**[VERIFIED]**
- `_watch_proc`（L153）：仅执行 `proc.wait()`，把 `{"event":"exited","experiment_id","rc","finished_epoch","pid_gone":true,"cancelled"}` 放入 `queue.Queue`。daemon 线程随进程退出，不阻止 Controller 退出。
- `poll_events()`（L187）：`get_nowait()` 循环排空，绝不阻塞。
- `attach(handle)`（L162）：Controller 重启后内存中没有 `Popen` 对象，改为按 `pid` 轮询 `pid_alive`（0.5s 间隔）；进程消失后放入 `{"event":"exited","rc":null,"attached":true}`。此时结果是否可消费由主线程依据结果文件与身份校验决定（`_reconcile_experiment_handles` 在启动时已先行处理死进程；attach 仅用于存活进程）。
- `cancel(eid, grace=3.0)`（L206）：Windows `taskkill /F /T /PID`（杀进程树）；POSIX `os.killpg(pid, SIGTERM)` → 宽限期后 `SIGKILL` / 再 taskkill；返回是否确认死亡。`cancel_all` 遍历所有已知 pid/proc。
- `pid_alive(pid)`（L36）：Windows `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` + `GetExitCodeProcess == 259`；POSIX `os.kill(pid, 0)`（`PermissionError` 视为存活）。不信任陈旧 PID 文件。

### 5.2 唯一写者约束

| 资源 | 唯一写者 | Supervisor 行为 |
|---|---|---|
| `state.json` | Controller 主线程（`save_state`） | 只读不写；仅在创建/结束时由主线程写入 Handle |
| `events.jsonl` / `LIVE/EVENT_LOG.jsonl` | Controller 主线程（`log_event`/`live_event`） | 不写（静态断言） |
| `CURRENT_STATE.json` / memory / Gate | Controller 主线程 / `state_machine` | 不写（静态断言） |
| `experiments/<eid>.handle.json` | Supervisor | 写执行事实（tmp + `os.replace`） |
| 子进程 stdout/stderr | Supervisor 打开日志句柄交给子进程 | 不解析日志，不做 Gate 判定 |

### 5.3 主循环集成（非阻塞）

- 每轮循环先 `_poll_experiments(state)`（L4520），再按 `_lane_ids(state)` 遍历 `_step_lane`（L4523–4525）；`main_loop_iteration` 每轮 +1 并写入 `heartbeat.json` 的 `main_loop_iteration` / `main_loop_last_iter_utc` / `experiments`。
- `_step_lane` 的 `stage10_running` 分支（L4279–4284）：若 `cand["active_experiment_id"]` 对应 Handle 仍处活动态则**不启动**；否则调用 `_launch_stage10_experiment`（立即返回）。`validate_step`（L3725–3731）同样先检查活动 Handle，存在即返回 `False`；再检查 `retry_after_epoch` 退避。
- 启动后立即 `save_state(state)`，随后主循环进入空闲 sleep（`_loop_idle_sleep()`），期间 stop 文件/信号每轮被检查；实验运行期间主循环持续以秒级节拍轮询。**[VERIFIED 静态 + `test_controller_loop_launch_poll_no_duplicate`]**
- `run_stage10_verification` 保留为兼容包装（L2787–2789），只做非阻塞 launch；`validate_loop`、`run_validation`、`_execute_10ep_measurement` 已从 `lifecycle.py` 移除（静态断言）。

---

## 6. Stop 与崩溃恢复

### 6.1 正常 Stop

三个 stop 路径均先调用 `_cancel_active_experiments_for_stop(state)`（L4209）：
1. `STOP_CONTROLLER` 文件或 SIGINT/SIGTERM/SIGBREAK（主循环 L4442–4455）；
2. brain control `stop_requested`（L4469–4479）；
3. （hold 路径不取消实验，仅暂停派发；实验监督仍由 `_poll_experiments` 在主循环中继续？——注意：`PAUSED_BY_BRAIN` 分支在 L4489–4505 `continue`，不执行 `_poll_experiments`，因此 hold 期间完成事件留在队列，resume 后继续消费，Handle 保持 `PROCESS_STARTED`；这是有意的"暂停调度不丢事实"语义，标记 **[INFERRED]** 行为说明，未单独测试。）

`_cancel_active_experiments_for_stop` 对每个非终态 Handle 调用 `sup.cancel(eid, grace=2.0)`，写 `state="CANCELLED"`、`cancel_confirmed_dead`、`cancelled_utc`，然后 `save_state`。测试实测从调用到确认进程树死亡 < 5s（实际约 1–2s，远小于 30s 训练时长）。**[VERIFIED `test_stop_cancel_latency_and_process_tree`]**

### 6.2 启动恢复（Controller 崩溃/被杀后重启）

`main()` 顺序：`load_state` → `migrate_state`（含 `_migrate_lanes`）→ `detect_live_controller` → `reconcile_startup(state)` → `run_startup_recovery_audit`。`reconcile_startup` 内对每个 lane 调用 `_reconcile_experiment_handles(state)`（L2855；在 `reconcile_startup` 中按 lane 循环执行）。恢复决策矩阵：

| 持久 Handle 情况 | 判定依据 | 动作 | 结果 | 是否新起进程 |
|---|---|---|---|---|
| 终态（`GATE_EVALUATED`/`RESULT_INVALID`/`CANCELLED`/`QUARANTINED`/`TIMEOUT`） | state | 跳过 | 不变 | 否 |
| 候选不存在 | `candidates[cid]` 缺失 | `state="QUARANTINED"` | 不再处理 | 否 |
| `pid` 存活 | `ES.pid_alive(pid)` | `sup.attach(rec)`，`state="RUNNING"`，记 `reattached_utc`，`log_event("experiment_reattached")` | 继续监督同一进程；完成事件由 attach watcher 投递 | **否（不重复启动）** |
| `pid` 已死 + 结果完整合法 | 10ep：`stage10_gate_artifact(sha)`；30/200ep：`_validation_result_artifact(cand, stage)`（含 `ok`） | `state="PROCESS_EXITED"`, `rc=0`，调用正常完成处理器（走真实 Gate/Evidence/decision） | 消费已有结果，不重跑 | 否 |
| `pid` 已死 + 无结果/结果不合法 | 同上为 None/非法 | `state="PROCESS_EXITED"`, `rc=-1`，调用完成处理器 → 失败分类 | `INFRA_RETRYING`（10ep `stage10_verify_retry` / 30-200ep 退避），绝不判算法失败 | 否（随后按退避由主循环以新 attempt 重试） |
| `pid` 缺失 / 状态无法确定 | `pid` 为空 | `state="QUARANTINED"`；候选 `status="experiment_quarantined"`、`failure_reason`；lane error `QUARANTINED`；`log_event("experiment_quarantined")` | 主循环 `_step_lane` 置 `PAUSED_EXPERIMENT_QUARANTINED` | 否（fail-closed） |
| 阶段未知（非 10ep/30ep/200ep） | `stage` 字段 | `state="QUARANTINED"` | 同上 | 否 |

恢复完成后 `save_state(state)`；随后 `_step_lane` 因 `active_experiment_id` 仍指向未终结 Handle 而不会重复 launch。**[VERIFIED `test_crash_recovery_reattach_no_duplicate`、`test_crash_recovery_dead_process_result_and_no_result`]**

---

## 7. 资源接口（Stage 1 仅接口，GPU lease 属 Stage 3）

`experiment_supervisor.py` L69 `NullGpuScheduler`：

```python
request(lane_id, candidate_id, stage, experiment_id, **kw)
  -> {"granted": True, "lease_id": None, "resource": "local-unmanaged",
      "state": "RESOURCE_GRANTED", "detail": "stage1_null_gpu_scheduler"}
release(experiment_id, reason="") -> {"ok": True, "state": "RELEASED", "reason": reason}
check_disk_headroom(min_free_gb=None)
  -> {"ok": True, "status": "UNCHECKED_STAGE1", "min_free_gb": min_free_gb}
```

- 调用点：`_start_experiment` 在 Popen 前调用 `request`，失败则 `resource_state="RESOURCE_DENIED"`、`state="PROCESS_LOST"`、不启动子进程；`_poll_experiments` 在完成/取消/隔离后调用 `release`。`check_disk_headroom` 目前无调用方（Stage 3 在 launch 前接入）。
- 本阶段**未实施**：真实 GPU UUID lease、租约账本、两阶段确认（进程↔GPU UUID 映射）、磁盘 headroom 阈值、Runner 侧 GPU 分配改造；生产 `.gpu_scheduler.lock` 与 Runner GPU 选择逻辑完全未动。
- Stage 3 契约（来自 Addendum A1，留给后续实现）：Controller 是 lease 状态唯一写者；Runner 只上报事实；训练环境 `jittor_env` 为 torch 1.12.1+cu102，`_CudaDeviceProperties` 无 `uuid` 属性且未安装 `pynvml`，两阶段核验须用 `nvidia-smi --query-compute-apps=pid,gpu_uuid`；任何不确定 → `QUARANTINED`。**[UNKNOWN — Stage 3 范围]**

---

## 8. 兼容性与不变量核对

| 不变量 | 落点 | 验证 |
|---|---|---|
| 10ep 完成仍走真实 `R.evaluate_gate` | `_finish_stage10_experiment` L2721 | `test_10ep_finish_compat_with_real_fixture`（真实历史 10ep `result.json`，verdict ∈ {STAGE_PASSED, ALGORITHM_GATE_FAILED}） |
| 30/200ep 身份校验（candidate_sha/stage/manifest_sha256/experiment_identity_hash）保留 | `_finish_validation_experiment` L3776–3800 | `test_30ep_200ep_validation_step_and_finish` + 静态检查 |
| Evidence 绑定 Gate 的 `_verified_evidence_gate` 与 20 次重试上限保留 | `_finalize_validation_success` L3941–3954 | 代码复用（未改），`[INFERRED]` 未单独注入绑定失败 |
| 失败分类函数 `R.classify_measurement_failure` 与重试上限/退避表未改 | `_finish_*` 调用原函数；`infra_policy` 读原配置 | 测试断言 rc=2/无 artifact → EXPERIMENT_INCOMPLETE、`stage30_running` 退避 |
| 候选状态字段（`stage10_running`/`stage10_verify_retry`/`stage30_running`/`stage200_running`）语义不变 | `_step_lane` L4262+ | 1B/1C 测试 |
| 不跨候选复用结果（按 `sha[:12]` / `cid/stage` 路径 + 身份校验） | 路径逻辑未改 | `[INFERRED]`（原逻辑保留） |
| 单写者：`lifecycle.py` 0 个 `proc.wait(` / `Popen(`；Supervisor 0 个 state 写入符号 | 静态断言 | `test_static_no_blocking_wait_in_lifecycle` |
| 取消后不再收到该实验完成回调 | `_poll_experiments` 对 `CANCELLED`/终态跳过 + `rec["state"]=="CANCELLED"` 分支 L2819 | `test_stop_cancel_latency_and_process_tree`（状态 CANCELLED） |

---

## 9. 边界与未验证事项

1. **[UNKNOWN]** 真实远端 SSH runner 在异步监督下的长跑、断线、sshd 对本地子进程被杀的 HUP 行为、远端孤儿进程清理（Stage 4/5 影子验证；本阶段仅本地假子进程 + 真实历史 result fixture）。
2. **[UNKNOWN]** 真实 10ep/30ep/200ep 训练时长与 `deadline_epoch` 阈值是否合适（当前沿用 `job_timeout_seconds+1800` / 24h 下限，未在生产实测）。
3. **[UNKNOWN]** `PAUSED_BY_BRAIN` 期间不轮询实验事件的行为（见 §6.1 注）未单独测试；resume 后事件仍在队列，理论上不丢失，但 attach watcher 的退出事件在长时间 hold 后是否仍正确投递未注入验证。
4. **[UNKNOWN]** Windows `taskkill /F /T` 对跨会话/远端 ssh 子进程树的覆盖度未测（测试覆盖本地 `python -c sleep` 进程树）。
5. **[UNKNOWN]** 多 Lane 并发实验（Lane B）未启用、未验证（Stage 2/3 范围）；`active_experiment_ids` 按 lane 记录已就绪。
6. **未改变**：Gate、canonical metrics、B0、seed policy、算法源码、evaluator、生产 state/queue/live/evidence/memory、WorkBuddy 自动化配置、Worker Prompt。
