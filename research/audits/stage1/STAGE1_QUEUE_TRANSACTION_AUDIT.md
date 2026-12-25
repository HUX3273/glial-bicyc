# STAGE 1 — Queue 事务与锁安全审计报告（Stage 1A）

- 代码分支：`executor/h6-stage1`，commit `6663eccc8f6e6708ab0472f380a884e22031bf58`（1A）+ `c8899818`（1B 增加 lane 字段）
- 涉及文件：`tools/autoresearch/session_agent.py`（sha256 `5e5e4b541e89ab2a075b75772a40b590b317525e0e38809f87ad6d18b0437f17`）
- 基线：`d19df2cb`（`session_agent.py` sha256 `d789a92e…`）

## 1. 原始缺陷 → 修复点逐项映射（VERIFIED）

| # | 原始问题（Stage 0 / A1 证据） | 修复实现（最终文件位置） | 验证测试 |
|---|---|---|---|
| 1 | `claim/renew/reclaim` 用 `.queue.lock`，`submit_output` 用 `.task_<id>.lock`，同一 task JSON 跨锁并发 → lost-update（旧 Worker 提交覆盖 reclaim 后的 generation） | 统一锁域：所有 task JSON 读写（`write_task` L403、`claim_task` L566、`renew_lease` L629、`reclaim_stale`、`_reclaim_stale_unlocked`、`submit_output` L843、`prune_retired_worktrees`、`recover_task_state` L390）全部使用 `.queue.lock`；源码中已无 `_task_lock_path` | `test_single_lock_domain_no_task_locks`、`test_1000_submit_reclaim_interleavings`（1000 次真实多进程，480 submit-first / 520 reclaim-first，0 lost-update） |
| 2 | `_cross_process_lock` 用 `O_EXCL` 锁文件，>300s 无条件 `unlink`，不校验持有者存活；finally 无条件 unlink 可能删他人锁 | 重写 `_cross_process_lock`（L215）：OS 级跨进程锁（Windows `msvcrt.locking` / POSIX `fcntl.flock`），进程退出/崩溃由内核自动释放；不再按年龄强拆活锁；锁文件仅存 owner 元数据 `{pid, process_start_epoch, owner_token, acquired_epoch, purpose}`；`_release_lock_meta` 校验 owner_token 后才标记 released，不匹配则记 `release_owner_mismatch` 审计且不清除他人元数据；`lock_owner_is_alive`（L145）用 PID+进程启动时间防 PID 复用；竞争/超时写 `locks_audit.jsonl` | `test_live_holder_not_preempted_by_old_mtime`（持锁者存活且 mtime 改旧 1h，第二进程 0.7s 超时拒绝）、`test_dead_holder_released_by_os`（持锁进程 `os._exit(17)` 后立即可获锁）、`test_lock_owner_pid_reuse_fencing`、`test_release_lock_meta_owner_check` |
| 3 | `renew_lease` 使用 `max(now, old) + extend`，多次续约无限累加租约 | 改为固定 TTL：`lease_expires_epoch = now + ttl`（可选 `max_ttl_seconds` 上限）；增加可选 `generation` 校验；写回走 `_write_task_locked` | `test_renew_fixed_ttl_and_fencing`（3 次 renew 均 ≈60s，不累加；错误 token/gen 拒绝；max_ttl 截断） |
| 4 | generation 无单调保护；旧 token/gen 可能覆盖新 claim | `_write_task_locked`（L300）写前重读磁盘记录：拒绝 `new_generation < old_generation`（抛错 + `generation_regression_refused` 审计）；支持 `expected_generation` CAS；`submit_output` 强制 `generation` 参数且锁内与最新记录比对；`renew_lease` 支持 generation 校验 | `test_generation_regression_fail_closed`、`test_old_token_and_old_generation_rejected`、`test_1000_submit_reclaim_interleavings` |
| 5 | 提交崩溃窗口（J27）：`.output.json` 写入后、task 未写 done 时崩溃 → reclaim 后 output 已存在导致永远无法提交 | `submit_output`（L843）在锁内先检测已有 output：合法则恢复 task 为 done（`recovered_from_hanging_output`）并返回成功；非法/身份不匹配则移入 `agents/tasks/.quarantine/` 后允许新提交；output 用临时文件 + `os.replace` 原子落盘；`_recover_hanging_outputs_unlocked`（L353）在每次 `claim_task` 与 `recover_task_state` 时收敛悬挂任务 | `test_crash_after_output_valid_recovers_done`（含 claim_task 路径恢复）、`test_crash_invalid_output_quarantined_then_retry` |
| 6 | `submit_output` 未强制 generation（旧 CLI 可省略） | CLI `submit` 缺少 `--generation` 返回 rc=2 并报错；`submit_output` 对 `generation=None` 返回 `generation is required for submit fencing` | `test_cli_submit_requires_generation`、`test_old_token_and_old_generation_rejected` |
| 7 | 无 lane 任务区分 | Stage 1B 附加：`write_task(..., lane_id=...)` 存 `lane_id`；`list_tasks/list_pending/claim_task` 支持 `lane_id` 过滤（legacy 无 lane 视为 A）；CLI `list/claim --lane` | `test_lane_queue_isolation_and_cli` |

## 2. 事务语义说明（VERIFIED）
- 第一版采用**全局单队列锁**（牺牲队列操作并发换正确性）；未提前引入 lane 级锁（符合任务书 2.2）。
- 所有 task JSON 读-检查-修改-写回都在同一 `.queue.lock` 内；锁持有期间不进行长时间网络/训练等待（`claim_task` 仅做 git worktree add；`submit_output` 只做 schema 校验 + 原子写）。
- `generation` 语义保持兼容：reclaim 时 `generation+1`、新 claim 再 `generation+1`（严格单调；1→2→3）。
- 审计日志：`autoresearch-lifecycle/agents/tasks/locks_audit.jsonl`（事件：acquire_timeout、contention_acquired、release_owner_mismatch、generation_regression_refused）。

## 3. 测试结果（VERIFIED）
- 文件：`tools/autoresearch_stage1_tests/test_stage1a_queue.py` + `worker_proc.py`
- 运行环境：Windows 10/11，生产同款运行时 Python 3.12.6（`C:/Users/13219/.office-raccoon/agent/box-agent-runtime/runtime/python/python.exe`），独立临时目录 + 真实跨进程 helper 子进程
- 结果：**Ran 13 tests in 74.6s — OK**；1000 次 submit/reclaim 并发交错：submit_first=480，reclaim_first=520，0 次双成功、0 次 stale submit 写 output、0 次 generation 回退。
- 证据日志：`D:/Desktop/H6 generalization/h6-worker-gate/stage1_logs/test_stage1a_queue_final.log`

## 4. 残余风险 / UNKNOWN
- `locks_audit.jsonl` 无轮转（测试/长期运行会增长）；建议后续加大小上限（P2）。
- 跨进程锁在 NFS/网络文件系统上的语义未验证（当前为本地磁盘）。
- Windows `msvcrt.locking` 对同一进程多句柄的行为由 `_THREAD_LOCKS` 进程内 RLock 兜底（VERIFIED 测试通过）。
