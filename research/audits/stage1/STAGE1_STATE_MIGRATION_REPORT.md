# STAGE 1 — Lane 状态模型与兼容迁移报告（Stage 1B）

- 代码分支：`executor/h6-stage1`，commit `c8899818b20e47a7b1615ce3e8e6f0a0b2a5c572`
- 涉及文件：`lifecycle.py`（`e9f95058…` 最终版含 1C）、`state_machine.py`（`f41585b1…`）、`session_agent.py`（`5e5e4b54…`）、`stage_config.json`（`4262b111…`）、`identity_pins.json`（`13ffeab6…`）
- 基线：`d19df2cb`

## 1. 数据模型（VERIFIED）
`state["lanes"]` 为权威 lane 状态；全局字段留在顶层。每个 lane 结构：

```
{
  "lane_id": "A", "enabled": true, "state": "IDLE",
  "current_candidate": null, "pending_postmortem": null, "evolve_task_id": null,
  "postmortem_task_id": null, "postmortem_retry_after": null,
  "last_failed_candidate": null,
  "worker_wakeup_requested": false, "worker_wakeup_requested_utc": null,
  "error": null,                 // {candidate_id, stage, category, message, timestamp, evidence_ref}
  "active_experiment_ids": []
}
```

- `stage_config.json` 新增：`lanes: {enabled: ["A"], max_active: 2, registry_dir: "autoresearch-lifecycle/shared_research_registry", rule: ...}`；**Lane B 存在于 schema 但 `enabled=false`**，`_lane_ids(state)` 只返回启用的 lane（默认仅 `["A"]`），`_step_lane` 对 disabled lane 立即返回 False 且不产生任何写入（测试验证）。
- 候选对象新增 `"lane_id": "A"`；候选生命周期字段（status/stage_status/verify_attempts/infra_retry_count/trials/stage*_summary/cells/active_experiment_id/validation_state 等）仍保存在 `candidates[cid]`，不重复复制进 lane。

## 2. 45 个顶层字段归属（对照 A1.4）
- **全局保留**：schema/schema_version/policy_version/gate_policy_version/controller/controller_state/pid/controller_process_start_time/session_id/status/pause_reason/shutdown_reason/blocked_reason/stop_reason/hold_reason/consecutive_errors/consecutive_launch_failures/last_heartbeat/last_applied_event_seq/last_successful_event_seq/recovery_audit/resume_from_run_id/predecessor_run_id/deployment/control_note/seed_policy/memory_sync/foundation_sha/foundation_checkpoint/best_checkpoint/development_parent/pareto_archive/accepted/candidates/evidence_archive/next_index/baseline_measurement；新增全局 `controller_error`、`experiments`、`main_loop_iteration`、`main_loop_last_iter_utc`。
- **迁移到 per-lane（8 个）**：`current_candidate`、`pending_postmortem`、`evolve_task_id`、`postmortem_task_id`、`postmortem_retry_after`、`last_failed_candidate`、`worker_wakeup_requested`、`worker_wakeup_requested_utc`。
- **顶层旧字段保留为只读镜像**：`_sync_legacy_lane_view(state)`（`lifecycle.py` L375）在 `save_state()` 中由 lane A 派生；**所有业务代码不再直接写这 8 个顶层字段**（静态测试断言 `state["<field>"] =` 出现次数为 0）。镜像移除时机：Stage 2 完成 Worker/外部消费者迁移后。

## 3. 迁移（VERIFIED）
- `_migrate_lanes(state)`（`lifecycle.py` L385）在 `migrate_state` 末尾调用：
  1. 若 `state["lanes"]` 缺失或无 `"A"`：用 8 个旧顶层字段构造 lane A（`enabled=true`），根据旧 `current_candidate` 的候选状态推断 `lane.state`；创建 `enabled` 配置中的其他 lane；确保 `B` 存在且 disabled；保留旧顶层字段（后续由镜像同步）。
  2. 若已有 `lanes`：补齐缺失字段/默认值（幂等），补 `B`。
  3. 给所有候选补 `lane_id="A"`；`state.setdefault("experiments", {})`；`controller_error` 默认 None。
- **测试证据**（`test_migration_lossless_idempotent_real_state_copy`）：对生产 `glial-bicyc/autoresearch-lifecycle/state.json` 的只读副本（复制到临时文件）迁移：
  - 8 个字段值与迁移前逐项相等；候选集合/`evidence_archive`/`next_index`/`accepted`/`pareto_archive` 不变；
  - `lanes.A.enabled=true`、`lanes.B.enabled=false`；所有候选 `lane_id="A"`；
  - 连续两次 `migrate_state` 的 canonical JSON 完全一致（幂等）；
  - 无 lanes 的新建 state 也能迁移出 A(启用)/B(禁用)。

## 4. 单例假设点审计与改造（VERIFIED）
| 代码点（最终行号） | 改造 |
|---|---|
| 主循环 `main`（L4300+）/ `_step_lane`（L4228） | 按 `_lane_ids(state)` 遍历 lane；原全局单候选分支迁入 `_step_lane(state, lane_id)`；所有 lane 字段经 `_lane(state, lane_id)` 读写 |
| `pick_next_from_failure(state, lane_id)`（L3591） | 读 lane `last_failed_candidate`；候选写 `lane_id`；设置 lane `current_candidate`/state/清 error；`next_index` 仍全局唯一分配 |
| `maybe_run_evolve(state, lane_id)`（L3516）/ `maybe_run_postmortem(state, lane_id)`（L3338） | 使用 lane 的 `pending_postmortem`/`evolve_task_id`/`postmortem_task_id`/`postmortem_retry_after`/`worker_wakeup_requested`；任务 payload 带 `lane_id`；`write_task(..., lane_id=...)` |
| `reconcile_startup`（L805） | 按 lane 循环；`stage10_running` 若存在活动 experiment handle 则交给 `_reconcile_experiment_handles`，否则回退 retry；`obs["lanes"][lid]` 记录 |
| `run_startup_recovery_audit`（L4138） | 按 lane 清理悬空 `evolve_task_id` / 缺失 `current_candidate` / `agent_waiting` 任务缺失检查 |
| `_archive_and_complete_stage10` / `validate` 失败与晋级分支 | 通过 `_lane_of_candidate` 写对应 lane 的 `last_failed_candidate/current_candidate/pending_postmortem/state` 与 per-lane error（含 evidence_ref） |
| `write_heartbeat`（L636） | 增加 `lanes`（每 lane enabled/state/current_candidate/pending_postmortem/error）、`experiments`、`main_loop_iteration`、`main_loop_last_iter_utc`；顶层 `current_candidate` 取 lane A |
| `write_ledger`（L1010） | 增加 `Lanes:` 行与候选表 `Lane` 列 |
| `state_machine.sync_from_legacy`（L418）/ `_project_lanes`（L577）/ `refresh_candidate`（L752） | `CURRENT_STATE.lanes` 投影；`refresh_candidate(cand, stage, error, lane_id)` 更新 per-lane 视图；新增 `clear_lane_error`（L602）；`controller_error` 与 lane error 分离；`current_error` 仅为 lane A 镜像 |
| `render_dashboard`（L2081） | 新增 `## Lanes` 表与 `controller_error` 行 |
| `_cli_publish` | 从 lane A 取当前候选 |

## 5. 错误隔离（VERIFIED）
- 修复 Stage 0 问题 A（`current_error` 跨候选残留）：`lanes[lane].error` 带 `candidate_id/stage/category/message/timestamp/evidence_ref`；新候选创建（`pick_next_from_failure`）与阶段开始（`_launch_stage10_experiment`/`validate_step`）清除该 lane 旧 error；`refresh_candidate` 发现 error 属于旧 candidate 时自动清空；`set_evidence_state` 只更新对应 lane 的 error。
- 测试 `test_current_error_per_lane_and_clear_on_new_candidate`：lane A 旧 error 在新候选 C103 后清空且顶层镜像同步清空；lane B 失败 error 不影响 lane A 与顶层；`clear_lane_error("B", candidate_id=...)` 精确清除。

## 6. 跨 lane 只读研究注册表（VERIFIED）
- `write_shared_research_registry(state)`（`lifecycle.py` L1967）：
  - 目录 `autoresearch-lifecycle/shared_research_registry/`；`registry_version.json` 记录 version、generated_utc、lanes、lane_snapshots、content_fingerprint、每文件 sha256；
  - 每个 lane 生成不可变 `lane_<ID>_<ver>.json`（字段：lane_id、snapshot_version、generated_utc、enabled、state、current_candidate{candidate_id, candidate_sha, parent_candidate, direction, research_question, failure_model, core_math_mechanism, mathematical_derivation, key_modules, stage, stage_status, research_spec_sha256, candidate_card_sha256, falsified_directions, evidence_refs}、recent_failed_candidates、open_directions、do_not_repeat）；
  - 内容指纹不变 → 返回 `unchanged=True`，不产生新版本/新文件；内容变化 → version+1，新文件，旧版本文件保持不变（不可变）；
  - `prepare_task_refs(task, state, lane_id)` 把 `peer_registry: {version, path, sha256, registry_dir, lane_snapshots, unchanged}` 与 `lanes_enabled` 写入 task（Worker `_ctx` 随之携带固定版本路径+哈希）。
- 测试 `test_shared_registry_versioned_immutable_and_task_refs`：版本 1→幂等→改 hypothesis 后版本 2，旧 `lane_A_1.json` 字节不变，SHA 与 `registry_version.json` 一致，`prepare_task_refs` 注入的 version/path/sha 正确。
- 约束：Worker 只能读固定版本快照，不得读/写另一 lane 的 worktree/evidence/live 可变文件（Stage 2 Prompt VNext 中落实；本阶段仅生成器+读取隔离验证，未启用第二 Worker）。

## 7. 测试结果（VERIFIED）
- `tools/autoresearch_stage1_tests/test_stage1b_lane_state.py`：**Ran 8 tests in 1.377s — OK**
- 日志：`D:/Desktop/H6 generalization/h6-worker-gate/stage1_logs/test_stage1b_lane_state_final.log`
- 另回归 Stage 1A 测试 13/13 OK（`test_stage1a_queue_final.log`）。

## 8. UNKNOWN / 边界
- `brain_control` 仍为全局 hold/stop（未做 per-lane hold；Stage 1 任务书未强制）。
- 历史 `state_pre_*.json` 备份未自动生成新版本（rollback 方案见 STAGE1_ROLLBACK_PLAN.md）。
