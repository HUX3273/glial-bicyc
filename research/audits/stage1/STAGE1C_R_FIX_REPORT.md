# STAGE 1C-R — 异步实验生命周期恢复与 Fail-Closed 定向修复报告

- 项目：`HUX3273/glial-bicyc`
- 代码分支：`executor/h6-stage1`
- 修复基线：`5ba6b733aa535f8242e4a6813db513fb2afbd071`（Stage 1C）
- 修复 commit：`2e3648ff519cddcb9a655505fd8178ebe6c0afdb`（已推送，远端 tip 一致）
- 变更文件（4 files，+940 / −129）：
  - `tools/autoresearch/lifecycle.py` — raw/normalized SHA256 `c1d03299170913b00556eaa75e0226541f53dc53598a734e121dcfc16a403d0d`（234,125 B）
  - `tools/autoresearch/experiment_supervisor.py` — `e3714e1f932a9293ca5331fe3ee7fae1a6936ab903fd37d6068d1e54706759cd`（17,184 B）
  - `tools/autoresearch/identity_pins.json` — normalized `c9ff3dd1469f7af2e93b004abfeb2da23a52d3b243b7441addd7555d668eaf9d`（pins 已刷新，`check_identity_pins_tree() == (True, [])`）
  - `tools/autoresearch_stage1_tests/test_stage1c_async_experiment.py`（10 → 17 tests）
- 标注：**[VERIFIED]** 本阶段测试/静态检查实测；**[INFERRED]** 代码结构推导；**[UNKNOWN]** 留待后续 Stage；**[BLOCKED]** 受边界约束未执行。
- 状态：**仅提交 Brain 复审，不自行签发完整 Stage 1 验收**；未部署生产，未进入 Stage 2。

---

## 1. 复审意见 → 修复项映射（A–E）

| 复审项 | 根因（`5ba6b733`） | 修复实现（`2e3648ff`） | 验证 |
|---|---|---|---|
| **A. Reattach 完成结果** | `_watch_pid` 发出 `rc=None`；`_poll_experiments` 直接把 `rc=None` 传给完成处理器，10ep `rc!=0` 即失败、30/200ep 仅 `rc==0` 才验证结果 → 重启时仍在跑的实验正常完成后被误判 INFRA_RETRYING | 新增 `_attached_exit_rc`（`lifecycle.py` L2590）与 `_validation_result_identity_ok`（L2565）：`rc=None` 且 `attached=True` 时**不把 None 当成功/失败**，而是独立验证结果产物——10ep 用 `stage10_gate_artifact(sha, verify_identity=True)`（ok/head/stage/variant/manifest_sha256/experiment_identity_hash），30/200ep 校验 ok/candidate_sha/stage/manifest_sha256/experiment_identity_hash；**仅当完整且身份校验通过时 rc=0**，缺失/非法一律 rc=-1 走既有失败分类（infra retry / invalid result）。完成处理器内部仍再次执行原有身份校验（纵深防御）。`_reconcile_experiment_handles` 对死进程/ PID 复用路径同样改用该 helper（替换旧 `res.get("ok")` 弱检查） | R01–R04（真实历史 10ep fixture 补全当前 harness 身份哈希后走真实 `R.evaluate_gate`；缺失/身份错误/30ep manifest+hash 篡改均不通过） |
| **B. 取消失败** | `_poll_experiments` 超时后无论 `sup.cancel()` 返回 True/False 都追加 `exited` 事件；`_cancel_active_experiments_for_stop` 无论 `dead` 结果都标 `CANCELLED` → 未确认死亡仍释放资源、清活动记录、自动重试 | 超时：`dead=False` 时不追加事件，调用 `_quarantine_experiment(state, rec, "timeout_cancel_unconfirmed")`（L2614）→ Handle `QUARANTINED`、候选 `experiment_quarantined`、lane error `QUARANTINED`、`completion_handled=True`，**不调用完成处理器、不 `release` 资源、不清 `cand.active_experiment_id` / `lane.active_experiment_ids`**。Stop：`dead=False` → `QUARANTINED`（`stop_cancel_unconfirmed`），仅 `dead=True` 才 `CANCELLED`。`ExperimentSupervisor.cancel` 仅在确认进程树全部退出时返回 True；身份不可验证（`start_epoch=None`）、无法枚举进程树（Windows 无 psutil）、PID 复用（不杀无关进程）等均 fail-closed | R05、R06（超时/Stop 两路径）+ 原有 C03/C07 回归 |
| **C. PID 身份** | `_reconcile_experiment_handles` 仅用 `pid_alive(pid)`；`cancel`/`attach` 只信 PID；`_watch_pid` 只轮询 PID 存活 → PID 复用会附着/终止错误进程 | `experiment_supervisor.py` 新增 `process_start_epoch`（L37：Windows `GetProcessTimes` / Linux `/proc/<pid>/stat`）、`pid_identity_state`（L119：`alive_match`/`alive_mismatch`/`dead`/`unknown`，容差 1.0s）、`_capture_descendants`（L149，psutil 递归子进程快照）、`_tree_alive`（L171，根进程 + 子进程按身份核验 + POSIX 进程组检查）。Handle 持久化 `process_start_epoch`（`_start_experiment` 从 supervisor 返回写入，fact 文件同步）。`attach` 要求 `alive_match` 否则拒绝；`_watch_pid` 检测到 `alive_mismatch` 发 `pid_reused=True` 事件；`cancel` 无自有 Popen 句柄时必须验证身份，`alive_mismatch` 视为原进程已死且**绝不 kill 复用 PID**；`reconcile`：`alive_match`→attach、`unknown`→QUARANTINED、`dead`/`alive_mismatch`→记录 `pid_reused_detected` 并按死进程消费结果或 infra retry | R07、R08（错误身份 attach 拒绝、cancel 不杀无关进程、reconcile 不 attach 不 kill；正确身份 attach + cancel 杀死真实进程） |
| **D. Spawn 崩溃窗口** | `_start_experiment` 先 `Popen` 再写 `state["experiments"]`，由调用方 `save_state`；spawn 成功但状态未提交时崩溃 → `state.json` 无 Handle，fact 文件可能成为孤儿，`_reconcile_experiment_handles` 只遍历 state 无法发现 | ① `_start_experiment`（L2668）在 **spawn 前** 把 Handle（`state=CREATED`，含全部身份字段、candidate/lane 关联）写入 `state.experiments` 并 `save_state`（durable launch intent），资源授予后再次落盘；spawn 返回后写 pid/start_epoch 并再次 `save_state`。② `ExperimentSupervisor.start`（L251）在 `Popen` **前** 原子写 fact `state=SPAWNING`（含 intent 字段），`Popen` 后原子更新 fact 为 `PROCESS_STARTED`（含 pid/pgid/process_start_epoch/started_epoch）。③ `_reconcile_experiment_handles`（L2990）新增 `_load_experiment_facts`（L2642）与 `_fact_intent_fields`：state Handle 无 pid 但 fact 有 pid → 采用 fact 的 pid/start 并 attach（不重复启动）；fact 为 `SPAWNING` 且无 pid → `QUARANTINED`（fail-closed，不重启）；孤儿 fact（eid 不在 state）→ 若候选存在则收养入 state 并 attach/消费结果，否则 `QUARANTINED`；`PROCESS_LOST` 无 pid → rc=-1 infra retry | R09（真实 `_start_experiment` 在第 3 次 `save_state` 抛错模拟 spawn 后状态提交前崩溃：磁盘为 intent 无 pid、fact 有 pid；重启后收养/attach、仅 1 个 Handle、无重复启动）、R10（SPAWNING fact → QUARANTINED；孤儿 fact 存活 pid → 收养+attach） |
| **E. 测试补齐** | C05 未断言 reattach 后 rc；C07 只测取消成功；C03 未测取消失败；无 PID 复用测试；无 spawn 窗口测试 | 新增 7 个真实故障测试（见 §3），修改 C05 增加 `rc==-1`（无结果不得接受）断言；全部使用真实子进程、真实 Supervisor、真实身份校验/结果产物，不以 mock 绕过被测行为（仅 30ep 身份用例对 `_expected_experiment_identity` 注入确定性期望值以测试比较逻辑，10ep 正例使用真实历史 fixture + 真实 `R.evaluate_gate`） | 17/17 OK（1C）；38/38 OK（1A+1B+1C） |

---

## 2. 关键语义说明

### 2.1 Reattach 退出状态与结果身份（A）

- 重启后 Supervisor 不再持有原 `Popen` 对象，无法取得 OS 退出码；因此**不以任何方式假设 rc=0**。判定链：
  1. `_poll_experiments` 收到 `attached=True, rc=None` 事件（或 `pid_reused=True`）；
  2. 调用 `_attached_exit_rc(cand, stage)`：
     - 10ep：`stage10_gate_artifact(sha, verify_identity=True)` 要求 `ok=True`、`head==candidate_sha`、`stage=="10ep"`、`variant==CFG.candidate_variant`、`manifest_sha256` 与当前 harness 计算一致、`experiment_identity_hash` 非空且一致；
     - 30/200ep：`_validation_result_artifact` + `_validation_result_identity_ok` 要求 `ok=True`、`candidate_sha`/`stage` 匹配、`manifest_sha256`/`experiment_identity_hash` 与当前 harness 计算一致；
  3. 验证通过 → `rc=0`，`rc_source="attached_result_identity_verification"`，`attached_exit_verification="verified_*_artifact"`；随后完成处理器再按既有逻辑执行 Gate/Evidence/decision（10ep 仍调用真实 `R.evaluate_gate`；30/200ep 仍调用 `_finalize_validation_success` 内原 Evidence 绑定与 Gate 逻辑）。
  4. 验证失败 → `rc=-1`，进入既有失败分类（`classify_measurement_failure` / `IDENTITY_INVALID`），只重试同候选，绝不误判算法失败、绝不接受非法结果。
- `_finish_validation_experiment` 中重复的身份校验改为调用同一 `_validation_result_identity_ok`，避免两套口径漂移。

### 2.2 取消失败 fail-closed（B）

- `_quarantine_experiment`（L2614）行为：Handle `state=QUARANTINED`、`quarantine_reason`、`quarantined_utc`、`completion_handled=True`；候选 `status="experiment_quarantined"`、`failure_reason`；lane error `QUARANTINED`；记录 `experiment_quarantined` 事件；**保留** `cand["active_experiment_id"]` 与 `lane["active_experiment_ids"]`（资源占用/现场证据不释放）；调用 `save_state`。后续 `_step_lane` 遇 `experiment_quarantined` 置 `PAUSED_EXPERIMENT_QUARANTINED`，`_reconcile_experiment_handles` 跳过 `QUARANTINED`（不自动重试）。
- `_EXP_TERMINAL_STATES` 增补 `INFRA_RETRYING`，并新增 `completion_handled` 去重标记，防止同一 Handle 的 watcher 事件与合成超时事件被重复处理。
- `ExperimentSupervisor.cancel` 进程树确认：
  - 自有 Popen 句柄：`proc.poll()` + 杀前捕获的子进程身份列表 + POSIX `killpg` 组检查；Windows 无 psutil 时无法枚举子树 → `_tree_alive` 返回 True（fail-closed）；
  - 非自有（重启后 attach / 仅 Handle）：必须先有 `process_start_epoch` 且 `pid_identity_state == alive_match` 才允许终止；`dead`/`alive_mismatch` 返回 True 但**不杀**（原进程已不存在）；`unknown` 或 start 缺失返回 False（触发 QUARANTINED）。

### 2.3 持久启动意图与事实文件协议（D）

- `state.experiments`（权威、Controller 主线程写）：
  - `CREATED`（intent 已落盘，尚未请求资源）→ `RESOURCE_GRANTED`（已落盘，尚未 spawn）→ `PROCESS_STARTED`（pid/start_epoch 已落盘）→ 后续 `PROCESS_EXITED`/终态。
- `experiments/<eid>.handle.json`（Supervisor 执行事实，tmp + `os.replace`）：
  - `SPAWNING`（Popen 前写，含 intent 全字段）→ `PROCESS_STARTED`（Popen 后写，含 pid/pgid/process_start_epoch/started_epoch）→ `RUNNING`（attach 后）。
- 崩溃矩阵：

| 崩溃时点 | state.json | fact 文件 | 重启恢复动作 | 是否重复启动 |
|---|---|---|---|---|
| spawn 前（intent 后） | `RESOURCE_GRANTED`, pid=None | 无 | `QUARANTINED`（`missing_pid_and_fact`） | 否（fail-closed） |
| fact SPAWNING 后、Popen 前/中 | `RESOURCE_GRANTED`, pid=None | `SPAWNING`, pid=None | `QUARANTINED`（`spawn_state_unknown_fact_spawning`） | 否 |
| Popen 后、fact 更新前 | `RESOURCE_GRANTED`, pid=None | `SPAWNING`, pid=None | `QUARANTINED`（同上；不盲目重启） | 否 |
| fact 更新后、state 提交前 | `RESOURCE_GRANTED`, pid=None | `PROCESS_STARTED`, pid/start | 采用 fact 的 pid/start → 身份核验 → attach/消费结果 | 否 |
| state 提交后 | `PROCESS_STARTED`, pid/start | `PROCESS_STARTED` | 原逻辑身份核验 → attach/消费结果 | 否 |
| 孤儿 fact（state 无该 eid） | 无 Handle | `PROCESS_STARTED`/`SPAWNING` | 候选存在则收养入 state；活 pid→attach，死 pid→消费结果/重试，SPAWNING→QUARANTINED；候选不存在→QUARANTINED | 否 |

---

## 3. 测试与证据

### 3.1 环境与结果

- 环境：`Windows-11-10.0.26200-SP0`，runtime Python 3.12.6，numpy 2.5.4（`C:/Users/13219/.office-raccoon/agent/box-agent-runtime/runtime/python/python.exe`），工作目录 `D:/Desktop/H6 generalization/_stage1_wt`，运行时间 2026-12-25 08:05:59Z–08:07:52Z。
- 命令：`python -m unittest -v tools.autoresearch_stage1_tests.test_stage1{a,b,c}_*`
- 结果：**38/38 OK**（退出码均为 0）：

| 套件 | 用例数 | 结果 | 耗时 | 日志 | 日志 SHA256 |
|---|---|---|---|---|---|
| Stage 1A Queue | 13 | OK | 74.320s | `h6-worker-gate/stage1_logs/test_stage1a_queue_1cr.log` | `d69edeb037c6b9a40a3ed7a734ef0c19c02f9d444fea5e167c3d8d28694d5263` |
| Stage 1B Lane | 8 | OK | 1.640s | `h6-worker-gate/stage1_logs/test_stage1b_lane_state_1cr.log` | `e31ce17c27de110b78950194e5cbcdc734e60daa4ccb9488b2b65840f5f8a2af` |
| Stage 1C Async（含 1C-R 新增） | 17 | OK | 35.735s | `h6-worker-gate/stage1_logs/test_stage1c_async_experiment_1cr.log` | `eae95a3425435e1648cf274387a6cb61a41342c6404b8e16ab7afd56dfcb2610` |

- 1A 1000 次交错复跑：`submit_first=484 / reclaim_first=516`，0 冲突。
- 静态/一致性：`check_identity_pins_tree() == (True, [])`；C01 静态断言（lifecycle 0 `proc.wait(`/`Popen(`；Supervisor 0 状态写入符号）通过；`py_compile` 通过；远端 `executor/h6-stage1` tip = `2e3648ff` = 本地 HEAD；生产 `glial-bicyc` 仍 `ar/C041-10ep` @ `d19df2cb` 干净，Controller PID 57120 `RUNNING`。

### 3.2 新增/修改测试（`test_stage1c_async_experiment.py`）

| 测试名 | 类型 | 输入/夹具 | 预期 | 实际 |
|---|---|---|---|---|
| `test_reattach_normal_completion_consumes_verified_result` | A 正/负 | 真实历史 10ep fixture（补全当前 harness 身份哈希）写入临时 `verify/<sha12>/result.json`；真实 `sleep` 子进程；真实 `R.evaluate_gate`（仅 archive 钩子记录）；再测无结果、head 身份不匹配两负例 | 正例 attach 后正常退出 rc=0、`verified_10ep_artifact`、GATE_EVALUATED、verdict ∈ {STAGE_PASSED, ALGORITHM_GATE_FAILED}；负例 rc=-1、不误判算法失败 | 通过（正例 arch=1；负例 EXPERIMENT_INCOMPLETE / IDENTITY_INVALID） |
| `test_validation_result_identity_requires_manifest_and_hash` | A 30/200ep | 确定性期望 identity；result.json 依次：合法 / 改 experiment_identity_hash / 改 manifest_sha256 / 改 candidate_sha | 仅合法返回 `(0, verified_validation_artifact)`，其余 -1 | 通过 |
| `test_timeout_cancel_unconfirmed_quarantines_keeps_active` | B 超时 | 真实 `sleep(30)` 进程 + Handle 已过 deadline；Supervisor 无该实验 pid 句柄 → `cancel` 返回 False | Handle QUARANTINED、reason `timeout_cancel_unconfirmed`、候选 `experiment_quarantined`、active_experiment_id 与 lane active 保留、finish 未调用、release 未调用、进程仍存活 | 通过 |
| `test_stop_cancel_unconfirmed_quarantines_keeps_active` | B Stop | 真实 `sleep(30)`；Supervisor 知道 pid 但 Handle `process_start_epoch=None` → 身份不可验证 `cancel` 返回 False | `_cancel_active_experiments_for_stop` 置 QUARANTINED（`stop_cancel_unconfirmed`）、非 CANCELLED、active 保留、进程存活 | 通过 |
| `test_pid_identity_reuse_fenced_on_attach_and_cancel` | C | 真实 `sleep(30)`；错误 `process_start_epoch=start+1000`：`attach`、`cancel`、`_reconcile_experiment_handles`；再用正确 start 附着并取消 | 错误身份 attach 拒绝 `alive_mismatch`；cancel 返回 True 但不杀进程；reconcile 记录 `pid_reused_detected`、不 attach、不 kill、按 rc=-1 重试；正确身份 attach RUNNING 且 cancel 杀死进程 | 通过 |
| `test_spawn_crash_window_intent_and_fact_recovery` | D | 真实 `_start_experiment` + 真实 `sleep(5)`；包装 `save_state` 在第 3 次（spawn 后状态提交）抛异常；检查磁盘 state 与 fact；新 Supervisor + `_reconcile_experiment_handles` | 磁盘 Handle 为 RESOURCE_GRANTED/pid=None、fact 为 PROCESS_STARTED 且有 pid+start；重启后采用 fact pid、RUNNING、reattached、仅 1 Handle、无重复启动；可取消确认死亡 | 通过 |
| `test_spawn_crash_window_spawning_fact_and_orphan_adoption` | D | (a) state CREATED/pid=None + fact SPAWNING/pid=None；(b) 真实 `sleep(30)` + fact PROCESS_STARTED，state 无该 eid | (a) QUARANTINED（`spawn_state_unknown_fact_spawning`）、候选 `experiment_quarantined`、active 保留、不重启；(b) 收养入 state、attach RUNNING、active 关联、1 Handle、可取消 | 通过 |
| `test_crash_recovery_reattach_no_duplicate`（修改） | A 回归 | 原 C05 | 增加断言：无结果 artifact 的 attach 完成 rc==-1（不得接受为成功） | 通过 |

> 未修改 1A/1B 测试；1A/1B 原有证据保留并复跑通过。

---

## 4. 故障注入汇总（本轮新增 R01–R10）

| ID | 注入故障 | 期望不变量 | 观测 | 测试 |
|---|---|---|---|---|
| R01 | 重启后附着进程正常完成 + 合法结果 | rc 由结果身份验证决定为 0；真实 Gate 评估并消费 | rc=0、GATE_EVALUATED、真实 verdict | A 正例 |
| R02 | 重启后附着进程完成但无结果 | 不得判成功；rc=-1 同候选 infra 重试 | EXPERIMENT_INCOMPLETE / 重试 | A 负例1 |
| R03 | 结果存在但候选/head 身份不匹配 | 不得接受；不判算法失败 | rc=-1、IDENTITY_INVALID | A 负例2 |
| R04 | 30/200ep 结果 manifest/hash/candidate 篡改 | 仅完全匹配才 rc=0 | 仅合法=0，其余=-1 | identity 测试 |
| R05 | 超时取消无法确认进程死亡 | QUARANTINED、不释放、不清 active、不自动重试 | 符合、进程保留 | timeout 测试 |
| R06 | Stop 取消身份不可验证 | QUARANTINED（非 CANCELLED）、保留现场 | 符合、进程保留 | stop 测试 |
| R07 | PID 复用（错误创建时间） | 不 attach、不 kill、按死进程处理 | `pid_reused_detected`、rc=-1、无关进程存活 | PID 复用测试 |
| R08 | 正确身份进程 | attach 成功；取消确认树死亡 | RUNNING → 死亡 | PID 复用测试 |
| R09 | spawn 成功但 state 未提交即崩溃 | 由 fact 恢复 pid、attach、不重复启动 | 符合 | spawn 崩溃测试 |
| R10 | SPAWNING 事实 / 孤儿事实 | 无 pid→QUARANTINED；孤儿活 pid→收养+attach | 符合 | spawn 崩溃测试 |

原有 31 项测试（1A 13、1B 8、1C 10）全部保持通过；本轮总计 38/38。

---

## 5. 边界与残留风险（诚实标注）

1. **[UNKNOWN]** 真实远端 SSH runner 异步长跑、sshd HUP、远端孤儿进程清理（Stage 4/5）；本轮仅本地真实子进程 + 真实历史 result fixture。
2. **[UNKNOWN]** 真实 GPU UUID lease 与磁盘 headroom（Stage 3；仍 `NullGpuScheduler`）；未改生产 `.gpu_scheduler.lock`。
3. **[UNKNOWN]** WorkBuddy 不同 cwd 双 Worker 并发（Stage 2）；Lane B 仍禁用。
4. **[UNKNOWN]** 完整回滚演练仍未执行（回滚计划保留；相关项仍为 UNKNOWN/INFERRED，未改写为 VERIFIED）。
5. **[INFERRED/依赖说明]** Windows 进程树枚举依赖 runtime python 自带的 `psutil`（生产 Controller 实测使用同一 runtime python，`psutil` 可用）；若缺失，`cancel` 无法确认子树将 fail-closed 返回 False → QUARANTINED。子进程在捕获快照之后、`taskkill /T` 之前新生成的极短窗口未被形式化覆盖（`taskkill /T` 按当前树终止；如需更强保证可在 Stage 4 引入 Job Object / cgroup）。
6. **[INFERRED]** Reattach 无法获得真实 OS 退出码，rc 完全由结果产物身份验证推导（符合复审 A 项要求；非成功结果统一 rc=-1 走失败分类，不会把 None 当成功）。
7. **[UNKNOWN]** 30/200ep 成功路径的远端 Evidence 绑定重试未端到端注入（代码未改，复用原逻辑）；30ep 身份单测使用确定性期望 identity 验证比较逻辑，10ep 正例使用真实 harness 身份计算。
8. 未部署生产：生产 `glial-bicyc` 仍 `ar/C041-10ep` @ `d19df2cb` 干净，Controller PID 57120 `RUNNING` / `IMPLEMENTING_CANDIDATE` / C041 全程未触碰；未启动正式 GPU 实验。

---

## 6. 结论

- 复审指出的 A–E 五项已在 `executor/h6-stage1` 的 `2e3648ff` 定向修复，并新增真实故障注入测试覆盖此前缺口；1A/1B 未改动、原证据保留并复跑通过；总计 38/38 OK。
- 当前仍停在 Stage 1C-R，**不自行签发完整 Stage 1 验收**，等待 Brain 按五项逐条复审源码与测试后再决定是否签发完整 Stage 1 验收；Stage 2、Prompt VNext、第二 Worker、Lane B 保持暂停。
