# STAGE 1 — 故障注入与恢复验证报告（Failure Injection Report）

- 项目：`HUX3273/glial-bicyc`
- 代码分支 / commit：`executor/h6-stage1` @ `5ba6b733aa535f8242e4a6813db513fb2afbd071`
- 被测文件 SHA256：`session_agent.py 5e5e4b54…`、`lifecycle.py e9f95058…`、`state_machine.py f41585b1…`、`experiment_supervisor.py 08d68cab…`
- 测试日志：`h6-worker-gate/stage1_logs/test_stage1{a,b,c}_*_final.log`（31/31 OK，退出码 0）
- 注入环境：Windows 11（`Windows-11-10.0.26200-SP0`）、Python 3.12.6（runtime python）、全部在 `tempfile.TemporaryDirectory()` 隔离目录；故障通过真实多进程（`worker_proc.py`）、真实 OS 锁崩溃、模拟 Controller 重启（替换 Supervisor 实例 + 重放 `_reconcile_experiment_handles`）、可控假实验子进程（`python -c "time.sleep(...)"`）、篡改 Handle deadline/pid 等**真实机制**注入，不使用 mock 绕过锁/进程/恢复逻辑（仅 10ep 完成处理器中 Gate 依赖的 `stage10_gate_artifact` 在部分用例中替换为固定结果以隔离磁盘产物；C09 使用真实历史 fixture 跑真实 `R.evaluate_gate`）。

---

## 1. 注入总览

| ID | 类别 | 注入的故障 | 期望不变量 | 观测结果 | 证据测试 | 结论 |
|---|---|---|---|---|---|---|
| F01 | 队列竞态 | 两独立进程同时 claim 同一 task | 互斥：仅一个成功，token 一致 | 恰 1 成功；gen=1；token=胜者 | A01 | PASS |
| F02 | 队列竞态 | 1000 次 submit↔reclaim 并发交错 | 每轮恰一胜；无 lost-update；无 stale output | 480 submit-first / 520 reclaim-first；0 冲突、0 脏 output | A02 | PASS |
| F03 | 围栏 | 旧 claim_token 提交；新 token + 旧 generation 提交 | 全部拒绝且不落盘 output | token mismatch / generation mismatch；无 output | A03 | PASS |
| F04 | 围栏 | 锁内把 task generation 从 5 回写为 3 | fail-closed 抛错 + 审计；磁盘不回退 | RuntimeError；audit 含 `generation_regression_refused`；磁盘=5 | A04 | PASS |
| F05 | 锁抢占 | 活锁持有者 + 把锁文件 mtime 改到 1h 前，另一进程抢锁 0.7s | 不按年龄强拆活锁；超时失败；释放后可获取 | 超时失败（≥0.6s）；释放后成功 | A05 | PASS |
| F06 | 锁崩溃 | 持锁进程以 rc=17 直接崩溃（不走 finally） | OS 内核自动释放；后续进程快速获取 | 新获取 <1.5s 成功 | A06 | PASS |
| F07 | 锁身份 | 伪造 PID 复用（同 pid 不同进程启动时间）/ 不存在 pid / 空元数据 | 仅 pid+启动时间都匹配才视为存活 | True/False/False/False | A07 | PASS |
| F08 | 锁身份 | 非 owner（owner_token 不匹配）调用 `_release_lock_meta` | 不得释放/改写他人锁；owner 可释放 | MINE→False 且文件不变；OTHER→True 且 released | A08 | PASS |
| F09 | 提交崩溃窗口 | 已写合法 output 但 task 仍 claimed（模拟 submit 中途崩溃）；另测过期 claimed+output 被 claim 扫描 | 合法 output 收敛 done（不重复执行）；claim 不再派发 | `done_recovered`、`recovered_from_hanging_output=true`；claim 返回 None 且 task=done | A09 | PASS |
| F10 | 提交崩溃窗口 | 已写非法 output（坏 JSON）后崩溃 | 隔离到 `.quarantine/`，task 可重试，重试成功 | `output_quarantined`；原文件移除；隔离目录非空；重提交 done | A10 | PASS |
| F11 | 续租 | 错误 token / 错误 generation / 超大 extend 带 max_ttl | 拒绝非法续租；TTL 固定为 now+extend 且受 max_ttl 上限 | 3 次 TTL∈[50,61]s；坏 token/gen=False；9999→≤61s | A11 | PASS |
| F12 | CLI 契约 | CLI `submit` 不传 `--generation` | 拒绝（rc=2）并提示 | rc=2，输出含 generation | A12 | PASS |
| F13 | 锁域 | 完整流程后检查残留锁文件 + 源码 | 仅单一 `.queue.lock`，无 per-task 锁 | 仅 `.queue.lock`；源码无 `_task_lock_path` | A13 | PASS |
| F14 | 状态迁移 | 用真实生产 state 副本（含 41 候选、历史证据、next_index）迁移两次 | 8 单例字段/候选/证据/索引无损；幂等；Lane A enabled、B disabled | 逐项相等；两次规范化 JSON 完全一致 | B01 | PASS |
| F15 | 配置故障 | Lane B disabled 但注入 `new` 候选与 current_candidate | 主循环不触碰 B：不创建/不推进/不改候选 | `_lane_ids=["A"]`；`_step_lane(B)=False`；候选字节级不变 | B02 | PASS |
| F16 | 静态退化 | 检查是否仍有对 8 个单例字段的直接赋值 | 0 直接写；必须存在 `_lane_ids/_step_lane/_migrate_lanes` | 全部满足 | B03 | PASS |
| F17 | 错误污染 | lane A 旧 error → A 新候选；lane B error；清除 B error | 新候选清 A 旧 error；B error 不污染 A/顶层；显式清除生效 | 全部断言通过 | B04 | PASS |
| F18 | 观测面 | 迁移 state 写 heartbeat/ledger/dashboard | 均呈现 lanes 与 controller_error | heartbeat.lanes A/B、LEDGER `Lanes:`、dashboard `## Lanes` + controller_error | B05 | PASS |
| F19 | 注册表 | 同内容重复生成；改 hypothesis 后再生成 | 内容未变幂等不新增版本；变化生成新版本且旧版字节不可变 | v1 unchanged；v2 生成；v1 字节不变；task 引用 v2 path+sha | B06 | PASS |
| F20 | 队列隔离 | lane A/B 任务 + 无 lane legacy 任务 + CLI `list --lane B` | 各 lane 只能领/看本 lane；legacy 归 A | 全部通过 | B07 | PASS |
| F21 | 主循环阻塞 | 源码扫描 + 运行时两次并发启动 | lifecycle 0 处 `proc.wait(`/`Popen(`；start 不阻塞；2 实验真并发 | 静态 0；启动 <1s；双 rc=0 总时长 <4s（串行需 2.4s+） | C01、C02 | PASS |
| F22 | Stop 中断 | 长实验 `sleep(30)` 运行中触发 stop 取消 | 快速终止进程树并持久化 CANCELLED，不等待训练结束 | <5s（实测约 1–2s）；pid 死亡；cancel_confirmed_dead=true | C03 | PASS |
| F23 | 重复启动 | 实验运行中重复 `_step_lane`；完成后主循环轮询 | 不重复 launch；完成回调恰 1 次；active 清理完整 | 1 Handle；第二次 step 无新增；回调 1 次 rc=0；lane 列表清空 | C04 | PASS |
| F24 | Controller 崩溃（进程存活） | 启动实验后丢弃 Supervisor（模拟重启），调用 `_reconcile_experiment_handles` | 重新 attach 存活 pid，不新建实验；最终单次完成回调 | 仍 1 Handle、pid 不变、RUNNING、有 reattached_utc；回调 1 次 | C05 | PASS |
| F25 | Controller 崩溃（进程已死） | 死 pid + 合法结果；死 pid + 无结果；无 pid | 有结果→消费 rc=0；无结果→rc=-1 同候选 infra 重试（非算法失败）；无 pid→QUARANTINED + 候选 experiment_quarantined 且不调用完成 | 三支均符合；无盲目重启 | C06 | PASS |
| F26 | 超时 | 把运行中 `sleep(20)` 的 deadline 改为过去 | 取消进程树，按 rc=124/timed_out 走 infra 重试，不判算法失败 | 回调 1 次 (124, True)；进程死亡 | C07 | PASS |
| F27 | 超时/无结果兼容 | 30ep rc=0 但无 artifact；200ep 启动；10ep 真实 fixture 成功；10ep rc=2 无 artifact | 无 artifact→EXPERIMENT_INCOMPLETE 退避重试同候选；真实 fixture→真实 Gate verdict；rc=2 不产生 ALGORITHM_GATE_FAILED | 全部符合（见日志 C09/C10 行） | C09、C10 | PASS |

**汇总：27 组故障注入 / 31 个测试全部按预期通过（PASS），未发现未修复的失败。**

---

## 2. 关键故障窗口分析（按类别）

### 2.1 Queue 锁与竞态（F01–F08、F13）

- **旧实现缺陷回顾（Stage 0 审计）**：O_EXCL 锁文件 + 300s mtime 强拆 → 活锁可被抢占、崩溃后 300s 内全队列阻塞、`.task_<id>.lock` 与 `.queue.lock` 双锁域导致跨操作竞态、`submit_output` 在锁外校验 token 存在 TOCTOU。
- **新实现**：OS 级跨进程锁（Windows `msvcrt.locking` / POSIX `fcntl.flock`）保证进程死亡由内核释放（F06 <1.5s）；锁文件只存 owner 元数据；不再按年龄拆锁（F05 证明活锁不被旧 mtime 抢占）；单一 `.queue.lock` 覆盖全部写路径（F13）；`_write_task_locked` 单调 generation + 审计（F04）；`submit_output` 锁内二次校验 token+generation（F03），output 以 tmp+`os.replace` 原子落盘。
- **1000 次真实多进程交错（F02）**：两种线性化顺序均出现（480/520），每轮恰一个操作生效；reclaim-first 分支验证旧 submit 未能写入 output（`output` 不存在、generation=3），证明没有"过期提交覆盖新租约"的脏写。
- **残留风险**：Windows `msvcrt.locking` 锁定的是字节范围（首字节），其他非合作进程若直接写 `.queue.lock` 可能干扰——所有队列写路径均通过 `session_agent` 合作调用，未发现绕过；若未来有外部脚本直接写 task JSON，需纳入统一 API。**[INFERRED]**

### 2.2 提交崩溃窗口（F09、F10）

- 旧实现中 `submit_output` 写 output 后更新 task 非原子：若崩溃在两者之间，task 保持 `claimed` 直至租约过期，之后 `claim_task` 可能重新派发导致重复执行/结果丢失。
- 新实现 `_recover_hanging_outputs_unlocked` 在 `claim_task` 与显式 `recover` 命令中扫描"output 存在但 task 非 done"：
  - 合法 output（task_id/kind/candidate_id 匹配 + schema 校验通过）→ 直接收敛 `done`，`claim_token=None`，`recovered_from_hanging_output=true`（F09）；
  - 非法 output → 移入 `tasks/.quarantine/`（保留证据），task 维持 claimed 可被原 token 重提交或过期后重领（F10）。
- 测试同时覆盖了"claim_task 路径触发恢复"（不依赖人工 `recover`），保证 Worker 轮询即可自愈。

### 2.3 状态迁移与 Lane 隔离（F14–F20）

- 用**真实生产 state.json 的只读副本**验证迁移无损（不是合成样例）：8 个单例字段、candidates 集合、evidence_archive、next_index、accepted、pareto_archive 全部逐项相等；两次迁移规范化 JSON 完全一致（幂等）。
- Lane B 禁用验证采用"注入候选 + 直接调用 `_step_lane("B")`"：候选字典字节级不变、不产生任何事件/文件；`_lane_ids` 只返回 A。
- 错误隔离：构造 A/B 双 lane 同时有 error 的 `LiveState`，验证 A 新候选只清 A、B error 不影响 A 与顶层 `current_error`（修复 Stage 0 发现的 `CURRENT_STATE.current_error` 跨候选残留）。
- 静态断言确保未来修改不会回退到直接写单例字段（F16）。

### 2.4 异步实验监督（F21–F27）

- **非阻塞**：源码级断言（0 `proc.wait(`/`Popen(` in lifecycle）+ 运行时实测（两次 `start` <1s、主循环 0.6s 内 >5 次迭代、两实验并发完成总耗时 <4s 而串行需 ≥2.4s）。
- **Stop 中断**：`sleep(30)` 实验中取消实测 <5s 且进程树死亡、Handle 标记 `CANCELLED` + `cancel_confirmed_dead=true`；主循环在 stop 路径先取消再落盘，不会遗留孤儿实验继续消耗 GPU。
- **重复启动防护**：运行中第二次 `_step_lane` 不新增 Handle；`validate_step` 对活动 Handle 直接返回；恢复后仍只有 1 个 Handle（F23/F24）。
- **崩溃恢复三态**（F24/F25）：存活→attach 不重跑；已死+合法结果→消费；已死+无结果→同候选 infra 重试 rc=-1（**不是** `ALGORITHM_GATE_FAILED`）；无 pid→`QUARANTINED` + 候选 `experiment_quarantined` + 主循环 `PAUSED_EXPERIMENT_QUARANTINED`（fail-closed）。
- **超时**（F26）：deadline 触发 `cancel` 并合成 `rc=124, timed_out=True` 事件，完成处理器分类 `INFRA_RETRYING` 并记录 `timeout_confirmed_dead`；进程确认死亡。
- **兼容**（F27）：10ep 真实历史 fixture 经真实 `R.evaluate_gate` 得合法 verdict；10ep rc=2 无 artifact → `EXPERIMENT_INCOMPLETE` 重试；30ep rc=0 无 artifact → `INFRA_RETRYING` + 退避、候选仍 `stage30_running`；200ep 走同一路径。

---

## 3. 测试开发过程中发现并修正的问题（如实记录）

| 问题 | 现象 | 处理 | 结果 |
|---|---|---|---|
| 测试断言与 reclaim/claim 双重 generation 递增不符 | A03 初始预期 reclaim 后 gen=2，实际 reclaim 1→2、新 claim 2→3 | 修正断言为 3（实现语义正确：每次状态跃迁递增） | 复跑通过 |
| 1C 代码块替换误删 `summarize_validation` / `write_candidate_report` | 首次运行 NameError | 从 `HEAD` 恢复两函数并重跑 1B/1C | 全部通过（最终 31/31） |
| 默认 `python` 缺 numpy 导致 Gate fixture 测试报 `ModuleNotFoundError('numpy')` | C09 失败 | 改用 runtime python（numpy 2.5.4）执行全部套件 | 通过 |
| Supervisor 模块 docstring 含 `EVENT_LOG` 导致静态测试误报 | C01 断言失败 | 静态检查排除 docstring 正文后再断言 | 通过 |
| fixture 选择：旧 v2/多 seed 产物触发 IDENTITY_INVALID | C09 无法得到合法 verdict | 选择 `seeds==[0]` 且 `gate_policy_version=="v3_strict"` 的真实历史产物 | 通过 |
| `_deactivate_experiment` 调用参数错误 | 运行时 TypeError | 改为位置参数 `(state, None, rec, terminal_state="CANCELLED")` | 通过 |

> 以上均为测试/接线问题，不涉及设计缺陷；最终代码与测试在同一 commit 树验证。

---

## 4. 未注入 / 残留风险（UNKNOWN，留待后续 Stage）

1. **[UNKNOWN] 真实 GPU 资源故障**：GPU 被占用、UUID 变化、训练进程与 GPU 映射不符、磁盘满（`/data` 96% 使用）——Stage 3 实施 lease 与 headroom 后再注入。
2. **[UNKNOWN] 真实远端 SSH runner 故障**：网络中断、sshd HUP、远端孤儿进程、远端结果文件部分写入——Stage 4/5 影子验证。
3. **[UNKNOWN] WorkBuddy 双 Worker 不同 cwd 并发**：是否真并行、是否会互相抢占同 lane 任务——Stage 2 实测。
4. **[UNKNOWN] `PAUSED_BY_BRAIN` 长时间 hold 后 resume**：事件在内存队列中滞留期间若 Controller 重启，Handle 由 `_reconcile_experiment_handles` 恢复（死进程→无结果→infra retry；活进程→attach），该组合未单独注入测试，逻辑路径已被 F24/F25 分别覆盖。
5. **[UNKNOWN] 30ep/200ep 成功路径的 Evidence 远端同步与 Gate-Evidence 绑定重试**：测试未发起真实 GitHub 证据提交；`_finalize_validation_success` 代码原样保留，仅调整调用方式，风险低但未端到端注入。
6. **[INFERRED] Windows `taskkill /F /T` 对跨会话进程树**：测试覆盖本地父子进程树（`python -c sleep`），未覆盖远端 ssh 拉起的孙进程。

---

## 5. 结论

- Stage 1 定义的三类故障面（Queue 事务/锁、Lane 状态迁移/隔离、异步 Experiment 生命周期/恢复）共 27 组故障注入全部通过，关键不变量（互斥、无脏写、fail-closed、不重复启动、不误判算法失败、快速 stop、唯一写者）均得到运行时或静态证据支持。
- 未发现需要阻塞 Stage 1 验收的缺陷；残留风险全部属于后续 Stage（2/3/4/5）范围，已在任务书边界内明确不实施。
