# H6 Autoresearch — Stage 0: N-Lane Parallel Research Infrastructure Read-Only Architecture Audit

- 审计时间：2026-12-25 15:08–15:40 (GMT+8)
- 审计角色：Executor（只读审计，未修改任何运行代码/配置/队列/状态/实验，未提交/推送，未启动训练，未读取或输出任何凭证）
- 审计对象：本机 `D:/Desktop/H6 generalization/glial-bicyc` 的 `tools/autoresearch/*`（Controller/Queue/Runner/Evidence/Gate 真实运行代码）、WorkBuddy 自动化 DB 中的当前生效 Worker Prompt、GPU 服务器 `hxz@10.108.12.142` 的只读进程/GPU/锁状态、`autoresearch-lifecycle/` 运行态文件与日志。
- 证据标记：`[V]` = VERIFIED（代码/文件/进程直接观测），`[I]` = INFERRED（由多个已验证事实推出），`[U]` = UNKNOWN（无证据，不得当成 PASS）。
- 结论：**STAGE_0_PASS**（含 6 项 `[U]` 需在 Stage 3/4 用受控实验确认，见 P 节）。C040 运行身份与状态未被改变（`aec7be4a` 仍为 `ar/C040-10ep` HEAD，工作区干净，10ep 正在运行）。

---

## A. Executive Summary

### A.1 真实系统一句话
当前不是"多 Agent 框架"，而是 **1 个单进程 Controller + 3 个 WorkBuddy 原生定时自动化会话（串行）+ 每任务 1 个 Kimi 子代理 + 1 台 8×RTX2080Ti GPU 服务器 + 1 个整 stage 级全局文件锁** 的本地科研流水线：

1. **Controller**：`tools/autoresearch/lifecycle.py`（PID 57120，run `5bc3f61d`，`2026-12-24T14:22:55Z` 启动）是唯一的状态机、唯一 writer。它维护 `state.json`（1.25MB）、`events.jsonl`、`live/LIVE/EVENT_LOG.jsonl`（带 seq）、`heartbeat.json`，并负责候选分配（`next_index`）、worktree 治理、10ep/30ep/200ep 实验调度、canonical metrics、Gate、Evidence、研究记忆和 GitHub 发布。
2. **Worker**：不是常驻进程，而是 WorkBuddy 应用内 3 个 `ACTIVE` 自动化（`:00` `539764b5`、`:20` `9e8dc947`、`:40` `7044be3d`，均 `custom-local:group/executor`，cwd=`D:/Desktop/H6 generalization`）。每次触发在一个可见会话里执行 14,203 字符的 `H6 Autoresearch — Research Engineer Orchestrator` Prompt：`session_agent.py list` → `claim` 最早 pending → 建隔离 worktree → 调 **1 个 Kimi K3.1 Pro 子代理**（`Agent` 工具，`model=custom-local:auto/kimi-k3.1-pro`, `max_turns=200`）做科研设计/伪代码 → 外层力工实现源码+测试+服务器 CPU 验证 → 组装 `_out` → `preflight`/`submit` → 退出。Worker 不写 Controller 状态、不 commit/push。
3. **Runner/GPU**：Controller 的 `h6_verify.py`（10ep）或 `stage_validate.py`（30/200ep）通过 SSH 在服务器干净 worktree 里启动 `remote_runner.py`；runner 获取**整 stage 全局独占 flock**（`.gpu_scheduler.lock`），按 `nvidia-smi memory.used <= 800MiB` + 硬编码顺序 `[2,3,4,5,6,7,1]`（非 200ep 才追加 0）挑 GPU，每个 GPU 一个 `run_h6_reset.py --gpu <host_index>`（内部设 `CUDA_VISIBLE_DEVICES=<index>`），`preexec_fn=os.setsid` 建进程组，单 job 超时 `killpg(SIGKILL)`。**不存在 GPU UUID 租约账本、不存在 CPU/RAM 配额、不存在两阶段设备确认。**
4. **Evaluation/Evidence**：Controller 独占 Gate（`h6_rules.evaluate_gate` v3_strict，重算 canonical metrics + 校验 B0/manifest/identity pins/forbidden patterns/mechanism evidence），Evidence 用内存 git tree（临时 `GIT_INDEX_FILE`）提交并推 `autoresearch-evidence` + fetch 回读校验；Live 单飞发布线程推 `autoresearch-live`；研究记忆推 `autoresearch-memory`（postmortem + 本轮新加的 outcome 看门狗）。

### A.2 本轮用户特别关心的两个问题
- **问题 A（`current_error` 跨候选残留）— 确认为真实字段卫生 Bug `[V]`**：`CURRENT_STATE.json` 里 `current_candidate=C040`、`current_stage=10ep`，但 `current_error` 仍是 C039 的 `"10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%)"`。代码证据：`state_machine.py` 仅在 3 处写 `current_error`（`refresh_candidate` L655、`transition` L1049、`set_evidence_state` L1384，以及发布失败 L1729），只在 2 处清空（`sync_from_legacy` L458 仅当 PAUSED 且 pause_reason；`set_evidence_state` L1386 仅当 REMOTE_VERIFIED/ARCHIVED/GENERATING）。`_project_candidate`（L513–561）与 `pick_next_from_failure` 建新候选后**从不清空** `current_error`。当前只影响展示（Gate/恢复不读该字段），但双 lane 复用同一快照字段会变成"A 的错误显示在 B 上/被 B 恢复逻辑误判"的 P0 风险。
- **问题 B（GitHub 状态 ≠ 服务器运行时代码）— 确认 `[V]`**：`autoresearch-live` 只是派生快照；真实运行时代码在本地 `glial-bicyc/tools/autoresearch/`（不在 `main` 分支树里，也不在 GitHub 默认视图）。本报告全部结论均基于**本地真实运行代码 + 本机/服务器实时进程观测**，不是 GitHub Markdown。

### A.3 对双 lane 最关键的事实（按重要性排序）
1. **服务器没有 GPU 调度器进程/账本**：`remote_runner.py` 内嵌全局 `fcntl.flock` 独占整 stage（L350–353），持锁期间完成 `wait_for_gpus`（L122–138）与所有 cell。**任何两个 stage 都无法并行**（哪怕两台不同 lane 各跑 10ep）。这是双通道"看似并行实际串行"的直接原因 `[V]`。
2. **WorkBuddy 同工作区自动化会话是串行的**：44 次运行 0 次重叠；18:20 的触发等到 18:39:07（C032 会话结束）才跑；22:40 的 `:40` 会话跑完 C035（到 23:19:39）后，23:20:09/23:20:53 才依次补跑 `:00`/`:20` `[V]`。且今晨 00:11:25 锁屏后 `AutomationPowerLifecycle` 暂停调度到 08:04:54 解锁才 sweep `[V]`。→ 3 个自动化 cwd 相同，**无法同时承载两条 lane 的并发 Worker 会话**；Stage 2 必须解决（不同 cwd/独立自动化或接受 Worker 串行）。
3. **队列锁粒度不一致（潜在 P0）**：`claim_task`/`renew_lease`/`_reclaim_stale_unlocked` 用**全局队列锁** `.queue.lock`（`_cross_process_lock` L74–111，`O_EXCL` 锁文件 + 300s 陈旧强拆），而 `submit_output`（L545–603）用**每任务锁** `_task_lock_path`。两把不同锁保护同一 task JSON → reclaim 与旧 Worker submit 可并发交错（read-modify-write lost update / generation 回写倒退）。当前租约 7200s 远大于会话时长所以罕见；双 lane 并发回收时必现。
4. **事件/快照/状态全部假设"单 Controller 进程"**：`LiveState.emit` 只有进程内 `threading.RLock`，seq = 尾部 seq+1（`state_machine.py` L768–813）；外部写入只有"大小变化检测"标志 `_ledger_external_write` 和启动/60s `audit_event_ledger`。**绝不能启动第二个 Controller**（`detect_live_controller` L579 用 PID 存活拒绝重复启动 `[V]`）。N-lane 设计必须保持单 Controller 单 writer。
5. **GPU 选择只看显存阈值，无 UUID/利用率/进程身份**：`read_gpus` 只查 `index,memory.used`（L95–108）；当前 GPU1 被他人进程占 3164MiB/96%，因 >800MiB 被跳过（安全）；但若有进程占 <800MiB 或利用率 100% 但显存低，会被误判空闲。`run_h6_reset.py` 用 `CUDA_VISIBLE_DEVICES=str(args.gpu)`（L384），未在启动后核对实际 GPU UUID（无两阶段确认）。
6. **实验/缓存身份强（可跨 lane 复用）**：`h6_verify.experiment_identity`（L42–79）覆盖 manifest + config + evaluator + dataset + h6_common/h6_rules/h6_verify/remote_runner + B0 + gate policy；远端结果目录按 `ar_runs/<sha12>/<stage>/<proto>_s<seed>/attempt<N>`，复用需 `attempt*_result.json` 且 manifest_sha+variant+remote_commit 全匹配（`remote_runner.py` L282–317）；`h6_verify` 要求本地 worktree 干净（L268）且服务器 `sync_worktree` 校验 HEAD==sha 且干净（`h6_common.py` L319–340）。
7. **锁/租约/围栏现状**：queue claim 有 `claim_token` + `generation` 双围栏（claim L291–297、renew L345、check L357–368、submit L559–565、preflight L626）；但 **fencing 只到 Worker 任务提交层**，实验启动/完成/证据发布不检查 generation（因为 Controller 独占执行，目前不需要）；worktree 隔离默认开启（`infra_policy.worker_worktree_isolation=true`），claim 时建 detached worktree（L202–231），提交后 `reset --hard sha` 到主工作树并删除 worktree（L1562–1566）。
8. **失败分类已区分 infra/算法**：`infra_policy.rule` 明文禁止把 infra/incomplete/identity 失败转成 `ALGORITHM_GATE_FAILED`；`classify_measurement_failure`（`h6_rules.py` L489–506）把 ssh/timeout/network 归 `INFRA_RETRYING`，其余 rc!=0 归 `EXPERIMENT_INCOMPLETE`，实测 C034 rc=2 被归类 `EXPERIMENT_INCOMPLETE` 并自动重试 3 次后成功 `[V]`。
9. **服务器资源画像**：64 CPU、251GB RAM（235GB avail）、`/data` 5.5T 已用 96%（仅 215G 空闲，P1 风险）、8×RTX2080Ti 11GB（Driver 450.57 / CUDA 11.0 / torch 1.3.0 / jittor 1.3.8.1）；当前 GPU3 被 C040 P3 s0 attempt1 占用（5911MiB，PID 32894，父进程 remote_runner 32870 持 flock 23 分钟）。
10. **当前生效 Worker 架构与 VNext 冲突点**：现行 Prompt 明确要求外层力工创建 **Kimi 科研子代理**（`Agent` 工具 + `resume` 同一 `AID`），并含"Token 纪律"（不重复读 Charter/记忆、只读摘要）。VNext 要求"Worker 自己完成全部科研、不用子代理、不因省 token 过度截断"——这是**方向性变更**，且隐含外层自动化模型是否要从力工改为强模型（如 Kimi）需用户拍板（当前 3 个自动化 `model_id=custom-local:group/executor`）。本报告只出草案，不安装。

---

## B. 当前真实架构图（VERIFIED）

```
┌──────────────────────────── Windows 本机（D:/Desktop/H6 generalization）────────────────────────────┐
│                                                                                                   │
│  WorkBuddy 应用（宿主调度器，进程 WorkBuddyAI-app.exe）                                             │
│    ├── 自动化 :00 539764b5 (ACTIVE, 每小时, model=group/executor, cwd=workspace)                     │
│    ├── 自动化 :20 9e8dc947 (ACTIVE, 每小时, 同上, prompt 3 份字节一致 14,203 chars, sha 54bf9012…)   │
│    └── 自动化 :40 7044be3d (ACTIVE, 同上)                                                          │
│        · 同一 workspace 内自动化会话串行；锁屏时 dispatch 暂停；解锁后 sweep 补跑 [V]                 │
│        · 每个会话是一个可见 WorkBuddy 会话（session id = claimed_by）                                │
│        · 会话内跑外层 力工 模型；需要科研时通过 WorkBuddy `Agent` 工具创建 1 个 Kimi 子代理          │
│          （model=custom-local:auto/kimi-k3.1-pro, max_turns=200, resume 同一 AID）                  │
│                                                                                                   │
│  Worker 会话（瞬时，无常驻进程）                                                                    │
│    ├─ Bash → session_agent.py list/claim/renew/check/preflight/submit  --root glial-bicyc         │
│    ├─ Write/Edit → 仅 worktree 内 mutable_scope 文件 + 仓库外 _ctx/_evidence/_out/_run_test 脚本    │
│    └─ 不写 state.json / 不写 EVENT_LOG / 不 git commit/push                                        │
│                                                                                                   │
│  Controller 进程（唯一常驻，PID 57120, run 5bc3f61d, python -u tools/autoresearch/lifecycle.py）    │
│    ├─ 主循环（~2s idle）：refresh_cfg → heartbeat → 内存同步看门狗 → stop 检查 → ledger 审计 →       │
│    │                      brain_control → 状态机推进（candidate 状态）→ live_maybe_publish          │
│    ├─ 状态：state.json（单 writer, 原子替换）、events.jsonl（无 seq）、heartbeat.json                │
│    ├─ Live：state_machine.LiveState → live/LIVE/EVENT_LOG.jsonl(seq) + CURRENT_STATE.json +          │
│    │        candidate_cards + decisions；单飞发布线程 → autoresearch-live（内存 git tree + readback）│
│    ├─ 队列：agents/tasks/<task_id>.json + .output.json；session_agent 模块（队列锁 O_EXCL）           │
│    ├─ 候选分配：state["next_index"] → "C%03d"；分支 ar/Cxxx-10ep；harness snapshot 覆盖              │
│    ├─ 实验：h6_verify.py(10ep) / stage_validate.py(30/200ep) ──ssh──▶ 服务器                         │
│    ├─ Gate：h6_rules.evaluate_gate（v3_strict）+ prepromotion_guard（identity pins/guard/机制证据）   │
│    ├─ Evidence：evidence_sync（内存 git tree + GIT_INDEX_FILE 临时索引 → push + fetch 回读校验）      │
│    └─ 记忆：research_memory（RESEARCH_KNOWLEDGE/CANDIDATE_HISTORY/knowledge_archive）→ autoresearch-memory│
└───────────────────────────────────────────────┬───────────────────────────────────────────────────┘
                                                │ ssh (BatchMode, 无 tty, ConnectTimeout 20s)
┌───────────────────────────────────────────────▼────── Linux GPU 服务器 hxz@10.108.12.142 ─────────┐
│  /data/hxz/fsccl74_h6_autoresearch/                                                               │
│    repo_ar.git (bare)  ← git push sha:refs/heads/ar-verify（sync_worktree）                       │
│    ar_worktrees/<sha12>/  ← clone --shared --no-checkout + checkout <sha>（干净工作树）            │
│    ar_runs/<sha12>/<stage>/<proto>_s<seed>/attempt<N>/  ← 训练输出（run_h6_reset --run-root）       │
│    ar_runs/.gpu_scheduler.lock  ← remote_runner.py fcntl.flock(LOCK_EX) 整 stage 独占             │
│    ar_runs/<sha12>/verify_<stage>_summary.json ← runner 汇总（cells/failed）                        │
│                                                                                                   │
│  remote_runner.py（每次 stage 一个进程）：                                                        │
│    1) fcntl.flock(全局锁, LOCK_EX)   ← 阻塞等待直到前一 stage 释放                                │
│    2) nvidia-smi --query-gpu=index,memory.used → free_gpus(stage, 800MiB, order=[2,3,4,5,6,7,1](+0))│
│    3) 每 GPU 一线程 run_job：Popen(run_h6_reset.py --gpu <idx>, preexec_fn=os.setsid)              │
│       run_h6_reset: os.environ["CUDA_VISIBLE_DEVICES"]=str(args.gpu) 后训练（内部用可见设备 0）     │
│    4) 成功判定：status=COMPLETED & variant 匹配 & source_manifest_sha256 匹配 & remote_commit==sha  │
│    5) 复用：ar_runs/<sha12>/.../attempt*_result.json（校验 manifest_sha+variant）                  │
│    6) 超时：job_timeout(10ep=3600s/30ep=7200s/200ep=43200s) → os.killpg(SIGKILL)                    │
│                                                                                                   │
│  服务器现状 [V]：8×RTX2080Ti 11GB；GPU1 他人进程 yunmeng 3164MiB/96%；GPU3 C040 P3 PID 32894 5911MiB│
│  （父 remote_runner PID 32870 持 flock）；64 CPU；251GB RAM；/data 96% used（215G free）           │
└───────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## C. Controller / Worker / Runner 调用链（VERIFIED，含文件:行号）

### C.1 Controller（`tools/autoresearch/lifecycle.py`，192,222 bytes，3852 行，sha256 `f075f06e940be432…`）
| 阶段 | 入口函数（行号） | 调用链 / 关键行为 |
|---|---|---|
| 启动 | `main()` L3539 | `load_state()` → `migrate_state` → `detect_live_controller` L579（PID 存活即拒绝二启）→ `start_controller_identity` L609 → `refresh_cfg` L734 → 启动 `_heartbeat_loop` L753 与 `start_publish_worker` L222 → `reconcile_startup` L619 → `run_startup_recovery_audit` L3470（ledger 审计 `repair=True`，evidence commit 本地可解析检查，queue reconcile）→ `live_transition("IDLE")` → 主循环 |
| 主循环 | L3643– | 每轮：`refresh_cfg()`（重读 stage_config.json 热更 `C.CFG`）→ `write_heartbeat` L486 → `_maybe_sync_memory_outcome` L1640（本轮新增）→ `_consume_stop_file` L3453（`STOP_CONTROLLER` 文件/SIGTERM → `STOPPED_BY_SESSION`，state/GPU/lease 保留）→ 60s `audit_event_ledger(repair=False)` → `SM.read_brain_control`（hold/stop 文件）→ 状态机推进（按 `current_candidate.status` 分支 L3720+）→ `live_maybe_publish`（`_PUBLISH_WAKE` 唤醒单飞线程 L197） |
| 候选分配 | `pick_next_from_failure` L2967 | `cid = "C%03d" % state["next_index"]; state["next_index"] += 1`（L2973/2980）→ `choose_parent`（Pareto archive 选父）→ `save_state` → `live_event CANDIDATE_CREATED` → 写 state；**唯一分配点，无锁（单 writer 保证）** |
| 任务派发 | `maybe_run_evolve` L2895 / `build_evolve_task` L2824 / `prepare_task_refs` L1671 | `fused_evolve=true`：把 `pending_postmortem`（失败候选）+ 下一候选打包成一个 `evolve` 任务 → `SA.write_task(LIFECYCLE, task, kind="evolve", candidate_id, attempt)` → `state["evolve_task_id"]`；等待 Worker claim/submit；`apply_evolve_output` L2860 原子落 postmortem（`apply_postmortem_output` L2671）+ `apply_agent_output` L1886 |
| 候选提交 | `apply_agent_output` L1886 → `commit_candidate_changes` L1472 | `git add -A`（在 claim worktree 或主树）→ 以 `worktree_base_sha` 为 diff_ref → 自动 revert 非 mutable_scope/受保护路径（`_protected_paths_set` L1391，`tools/`、`autoresearch-lifecycle/` 等）→ `_auto_repair_card` L1430 → `validate_candidate_diff` L1293（`src/approach` 必须有真实改动 + h6_guard 禁词）→ `git reset --soft diff_ref` + `git commit` → 若 isolated：`git reset --hard sha` 主树 + `_remove_worktree` → `ensure_trial_ref` → `E.publish_branch_ref(sha, "ar/Cxxx-10ep")`（force-with-lease + ls-remote 校验） |
| 10ep 验证 | `run_stage10_verification` L2167 → `_execute_10ep_measurement` L2145 | `subprocess.Popen([PY, h6_verify.py, "--stage","10ep"], cwd=ROOT)`，`proc.wait(timeout=job_timeout+1800)`（10ep 3600+1800=5400s），超时 `proc.kill()` 仅杀本地子进程；`rc!=0 or res is None` → 读 `verify/<sha12>/result.json` 与日志尾 → `classify_measurement_failure`（h6_rules L489）→ `INFRA_RETRYING/EXPERIMENT_INCOMPLETE/IDENTITY_INVALID/RESULT_INVALID` → `stage10_verify_retry` + 指数 backoff（`agent_policy.backoff_seconds=[15,60,180,300]`），**绝不转成 ALGORITHM_GATE_FAILED** |
| 30/200ep | `validate_loop` L3142 → `run_validation` L3035 | `stage_validate.py --stage 30ep/200ep`，`proc.wait()` 无超时（由子进程内 ssh timeout 8 天兜底） |
| Gate 与归档 | `run_stage10_verification` L2244 → `R.evaluate_gate` → `prepromotion_guard` L904 → `_archive_and_complete_stage10` L2456 | Gate 通过才 `prepromotion_guard`（artifact_ok / stage_variant_seeds / protocols / manifest_matches_commit / identity_pins / scope_paths / algorithm_change_present / forbidden_scan / mechanism_evidence）；失败则 `status=stage10_failed`、`pending_postmortem=cid`、`live_event CANDIDATE_ARCHIVED` |
| 记忆/证据 | `sync_stage_evidence` L1022 / `_sync_memory_to_github` L1588 / `RM.append_knowledge_increment` | Evidence 必须 `ok` 且 `remote_verified` 才推进（`stage10_sync_pending` + `resume_stage10_sync_pending` L2603 重试）；postmortem 落盘时写 `memory/knowledge_archive/<CID>.md` + curated store → `refresh_history` → `sync_memory_branch`（push + fetch readback）；看门狗 L1640 按 state 指纹在候选状态变化时也同步 |
| 心跳 | `_heartbeat_loop` L753 / `write_heartbeat` L486 | 线程每 30s 写 `heartbeat.json`（`process_alive` 用 `C.pid_alive`），唤醒 publisher；`live` 发布间隔 60s 或事件触发 |

### C.2 Worker（当前生效）
- 触发：WorkBuddy 自动化（3 个 recurring，`rrule=FREQ=HOURLY;INTERVAL=1;BYMINUTE=0/20/40`，`model_id=custom-local:group/executor`，`cwds=["D:/Desktop/H6 generalization"]`，prompt 14,203 chars，3 份 sha256 `54bf9012cdd6950a…` 完全一致，与 `h6-worker-gate/outer_orchestrator_prompt.md` 逐字节一致 `[V]`）。
- 队列 CLI：`tools/autoresearch/session_agent.py`（`list|claim|renew|submit|preflight|check|status`），见 E/G 节。
- 科研子代理：Prompt §3 要求 `Agent(subagent_type="general-purpose", model="custom-local:auto/kimi-k3.1-pro", max_turns=200, run_in_background=false)`；`resume=<AID>` 同一子代理（§5.B）；子代理 Charter 在 `h6-worker-gate/subagent_charter.md`（28,805 chars，sha256 `8db8ff0b…`，本轮未改）`[V]`。
- 产出：worktree 内 `src/approach/*`、`tests/*`、`research/h6_autoresearch/{candidate_cards,research_specs}/*`；仓库外 `_ctx_<task>.json`、`_evidence_<task>/`、`_out_<task>.json`、`_test_<task>_*.log`；不 commit/push，不写队列状态，不调 Controller API。

### C.3 Runner/GPU（`remote_runner.py`，19,368 bytes，481 行）
- `main()` L320：读 stage 配置（10ep: epochs=10, seeds=[0], protocols=[P0,P3], job_timeout=3600；30ep: 7200；200ep: epochs=200, seeds=[0,1], job_timeout=43200）；校验 seed policy；`sha=git HEAD`；`dirty` 检查（L345–347 拒绝脏工作树）；`source_manifest_sha()` 按 `git ls-files src fsccl74 fsccl61/pipeline` 对**工作树字节**算 sha（L79–92）。
- **全局锁**：`lock_fh = open(ar_runs/.gpu_scheduler.lock, "a+"); fcntl.flock(lock_fh, LOCK_EX)`（L351–353）——持锁整个 stage（含 `wait_for_gpus` 等待）。
- **GPU 选择**：`read_gpus()` L95 `nvidia-smi --query-gpu=index,memory.used`；`free_gpus()` L111 按 `order=[2,3,4,5,6,7,1]`（stage != "200ep" 追加 0）筛 `memory.used <= free_mib`（默认 800）；`wait_for_gpus` L122 每 15s 轮询，默认等 86400s（10ep 由 h6_verify 传 7200s）。
- **进程管理**：`run_job` L233：`Popen(cmd, cwd=REPO, stdout=log, stderr=STDOUT, env=..., preexec_fn=os.setsid)`（L265）；`proc.wait(timeout=job_timeout)`；超时 `os.killpg(os.getpgid(pid), SIGKILL)`（L271）；结果校验 L282–289（`status=COMPLETED`, `variant`, `source_manifest_sha256`, `remote_commit==sha`）。
- **并发上限**：`--max-concurrent` 默认 6（L331），线程池 round-based 调度（L435–470）；每 job 占 1 GPU。
- **复用/幂等**：`find_reusable` L306 读 `ar_runs/<sha12>/<stage>/<proto>_s<seed>/attempt*_result.json`（校验 ok/variant/manifest_sha）；`next_attempt_number` L144 从真实 attempt 目录续号，`max_attempts=12`。

### C.4 Evaluation / Evidence
- `h6_verify.py`（24,398 bytes，486 行）：`experiment_identity()` L42（manifest + 8 个 file hashes + stage/variant/seeds + gate policy → identity_hash）；`_cache_candidate()` L283（同 head 或跨 head 仅当 manifest 相同才复用，schema_version∈{2,3,4}）；`main()` L253：`sync_worktree(head)` → ssh `remote_runner.py --stage 10ep ... --gpu-wait-seconds 7200`（`ssh_run_stream` timeout=7000s，L371）→ `fetch_remote_json(remote_out)` → 校验每 cell（variant/manifest/remote_commit/matrix 形状/有限值）→ `C.official_metrics(matrix, cc)` 重算 canonical 并 `metrics_close` 与 summary 对比（L407–411）→ 与 B0 配对算 signed deltas/coverage → `apply_gate_policy` L124 → 写 `autoresearch-lifecycle/verify/<sha12>/result.json` + `report.md`。
- `stage_validate.py`（14,425 bytes，282 行）：30/200ep 同构；ssh timeout 8 天（L127）；`--gpu-wait-seconds 604800`（L124）；输出 `autoresearch-lifecycle/validation/<cid>/<stage>/result.json`。
- `evidence_sync.py`（35,535 bytes，729 行）：`bundle_from_result` L167（manifest + source snapshot + report + result + B0 对照）→ `validate_bundle` L386（哈希完整性）→ `sync_stage_bundle` L639 → `_make_commit` L484（`GIT_INDEX_FILE=git_dir/h6_tmp_index_<uuid>`，`read-tree old` + `hash-object` + `update-index --cacheinfo` + `write-tree` + `commit-tree` + `update-ref refs/heads/<branch> commit old` CAS；`finally: tmp_index.unlink()`）→ `_push_and_verify` L562（`git push url commit:refs/heads/branch` → `fetch url +refs/heads/branch:refs/remotes/evidence_verify_xxx` → 校验 remote commit==commit 且每文件 blob sha256 一致）。
- `h6_rules.evaluate_gate` L208（v3_strict）：integrity OK + 6 个 signed delta 严格 >0 + coverage 阈值（P0≥8/10, P3≥16/20）+ 每 seed 覆盖达标；`evaluate_mechanism_evidence` L664 校验候选卡 `H6_MECHANISM_EVIDENCE` 与 diag_counts；`classify_measurement_failure` L489。
- `h6_guard.py`（9,981 bytes）：`FORBIDDEN_PATTERNS` L26–34（task_id/task_position/old_images/exemplar_memory/tiny_imagenet/num_tasks==10|20/P0|P3 literal branch）；`prepromotion_guard` 与 `session_agent.preflight_task` 都会扫描新增行。
- `identity_pins.json`：23 个受保护文件（含 lifecycle.py `f075f06e…`、session_agent.py、state_machine.py、stage_config.json、official_metrics.py、dataset_config.py、run_b0_official.py 等），`check_identity_pins_tree` L1237 在 `prepromotion_guard` 中校验。

---

## D. Worker Prompt 原文位置及版本（VERIFIED）

- 真实生效位置：WorkBuddy DB `C:/Users/13219/.workbuddy-ai/workbuddy.db` → 表 `automations`（3 条非删除记录），字段 `prompt`。
  - `539764b5-cc64-4e4a-8ba4-b2c713747b59`（`:00`）、`9e8dc947-0d17-4de0-83c0-0bb3728d7d70`（`:20`）、`7044be3d-7f8d-48e4-bdc9-fc0e2c6baf05`（`:40`）。
  - 3 份 prompt **字节级一致**：14,203 字符，159 行，sha256（UTF-8）= `54bf9012cdd6950a…`（完整值见下）；`model_id=custom-local:group/executor`；`cwds=["D:/Desktop/H6 generalization"]`；`status=ACTIVE`；`schedule_type=recurring`；`rrule=FREQ=HOURLY;INTERVAL=1;BYMINUTE=0/20/40`。
- 仓库外参考副本：`D:/Desktop/H6 generalization/h6-worker-gate/outer_orchestrator_prompt.md`（与本轮 DB 提取逐字节一致，`rstrip` 比较为 True）。
- 本轮提取副本：`D:/Desktop/H6 generalization/h6-worker-gate/STAGE0_worker_prompt_current.md`（供审计引用）。
- 标题：`# H6 Autoresearch — Research Engineer Orchestrator`；章节：`## 0` 队列/claim → `## 1` 职责边界与红线（外层力工 Research Engineer + 唯一 Kimi K3.1 Pro Research Scientist 子代理）→ `## 2` claim 后 worktree 校验 + 写 `_mk_ctx` 生成 `_ctx`（实时算 Charter SHA256、不含 claim_token）→ `## 3` 创建唯一 Kimi 子代理（`Agent` 参数模板）→ `## 4` 工程实现与可复现测试闭环 → `## 5` A/B/C 分流（A 类工程问题自修不 resume Kimi；B 类科研问题 6 项最小问题包 resume 同一 AID；C 类禁止 Worker 自行科研归因）→ `## 6` 一致性审查/候选卡/`_out` 机械组装 → `## 7` Preflight→Submit（≤3 次 preflight，单次 submit）→ `## 8` Token 纪律与最终原则。
- 子代理 Charter：`D:/Desktop/H6 generalization/h6-worker-gate/subagent_charter.md`（28,805 chars，sha256 `8db8ff0bb7ba8b9e5ccc2f9716165137b55f4a52e57948156bb3e1394ddc2974`，`_ctx.charter_sha256` 每轮实时计算）。
- 相关运行态补充：`native_agent.agent_mode="session"`、`fused_evolve=true`、`session_task_ttl_seconds=3600`；`agent_policy.max_attempts_before_pause=12`。
- **审计发现（与 VNext 的差异）**：现行 Prompt 依赖子代理（Kimi）承担科研，外层力工只做工程；VNext 要求无子代理、Worker 自主科研——**涉及自动化模型是否改为强模型**（当前 `group/executor` 力工为低消耗模型），需在 Stage 2 前由用户明确（本报告不更改任何配置）。

---

## E. Shared Mutable Resource Inventory（VERIFIED）

| # | 资源（路径/标识） | 读/写者 | 跨进程? | 现有锁/原子性 | 双 lane 风险 |
|---|---|---|---|---|---|
| E1 | `autoresearch-lifecycle/state.json`（1.25MB） | 仅 Controller 写；live publisher 读快照 | 是（读） | 单 writer；`C.write_json_atomic`（tmp + `os.replace`）；`state_version` 递增 | 若出现第二 writer → lost update；必须保持单 Controller |
| E2 | `autoresearch-lifecycle/live/LIVE/EVENT_LOG.jsonl`（1.28MB，last seq 17168） | 仅 Controller `LiveState.emit` 写 | 是（读） | 进程内 `threading.RLock` + 缓存 `_seq`；**无跨进程锁**；`_ledger_external_write` 仅检测大小变化；启动/60s `audit_event_ledger` | 第二 writer/进程 → 重复 seq；N-lane 必须仍单 Controller emit |
| E3 | `autoresearch-lifecycle/events.jsonl`（164KB，legacy） | 仅 Controller `log_event` 追加 | 是（读） | 无锁、无 seq（追加 JSONL） | 同 E2；单 writer 假设 |
| E4 | `autoresearch-lifecycle/heartbeat.json` | 仅 Controller 写（主循环 30s + 启动） | 是（读） | `write_json_atomic` | 单 writer |
| E5 | `live/LIVE/CURRENT_STATE.json`、`CURRENT_CANDIDATE.md`、`AUTORESEARCH_STATUS.md`、`candidate_cards/*`、`decisions/*` | 仅 Controller 写（`LiveState._write_current` 等，`_lock` 内） | 是（读） | 进程内锁 + `_atomic_write_json`；发布线程读 `ACTIVE_STATE` 深拷贝快照（`lifecycle.py` L210） | 单 writer；**current_error 字段跨候选残留（见 A.2）** |
| E6 | `agents/tasks/<task_id>.json` + `.output.json`（当前 40 任务/80 文件） | Controller `write_task`（无锁，仅新建）；Worker 经 CLI `claim/renew/submit/preflight`；`_reclaim_stale_unlocked` | 是 | `.queue.lock`（`O_EXCL` 锁文件，300s 陈旧强拆，30s 超时）用于 claim/renew/reclaim；**`submit_output` 用 `.task_<id>.lock`（不同锁）**；`open(out,"x")` 独占建 output；`_atomic_write` | **P0：锁域不一致（E/G 节）**；无 lane 字段；`list_pending` 按文件名字典序取 `[0]` |
| E7 | `agents/tasks/.queue.lock`、`.task_*.lock` | 所有队列 CLI 调用者 | 是 | `O_EXCL` 创建；写入 PID 但**不校验持有者存活**；mtime > 300s 即 unlink 强拆 | 长临界区（>300s）会被抢锁；双 lane 高并发下 stale-break 竞争概率↑ |
| E8 | `autoresearch-lifecycle/worktrees/<task>_g<gen>` | Worker 在隔离 worktree 编辑；Controller commit 后删除；`prune_retired_worktrees`（当前目录空） | 是 | 每个 claim 独立 detached worktree（`git worktree add --detach <wt> <branch HEAD>`） | N-lane 需保证同候选不共享 worktree；当前每 task 唯一 |
| E9 | 主工作树 `glial-bicyc` 分支/HEAD | Controller `prepare_candidate_branch`（checkout/reset）；`commit_candidate_changes` `reset --hard sha`；Worker 不写主树 | 是 | 单 writer Controller；`git` 重试 4 次 | 若两 lane 同时由不同进程 checkout → 必然冲突；必须单 Controller |
| E10 | 研究记忆 `autoresearch-lifecycle/memory/*`（4 核心 + `knowledge_archive/` + `directions/` + `curated_knowledge.json`） | 仅 Controller 写（postmortem / 看门狗 `refresh_history` / `_sync_memory_to_github`）；Worker 只读快照 `memory_snapshots/` | 是（读） | 单 writer；`RM.append_knowledge_increment` 幂等 marker；`sync_memory_branch` 内容哈希短路 | N-lane 必须继续 Controller-only 写 + 版本化追加 |
| E11 | `memory_snapshots/ms_*`（manifest.json + 文件哈希） | Controller `prepare_task_refs` 写；Worker/Kimi 读并校验 | 是（读） | 内容寻址（snapshot_id=hash）；不可变 | 安全 |
| E12 | `autoresearch-lifecycle/verify/<sha12>/result.json`、`validation/<cid>/<stage>/result.json`、`reports/*` | Controller 的 h6_verify/stage_validate 写 | 是 | 目录按 sha12/cid 隔离；`write_json_atomic` | 不同候选天然隔离；同候选并发（不应发生）会冲突 |
| E13 | `autoresearch-lifecycle/logs/*`、`live_publish_state.json`、`github_sync_state.json` | Controller | 是 | 追加/原子写 | 单 writer |
| E14 | 服务器 `ar_worktrees/<sha12>` | `sync_worktree` 创建/复用 | 是 | 校验 HEAD==sha 且干净才复用，否则 `rm -rf` 重建 | 不同 sha 不同目录；同 sha 复用只读（runner 不改 tracked 文件） |
| E15 | 服务器 `ar_runs/<sha12>/...` | `remote_runner` 写；Controller fetch 读 | 是 | 目录按 sha12/stage/cell/attempt 隔离；`write_json_atomic` | 同候选不同 lane 不会出现（全局唯一候选分配）；**跨候选不会串**（sha12 目录隔离） |
| E16 | 服务器 `ar_runs/.gpu_scheduler.lock` | `remote_runner.py` `fcntl.flock(LOCK_EX)` | 是 | 整 stage 独占 flock；进程退出内核自动释放 | **P0：全 stage 串行化，双 lane 无法并行** |
| E17 | 服务器 8×GPU（UUID 见 F 节） | `remote_runner` 选择 + `run_h6_reset` 使用；他人进程共享 | 是 | **无 GPU lease/UUID 账本**；仅 `memory.used<=800MiB` 判断 | **P0/P1：无法互斥租约、无法确认旧进程退出** |
| E18 | GitHub 分支：`autoresearch-evidence`、`autoresearch-live`、`autoresearch-memory`、`ar/Cxxx-10ep` | 仅 Controller push（`evidence_sync`/`LiveState`） | 是 | 内存 git tree + `update-ref` CAS；push 后 fetch 回读校验；live 有 single-writer 冲突检测（L1647–1662） | 单 writer 保持安全；N-lane 仍由单 Controller 发布 |
| E19 | `.git/h6_tmp_index_*`（evidence/live/memory 的临时 index） | `evidence_sync._make_commit` 创建，finally unlink | 是 | 每次 uuid 唯一名；本机安全删除钩子会拦截后台进程 unlink → 曾堆积 580 个/9.88MB（已人工清理 531） | P2 磁盘卫生；N-lane 写入频次↑会加速堆积 |
| E20 | `agents/tasks` 外：仓库外 `_ctx_/ _out_/ _evidence_/ _test_`（workspace 根） | 各 Worker 会话按 `<task_id>` 命名写；Controller 读 `_out`（实际通过 tasks/*.output.json） | 是 | 文件名含 task_id 隔离 | 不同 task 不冲突；同 task 并发由 claim 互斥保证 |
| E21 | `autoresearch-lifecycle/strict_wt`（独立 worktree @ `executor/h6-worker-led-research`） | 无（备用 Controller 代码分支，未参与当前进程） | — | — | 保持不误用 |
| E22 | WorkBuddy `automations` / `automation_runs` / session 存储 | WorkBuddy 宿主 | 是 | 宿主内部；同 workspace 串行 | 双 lane 并发 Worker 受宿主限制（见 J21） |

---

## F. GPU / CPU / RAM / I/O 资源画像（VERIFIED 2026-12-25 15:08–15:10）

| 项 | 实测 | 备注 |
|---|---|---|
| GPU | 8 × NVIDIA GeForce RTX 2080 Ti，11,019 MiB 显存/卡 | Driver 450.57，CUDA 11.0；`nvidia-smi` 索引 0–7，UUID 见下 |
| GPU 0 | `GPU-ba67faad-b211-1188-977c-2cdad48840ae` 0 MiB / 0% | 空 |
| GPU 1 | `GPU-fc1acd5b-e6ed-44f0-cc29-2bfc8a5522ca` 3164 MiB / 96% | 他人进程 `yunmeng`（PID 33120，非本流水线）；因 >800MiB 被 runner 跳过 |
| GPU 2 | `GPU-d19ae658-0928-fae0-732a-2c40a9750727` 0 MiB / 0% | 空 |
| GPU 3 | `GPU-e3535211-aa3b-f70c-9bf2-6e2456dd1ec9` 5914 MiB / 0%（采样时） | **C040 P3 seed0 attempt1**（PID 32894，父 remote_runner PID 32870，已运行 ~23min，持全局 flock） |
| GPU 4 | `GPU-9dd7aef7-37e6-f21f-a806-730c0d8b3cb0` 0 MiB | 空 |
| GPU 5 | `GPU-ce0dbacd-8c04-f946-233a-ad22e2b19335` 0 MiB | 空 |
| GPU 6 | `GPU-0a4b995e-b852-4414-a23b-28334e85ce1b` 0 MiB | 空 |
| GPU 7 | `GPU-b9dc26c3-1a19-1693-d0a8-9c553ef1b76a` 0 MiB | 空 |
| CPU | 64 逻辑核（服务器） | `OMP_NUM_THREADS=4`、`MKL_NUM_THREADS=4` 每训练进程 |
| RAM | 251 GB total，14 GB used，235 GB available | 充裕 |
| 磁盘 | `/data` 5.5T total，5.0T used，**215G free（96%）** | **P1：200ep checkpoint/日志可能撑爆**；需监控/清理策略 |
| 运行环境 | Python `/home/hxz/miniconda3/envs/jittor_env/bin/python`；torch 1.3.0；jittor 1.3.8.1 | `LD_LIBRARY_PATH=…/jittor_env/lib` |
| 并发上限（现状） | `remote_runner --max-concurrent` 默认 6；10ep 实际 2 cells（P0/P3）→ 2 GPU；30ep 2 cells；200ep 4 cells（P0/P3 × seed0/1） | 由 `gpu-free-mib=800` 阈值和空闲 GPU 数进一步限制；**无 CPU/RAM/I/O 约束测量** |
| 实测耗时（参考） | 10ep P0+P3 并行约 20–35 min；30ep 约 45–50 min（C035 22:47? 23:48→00:36 ~47min） | 双 lane 并行收益需在 Stage 4 实测 CPU/IO 争用 |

---

## G. Lock / Lease / Fencing 审计（逐项 VERIFIED）

| 机制 | 真实实现（证据） | 结论 |
|---|---|---|
| Atomic claim | `session_agent.claim_task` L276–335：`with _cross_process_lock(.queue.lock)` → `_reclaim_stale_unlocked` → `list_pending`（文件名排序取 `[0]`，或按 `task_id` 过滤）→ 设 `status=claimed`, `claim_token=uuid4`, `generation+=1`, `lease_expires_epoch=now+ttl`（默认 7200s）→ 建隔离 worktree（失败回滚 pending）→ `_atomic_write` | **PARTIAL**：同锁内互斥有效；但 `list_pending` 无 lane 过滤、按文件名字典序非显式 created 序；stale-break 无 owner 存活校验 |
| Lease | `lease_expires_epoch`；`renew_lease` L338（token 校验，`max(now, old)+extend` **可累加**）；`_reclaim_stale_unlocked` L169（过期→`pending`、`claim_token=None`、`generation+1`、retire worktree）；`submit_output` L567 若过期但 token/gen 仍匹配则自动续期（`lease_auto_renewed_on_submit=True`） | **PARTIAL**：续约累加可能把租约无限推长；reclaim 与 submit 不同锁（见下） |
| Fencing | `claim_token` + `generation` 校验点：claim（写入）、`renew_lease`（token）、`claim_is_current`（token+gen+lease）、`submit_output`（token+gen）、`preflight_task`（claim_is_current）。**实验启动/完成/证据发布无 generation 校验**（因 Controller 独占执行） | **PARTIAL**：Worker 任务层有 fencing；跨锁竞态可绕过（见 H/J） |
| Queue lock | `_cross_process_lock` L74–111：`os.open(path, O_CREAT|O_EXCL|O_WRONLY, 0o600)` 写 PID；`FileExistsError` 时读 mtime，`> LOCK_STALE_SECONDS(300)` 则 `unlink` 重试；默认 timeout 30s 抛 `RuntimeError`；退出 finally `unlink`（不校验是否仍为自己创建） | **PARTIAL**：① 持有超 300s 会被强拆 → 双持有；② finally 可能删掉别人刚建的锁（经典 race）；③ 无 PID 存活验证 |
| Task lock vs queue lock | `submit_output` 用 `_task_lock_path(task_id)` L552，而 `claim_task`/`renew_lease`/`_reclaim_stale_unlocked` 用 `_lock_path()`（queue lock） | **FAIL（P0 for N-lane）**：同一 task JSON 存在跨锁并发写风险；单 lane 下因租约 7200s 极少触发 |
| Event seq | `LiveState.emit` L768：`seq = self._last_seq()+1`；`_last_seq` 尾部读取+进程内缓存；`with self._lock`（RLock）；启动/60s `audit_event_ledger`（L898）连续性校验、torn-tail quarantine、baseline | **PASS（单 Controller 单 writer 前提）**；无跨进程锁 → **N-lane 绝不能多 writer** |
| State snapshot | `save_state` L448：`state_version+=1`，`C.write_json_atomic`（tmp+`os.replace`），`write_ledger`；`load_state` 直接 json；启动 `migrate_state` + `run_startup_recovery_audit` | **PASS（单 writer）**；无文件锁保护多读一写之外的写者 |
| Worktree isolation | `claim_task` L307–333：`H6_WORKTREE_ISOLATION=1` 或 task/CFG 要求 → `git worktree add --detach <wt> <branch HEAD>`；`worktree_base_sha=HEAD`；commit 后 `reset --hard sha` + remove；`prune_retired_worktrees` min_age 3600s | **PASS** |
| Runner process mgmt | `run_job` L265 `preexec_fn=os.setsid`；超时 `os.killpg(SIGKILL)`；`h6_verify` `ssh_run_stream` timeout 7000s 只 `proc.kill()` 本地 ssh；`stage_validate` timeout 8 天 | **PARTIAL**：远端 runner 自身异常退出无清理；ssh 客户端被杀后远端是否收到 HUP 未验证 [U] |
| GPU lock | `remote_runner` L351–353 `fcntl.flock(LOCK_EX)` on `.gpu_scheduler.lock`，持锁整个 stage | **FAIL（设计层面）**：整 stage 全局串行，无 GPU 级租约；双 lane 无法并行 |
| GPU identity | `read_gpus` 只读 index+memory.used；`free_gpus` 硬编码顺序；`run_h6_reset` 设 `CUDA_VISIBLE_DEVICES=index`；启动后无 UUID 核对 | **FAIL（N-lane 必须重做）**：无 UUID/利用率/进程身份/两阶段确认 |
| Cache | `h6_verify.experiment_identity` L42（8 文件 hash + manifest + stage/variant/seeds + policy）；`_cache_candidate` L283；remote `find_reusable` L306（manifest_sha+variant+attempt*_result） | **PASS**：身份覆盖完整；跨候选隔离靠 sha12 目录 |
| Evidence | `_make_commit` 临时 index + `update-ref CAS`；`_push_and_verify` fetch 回读逐文件 sha256；`sync_stage_bundle` 失败 → `SYNC_PENDING` + `stage10_sync_pending` 重试（`resume_stage10_sync_pending` L2603） | **PASS**（单 writer + CAS + 回读） |
| Recovery | `run_startup_recovery_audit` L3470（ledger audit repair、evidence commit 本地可解析、queue reconcile）；`reconcile_startup` L619（agent_running→retry same candidate；stage10_running→verify_retry；recover_interrupted_cells）；`STOP_CONTROLLER` 优雅停机（实测 PID 53512→57120 恢复 `recovery_audit.ok=true`） | **PASS**（实测验证） |

---

## H. Event / State / Snapshot 一致性审计（VERIFIED）

1. **两层账本并存**：
   - `live/LIVE/EVENT_LOG.jsonl`：带 `seq`/`event_id`/`utc`/`controller_run_id`/`candidate_id`/`stage`/`event`/`outcome`/`details`，`emit` 在快照更新前追加（L771 注释 "Append one event ... BEFORE any snapshot update"）；当前 last seq **17168**（`2026-12-25T06:46:42Z STAGE_STARTED`），`CURRENT_STATE.snapshot_event_seq=17168` 与之一致；`snapshot_seq=1481`。
   - `events.jsonl`（legacy）：`log_event` L468 追加，无 seq/无锁（单 writer）。
   - 结论：当前一致；`state.json.last_applied_event_seq=17162` 略小于 17168 属正常（`save_state` 在 `STAGE_STARTED` emit 前写入，`save_state` L454 读取当时 `_last_seq()`）。
2. **快照与事件顺序**：`LiveState.transition` L1043 先 `emit(STATE_TRANSITION)` 再改 `_current` 并 `_write_current`；`set_evidence_state` 同理；`save_state` 先 `write_json_atomic(state)` 再 `write_ledger`。
3. **崩溃恢复**：`audit_event_ledger(repair=True)` 建 baseline、torn-tail quarantine、连续性校验；`reconcile_startup` 处理 `agent_running`/`stage10_running` 等中间态（回退同候选重试，不丢候选）；`recover_interrupted_cells` 将 RUNNING cell 标 RETRYING。
4. **外部写者检测**：`emit` 发现文件大小与 `_known_offset` 不符且非本 writer → 记录 `_ledger_external_write`（不阻止写入）；`audit_event_ledger(repair=False)` 每 60s 在 main loop 检查，失败 → `RECOVERY_REQUIRED` 停机。
5. **发现**：`LiveState.emit` 的锁是 `threading.RLock`（进程内）；没有跨进程文件锁。**在 N-lane 中若让 lane 进程直接 emit，会破坏 seq 唯一性；必须保持"仅 Controller emit"或引入跨进程锁。**
6. **`current_error` 残留（问题 A）**：见 A.2，已验证；建议修复为"候选切换/新候选创建/阶段开始（stage10_running 等）时清空 `current_error`"，或在 N-lane 中把 `current_error` 改为 per-lane 字段并带 `candidate_id`/`stage` 归属。

---

## I. Worktree / Cache / Evidence 隔离审计（VERIFIED）

| 项 | 现状 | 结论 |
|---|---|---|
| Worktree 路径 | `autoresearch-lifecycle/worktrees/<task_id>_g<generation>`，detached at 候选分支 HEAD（`worktree_base_sha` 写入 task rec） | 每个 claim 唯一；generation 递增避免旧 worktree 复用冲突（旧 worktree 进 `retired_worktrees`，`prune_retired_worktrees` 1h 后清） |
| 主树污染防护 | `commit_candidate_changes` L1512–1528：`mutable_scope` 外/`tools/`/`autoresearch-lifecycle/`/`autoresearch-results/` 全部 `_revert_path_to_base`；候选必须含 `src/approach/` 改动（`validate_candidate_diff` L1293） | PASS；实测 C030 自动 revert 3 个越界文件，C032/C033 均按 scope 入库 |
| Worktree 回收 | commit 后 `reset --hard sha` 主树 + `_remove_worktree(wt)`；`worktrees/` 当前为空 | PASS |
| 候选分支 | `ar/Cxxx-10ep` 由 `prepare_candidate_branch` L1207 从 `parent_sha` 创建/checkout；`sync_harness_into_branch` L1174 覆盖 `tools/autoresearch/*` 并提交 `chore(harness)`（`_harness_snapshot` L1163 在 checkout 前抓字节） | PASS；实测 C035 分支继承补丁 `2e083453` |
| 缓存键（本地） | `verify/<sha12>/result.json`；`_cache_candidate` 要求 `head==head` 或同 manifest 且 schema∈{2,3,4} 且 `experiment_identity_hash` 匹配；`result_path` 按 head[:12] | PASS：不同候选/不同 manifest 不会串 |
| 缓存键（服务器） | `ar_runs/<sha12>/<stage>/<proto>_s<seed>/attempt<N>`；`find_reusable` 校验 `ok` + `variant` + `source_manifest_sha256`；`run_job` 结束还校验 `status=COMPLETED`、`remote_commit==sha`、manifest 匹配 | PASS：跨候选不串；同候选 harness-only commit 不同 sha12 会重算（安全但可能重复计算，不污染） |
| 实验身份 | `h6_verify.experiment_identity`（8 文件 hash + manifest + stage/variant/seeds + policy）写入 result；`prepromotion_guard` 的 `manifest_matches_commit` 从 `git show sha:...` 重算 manifest 比对；`h6_verify` 要求工作树干净 | PASS（强身份） |
| Evidence | `autoresearch-evidence` 分支 `research/h6_autoresearch/candidates/<CID>/<stage>/...`（`bundle_from_result` L167 + source snapshot 哈希 + report + result + B0）；`validate_bundle` L386；推送后 fetch 回读逐文件 sha256；`_archive_and_complete_stage10` 记录 `evidence_archive[cid][stage]` | PASS；实测 C039/C040 证据 commit 远端 verified |
| 目录覆盖风险 | 同候选同 stage 若并发两 runner → 共享 `ar_runs/<sha12>/<stage>/...`；当前由全局 flock + 单 Controller 防止 | 单 lane PASS；N-lane 需保留"同候选同 stage 仅一个 runner"（candidate-stage 锁） |
| 临时索引残留 | `_make_commit` 的 `finally: tmp_index.unlink()` 在后台进程被环境安全删除钩子拦截 → `.git/h6_tmp_index_*` 曾积累 580 个/9.88MB（本轮已清理 531 个，剩 0） | P2：需定期清理或改为固定名复用 |

---

## J. P0 / P1 / P2 Hazard Register（20+ 场景推演，VERIFIED/INFERRED/UNKNOWN 标注）

> 级别定义：**P0** = 会污染实验结论/破坏状态/产生错误科研判断；**P1** = 并行效率下降/长期故障/恢复困难；**P2** = 长期卫生/质量问题。
> "现状"列指当前**单 lane**实现；"双 lane"列指直接并行化（不改造）后的结果。

| # | 场景 | 级别（双 lane） | 触发条件 | 当前实现是否安全（证据） | 潜在后果 | 目标防护 | 自动化测试 | 恢复策略 |
|---|---|---|---|---|---|---|---|---|
| J1 | 两 lane 同时创建候选（C041/C042 编号冲突） | P0 | 两进程各自读 `next_index` 写 state | 当前单 Controller：`pick_next_from_failure` L2967 唯一分配；`detect_live_controller` L579 阻止双 Controller | 编号碰撞/覆盖候选 | 候选分配仅在 Controller 内部（lane 只提交 lane 内请求，不直接写 state） | 并发调用分配 API 1000 次断言 ID 唯一 | 重启 Controller 从 state.json 恢复 `next_index` |
| J2 | 两 Worker 同时 claim | P1→P0 | 两 Worker 同时 `claim_task` | 单 queue 锁 O_EXCL 串行化（L278）；同 task 不会双 claim；但 `list_pending` 无 lane 过滤、按文件名字典序取 `[0]`（L136–154, L280–285） | 两个 lane 抢到对方的 task（若按全局队列） | lane 字段 + 每 lane 独立队列/过滤；`list --lane A` | 两个线程同时 claim 同 task → 仅 1 个成功；两 lane 并发 claim 各得本 lane 任务 | 释放/重排 pending；保留 claim token 审计 |
| J3 | Worker lease 超时后旧 Worker 复活（fencing） | P0 | A 失联→reclaim→B claim(gen=2)→A 恢复 submit | claim 有 token+gen；submit 校验 token+gen（L559–565）；**但 `submit_output` 用 `.task_<id>.lock`，`_reclaim_stale_unlocked` 用 `.queue.lock` → 两锁并发可交错**：A 在 reclaim 前读到 gen=1，reclaim 写 gen=2 pending，A 再写 done(gen=1) 覆盖 → 旧结果污染 | 旧 Worker 结果覆盖新 claim / 状态回退 | 统一用 queue lock 或 task lock 保护所有 task 写（单一锁域）；submit 前二次确认 generation 在锁内；reclaim 写 `fenced_generations` | 故障注入：暂停 A 至 lease 过期，B claim 后 A submit → 断言 A 被拒且状态不回退 | 若检测到 generation 回退，以 ledger/state 中更大 generation 为准并记录审计事件 |
| J4 | 两 Worker 同时写共享状态 | P1→P0 | 两 Worker 直接改 state.json/CURRENT_STATE | Worker 不写 Controller 状态（Prompt §1 红线；实测 `git status` clean、无 Worker 写 state 证据）；但 `session_agent` 允许任何进程调用（无调用者鉴权） | 若某 Worker 脚本绕过 CLI 写 state → lost update | 状态文件写权限仅 Controller；Worker CLI 只改 tasks/*.json；state 加 `controller_run_id` 写入校验 | 静态检查 Worker 工具调用记录中无写 state/live 路径；注入非法写 → audit 失败 | 从 `state.json` 备份/ledger 恢复；`RECOVERY_REQUIRED` |
| J5 | 两 Worker 同时追加 Event Log | P0 | 两进程调 `LiveState.emit` | 仅 Controller 进程 emit；`_lock` 是进程内 RLock；无跨进程锁（state_machine.py L768–813） | seq 重复/乱序/丢事件 | 保持单 Controller emit；或给 emit 加跨进程锁 + 启动校验 `controller_run_id` 唯一 | 双进程并发 emit 500 次 → 断言 seq 连续唯一（若支持）或断言第二进程被拒 | 启动 `audit_event_ledger(repair=True)` 隔离 torn tail；以 baseline 重建 |
| J6 | Controller 在状态更新中崩溃 | P1 | 写 state.json 时 kill -9 | `write_json_atomic` tmp+`os.replace`（h6_common L69–76）；写前 `state_version+=1`；启动 `load_state` + `migrate` + `run_startup_recovery_audit` | `.tmp` 残留或 state 与 ledger 短暂不一致 | 保留双缓冲/版本号；`state.json.bak`（当前无显式备份文件，靠 `state_pre_*` 手动） | kill -9 于 save_state 中途循环 50 次 → 重启后 state 可解析、ledger 一致 | `state_pre_*.json` 手动回退；`RECOVERY_REQUIRED` 阻止自动晋级 |
| J7 | Worker 崩溃但训练子进程仍在 | P1 | Worker 只做代码/测试，不跑正式训练（Prompt 红线）→ 训练由 Controller/h6_verify 启动；若 Controller 崩溃，本地 h6_verify 子进程+ssh 客户端死亡 | 远端 `remote_runner` 以 setsid 启动训练；ssh 客户端被杀时 sshd 是否向远端发 HUP 未验证 [U]；`remote_runner` 自身有 job timeout+killpg | 远端训练进程/runner 残留，持 flock 或占 GPU | 启动时记录远程 pgid；Controller 重启后对 `ar_runs/<sha>/` 检查活进程并回收；ssh 用 `-tt`? 不；在 runner 里写 pidfile + 启动清理 | 模拟 Controller 崩溃（kill 本机 h6_verify 进程）→ 检查远端进程与 flock 状态 | 手动/自动 `killpg` 残留进程；按 attempt 续跑（`find_reusable` 幂等） |
| J8 | GPU lease 超时但旧进程仍持有 GPU | P0 | 无 GPU lease；若未来按超时释放 lease 而旧训练进程未死 | **现状无 GPU lease**；仅全局 flock（进程死则释放）+ memory 阈值（>800MiB 的卡被跳过） | 两实验共享一卡（若旧进程显存<800MiB 或测量窗口差）→ 污染指标 | GPU UUID 级 lease + 进程身份（pid+starttime+pgid+UUID）+ 释放前验证进程已死/不再持有 GPU；QUARANTINED 状态 | 注入：runner 被杀但训练 child 存活 → 新 stage 不得使用该 GPU；验证 lease 审计 | 标记 QUARANTINED，人工/脚本清理进程后再释放 |
| J9 | CUDA_VISIBLE_DEVICES 映射错误 | P1 | 容器/MIG 或索引顺序变化；runner 把 host index 传 `--gpu` 且 `run_h6_reset` 设 `CUDA_VISIBLE_DEVICES=index`（L384） | 当前同机裸卡，`nvidia-smi` 索引与 CUDA 索引一致（假设 [I]）；无启动后 UUID 校验 | 用了错误 GPU（与别人共享）或报错 | 用 UUID 设 `CUDA_VISIBLE_DEVICES=GPU-xxx`；启动后 `torch.cuda.get_device_properties(0).uuid` 与 lease UUID 核对（两阶段确认） | 在 runner 注入错误 index/UUID → 实验必须拒绝启动并隔离 | 终止该实验，释放 lease 标 QUARANTINED |
| J10 | Runner 启动失败 | P1 | ssh 失败/worktree 同步失败/runner 抛错 | `sync_worktree` 校验 HEAD；`h6_verify.fail()` rc=2；`classify_measurement_failure` → INFRA/INCOMPLETE → retry same candidate（backoff）；flock 随进程退出释放 | 重试成本；若失败原因未分类可能误判 | 保留分类；增加 runner 启动前置检查（磁盘/GPU/锁）与明确错误码 | 断网/删 worktree/占满 GPU → 断言分类为 INFRA 且不产生 ALGORITHM_GATE_FAILED | 按 `infra_policy` 重试；超 `max_attempts` 暂停 |
| J11 | 实验完成但 Evidence 同步失败 | P1 | 网络/TLS/权限失败 | `sync_stage_evidence` → `SYNC_PENDING`；candidate `stage10_sync_pending`；`resume_stage10_sync_pending` L2603 重试；`evidence_policy.retry_sleep_seconds=10` | 卡在归档前，不丢结果 | 保留；重试上限+告警；同步幂等（`_make_commit` CAS） | 断网 60s 后恢复 → 自动补推成功且 commit 一致 | 手动 `resume_stage10_sync_pending`（下次主循环自动） |
| J12 | 两候选错误读取对方 cache | P0 | 共享缓存目录或键缺身份 | `verify/<sha12>/result.json` 与 `ar_runs/<sha12>/...` 按 sha 隔离；`experiment_identity_hash` 校验 8 文件+manifest+seeds；`find_reusable` 校验 manifest_sha+variant | 若未来缓存键去 sha12 或共享 | 保持 sha12 目录 + 完整 identity hash；Stage 1 加 lane 维度（可选） | 伪造另一候选 result 改 sha → 断言被拒 | 删除可疑缓存条目重跑（幂等） |
| J13 | 两候选覆盖同一输出目录 | P1 | 同 sha 同 stage 并发（不应发生） | 同 sha 不会并发（单 Controller + 全局 flock）；`reports/verify_10ep_<cid>.log` 按 cid | 日志交错/结果覆盖 | 保留全局 flock 或加 candidate-stage 互斥锁；目录加 attempt/lane | 并发启动同 sha 两次 → 第二被锁拒绝 | 清空该 attempt 目录重跑 |
| J14 | 共享研究记忆写入冲突 | P0 | 两 Worker 同时更新记忆文件 | 记忆只由 Controller 写（postmortem / 看门狗）；Worker 只读 `memory_snapshots/`；`append_knowledge_increment` 幂等 marker | 若 lane 直接写 → 丢经验/错乱 | 保持 Controller-only 写；lane 产出 memory proposal，Controller 校验后追加（带 candidate/sha/evidence/结论等级） | 两 lane 同 tick 产出 postmortem → 断言两条知识均在、无覆盖 | 从 `curated_knowledge.json` + archive 重建 `RESEARCH_KNOWLEDGE.md` |
| J15 | 一 lane Gate 失败，另一 lane 200ep | P1 | 200ep 持全局 flock 最长 12h（4 cells） | **当前会阻塞另一 lane 的 10ep**（整 stage flock） | 双 lane 吞吐下降/饿死短任务 | 用 GPU UUID 级 lease 取代整 stage flock；公平调度（lane 权重/长任务配额） | 模拟 lane A 200ep + lane B 10ep 并发 → 断言 B 用空闲卡推进且不共享卡 | 释放/重排 lease；暂停长任务可重入 |
| J16 | Controller 暂停/会话中断 | P1 | `STOP_CONTROLLER`/SIGTERM/brain hold/宿主锁屏 | 实测：`STOP_CONTROLLER` → `STOPPED_BY_SESSION` → 重启恢复 `recovery_audit.ok=true`；锁屏时 WorkBuddy 暂停自动化（00:11–08:04 实测） | 自动化暂停导致任务滞后（已发生 8 小时） | 操作层面：保持屏幕解锁/电源策略；Controller 侧已有优雅停机 | 停/启循环 3 次 → state/ledger/heartbeat 一致、无重复任务 | 解锁后 `automation sweep` 自动补跑；`STOPPED_BY_SESSION` 重启自动恢复 |
| J17 | 服务器重启后存在残留 GPU 进程 | P1 | 服务器 reboot/崩溃 | 无启动时 GPU 进程扫描；`free_gpus` 仅看 memory.used（>800MiB 的卡被跳过） | 残留进程与新一轮抢卡（若显存低） | runner 启动时检查 `nvidia-smi --query-compute-apps` 并记录 owner；对未知占用不分配 | 人为起占卡进程（<800MiB）→ 断言不被误用 | 手动清理残留进程；lease 审计 |
| J18 | GitHub 同步失败后重复发布事件 | P2 | push 失败重试 | Live/Evidence 是"整文件快照 commit"而非事件增量；`_make_commit` CAS；`publish` 有 single-writer 冲突检测（L1647–1662）；重试幂等（内容相同 `unchanged` 短路） | 无重复事件；仅可能重复尝试 | 保留；证据/记忆发布同样幂等 | 断网重试 5 次 → 远端只有 1 个有效 commit，内容一致 | 重试直到 SYNCED；`SYNC_PENDING` 自动重试 |
| J19 | Candidate ID 冲突 | P0 | 两个分配者 | `next_index` 单 writer；`detect_live_controller` 防双 Controller；`ar/Cxxx-10ep` 分支名含 cid | 若双 Controller → 冲突 | 保持单 Controller；启动强制 PID/run_id 唯一检查（已有 L579） | 尝试启动第二 Controller → 断言退出（不写状态） | 终止第二进程；从 state.json 恢复 |
| J20 | 代码在实验启动后被修改 | P0 | 运行期间改工作树/源码 | `h6_verify` `repo_clean()` 拒绝脏树（L268）；`sync_worktree` 校验服务器 HEAD==sha 且干净；`source_manifest_sha` 从 git ls-files 工作树字节算；`run_job` 校验服务器 manifest == 本地 manifest；`prepromotion_guard.manifest_matches_commit` | 若校验缺失 → 结果不代表提交代码 | 保留；实验启动后禁止修改对应 worktree（只读挂载/权限）；Stage 1 加"启动前 manifest 锁定 + 启动后复核" | 启动后修改一个 src 文件 → 断言 cell 判 identity mismatch 被拒 | 丢弃该 attempt，重新从干净 sha 同步 |
| J21 | WorkBuddy 同 workspace 自动化串行（**新发现**） | P0（双 lane 架构） | 两 lane 各靠一个自动化会话并发执行 | 实测 44 runs 0 重叠；18:20→18:39 延迟；22:40 会话跑完 23:19:39 后 23:20:09/23:20:53 才补跑 | 双 lane 不能同时跑 Worker 会话；并行退化为串行 | 为 lane B 配置独立 cwd 的工作区/自动化（待验证宿主是否允许并发）或改用非 WorkBuddy 的独立 Worker 进程；Stage 2 必须实测 | 两个不同 cwd 自动化同点触发 → 观测是否并发（Stage 2 影子） | 回退为单 lane 串行；任务不丢 |
| J22 | 锁屏暂停自动化（**新发现**） | P1（运行） | 系统锁屏 | 今晨 00:11:25 `lock-screen detected, run while locked disallowed` → 08:04:54 unlock 后 sweep（实测） | 夜间数小时不触发（已发生） | 运维：不锁屏/电源设置；或缩短任务窗口；可加监控告警 | 锁屏 10min → 断言 automation_runs 无新增、解锁后补跑 | 解锁自动 sweep；无需人工 |
| J23 | `current_error` 跨候选残留（问题 A） | P1→P0（双 lane 共用字段） | 新候选创建/阶段开始未清旧错误 | 实测 CURRENT_STATE：C040 带 C039 error；代码仅 L458/L1386 清 | 状态展示错误；双 lane 误判 | 新候选/阶段切换清空或 per-lane `error{candidate,stage,msg}` | 断言新候选创建后 `current_error is None` | 直接清空字段（下次 refresh） |
| J24 | `.git/h6_tmp_index_*` 临时索引泄漏 | P2 | `_make_commit` finally unlink 被安全删除钩子拦截 | 实测曾 580 个/9.88MB；已清 531 剩 0；后台进程仍会被拦 | 缓慢增长（~几 MB/天） | 改为固定名复用 index（每 repo 一个）或定期清理脚本 | 运行 1 天统计数量上限 | 手动清理（已验证安全） |
| J25 | 服务器 `/data` 96% 满 | P1 | 200ep checkpoint/日志增长 | 实测 215G free；无自动清理策略证据 [U] | 训练失败/写盘失败 | 监控 + 旧 attempt 归档/清理策略（Stage 3） | 检查可用空间阈值告警 | 清理旧 attempt（保留 manifest/result） |
| J26 | `_cross_process_lock` 300s stale 强拆竞态 | P1 | 持锁 >300s（慢 git worktree/磁盘抖动）或两等待者同时强拆 | `_cross_process_lock` L94–99：`age>300` 直接 unlink，不校验 PID 存活；finally 无条件 unlink（L107–111） | 双持有锁 → 同时写 task/queue 状态 | 锁文件写 pid+starttime；stale 前 `pid_alive` 检查；用 OS 文件锁（msvcrt/`filelock`）替代 O_EXCL 自旋；unlink 前核对 inode/内容 | 持锁 sleep 350s，第二进程进入 → 断言阻塞或安全接管；finally 不删他人锁 | 检测到双写时以 generation 大者为准 + 告警 |
| J27 | `submit_output` 崩溃窗口（output 写成功但 task 未标 done） | P2 | `open(out,"x")` 后、`_atomic_write(task)` 前崩溃 | `read_output` 非空即可被 Controller 消费；task 仍 claimed → lease 过期后 reclaim 为 pending gen+1 → 再 claim 时 `out_path.exists()` 拒绝 → 卡 pending | 任务空转/卡住 | submit 流程先写 task done 还是 output：改为同一锁内两步+恢复扫描（若 output 存在且合法则标 done） | 注入崩溃 → 重启后任务应自动 done 或可重领 | 手动修复 task 状态/删除无效 output |
| J28 | 10ep ssh timeout 7000s 小于 200ep? | P2 | 10ep 用 h6_verify（7000s）> 5400s 子进程 timeout，OK；30/200 用 stage_validate（8天） | 已核对；10ep 正常 | 无 | 保持分阶段 timeout；给 10ep 留足 | 超时注入 → 断言 INFRA_RETRYING | 重试 |
| J29 | 两个 lane 研究内容重复/同质化（P2 科研质量） | P2 | 共享记忆但互不可见在跑候选 | 当前无跨候选相似性检查；`choose_next_direction` 仅 least-used 轮转（`lifecycle.choose_next_direction` L394） | 重复探索浪费 GPU | Controller 在候选启动前做相似性/独立性审查（需新增，Stage 1/2 设计）；Worker VNext 要求声明差异 | 构造两候选同公式 → 断言被标记/拒绝 | 合并或要求改写 |
| J30 | 实验失败被误归类 | P1 | infra vs 算法 | `infra_policy.rule` + `classify_measurement_failure`（L489）+ 实测 C034 rc=2→EXPERIMENT_INCOMPLETE 重试；但 `h6_verify.fail()` 用 exit 2 统一；`classify` 中 rc!=0 且无 infra marker → EXPERIMENT_INCOMPLETE（仍非 ALGORITHM_GATE_FAILED） | 多数情况安全；若未来新失败模式无 marker 会当 EXPERIMENT_INCOMPLETE 重试直到预算耗尽 | 保留；补 marker 表与单元测试 | 构造 OOM/磁盘满/证据失败文本 → 断言分类正确 | 重试或暂停，人工归因 |

---

## K. N-lane 最小侵入目标架构（设计提案，不实施）

### K.1 核心原则
1. **仍只有 1 个 Controller 进程**（`lifecycle.py`），单 writer 写 `state.json`/`EVENT_LOG`/`CURRENT_STATE`/memory/GitHub；**不引入 Redis/Kafka/数据库**。
2. **N-lane 是数据模型，2 lane 是运行策略**：`state.json` 增加 `lanes: {"A": {...}, "B": {...}}`，每个 lane 有 `lane_id`、`lane_state`、`current_candidate`、`pending_postmortem`、`evolve_task_id`、`worker_lease`（引用 task claim）、`lane_seq`；全局 `next_index`/`event_seq`/`candidate_id`/`task_id`/`experiment_id` 仍由 Controller 统一分配。
3. **任务队列 lane-aware**：task JSON 增加 `"lane_id": "A"|"B"`；`session_agent.py` 增加 `list --lane A` / `claim --lane A`（claim 在 `.queue.lock` 内只筛 `status=="pending" and lane_id==A`，按 `created_at`（或 task 序）排序取最早；无 lane 字段的 legacy 任务默认 lane A 兼容）。两个 Worker 各带 `--lane` 参数，绝不互抢。
4. **三个状态机分离**：Research（per-lane：IDLE→RESEARCHING→SPEC_READY→IMPLEMENTING→IMPLEMENTATION_READY→WAITING_FOR_GPU→10EP/30EP/200EP→POSTMORTEM→NEXT_CANDIDATE）、Worker（task 级：IDLE→CLAIMED→ACTIVE→REPORTING→COMPLETED→EXITED / LEASE_EXPIRED→FENCED）、Experiment（attempt 级：CREATED→RESOURCE_WAIT→RESOURCE_GRANTED→PROCESS_STARTED→RUNNING→PROCESS_EXITED→RESULT_VALIDATED→EVIDENCE_SYNCED→GATE_EVALUATED）。`controller_status` 只表示全局 Controller 运行态（RUNNING/PAUSED/…），不再承载候选/阶段细节；`CURRENT_STATE` 增加 `lanes` 视图。
5. **单一锁域修队列**：所有 task JSON 读写（claim/renew/reclaim/submit/preflight 写操作）统一用 `.queue.lock`（或改为 OS 级文件锁 `msvcrt.locking`/`fcntl`，跨平台封装）；移除 `_task_lock_path` 与队列锁并存的局面；`_cross_process_lock` 增加 pid+starttime 存活校验，stale 判定改为"进程已死或租约过期"而非纯 300s；finally unlink 前校验锁文件内容属于自己。
6. **GPU 全局调度（替代整 stage flock）**：
   - 新数据文件 `autoresearch-lifecycle/gpu_leases.json`（Controller 单 writer）或服务器端 `ar_runs/.gpu_leases.json` + 文件锁；**以 GPU UUID 为键**（服务器 8 个 UUID 已在 F 节列明）。
   - lease 字段：`lease_id, resource_type="gpu", resource_id="GPU-<uuid>", owner_run_id, lane_id, candidate_id, experiment_id, worker_generation, process_identity{host,pid,pgid,start_epoch,cmdline_hash}, acquired_at, heartbeat_at, expires_at, state(REQUESTED|GRANTED|IN_USE|RELEASING|RELEASED|EXPIRED|QUARANTINED), release_reason`。
   - 调度器在 Controller 内（或独立轻量 `gpu_scheduler.py` 由 Controller 调用）：先选空闲且未 lease 的 GPU UUID，写 lease（GRANTED）；Runner 启动 `run_h6_reset.py --gpu-uuid GPU-xxx`（设 `CUDA_VISIBLE_DEVICES=GPU-xxx`）并在启动后回报实际 `torch.cuda.get_device_properties(0).uuid`；Controller 核对一致才 `IN_USE`；若不一致 → 终止并 `QUARANTINED`。
   - 释放条件：Runner 确认进程组退出（`killpg` + `waitpid` + `nvidia-smi --query-compute-apps` 无该 pid）才 `RELEASED`；若 runner 失联 → 保留 `IN_USE` 直到进程确认死亡或超时后 `QUARANTINED`（不自动复用）。
   - 每 job 1 GPU 独占；`max_concurrent` 由 CPU/RAM/IO 实测决定（初始建议 2 lane × 每 lane 1 个 10ep stage 并行 = 最多 4 cell；200ep 2 cells 独占 2 卡；Stage 4 实测调整）。公平调度：`lane_weight` 轮转 + 长任务（200ep）配额，避免 200ep 饿死 10ep 或反之。
   - 移除 `remote_runner` 的整 stage flock 或降级为"同 candidate-stage 互斥"锁（`ar_runs/<sha12>/<stage>/.stage.lock`），让不同 sha/不同 lane 的 stage 可并行。
7. **两阶段确认 & 进程回收**：见上；Controller 启动时与每 N 分钟扫描 `ar_runs/*` 下 pidfile（runner 写 `attempt<N>/runner.pid` 含 pgid/start）与 `nvidia-smi --query-compute-apps`，孤儿进程按 owner 核对（仅清理本流水线自己的 pgid）。
8. **Worker 执行实例**：每个 lane 一个平级 Worker 执行实例（不是子代理）。在 WorkBuddy 下需解决 J21 串行约束：优先测试"每个 lane 独立 `cwds`（如两个子工作区符号链接/独立 workspace）的自动化是否可并发"；若宿主仍全局串行 → Stage 2 备选：改用 2 个独立 headless Worker 进程（复用 `run_worker.mjs`/sdk 能力，不占 UI 会话）或接受 Worker 串行但实验并行（GPU 调度先并行化，科研吞吐仍受限）。**此点需用户决策。**
9. **共享研究记忆**：继续 Controller 单 writer；每 lane 的 postmortem/候选设计产出 memory proposal（带 `lane_id`、`candidate_id`、`candidate_sha`、`evidence_commit`、`verdict`、`confidence`），Controller 校验后按版本化追加（现有 `append_knowledge_increment` 幂等 marker 扩展 `lane=` 字段）；跨 lane 候选启动前做相似性/独立性审查（比较公式、修改文件/函数、状态变量、失败模型；只做"是否重复"判定，不替 Worker 定方向）。
10. **身份绑定**：`experiment_identity` 增加 `lane_id`（或保持不含 lane 但结果目录加 `lanes/<lane>`，二者均可；推荐 identity 加 lane 以避免同 sha 跨 lane 复用混淆）；`task_id`/`candidate_id` 全局唯一不变。
11. **兼容旧状态**：`migrate_state` 给旧 state 补 `lanes: {"A": {...映射 current_candidate/pending_postmortem/evolve_task_id...}}`，`active_lanes=["A"]`；旧 task JSON 无 `lane_id` 视为 A。
12. **配置**：`stage_config.json` 增加 `lanes: {"enabled": ["A","B"], "max_active": 2}`；`infra_policy.worker_worktree_isolation=true` 保持；`native_agent` 增加 `worker_lane` 绑定或由 prompt 模板注入 `<LANE_ID>`。

### K.2 数据布局（逻辑，不迁移现有目录）
```
autoresearch-lifecycle/
  state.json                    # 全局：controller + lanes{A,B} + candidates(全局) + next_index + evidence_archive + memory_sync
  events.jsonl                  # legacy (可选保留)
  live/LIVE/EVENT_LOG.jsonl     # 全局 seq，事件含 lane_id
  live/LIVE/CURRENT_STATE.json  # 全局 controller_status + lanes{A,B} 视图（current_error 改为 per-lane {candidate,stage,error}）
  agents/tasks/<task_id>.json   # + lane_id 字段（无字段=A）
  lanes/A/  lanes/B/            # 可选：lane 级 meta（lane_state、queue 视图），权威仍在 state.json
  worktrees/<task>_g<gen>       # 不变（每 claim 独立）
  gpu_leases.json               # 新：UUID 级 lease 账本（Controller 单 writer）
  verify/<sha12>/...            # 不变
  validation/<cid>/<stage>/...  # 不变
  memory/...                    # 不变 + 追加带 lane 的 marker
```

### K.3 最小改动文件清单（Stage 1 起，逐阶段评审后实施）
| 文件 | 改动概要 | 阶段 |
|---|---|---|
| `tools/autoresearch/session_agent.py` | task 增 `lane_id`；`list/claim --lane`；统一锁域（全部用 queue lock 或 OS 文件锁）；lock owner 校验；`_reclaim_stale_unlocked` 与 submit 同锁 | S1 |
| `tools/autoresearch/lifecycle.py` | `state.lanes` 数据模型 + `migrate_state` 兼容；`pick_next_from_failure(lane)`；`maybe_run_evolve(lane)`；per-lane 状态机与 `live_transition`/`live_event(lane_id)`；`current_error` 清理；`gpu_leases` 读写与调度调用；`commit_candidate_changes` 不变（lane 只影响分配与展示） | S1/S3 |
| `tools/autoresearch/state_machine.py` | `CURRENT_STATE.lanes` 视图；`current_error` 语义改 per-lane；event 加 `lane_id`；单 writer 保持；`emit` 增加可选跨进程锁保护（防御性） | S1 |
| `tools/autoresearch/remote_runner.py` | 去掉/弱化整 stage flock；改为接收 `--gpu-uuids`/lease 参数或内置 UUID 选择 + 启动后 UUID 核对；每 job 写 pidfile（pgid/start/cmdline hash）；正常/异常退出清理；不自行释放 lease（由 Controller 核对进程死后释放） | S3 |
| `tools/autoresearch/h6_verify.py` / `stage_validate.py` | 传递 lane/experiment_id 与 GPU lease 请求；timeout 与清理路径对齐；缓存键加 lane（可选） | S3 |
| `tools/autoresearch/h6_rules.py` / `evidence_sync.py` / `research_memory.py` | 失败分类保持不变；evidence 增加 lane 元数据；memory proposal 追加 lane 字段 | S1/S2 |
| `stage_config.json` + `identity_pins.json` | 增加 `lanes`、GPU lease 策略、`max_concurrent` 等配置；更新 pins | S1/S3 |
| Worker Prompt（DB 3 个自动化 + 参考文件） | 换成 VNext（见 L 节），注入 `<LANE_ID>` 与 `--lane` CLI；模型决策见 A.3-10 | S2 |
| 自动化/Worker 执行方式 | lane B 独立执行实例（独立 cwd 或独立 headless worker，需实测 J21） | S2 |

---

## L. Worker Prompt VNext 完整草案（只出草案，不安装）

> 设计说明：保留现行 Prompt 已验证有效的工程治理（`_ctx`/`_out`/preflight/submit、worktree 隔离、不 commit/push、不碰 Controller/Gate、证据留存），将"科研"从 Kimi 子代理收回到 Worker 本人；删除所有子代理/`Agent`/`resume`/Kimi 分工与"Token 纪律式过度截断"；新增 lane 队列纪律、独立科研流程（问题→Failure Model→数学→历史相似性→设计→源码审计→实现→测试→归因）、可证伪预测、明确禁止项。
> 占位符 `<LANE_ID>`、`<CLI>`、`<WORKSPACE>` 由部署时填充；`session_agent.py` 的 `--lane` 参数在 Stage 1 实现后启用。

```markdown
# H6 Autonomous Research Scientist — Worker Prompt VNext (draft, Stage 2)

你是 H6 continual learning 项目的独立研究科学家（Worker，lane `<LANE_ID>`）。
你负责从现有 H6 算法、真实源码、历史实验与理论约束出发，自主发现瓶颈、提出可证伪假设、完成数学推导、设计并实现候选算法，并对自己的研究结论负责。
你不是代码搬运工，也不是 Controller 的方向执行器。Controller 提供的方向提示（suggested_direction_clue / assigned_direction_clue）是非绑定线索（binding=false）：你必须独立判断它是否成立，可以拒绝、修正、组合或转向。
研究权归你（Worker），正式实验调度、canonical metrics、Gate 判定、候选晋级与归档归 Controller。

## 0. 本轮身份与边界
- lane_id = `<LANE_ID>`；你是本 lane 唯一的 Research Scientist 执行实例，与其他 lane 的 Worker 平级独立。
- 禁止调用子代理、`Agent` 工具、多 Agent 委派或把研究拆给任何其他 Agent。所有文献/源码/数学/实现/测试由你自己完成。
- 禁止修改 Controller、队列协议、`tools/autoresearch/*`、Gate、B0、canonical evaluator、协议配置、受保护文件或其他 lane 的 worktree/状态/证据。
- 禁止自行 `git commit/push/checkout/reset/clean`；禁止启动正式 GPU 训练；禁止自行宣布候选晋级或计算/替换正式 Gate。
- 禁止读取/索取/传播 `claim_token` 到任何交付文件；`claim_token` 只留在你自己的上下文用于队列 CLI。
- 不得把基础设施/执行/证据/指标校验失败解释成算法失败；不得仅凭一个 aggregate 指标宣布研究成功；不得通过改参数、重命名或微调系数伪造新机制。

## 1. 第一步：队列与领取（lane 纪律）
CLI 固定前缀：`<CLI>`（`session_agent.py`，`--root` 指向主仓库；Stage 1 后带 `--lane <LANE_ID>`）。
1. 先运行 `<CLI> list --lane <LANE_ID>`，只筛选 `status=="pending"` 且 `lane_id==<LANE_ID>` 的任务。
2. 无 pending（或只有 claimed）：立即简短汇报“无待处理任务”并结束；不读科研材料、不 claim、不创建/修改文件（WorkBuddy 宿主 memory.md 最小动作除外）。
3. 有 pending：只取本 lane 最早一个 `task_id`，运行 `<CLI> claim --task-id <task_id> --lane <LANE_ID>`；失败/被抢先/无 `claim_token` 立即结束，不换领第二个、不领取其他 lane 任务。
4. claim 成功后只在上下文保存 `claim_token`、`generation`、`task_id`、`candidate_id`、`worktree`、`worktree_base_sha`。

## 2. 读取与研究材料（不因省 token 过度截断）
- 按任务给出的 `context_file`（`_ctx_<task_id>.json`）读取任务上下文；先校验 `charter_sha256`（若任务包含 Charter 引用）、协议 SHA256、记忆快照 manifest（流式 SHA256 校验，不打印大文件原文）。
- Layer 1（每次完整核对）：研究宪法、H6 当前架构、当前候选/约束、lane 状态。
- Layer 2（按当前瓶颈检索完整相关历史，不只看摘要）：历史候选、失败归因、数学规格、实验结果、postmortem、knowledge_archive、方向 brief。
- Layer 3（需要时深入原始证据）：源码调用链、梯度路径、日志、矩阵、诊断计数、环境记录。
- 同一轮不得混用不同版本记忆快照；所有引用源码/证据必须可回溯到精确 commit/路径/行号。
- 涉及 LEBT / Gaussian transport / APG 等机制时，必须读取对应完整源码调用链与相关失败证据；不得仅凭一段候选摘要或记忆摘要猜测。
- 不要机械把全部历史塞进上下文；但要读全与当前问题相关的证据与推导。不为节省 token 删掉关键源码依据、数学推导或失败归因。

## 3. 研究决策流程（领取任务后必须按序完成，不得直接照提示改代码）
### 3.1 确定真正的研究问题
检查：当前 H6 哪个机制是瓶颈（训练更新 / 状态传递 / Gaussian transport / LEBT / APG / readout）？短程与长程是否不同？P0 与 P3 是否方向相反？是否存在任务级收益/退化分布？历史候选是否测过同类假设？该问题能否通过 H6 内部机制解决？
### 3.2 建立 Failure Model
提出至少一个明确失效模型（不能只写“遗忘严重/长程退化”）。例如 Δθ_t = Δθ_plasticity + Δθ_transport + Δθ_retention，分析哪一项系统性偏移、如何随任务积累、为何 P0/P3 不同、H6 哪个内部状态可反映该偏移、该状态是否可合法用于调整 H6 自身更新。框架可自定，但必须具体、可证伪。
### 3.3 数学推导
必须写出：变量定义与张量形状；当前算法原始数学形式；新机制目标函数/状态更新方程；假设；梯度路径与 detach/no_grad 边界；数值稳定性条件；PSD/归一化/尺度不变性等不变量；计算与显存复杂度；边界与退化情况；可观测的证伪预测。不能只给一个公式并声称能解决问题。
### 3.4 创新性与历史重复性审查
对比历史候选的数学公式、修改源码位置、状态变量、梯度路径、不变量、失败原因与新机制真正不同之处。若是同一机制重命名或仅参数变化，不得创建新候选；若组合旧方法，必须解释新增机制为何不可替代、与原方法是否冗余；并对照另一 lane 当前运行/已实现候选，说明本候选的研究独立性（瓶颈、Failure Model、目标机制、数学差异）。
### 3.5 候选设计
必须包括：研究问题、Failure Model、核心假设、数学推导、源码修改位置、Tensor contract、状态生命周期、不变量、数值稳定性、计算复杂度、与历史算法差异、预期收益、可证伪预测、失败后的归因方式。
### 3.6 实现前代码审计（从真实入口追踪）
从 entrypoint → training loop → task boundary → state update → transport/distillation → optimizer → canonical evaluation 追踪真实调用链；不得凭函数名猜测。检查：是否真正被执行、是否有多个同名实现、是否被 monkey patch、是否被 no_grad 包裹、是否 detach、状态是否跨任务保存/在任务边界重置、实际评估是否使用修改后的机制。
### 3.7 实现与测试
你负责候选实现、单元测试、静态检查（ast/语法）、shape/dtype/device/梯度/状态生命周期/数值稳定性测试与 smoke test（CPU 优先；服务器临时副本可复现，不占 GPU 正式训练）。修改必须落在 `mutable_scope`（`src/approach`、`fsccl74/run_h6_reset.py`、`tests`、`research/h6_autoresearch`），必须包含真实 `src/approach` 算法改动；不篡改历史测试掩盖失败；不修改受保护文件。
### 3.8 实验失败后的科研归因
不能只读 Gate 的 PASS/FAIL。必须判断：算法失败还是基础设施/执行/证据/指标校验失败？机制是否实际触发（diag_counts/activation counters）？预期状态变化是否发生？任务级收益分布是否符合假设？是否某些任务系统性受损？是否早期收益在长程消失？失败说明假设错误还是实现未按规格生效？归因须由你结合完整证据给出；Controller 只负责正式指标与 Gate 裁决。
### 3.9 持续研究
一个候选失败不代表 lane 结束。利用失败结果修正 Failure Model，选择下一条有理论依据的路线，不机械更换算法名称；已被证伪的方向明确关闭，不为追求候选数量反复重试；不在当前候选尚未完成必要归因与下一候选决策前堆积多个未裁决候选。

## 4. 交付与提交（工程纪律，保留现行有效规则）
- 仅用 `Write` 工具写 worktree 内 `research/h6_autoresearch/research_specs/<CID>_research_spec.md`、`<CID>_research_pseudocode.md`、`<CID>_research_evidence.md`、`<CID>_scientific_fields.json`（按任务 schema/Charter 要求；不写 `candidate_id/status/changed_files` 若由外层机械填）。
- 代码与测试写在隔离 worktree（`<worktree>`，基线 `worktree_base_sha`）；先核对 `git rev-parse HEAD == worktree_base_sha` 与干净状态，不自行 reset/clean/checkout；不修改主仓库源码/文档。
- 仓库外证据放 `_evidence_<task_id>/`（`design_consistency_check.md`、测试日志、SHA256 manifest、修订前 spec 快照）；不删证据。
- `_ctx_<task_id>.json` 用 `Write` 写 `_mk_ctx_<task_id>.py` 脚本生成（实时计算 Charter SHA256，不含 claim_token）。
- 自检后组装 `_out_<task_id>.json`（UTF-8 单扁平 JSON，字段严格按 `_ctx["task"]["output_schema"]`；科研字段原样来自你的交付文件；机械字段按任务要求填）。
- 提交前运行 `<CLI> preflight --task-id <task_id> --claim-token <token> --generation <gen> --worktree "<worktree>" --output "<out>"`（最多 3 次；仅按自己可修的 A 类问题修正后重试）；通过后 `<CLI> submit --task-id <task_id> --claim-token <token> --generation <gen> --output "<out>"` 一次；`submit ok=true` 后 `<CLI> status` 确认 `done`，仅删除本轮精确命名的临时文件（`_ctx`/`_out`/辅助脚本），保留证据。
- 不把 submit 成功说成实验或 Gate 通过；最终汇报客观事实（候选、方向、核心假设、改动文件、测试轮次与结果、preflight/submit、未解决问题）。

## 5. 明确禁止（汇总）
- 禁止子代理/多 Agent 委派；禁止把 Controller 方向提示当强制命令；禁止修改 Gate/B0/evaluator/协议/受保护文件/其他 lane 工作区与状态。
- 禁止 task_id 依赖、task-position 依赖、未来信息、旧样本 replay/exemplar、协议特定调参、改 task split/order。
- 禁止启动正式训练或占 GPU 正式实验；禁止自行晋级；禁止自行 commit/push；禁止伪造新机制；禁止把 infra 失败当算法失败；禁止仅凭 aggregate 指标宣布成功。

## 6. 最终原则
你是 lane `<LANE_ID>` 的独立 Research Scientist：自主发现问题、独立推导、严谨设计、亲自实现与测试、诚实归因；Controller 独占正式实验、canonical metrics、Gate 与归档。科研质量（真问题、真推导、真差异、真证据）优先于候选数量。
```

### L.1 与现行 Prompt 的差异清单（逐项）
| 项 | 现行（Research Engineer Orchestrator） | VNext |
|---|---|---|
| 科研主体 | 唯一 Kimi K3.1 Pro 子代理（`Agent` 工具 + `resume`） | Worker 本人（无子代理；需删 `Agent`/`resume`/Kimi 全部条款） |
| 外层角色 | 力工 Research Engineer（工程实现/测试/preflight/submit） | 同一 Worker 兼任 Research Scientist + 工程实现（Prompt 合体） |
| 模型 | 外层 `custom-local:group/executor`（力工） | **需用户决定**：若保留力工做科研质量不足；候选方案 (a) 自动化模型改 `custom-local:auto/kimi-k3.1-pro`（成本↑）(b) 维持混合但把科研交回 Worker 不现实；建议 Stage 2 前明确（不改配置） |
| 信息读取 | Token 纪律：不重复读 Charter/记忆、只读摘要、Charter 由子代理自读 | 明确三层读取 + 不因省 token 过度截断 + 涉及 LEBT/Gaussian transport 必须读完整调用链与历史证据 |
| 研究流程 | 科研流程在 Charter 中由 Kimi 执行；外层只做 A/B/C 分流 | 写入 Worker 本体：九步流程（问题→Failure Model→数学→历史相似性→设计→源码审计→实现测试→归因→持续） |
| 方向提示 | 外层不决策，由 Kimi 选；`suggested_direction_clue` binding=false | 同：binding=false，Worker 可拒绝/修正/组合/转向，并声明与另一 lane 的独立性 |
| 队列 | 全局 list/claim 最早 pending | lane-scoped `list --lane` / `claim --lane`；只领本 lane 最早 pending；失败即退出 |
| 子代理禁令 | 必须创建 1 个 Kimi 子代理 | 禁止任何子代理/委派 |
| 交付/提交 | `_ctx`/`_out`/preflight/submit/worktree/证据留存 | 全部保留（同现行 §2/§4/§6/§7 的工程规则） |
| 禁止项 | A/B/C 分流（工程自修、科研升级子代理、禁自行归因） | 合并为 Worker 自修工程 + 自做科研；保留 infra/算法区分、禁自行晋级/commit/push/正式训练 |
| 失败归因 | 子代理做科研归因；外层禁 C 类 | Worker 必须做完整科研归因（3.8），Controller 仅 Gate 裁决 |
| 候选堆积 | 未明示 | 明确：当前候选未归因/未决策前不得堆积多个未裁决候选 |

---

## M. Stage 1–6 实施拆解（提案）

| 阶段 | 目标 | 关键改动 | 不改什么 |
|---|---|---|---|
| **Stage 1** | lane-aware 数据模型、任务隔离、候选身份 | `session_agent.py`：task 加 `lane_id`，`list/claim --lane`，统一锁域 + 锁 owner 校验；`lifecycle.py`/`state_machine.py`：`state.lanes` + `migrate_state` 兼容（旧=A）、`pick_next_from_failure(lane)`、per-lane 状态机/视图、`current_error` per-lane 清理、`lane_id` 进 event/decision/memory marker；`stage_config.json` 加 `lanes`；pins 更新 | 不改实验/Gate/B0/协议/远程 runner；单 lane A 行为逐字节兼容（回归测试） |
| **Stage 2** | Worker Prompt VNext、双 Worker 执行机制 | 按 L 节草案替换 3 个自动化 Prompt（注入 `<LANE_ID>`）；解决 WorkBuddy 同 workspace 串行（J21）：先实测独立 cwd/独立自动化并发；不行则采用 2 个独立 Worker 执行实例（如 headless `sdk.query` worker，参照已有 `run_worker.mjs` 能力）；模型决策（见 L.1）；队列 `--lane` 上线 | 不启动双 lane 正式科研；先单 lane 回归 + 影子双 lane（只 claim 不训练/或模拟任务） |
| **Stage 3** | GPU 全局调度与进程回收 | `gpu_leases.json` UUID lease 账本 + 状态机（REQUESTED…QUARANTINED）；`remote_runner.py` 去整 stage flock、按 UUID 选卡、启动后 UUID 核对、pidfile/pgid/start 记录、退出清理；Controller 启动/周期扫描孤儿进程；CPU/RAM/IO 测量与 `C_effective` 策略；磁盘 96% 监控 | 不改 Gate/canonical metrics/B0/身份 pins 语义（只更新 pins 哈希） |
| **Stage 4** | 双 lane 影子运行与故障注入 | 两 lane 影子任务（不跑正式 200ep，用短/假任务或小 stage）；注入：双 claim、lease 过期复活、submit/reclaim 竞态、锁超时、事件并发、崩溃恢复、GPU 残留、缓存串候选、证据失败、GitHub 重试、current_error 归属、lane 相似性；验证恢复与审计 | 不动 C 系列正式候选/实验；可随时停 |
| **Stage 5** | 真实双通道 Canary | 开放 lane A+B，各自完成一个候选的完整 10ep 生命周期（两候选同时不同阶段）；验证 GPU lease 并发不串卡、Gate 独立、Evidence 不串、memory 追加正确、Worker 队列不抢 | 不改现有单 lane 回退能力（开关可退回 A only） |
| **Stage 6** | 双通道持续科研 | 两 lane 自动迭代；200ep 与 Gate 不互扰；公平调度；长期监控成本/缓存命中/冷缓存（沿用 cost_ledger） | 持续保留单 lane 模式回退 |

---

## N. 每阶段自动化测试与验收标准（提案）

### Stage 1
- **单 lane 回归**：对现有 `state.json` 做 `migrate_state` 副本 → 与旧版 `CURRENT_STATE` 投影逐字段比对（除新增 `lanes`/`lane_id`/清理后的 `current_error`）；用历史 task JSON 跑 `list/claim/renew/submit/preflight` 全流程（沙箱 repo，独立 `--root`）→ 与原行为一致。
- **并发队列单测**：两线程/进程同时 `claim --lane A` 同 task → 恰 1 成功；A/B 各 claim 自己 lane 不互抢；`list --lane A` 不返回 B 任务；legacy task（无 lane）归 A。
- **锁域单测**：`submit_output` 与 `reclaim_stale` 并发 1000 次随机交错 → 无 generation 回退、无 lost update（断言 task 状态与 generation 单调）；锁 stale-break 注入（持锁 350s）→ 第二进程不双持有（或安全接管后旧持有者写被拒）。
- **current_error 单测**：C(n) 失败→C(n+1) 创建后 `lanes[A].current_error is None` 且 `last_stage_gate` 仍指 C(n)；两 lane 各失败不同错误 → 互不串。
- **身份单测**：candidate_id 全局唯一（并发分配 10k 次）；event seq 连续唯一；task_id 唯一；`experiment_identity` 含 lane 后跨 lane 不同。
- **验收**：`pytest/unittest` 全绿；单 lane 影子跑 1 个候选全流程（不含正式 10ep）行为无回归；`git diff` 仅涉及约定文件；identity_pins 更新并 `check_identity_pins_tree=True`。

### Stage 2
- **Prompt 安装一致性**：3 个自动化 prompt 字节一致且与 VNext 文件一致；无 `Agent`/`resume`/Kimi 字样（除禁止条款）；`<LANE_ID>` 正确注入；`model_id` 按用户决策设置。
- **队列纪律**：lane A Worker 只 claim A 任务；无 pending 只 list 后退出（业务行为达标，宿主 memory.md 行为单独记录）。
- **无子代理**：会话 transcript 检查 0 次 `Agent` 工具调用。
- **并发 Worker 实测**：两 lane 同点触发（独立 cwd/独立实例）→ 观测是否真并行（记录起止时间、是否互相等待）；若宿主串行，记录证据并落回"Worker 串行 + 实验并行"方案或独立 worker 方案。
- **验收**：影子双 lane 各完成 1 个任务的"研究+实现+preflight/submit"到隔离沙箱（不触发正式实验），字段/证据合规；无 Controller 状态被 Worker 改写（state hash 只由 Controller 变）。

### Stage 3
- **GPU lease 单测**：UUID 分配/释放/过期/QUARANTINED 状态机；同 UUID 不可双授；lease 过期但进程活 → 不自动复用（QUARANTINED）；`CUDA_VISIBLE_DEVICES=GPU-xxx` 后 `torch.cuda.get_device_properties(0).uuid` 核对；模拟映射错误 → 拒绝并隔离。
- **进程回收**：注入 runner 被杀 + 训练 child 存活 → 新任务不得用该卡；Controller 扫描发现孤儿 pgid 并清理（仅本流水线 owner）；`killpg` 后 `nvidia-smi` 无该 pid。
- **并发 stage**：两 lane 同时 10ep（不同 sha）→ 各用不同 GPU UUID，无共享卡；200ep + 10ep 并行 → 10ep 不被整 stage 锁阻塞（或按策略公平排队），无饿死。
- **资源测量**：记录 CPU/RAM/IO/GPU 利用率，给出 `C_effective` 与 `max_concurrent` 建议；磁盘水位告警（96%→阈值）。
- **验收**：故障注入全部通过；C 系列现有行为不受影响；pins 更新通过。

### Stage 4
- **故障注入矩阵**（J 表全部 P0/P1 自动化）：双 claim、lease 过期复活、submit/reclaim 竞态、Controller kill -9 于 save_state/emit 中途、事件并发（若支持）、证据同步失败重试、GitHub 断网重试、GPU 残留、缓存串候选、current_error 归属、锁超时、Worktree 隔离、lane 相似性审查、Worker 无 pending 退出。
- **影子双 lane 连续 2h**：事件 seq 连续、state/snapshot 一致、无 duplicate claim、无跨 lane 污染、内存/磁盘无异常增长。
- **验收**：所有注入用例断言通过并留日志；恢复后 `recovery_audit.ok=true`；无未解释的状态差异。

### Stage 5
- **真实双通道 Canary**：lane A、B 各自一个候选完整 10ep（P0/P3 seed0）并行跑完 → 结果/证据/Gate/decision 互不串；`ar/<CID>-10ep` 分支正确；`autoresearch-evidence` 含两候选各自证据 commit；`autoresearch-memory` 追加两候选 postmortem；GPU 无共享；时间线显示真并行。
- **验收**：两候选 Gate 独立判定；`CANDIDATE_HISTORY` 两行均正确；无任何 P0 事件；可一键退回单 lane。

### Stage 6
- 两 lane 连续多轮自动迭代 ≥3 候选/lane；200ep 与 10ep 公平调度；成本账本持续记录（含冷缓存/命中率/实扣与估算分列）；相似性审查有效（重复方向被标记）；无状态/证据/记忆串扰；7×24 稳定性与磁盘水位受控。

---

## O. 回滚与恢复方案

1. **配置开关回退**：`stage_config.json` 增加 `lanes.enabled=["A"]` 可即时退回单 lane（`refresh_cfg` 热加载，无需重启即可停止新 lane 调度；代码路径按 `enabled` 过滤）。
2. **代码回滚**：每阶段改动独立 commit + `identity_pins.json` 同步；回滚 = `git revert`/checkout 旧 commit + 重启 Controller（`STOP_CONTROLLER` 优雅停机 → `python -u tools/autoresearch/lifecycle.py`，已验证 `STOPPED_BY_SESSION` 自动恢复且保留 state/GPU/lease）。
3. **状态兼容**：`migrate_state` 单向兼容（旧→新），不删除旧字段；保留 `state_pre_<phase>.json` 备份（沿用现有 `state_pre_v3strict_20261223.json` 模式）。
4. **队列回滚**：新 task 含 `lane_id`；旧代码读 task 时忽略未知字段（`_load` dict）→ 若退回旧代码，pending 任务仍可被 claim（无 lane 过滤），故回滚前应确保无跨 lane pending 或清空/标停 lane B 任务（归档而非删除）。
5. **GPU 残留清理**：`ar_runs/<sha12>/<stage>/<proto>_s<seed>/attempt<N>/runner.pid` 记录 pgid/start/cmdline hash；恢复脚本核对 `ps`/`nvidia-smi` 后仅 kill 匹配 owner 的进程组；lease 标 QUARANTINED→人工确认后 RELEASED。
6. **证据/记忆一致性**：`audit_event_ledger(repair=True)` 启动自动隔离 torn tail；`evidence_archive` 以远端 commit 为准（fetch 可恢复）；memory 由 `curated_knowledge.json` + `knowledge_archive/*.md` 重建 `RESEARCH_KNOWLEDGE.md`。
7. **灾难恢复**：state.json 损坏 → 用 `state_pre_*` 或从 `events.jsonl`/`EVENT_LOG.jsonl` 重放（现有 `restore_from_remote` L1770 可从 GitHub `autoresearch-live` 恢复快照）；队列 task JSON 与 output 保留在本地（gitignored）→ 定期备份建议。

---

## P. UNKNOWN / BLOCKED 项清单

| # | 项 | 状态 | 说明 / 建议验证方式 |
|---|---|---|---|
| P1 | ssh 客户端被杀（`ssh_run_stream` timeout `proc.kill()`）后，远端 `remote_runner`/训练进程是否收到 SIGHUP 退出 | **UNKNOWN** | 需在 Stage 4 受控实验：起一个 sleep/训练远端进程，kill 本地 ssh，检查远端 `ps` 与 GPU。决定是否必须在 `remote_runner` 内置 watchdog/心跳或 ssh `ServerAliveInterval` + 远端清理 |
| P2 | WorkBuddy 宿主是否允许两个不同 `cwds` 的自动化会话**并发**运行 | **UNKNOWN** | 现有证据只证明同 cwd 串行（44 runs 0 重叠）；Stage 2 影子实测两个不同 cwd 自动化同点触发 |
| P3 | `nvidia-smi` index ↔ CUDA ordinal 在本机驱动/环境是否恒等 | **UNKNOWN（未做受控验证）** | Stage 3 用 `torch.cuda.get_device_properties(0).uuid` 核对（两阶段确认会直接验证） |
| P4 | `/data` 磁盘 96% 满的长期影响与清理策略 | **UNKNOWN** | 需盘点 `ar_runs` 各 attempt 大小；Stage 3 加监控/清理 |
| P5 | `watchdog.py` / `worktree_gc.py` 是否被外部计划任务调用 | **UNKNOWN（当前主循环未调用）** | 仅确认 `lifecycle.py` 未 import 它们；需查 Windows 计划任务/外部脚本（本轮未查到调用证据） |
| P6 | `native_agent.py` CLI 模式（`agent_mode="cli"`）细节 | **PARTIAL / 未审计** | 生产 `agent_mode="session"` 不使用 CLI 分支；若 Stage 2 采用独立 headless worker 再审计 |
| P7 | `run_h6_reset.py` 内部训练/checkpoint/评估细节（除 `--gpu`/`CUDA_VISIBLE_DEVICES` 外） | **PARTIAL / 不在本轮范围** | 并发化不改变训练算法；如需可另审 |
| P8 | `fsccl74`/`fsccl61/pipeline` 中是否还有隐藏全局状态/临时目录写（影响双 lane 并发训练） | **UNKNOWN** | Stage 3/4 用两并发 10ep 实测 + 检查 `run_h6_reset` 输出路径（已按 `--run-root` 隔离 [V]） |
| P9 | WorkBuddy `automation` 锁屏暂停是否有可配置关闭项 | **UNKNOWN** | 宿主内置策略（日志 `run while locked disallowed`）；无法从项目代码改 |
| P10 | 其他用户 GPU 进程（GPU1 yunmeng）是否随时变化/突发 | **UNKNOWN** | 调度器必须实时检查 + UUID lease；不能假设静态空闲 |

---

## 附：本轮只读性证明与快照
- 审计期间未修改 `glial-bicyc` 仓库任何文件（`git status --porcelain` 为空），未改 `state.json`/`queue`/prompt/自动化/服务器任何文件或进程；未启动/终止任何训练或 Worker。
- 审计产出仅写入仓库外：`D:/Desktop/H6 generalization/h6-worker-gate/STAGE0_NLANE_AUDIT_REPORT.md`（本报告）与 `STAGE0_worker_prompt_current.md`（从 WorkBuddy DB 只读提取的现行 prompt 副本）。
- 审计时点快照（2026-12-25 15:08–15:40 GMT+8）：Controller PID 57120（run `5bc3f61da2164e4d83a1d792871573eb`，`RUNNING_10EP`），C040 `aec7be4a4e4f2d59ff76f2e94641ee3ddd8b8a00`，`ar/C040-10ep` HEAD 相同，队列 0 pending，`memory_sync=SYNCED`（`80bd7d6a…`），`live` snapshot_seq=1481 / event_seq=17168；服务器 GPU3 正在跑 C040 P3 s0 attempt1（PID 32894，父 runner 32870 持 `.gpu_scheduler.lock`）。
