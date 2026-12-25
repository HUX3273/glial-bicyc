# STAGE 1 — 测试矩阵（Test Matrix）

- 项目：`HUX3273/glial-bicyc`
- 代码分支 / commit：`executor/h6-stage1` @ `5ba6b733aa535f8242e4a6813db513fb2afbd071`（Stage 1A `6663eccc`、1B `c8899818`、1C `5ba6b733`；基线 `d19df2cb`）
- 被测代码 SHA256：
  - `session_agent.py` `5e5e4b541e89ab2a075b75772a40b590b317525e0e38809f87ad6d18b0437f17`（50,240 B）
  - `lifecycle.py` `e9f950589c3131d99901c06179bf5fde0c48d940aff240c0f7eca1ee5e6f9b2c`（224,251 B）
  - `state_machine.py` `f41585b1c7aef429457042bb99e900cf9b183c385db9b4240f7e1061c3fc30fb`（125,670 B）
  - `experiment_supervisor.py` `08d68cab90e3ca6e80de36afe192ba3d3eb7cdc6b3cd657693219724f61f4f9f`（9,897 B）
  - `stage_config.json` `4262b111727f2fd51805313d97e1f59b208371d306011be89a9f007e4b213221`
  - `identity_pins.json` `13ffeab6114e54f77659c45106b9c4d8fe6eb8931cf201f62b25dc14aff574d5`
- 测试文件（`tools/autoresearch_stage1_tests/`）：`worker_proc.py`（多进程 JSON-line 辅助子进程）、`test_stage1a_queue.py`（13 tests）、`test_stage1b_lane_state.py`（8 tests）、`test_stage1c_async_experiment.py`（10 tests）

## 0. 测试环境与记录口径

| 项 | 值 |
|---|---|
| 主机 OS | `Windows-11-10.0.26200-SP0` |
| 解释器 | `C:/Users/13219/.office-raccoon/agent/box-agent-runtime/runtime/python/python.exe` — Python 3.12.6，numpy 2.5.4（默认 `python` 无 numpy，无法跑 `evaluate_gate`，故统一用 runtime python） |
| 工作目录 | `D:/Desktop/H6 generalization/_stage1_wt`（独立 git worktree，`executor/h6-stage1`） |
| 运行命令 | `python -m unittest -v tools.autoresearch_stage1_tests.test_stage1a_queue` / `...test_stage1b_lane_state` / `...test_stage1c_async_experiment` |
| 运行时间（UTC） | 2026-12-25 07:46:03Z – 07:47:30Z（本地 UTC+8 15:46–15:47） |
| 隔离方式 | 所有测试使用 `tempfile.TemporaryDirectory()` 独立目录；不访问生产 `autoresearch-lifecycle`（1B 仅只读复制生产 `state.json` 到临时文件；1C 仅只读历史 10ep `result.json` fixture）；实验子进程为本地 `python -c "time.sleep(...)"` 假实验；`L.ROOT/LIFECYCLE/...` 全部重定向到临时目录并在 tearDown 还原 |
| 生产影响 | 零写入、零启动正式 GPU 实验、零触碰 Controller（PID 57120 全程 `RUNNING`） |

### 套件级结果

| 套件 | 用例数 | 结果 | 退出码 | 耗时 | 日志路径 | 日志 SHA256 |
|---|---|---|---|---|---|---|
| Stage 1A Queue | 13 | **OK** | 0 | 74.615s | `h6-worker-gate/stage1_logs/test_stage1a_queue_final.log` | `db0add4f6b1b088933045b40a02870a7c25814497033dfe47bf03f902d08d8cc` |
| Stage 1B Lane/State | 8 | **OK** | 0 | 1.377s | `h6-worker-gate/stage1_logs/test_stage1b_lane_state_final.log` | `c56e93c073e3efbb6541900c66f63563fe426e35004545c5f02b15fa2003776d` |
| Stage 1C Async | 10 | **OK** | 0 | 9.856s | `h6-worker-gate/stage1_logs/test_stage1c_async_experiment_final.log` | `038ec16a5a8b374ad2edcea8150cfc3794365b84322ecf243a6421739bc76f9f` |
| **合计** | **31** | **31/31 OK** | **0** | **85.848s** | 同上 | — |

> 所有 31 项均在最终 commit `5ba6b733` 对应工作树状态运行（1A/1B 在 1C 修改后复跑，日志 `*_final.log` 为复跑结果）。

---

## 1. Stage 1A — Queue 事务与锁安全（13 项）

| # | 测试名 | 输入 / 夹具 | 预期 | 实际 | 结果 |
|---|---|---|---|---|---|
| A01 | `test_two_processes_claim_same_task` | 1 个 pending task；2 个真实辅助子进程并发 `claim` | 恰好 1 个成功；最终 `status=claimed`、`generation=1`、`claim_token` 为胜者 token | 1 成功 1 失败；最终状态/generation/token 一致 | PASS |
| A02 | `test_1000_submit_reclaim_interleavings` | 1000 轮：主进程 claim → 过期租约 → 子进程 W1 `submit(generation=1)` 与 W2 `claim` 同时发出 | 每轮 submit 与 claim 恰一个成功；submit 先 → `done` 且 generation=1、output 存在；reclaim 先 → `claimed` 且 generation=3、output 不存在（旧 submit 未写脏文件） | 1000/1000 满足互斥；`submit_first=480, reclaim_first=520`；0 次双成功、0 次脏 output | PASS |
| A03 | `test_old_token_and_old_generation_rejected` | claim c1 → 过期 → reclaim → claim c2（gen=3）；用 c1 旧 token / c2 token+旧 gen=1 提交 | 两次均拒绝（token mismatch / generation mismatch）且无 output；用正确 token+gen=3 成功 → done | 两次均 `ok=False` 且错误信息含预期子串；output 不存在；正确提交成功 | PASS |
| A04 | `test_generation_regression_fail_closed` | 锁内写 gen=5 task 后尝试写 gen=3 记录 | `_write_task_locked` 抛 `RuntimeError`；`locks_audit.jsonl` 记 `generation_regression_refused`；磁盘仍 gen=5 | 异常抛出、审计存在、磁盘 generation=5 | PASS |
| A05 | `test_live_holder_not_preempted_by_old_mtime` | 子进程持锁 2.5s，主进程把 `.queue.lock` mtime 改到 1 小时前，再以 timeout=0.7 抢锁 | 活锁持有者不被旧 mtime 抢占：抢锁超时失败且耗时 ≥0.6s；释放后可获取 | 抛超时异常、耗时 ≥0.6s；释放后成功获取 | PASS |
| A06 | `test_dead_holder_released_by_os` | 子进程持锁后以退出码 17 直接崩溃（不释放） | OS 自动释放锁；新进程 timeout=2 内获取成功且耗时 <1.5s | 子进程 rc=17；新获取 <1.5s 成功 | PASS |
| A07 | `test_lock_owner_pid_reuse_fencing` | `lock_owner_is_alive` 输入：真实 pid+真实启动时间、真实 pid+偏移启动时间、不存在 pid、None | 仅第一项 True；其余 False（防 PID 复用） | True / False / False / False | PASS |
| A08 | `test_release_lock_meta_owner_check` | 锁文件元数据 owner_token="OTHER"；用 "MINE" 与 "OTHER" 分别调 `_release_lock_meta` | "MINE" 返回 False 且文件仍为 OTHER；"OTHER" 返回 True 且写入 released | False / 文件保持；True / released=true | PASS |
| A09 | `test_crash_after_output_valid_recovers_done` | (1) claimed task 已有合法 output 文件（无 done 状态）→ `recover_task_state`；(2) 过期 claimed + 合法 output → 新 `claim_task` | (1) `done_recovered`，status=done，claim_token=None，`recovered_from_hanging_output=true`；(2) claim 返回 None 且该 task 收敛 done | 均如预期；无重复执行 | PASS |
| A10 | `test_crash_invalid_output_quarantined_then_retry` | claimed task 的 output 写入 `{not valid json` | `output_quarantined`；原 output 移除并出现在 `tasks/.quarantine/`；task 仍 claimed；用原 token/gen=1 重新提交成功 → done | 如预期（隔离 + 可重试 + done） | PASS |
| A11 | `test_renew_fixed_ttl_and_fencing` | claim 后连续 3 次 `renew(extend=60)`；错误 token；正确 token+gen=99；正确 token+gen=1+extend=9999+max_ttl=60 | 每次 TTL 在 [50,61]s（固定 TTL 非累加）；错误 token/gen 返回 False；max_ttl 上限生效 TTL≤61s | 均满足；错误 token/gen 均 False | PASS |
| A12 | `test_cli_submit_requires_generation` | 子进程调用 `session_agent.py submit` 不带 `--generation` | 退出码 2；输出含 generation 提示 | rc=2；stderr/stdout 含 generation | PASS |
| A13 | `test_single_lock_domain_no_task_locks` | 完整 write→claim→submit 后列出 tasks 目录 `.lock` 文件；扫描源码 | 仅 `.queue.lock`；源码不含 `_task_lock_path` | 仅 `.queue.lock`；源码无 `_task_lock_path` | PASS |

---

## 2. Stage 1B — Lane 状态模型 / 迁移 / 错误隔离 / 注册表（8 项）

| # | 测试名 | 输入 / 夹具 | 预期 | 实际 | 结果 |
|---|---|---|---|---|---|
| B01 | `test_migration_lossless_idempotent_real_state_copy` | 只读复制生产 `state.json` 到临时文件；记录 8 个单例字段/candidates/evidence_archive/next_index/accepted/pareto；连续 `migrate_state` 两次；另测无 lanes 的最小 fresh state | 8 字段无损进入 `lanes.A`；A enabled / B disabled；所有候选 `lane_id="A"`；其余字段不变；两次迁移 JSON 规范化后逐字节相同；fresh state 也生成 A/B | 全部断言通过；幂等一致 | PASS |
| B02 | `test_lane_b_disabled_no_action` | 迁移后的真实 state 副本，向 lane B 放一个 `new` 候选并设 `lanes.B.current_candidate` | `_lane_ids(state)==["A"]`；`_step_lane(state,"B")` 返回 False 且候选完全未变；`include_disabled=True` 返回 A、B | 如预期，B 零动作 | PASS |
| B03 | `test_static_no_direct_singleton_writes` | 扫描 `lifecycle.py` 源码 | 8 个单例字段均无 `state["<key"] =` 直接赋值；存在 `_lane_ids(state)`、`_step_lane(state, _lid)`、`_migrate_lanes(state)` | 全部满足（0 直接写） | PASS |
| B04 | `test_current_error_per_lane_and_clear_on_new_candidate` | `state_machine.LiveState` 注入 lane A error(C101)、lane B 无 error；随后 lane A 新候选 C103（error=None）；再 lane B error(C102)；再 `clear_lane_error("B", C102)` | A error 正确投影且顶层 `current_error` 为 A 镜像；B 无 error；A 新候选清空 A error 与顶层镜像；B error 不污染 A/顶层；显式清除后 B error=None | 全部断言通过（修复跨候选残留） | PASS |
| B05 | `test_heartbeat_ledger_dashboard_lanes` | 迁移后的 state 副本；调用 `write_heartbeat`、`write_ledger`、`LiveState.sync_from_legacy` + `render_dashboard` | heartbeat 含 `lanes`(A,B)、`main_loop_iteration`、`current_candidate`=lane A 当前候选；LEDGER 含 `Lanes:`；dashboard 含 `## Lanes` 与 `controller_error` | 均存在且值正确 | PASS |
| B06 | `test_shared_registry_versioned_immutable_and_task_refs` | 迁移 state + 构造 C900（含 hypothesis/mechanism/changed_files/do_not_repeat 等）；`write_shared_research_registry` 连续 3 次（第 2 次不变，第 3 次改 hypothesis）；`prepare_task_refs` | 首次 version=1，生成 `lane_A_1.json`/`lane_B_1.json`/`registry_version.json`，sha256 与 meta 一致，A 候选字段/key_modules 正确，B disabled/current=null；第 2 次 `unchanged=True` 且 version 仍 1；第 3 次 version=2 且 v1 字节不变；task 注入 `peer_registry{version:2,path,sha256}` 且 `lanes.A.worker_wakeup_requested=True` | 全部断言通过 | PASS |
| B07 | `test_lane_queue_isolation_and_cli` | 写 lane A/B 各一 task；`list_tasks/claim_task` 按 lane；构造无 `lane_id` 的 legacy task；CLI `list --lane B` | 各自只看到本 lane；B 先 claim 得 B task、A 得 A task、A 再 claim 为 None；legacy 无 lane 视为 A 且不出现在 B；CLI 返回全为 B | 全部通过 | PASS |
| B08 | `test_pick_next_from_failure_lane_aware` | 迁移真实 state 副本；记录 next_index/lane B；`pick_next_from_failure(state, lane_id="A")` | 新候选 `lane_id="A"`；`lanes.A.current_candidate`=新 ID；next_index+1；lane B 不变；legacy `current_candidate` 镜像同步为新 ID | 全部通过（日志打印创建 C042 于测试临时 state，非生产） | PASS |

---

## 3. Stage 1C — 异步 Experiment 监督（10 项）

| # | 测试名 | 输入 / 夹具 | 预期 | 实际 | 结果 |
|---|---|---|---|---|---|
| C01 | `test_static_no_blocking_wait_in_lifecycle` | 扫描 `lifecycle.py` 与 `experiment_supervisor.py` 源码 | lifecycle 无 `proc.wait(`/`Popen(`/`validate_loop(`/`run_validation(`/`_execute_10ep_measurement(`，且含 supervisor/poll/reconcile/launch/validate_step 符号；supervisor 含 `proc.wait()`（后台线程）但正文无 `save_state`/`live_event`/`EVENT_LOG`/`record_decision`/`state.json` | 全部断言通过 | PASS |
| C02 | `test_multiple_simulated_experiments_concurrently` | 同一 Supervisor 启动 E1、E2（各 `time.sleep(1.2)`）；主线程在 0.6s 内循环迭代 | `start()` 总耗时 <1.0s；两者同时存活；主线程 0.6s 内 >5 次迭代；两者事件 rc=0；总耗时 <4.0s（真并发而非串行 2.4s+） | 启动 <1s、迭代 >5、双 rc=0、总耗时 <4s | PASS |
| C03 | `test_stop_cancel_latency_and_process_tree` | 启动 `sleep(30)` 实验 E_LONG；构造 state Handle 后调用 `_cancel_active_experiments_for_stop` | 耗时 <5s；`pid_alive` False；Handle `state=CANCELLED`、`cancel_confirmed_dead=True` | 耗时约 1–2s；进程死亡；状态与标记正确 | PASS |
| C04 | `test_controller_loop_launch_poll_no_duplicate` | 假实验 `sleep(0.9)`；`_step_lane` 启动；再次 `_step_lane`；主线程循环 `_poll_experiments` | 首次 `_step_lane` <1s 且生成 1 个 Handle（PROCESS_STARTED）；第二次不新增、`active_experiment_id` 不变；完成后回调恰好 1 次 rc=0、eid 匹配、候选移除 active、lane active 列表清空、Handle=GATE_EVALUATED | 全部通过 | PASS |
| C05 | `test_crash_recovery_reattach_no_duplicate` | 启动假实验 `sleep(1.6)` 后模拟 Controller 崩溃重启：替换全新 Supervisor，调用 `_reconcile_experiment_handles` | 不新增实验（仍 1 个）、pid 不变、状态 RUNNING/PROCESS_STARTED、有 `reattached_utc`；attach 后完成回调恰好 1 次 | 全部通过（无重复启动、单次完成） | PASS |
| C06 | `test_crash_recovery_dead_process_result_and_no_result` | (a) pid=999999 已死 + 合法结果；(b) pid=999999 已死 + 无结果；(c) pid=None | (a) 回调 rc=0；(b) 回调 rc=-1，仍 1 个 Handle，候选 `stage10_verify_retry`；(c) 不调用完成处理器，Handle=QUARANTINED，候选 `experiment_quarantined` | 三支均符合 | PASS |
| C07 | `test_deadline_timeout_cancels` | 启动 `sleep(20)`，把 Handle `deadline_epoch` 改为过去时间，调用 `_poll_experiments` | 回调恰好 1 次，rc=124、timed_out=True；进程被取消死亡 | 回调 (eid,124,True)；`pid_alive` False | PASS |
| C08 | `test_heartbeat_reflects_experiments` | state 含 RUNNING Handle；`write_heartbeat` | heartbeat.json 含 `experiments`，eid 状态 RUNNING | 通过 | PASS |
| C09 | `test_10ep_finish_compat_with_real_fixture` | 只读扫描生产 `autoresearch-lifecycle/verify/*/result.json` 选 `ok/10ep/seeds=[0]/v3_strict` fixture；(1) 调用 `_finish_stage10_experiment` rc=0；(2) rc=2 且无 artifact | (1) 真实 `R.evaluate_gate` 执行，verdict ∈ {STAGE_PASSED, ALGORITHM_GATE_FAILED}，Handle=GATE_EVALUATED；(2) 候选进入 `stage10_verify_retry`/`stage10_paused`，`stage_status != ALGORITHM_GATE_FAILED` | 均通过（(2) 日志分类 EXPERIMENT_INCOMPLETE 重试 15s） | PASS |
| C10 | `test_30ep_200ep_validation_step_and_finish` | 假实验 `sleep(0.4)`；30ep：`validate_step` 两次 → 轮询完成；200ep：`validate_step` 启动 | 首次 launch <1s 且 Handle stage=30ep；第二次不 relaunch；完成后无 artifact rc=0 → `INFRA_RETRYING`、`stage_status=EXPERIMENT_INCOMPLETE`、`retry_after_epoch` 在未来、候选仍 `stage30_running`；200ep 同样异步创建 Handle | 全部通过 | PASS |

---

## 4. 静态/一致性检查记录

| 检查 | 方法 | 结果 | 时间（UTC） |
|---|---|---|---|
| identity pins 树校验 | `lifecycle.check_identity_pins_tree()`（runtime python，`_stage1_wt`） | `(True, [])` | 2026-12-25T07:50:31Z 附近 |
| `lifecycle.py` 无阻塞等待 | C01 静态断言 | 0 个 `proc.wait(` / `Popen(` | 07:47:30Z（C01） |
| Supervisor 无状态写入 | C01 静态断言（排除 docstring） | 0 个禁用符号 | 07:47:30Z（C01） |
| 单例字段无直接写 | B03 静态断言 | 0 个 `state["<singleton>"] =` | 07:47:19Z（B03） |
| 统一锁域 | A13 静态 + 运行时目录 | 仅 `.queue.lock`；无 `_task_lock_path` | 07:47:18Z（A13） |
| 代码差异统计 | `git diff --stat d19df2cb..5ba6b733` | 10 files changed, +3259 / −588（新增 `experiment_supervisor.py`、4 个测试文件） | 2026-12-25 |
| 远端分支一致性 | `git ls-remote origin refs/heads/executor/h6-stage1` | `5ba6b733aa535f8242e4a6813db513fb2afbd071`（与本地 HEAD 一致） | 2026-12-25T07:50Z |
| 生产仓库未被改动 | `glial-bicyc` `git rev-parse --abbrev-ref HEAD` / `HEAD` / `git status --short` | `ar/C041-10ep` @ `d19df2cb`，工作树干净 | 2026-12-25T07:50Z |
| 生产 Controller 存活 | `tasklist /FI "PID eq 57120"` + state.json | python.exe PID 57120 存活；status RUNNING / IMPLEMENTING_CANDIDATE / C041（state 最后更新 07:22:20Z，C041 实现阶段） | 2026-12-25T07:50Z |

---

## 5. 需求覆盖映射（任务书 §8 综合回归）

| 任务书要求 | 覆盖测试 | 状态 |
|---|---|---|
| Queue 事务/竞态/崩溃恢复/generation fencing/锁所有权 | A01–A13 | VERIFIED |
| 旧 state 迁移无损、幂等、单 Lane 兼容、Lane B disabled | B01、B02、B05、B08 | VERIFIED |
| 单例字段归属完成、error 不跨候选/跨 lane | B03、B04 | VERIFIED |
| 跨 lane 只读注册表版本/不可变/任务引用 | B06 | VERIFIED |
| Controller 主循环非阻塞、并发实验、stop、restart/reattach | C01–C07 | VERIFIED（本地假实验） |
| Experiment 身份不串线、唯一写者 | C01、C04、C05、C06 | VERIFIED（静态+模拟） |
| Evidence/Gate/canonical metrics 未改、10ep 兼容 | C09、C10 + 代码复用 | VERIFIED（10ep 真实 fixture；30/200ep 失败路径） |
| 失败分类/重试语义保持 | C09(2)、C10 | VERIFIED |
| 旧版行为兼容（output schema / Evidence / candidate lifecycle） | A09–A11、B01、C09 | VERIFIED（核心路径） |
| 生产零触碰 | 见 §4 | VERIFIED |

## 6. 未覆盖 / 留待后续（诚实边界）

1. **[UNKNOWN]** 真实远端 SSH runner / 真实 10ep/30ep/200ep 长跑与超时（Stage 4/5）。
2. **[UNKNOWN]** 真实 GPU lease 与磁盘 headroom（Stage 3；当前 `NullGpuScheduler`）。
3. **[UNKNOWN]** 真实 WorkBuddy 不同 cwd 双 Worker 并发（Stage 2）。
4. **[UNKNOWN]** 30ep/200ep 成功路径（`_finalize_validation_success` 的真实 Evidence 同步 + `_verified_evidence_gate` 绑定重试）未在测试中跑完整远端同步（需网络/GitHub 证据提交），仅验证到 Gate verdict 与失败分类路径；Evidence/Gate 代码本身未修改。
5. **[UNKNOWN]** `PAUSED_BY_BRAIN` hold 期间事件队列积压后再 resume 的行为未单独注入。
6. 测试未覆盖多 Lane 同时活动（Lane B 保持 disabled）。
