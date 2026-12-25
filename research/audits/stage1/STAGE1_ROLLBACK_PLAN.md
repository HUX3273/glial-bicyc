# STAGE 1 — 回滚计划（Rollback Plan）

- 项目：`HUX3273/glial-bicyc`
- 代码分支：`executor/h6-stage1`（基线 `d19df2cb1acd4a80342fc9aed950032aa3ceb218`）
- 本阶段提交：`6663eccc`（1A）→ `c8899818`（1B）→ `5ba6b733`（1C）
- 报告分支：`executor/h6-autoresearch`（`research/audits/stage1/` + `research/ITERATION_LOG.md`）
- 当前部署状态：**未部署生产**（生产 `glial-bicyc` 仍 `ar/C041-10ep` @ `d19df2cb`，Controller PID 57120 运行中；本计划同时覆盖"分支级回滚"与"未来 Stage 2+ 部署后的回滚"）
- 标注：**[VERIFIED]** 已实测/静态核实；**[INFERRED]** 基于代码结构推导、需按 §7 清单在演练中确认；**[UNKNOWN]** 未验证。

---

## 1. 回滚目标与原则

1. **可逆性优先**：Stage 1 所有新增均为增量（新文件 `experiment_supervisor.py`、`tools/autoresearch_stage1_tests/`、新目录 `experiments/`、`shared_research_registry/`、`tasks/.quarantine/`、新日志 `locks_audit.jsonl`），对旧代码均为"额外文件/额外 JSON 键"，不破坏旧数据格式。
2. **不重写历史**：禁止 `git push --force`、禁止改写/强推 `brain/*` 与 `executor/h6-autoresearch`；回滚一律以**新 commit**（revert 或恢复树）表达，保留审计链。
3. **状态不丢**：回滚前必须备份 `state.json`、`agents/tasks/`、`events.jsonl`、`live/`、`memory/`；回滚后不删除任何历史证据（`.quarantine/`、`experiments/*.handle.json`、`locks_audit.jsonl`、注册表版本文件全部保留）。
4. **fail-closed**：若回滚过程中无法确认是否有实验进程仍存活或状态不确定，先停止 Controller 并人工确认/终止全部实验 pid，再切换代码；不得带着未知状态直接重启旧 Controller。
5. **单 Lane 是默认安全态**：即使不切代码，把 `stage_config.json` 的 `lanes.enabled` 保持/恢复为 `["A"]`、`lanes.B.enabled=false` 即可回到单 Lane 行为（Stage 1 默认即此）。

---

## 2. 触发条件（何时回滚）

| 级别 | 触发场景 | 采用层级 |
|---|---|---|
| T1 | 仅需停用多 Lane（未来 Stage 2 启用 B 后出现跨 lane 干扰） | R1（配置开关） |
| T2 | 异步实验监督出现异常：重复启动、实验身份串线、完成回调丢失、stop 无法及时终止实验、deadline 失效 | R2（代码回滚） |
| T3 | 队列锁出现持续超时、generation 围栏误拒正常提交、submit 恢复逻辑误隔离 | R2 + R3（队列清理） |
| T4 | state 迁移异常、lane error 污染、legacy 镜像不一致、CURRENT_STATE/heartbeat 字段异常 | R2 + R4（状态修复/恢复备份） |
| T5 | 生产数据损坏或大面积不确定 | R4（全量备份恢复）+ 人工审计 |

**紧急停止优先**：任何异常先执行 §4 Phase 0（优雅停止 Controller）与 Phase 1（确认实验进程全部终止），再决定回滚层级。

---

## 3. 回滚层级

| 层级 | 内容 | 影响 | 可逆性 |
|---|---|---|---|
| **R0** | 保持现状（Stage 1 默认：`lanes.enabled=["A"]`、`lanes.B.enabled=false`、单 Worker、无 VNext） | 无 | — |
| **R1** | 配置回退：`stage_config.json` 中 `lanes.enabled` 置 `["A"]`（或删除 `lanes` 块），`identity_pins.json` 相应刷新或恢复基线；不切代码 | 禁用多 Lane；Stage 1 单 Lane 异步代码仍可运行 | 高 |
| **R2** | 代码回退：将 `tools/autoresearch/` 恢复到基线 `d19df2cb`（移除 `experiment_supervisor.py` 与 Stage 1 测试目录），生成新 commit 并推送 | 回到同步阻塞 Controller；状态/队列需按 R3/R4 清理兼容 | 高 |
| **R3** | 队列兼容清理：删除遗留 `.queue.lock`（确认无持有者）、保留 `.quarantine/` 与 `locks_audit.jsonl`、确认无 `*.output.json.tmp` 残留 | 旧 O_EXCL 锁可正常获取 | 高 |
| **R4** | 状态恢复：从备份恢复 `state.json` / `events.jsonl` / `CURRENT_STATE.json` / `memory/`，或删除新增顶层键（`lanes`/`controller_error`/`experiments`/`main_loop_iteration`/`main_loop_last_iter_utc`）并校验 legacy 镜像 | 丢失备份点之后的进度，需 ledger 审计 | 中（依赖备份完整性） |

---

## 4. 标准回滚流程（未来部署后适用）

### Phase 0 — 冻结与优雅停止 Controller

1. 记录现场：`git rev-parse HEAD`、`state.json` SHA256、`heartbeat.json`、`CURRENT_STATE.json`、Controller PID。
2. 优雅停止：写入 `STOP_CONTROLLER` 文件（或发送 SIGTERM/SIGBREAK），等待 state `status=STOPPED_BY_SESSION` 且进程退出（Stage 1 代码会在停止前调用 `_cancel_active_experiments_for_stop` 取消活动实验并落盘 `CANCELLED`）。
3. 若 Controller 已崩溃/无法优雅停止：直接进入 Phase 1，**不要**先重启任何 Controller（旧/新均会触发 `detect_live_controller` 或盲目接管）。
4. 备份（见 §5），确认备份文件大小/SHA256 与源一致。

### Phase 1 — 确认/终止全部实验进程

1. 读取 `state.json` 的 `experiments`：列出 `state` ∈ {`CREATED`,`RESOURCE_WAIT`,`RESOURCE_GRANTED`,`PROCESS_STARTED`,`RUNNING`} 的 `pid`。
2. 逐一对存活 pid 终止进程树：Windows `taskkill /F /T /PID <pid>`；POSIX `kill -TERM -<pgid>` 后 `kill -KILL -<pgid>`。
3. 用 `experiment_supervisor.pid_alive(pid)` 或 `tasklist`/`ps` 确认全部死亡；检查 `verify/<sha12>/`、`validation/<cid>/<stage>/` 是否有半写结果文件（保留但不得被旧代码当作合法结果——旧代码会重新跑实验覆盖）。
4. 记录终止清单（experiment_id、candidate、stage、pid、终止方式、时间）到回滚记录。
5. **不删除** `experiments/<eid>.handle.json`（审计事实）。

### Phase 2 — 代码回滚（R2）

在独立 worktree 或分支上进行，不污染生产工作树，不强推：

```bash
# 1) 基于当前 executor/h6-stage1 新建回滚 commit（保留历史）
git worktree add --detach ../_stage1_rollback executor/h6-stage1
cd ../_stage1_rollback
# 2) 恢复 tools/autoresearch 到基线（会删除新增 experiment_supervisor.py）
git checkout d19df2cb -- tools/autoresearch
git rm -r --cached tools/autoresearch_stage1_tests 2>/dev/null || true
rm -rf tools/autoresearch_stage1_tests
# 3) 校验与基线无差异（应输出空）
git diff --stat d19df2cb -- tools/autoresearch
git status --short
# 4) 提交并推送（非强推）
git commit -m "revert(stage1): roll back Stage 1 kernel to baseline d19df2cb"
git push origin HEAD:refs/heads/executor/h6-stage1
```

等价方式：`git revert --no-commit 5ba6b733 c8899818 6663eccc && git commit`（按 1C→1B→1A 逆序；若与后续提交冲突则以文件级恢复为准）。

校验：
- `git diff d19df2cb -- tools/autoresearch` 为空（含 `identity_pins.json` 回到基线 blob；注意行尾：基线 git blob `identity_pins.json` sha256=`c73ab0dc…`（LF），生产检出工作区为 `9710bf5d…`（CRLF）；`stage_config.json` 基线 blob=`16412d0d…`、检出=`6659997f…`。以 `git diff` 为空为准，勿手抄哈希）。**[VERIFIED 基线 blob 哈希已核对]**
- `lifecycle.check_identity_pins_tree()` 返回 `(True, [])`（用基线 `lifecycle.py` 执行）。**[INFERRED — 基线代码原有校验逻辑，未在回滚演练中实跑]**
- 旧 `session_agent.py`（基线 `d789a92e…`，36,519 B）恢复 O_EXCL 锁、`submit` 不要求 `--generation`；旧 `lifecycle.py`（基线 `f075f06e…`，192,222 B，含 memory-sync watchdog）恢复 `proc.wait(5400)` 同步 10ep 路径与 `run_validation`。

### Phase 3 — 队列兼容清理（R3）

1. 确认无任何进程正在执行队列操作（Controller 已停、无 Worker 会话在 claim/submit）。
2. 删除遗留 `.queue.lock`：`agents/tasks/.queue.lock`。原因：旧实现用 `O_CREAT|O_EXCL` 判断锁存在，而 Stage 1 的 OS 锁释放后**文件仍保留**（含 owner 元数据 JSON）。旧代码会把它当作"被占用"，若文件 mtime 在 300s 内则等待，超过 300s 才按 stale 删除。回滚时在无持有者前提下直接删除可避免最长 300s 的假阻塞。**[VERIFIED 基线锁实现已读源码确认；删除安全性基于 OS 锁已随进程退出释放]**
3. 保留 `agents/tasks/.quarantine/`（目录，旧 `list_tasks` 只 glob `*.json` 不递归，不受影响）、`locks_audit.jsonl`（`.jsonl` 不匹配 `*.json`，不受影响）。
4. 检查无 `*.output.json.tmp` / `*.tmp` 残留（Stage 1 用 tmp+`os.replace`，正常无残留；若崩溃窗口遗留可人工检查后删除）。
5. 任务文件含 `lane_id` 字段：旧代码读取 JSON 字典并只访问已知键，`lane_id` 为额外键，无害。**[INFERRED — 旧代码用 `.get`/键访问，未逐行实测]**
6. 旧 CLI 重新接受不带 `--generation` 的 `submit`；带 `--generation` 的多余参数会报错（回滚后调用方需同步去掉该参数，Worker 会话提示词/脚本若已引用需一并回退）。

### Phase 4 — 状态兼容处理（R4）

`state.json` 在 Stage 1 下新增顶层键：`lanes`、`controller_error`、`experiments`、`main_loop_iteration`、`main_loop_last_iter_utc`；候选新增 `lane_id`；候选/任务新增 `active_experiment_id` 等字段。兼容性：

1. **legacy 镜像已同步**：Stage 1 `save_state` 每次调用 `_sync_legacy_lane_view(state)`，把 `lanes.A` 的 8 个单例字段（`current_candidate`、`pending_postmortem`、`evolve_task_id`、`postmortem_task_id`、`postmortem_retry_after`、`last_failed_candidate`、`worker_wakeup_requested`、`worker_wakeup_requested_utc`）写回顶层。因此只要在 Stage 1 代码下完成最后一次 `save_state`（优雅停止时必然发生），顶层字段即为最新值，旧代码可直接读取。**[VERIFIED by B08 断言 `current_candidate` 镜像同步 + 代码 `save_state` 调用 `_sync_legacy_lane_view`]**
2. **回滚前自检**：停止后读取 `state.json`，确认 `lanes.A` 与顶层 8 字段一致；若不一致（例如崩溃导致最后写入不一致），以 `lanes.A` 为准修复顶层字段（脚本见下），或直接使用最近备份。
3. **旧代码对未知顶层键**：旧 `load_state`/`migrate_state` 以字典方式加载并写回，不会删除未知键；旧代码忽略 `lanes`/`experiments`/`controller_error`/`main_loop_*`。**[INFERRED — 未在基线代码上实跑含新键 state]**
4. 如需彻底干净：可在停止状态下删除上述 5 个新增顶层键（保留备份），再启动旧 Controller；不删也可运行。
5. 若选择 R4 全量恢复备份：把 `state.json`、`events.jsonl`、`CURRENT_STATE.json`、`live/LIVE/*`、`memory/*` 从 Phase 0 备份覆盖回去，然后运行旧 Controller 的 `reconcile_startup` 与 `run_startup_recovery_audit`（ledger 审计失败会进入 `RECOVERY_REQUIRED`，属 fail-closed 预期）。

自检/修复脚本（只读检查，确认后再写）：

```python
import json, pathlib
p = pathlib.Path("autoresearch-lifecycle/state.json")
s = json.loads(p.read_text(encoding="utf-8"))
keys = ["current_candidate","pending_postmortem","evolve_task_id","postmortem_task_id",
        "postmortem_retry_after","last_failed_candidate","worker_wakeup_requested","worker_wakeup_requested_utc"]
a = (s.get("lanes") or {}).get("A") or {}
mismatch = {k: (s.get(k), a.get(k)) for k in keys if s.get(k) != a.get(k)}
print("mirror_mismatch:", mismatch)
# 仅在 mismatch 非空且确认以 lanes.A 为准时：
# for k in keys: s[k] = a.get(k)
# p.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
```

### Phase 5 — 重启与验证

1. 用既有生产启动方式启动 Controller（旧代码版本），确认 `detect_live_controller` 无重复实例。
2. 观察 `state.json` `status`/`controller_state`/`current_candidate` 正常推进；`heartbeat.json` 更新；`LEDGER.md`/dashboard 正常渲染（旧格式，无 `Lanes` 段属预期）。
3. 检查队列：`session_agent.py list` 正常列出任务；新 Worker 会话可 claim（旧 CLI 无 `--lane` 参数；带 `--lane` 的调用会失败，需回退 Worker 提示词/自动化脚本）。
4. 检查无遗留实验进程；确认未出现同一候选重复实验（旧同步路径一次只跑一个）。
5. 检查 GitHub 发布线程恢复（`live` 分支/事件日志继续同步；`executor/h6-stage1` 回滚 commit 已推送且远端一致）。

---

## 5. 备份清单（Phase 0 必须执行）

| 路径（相对 `autoresearch-lifecycle/`） | 内容 | 备份方式 |
|---|---|---|
| `state.json` | Controller 权威状态（含 lanes/experiments） | 复制到 `rollback_backup_<utc>/`，记录 SHA256 |
| `events.jsonl` | 事件日志 | 同上 |
| `live/`（含 `LIVE/EVENT_LOG.jsonl`、`CURRENT_STATE.json`） | Live 状态与序列 | `cp -r` |
| `memory/` | 研究记忆 | `cp -r` |
| `agents/tasks/`（含 `.quarantine/`、`locks_audit.jsonl`） | 任务队列与审计 | `cp -r` |
| `experiments/` | Experiment Handle 事实文件 | `cp -r` |
| `shared_research_registry/` | 跨 lane 注册表版本 | `cp -r` |
| `heartbeat.json`、`LEDGER.md` | 观测面 | 复制 |
| `reports/verify_10ep_*.log`、`reports/validation_*`（可选） | 实验日志 | 按需 |
| 代码 | `git rev-parse HEAD` + `git bundle` 或 tag | 记录 commit SHA |

校验：`sha256sum` 清单写入备份目录 `MANIFEST.sha256`；确认备份大小非零。

---

## 6. 各子系统回滚影响与恢复

| 子系统 | Stage 1 改动 | 回滚后行为 | 需人工动作 |
|---|---|---|---|
| **Queue** | OS 锁、单锁域、generation 围栏、固定 TTL、提交恢复、`recover` 命令、CLI `--generation` | 旧 O_EXCL 锁 + `.task_<id>.lock` 恢复；旧 CLI 无 generation 要求 | 删除遗留 `.queue.lock`；调用方去掉 `--generation`/`--lane`；`.quarantine/` 保留 |
| **State** | `lanes`、`controller_error`、`experiments`、`main_loop_*`、候选 `lane_id`、per-lane error、dashboard/heartbeat/ledger 扩展 | 旧代码忽略未知键，读顶层单例字段（由镜像保证最新） | 校验镜像；必要时删新增键或恢复备份；候选 `lane_id` 保留无害 |
| **Controller** | 异步实验监督、`_step_lane` 循环、`_poll_experiments`、`_reconcile_experiment_handles`、stop 取消 | 回到同步阻塞 `proc.wait` 路径（10ep 最长 5400s；30/200ep 无超时 wait） | 回滚前必须确认无活动实验进程，否则旧 Controller 可能重复启动同一阶段实验 |
| **GPU / Runner** | 无（仅 `NullGpuScheduler` 接口；未改 Runner、未改 `.gpu_scheduler.lock`、未实施 lease） | 完全不变 | 无 |
| **Evidence** | 代码未改（`sync_stage_evidence_blocking`/`_verified_evidence_gate`/decision 原样复用） | 完全不变 | 无 |
| **Memory** | 未改（沿用 `research_memory.py` 与 watchdog 补丁，基线已含） | 完全不变 | 无 |
| **GitHub 报告** | `executor/h6-autoresearch` 下 `research/audits/stage1/` 与 `ITERATION_LOG.md` | 报告为只追加审计记录，不随代码回滚删除 | 无需删除；可在 ITERATION_LOG 追加回滚记录 |
| **WorkBuddy 自动化 / Worker** | 未改（3 个常驻自动化、模型映射、Worker 提示词全部未动） | 不变 | 若未来 Stage 2 启用了多 Worker/带 `--lane` 的提示词，需同步回退 |
| **共享研究注册表** | 新增 `shared_research_registry/` 版本文件与 task `peer_registry` 字段 | 旧代码忽略目录与额外 task 键 | 保留文件（不可变审计）；无需删除 |

---

## 7. 回滚验证清单（执行后逐项打勾）

- [ ] Controller 已优雅停止（`STOPPED_BY_SESSION`）或已确认崩溃现场冻结；无第二个 Controller 进程。
- [ ] `state.experiments` 中所有活动 Handle 的 pid 已确认死亡（`pid_alive=False`）；无残留 `python`/实验子进程。
- [ ] 备份目录存在且 `MANIFEST.sha256` 校验通过。
- [ ] 代码 `git diff d19df2cb -- tools/autoresearch` 为空（或 revert commit 差异仅含预期文件）。
- [ ] `tools/autoresearch_stage1_tests/` 已移除；`experiment_supervisor.py` 不在树中。
- [ ] 旧 `lifecycle.check_identity_pins_tree()` 返回 True。
- [ ] `agents/tasks/.queue.lock` 已删除（确认无持有者后）。
- [ ] `state.json` legacy 镜像自检 `mirror_mismatch == {}`（或已修复/恢复备份）。
- [ ] 重启旧 Controller 后：`status=RUNNING`（或按现场预期状态）、heartbeat 更新、ledger 审计通过、队列可 claim、GitHub 同步正常。
- [ ] 回滚记录（时间、触发原因、层级、commit、操作人、验证结果）追加到 `research/ITERATION_LOG.md` 并推送 `executor/h6-autoresearch`。

---

## 8. 当前演练/证据状态（诚实标注）

| 项 | 状态 | 说明 |
|---|---|---|
| 基线 commit 与文件哈希核对 | **VERIFIED** | `d19df2cb` 的 `session_agent d789a92e`、`lifecycle f075f06e`、`state_machine def5293a`、`stage_config` blob `16412d0d`/检出 `6659997f`、`identity_pins` blob `c73ab0dc`/检出 `9710bf5d` 已计算核对 |
| Stage 1 分支/远端一致性 | **VERIFIED** | 本地 HEAD=远端 `executor/h6-stage1`=`5ba6b733`；生产仓库 `ar/C041-10ep` 干净未动 |
| 镜像同步与迁移可逆性 | **VERIFIED（部分）** | B01 证明迁移无损幂等；B08 证明 legacy `current_candidate` 镜像同步；`save_state` 每次调用 `_sync_legacy_lane_view` |
| 旧代码读取含 `lanes`/`experiments` 的新 state | **INFERRED** | 基于旧 `load_state` 字典读写与键访问方式推导，未在基线代码上实跑 |
| 旧代码在 Stage 1 队列文件上运行 | **INFERRED** | 任务 JSON 多 `lane_id` 键无害；`.queue.lock` 残留需按 Phase 3 删除 |
| 完整回滚演练（生产副本端到端） | **UNKNOWN / 未执行** | 本阶段未部署生产，未做生产副本回滚演练；建议 Stage 2 部署前在隔离环境执行一次 Phase 0–5 演练并记录耗时与异常 |
| 真实 GPU/远端 runner 回滚 | **UNKNOWN** | Stage 1 未改 GPU/Runner，回滚不涉及；Stage 3/4 部署时需补充对应计划 |
