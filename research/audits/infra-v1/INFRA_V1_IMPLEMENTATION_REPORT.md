# INFRA-V1 — 最小化双候选基础设施实施与 staging 原生 E2E 验收报告

- 项目：`HUX3273/glial-bicyc`
- 代码分支：`executor/h6-infrastructure-v1`（独立分支，已推送）
- 基线 commit：`4fb8c803437c2f60cb89247cac5afce9c755601e`（Stage 1C-R2，`executor/h6-stage1` tip）
- 最终 commit：`4db8cad607424505ba5f50b48b3d611d0d7a02af`（远端 tip 已核对一致）
- 报告分支：`executor/h6-autoresearch`（`research/audits/infra-v1/` + `research/ITERATION_LOG.md`）
- 标注：**[VERIFIED]** 实测；**[PARTIAL]** 部分验证；**[INFERRED]** 结构推导；**[UNKNOWN]** 未验证；**[BLOCKED]** 边界禁止
- 状态：隔离实现 + staging 验收完成；**生产零触碰**，未部署、未重启生产 Controller

## 0. 方向与边界（用户最终拍板）

- 架构收敛为一个任务 → 宿主会话模型提出 **两个真正不同的算法候选** → 两个独立 worktree 分别实现/测试 → **一次 bundle submit**（任务只 done 一次）→ Controller 落地为两个同父兄弟 commit → 两者各自独立跑 10ep，按各自 Gate 晋级 30ep/200ep；postmortem/evolve 延后到兄弟组全部结束。
- 不建 GPU Lease 服务/资源池/Runner 集群/分布式平台；GPU 忙时由简单 `gpu_check` 空闲/显存/磁盘门控排队（不判算法失败）。
- 全部工作使用宿主会话模型（科研组 `custom-local:group/auto-research`），不切换模型、不用子代理、不开新会话。
- 边界：未改生产 `glial-bicyc`（仍 `ar/C041-10ep` @ `d19df2cb` 干净）、未重启生产 Controller（PID 57120，heartbeat 停于 `2026-12-25T08:41:25Z`）、未动生产队列/状态/事件/记忆/Evidence、未跑正式 GPU 训练实验、未启用 Lane B、未改 Gate/canonical metrics/B0/seed policy/算法源码/evaluator。

## 1. 提交与改动清单（VERIFIED）

| commit | 说明 |
|---|---|
| `4222dfbd40f60959aedf75a1910e2b635897655c` | Stage 1 收口（1C-R3）：严格 Fact 持久化、最小 OS 进程树包含（Windows Job Object / POSIX 进程组）、结构化 `KillResult`、队列/状态损坏恢复、POSIX 真实测试 |
| `2213c07cee1ebfe3374e8c95ba64ddf9938b8644` | `gpu_check.py` 最小 GPU 空闲/显存/磁盘排队门控（无 Lease 服务）+ Supervisor env 传递 + 测试 |
| `9efd682b9cc1b4801014d307f9129d56603d840e` | 双候选 bundle 契约：双 worktree 认领、bundle schema 校验、一次提交、双同父兄弟 commit、独立 10ep/30ep/200ep 调度、postmortem 延后；**默认关闭** |
| `09d7e21aafa5e3fbb4f2493e6a3c27c1e375fb56` | 复用变体 worktree 作为各自专属实验目录（避免每次启动全量 checkout） |
| `368a5279570d2beb45986c951d7f1fe5b983bcfd` | 双候选 8 项端到端测试（真实 worktree/Gate/原子性）+ 崩溃窗口测试触发修正 |
| `7988d6aba59639115a0729c116077fba162116c5` | 兄弟组 per-candidate single-flight、完成处理异常退避、Windows `os.replace` 重试 |
| `5b9ce143ae252323a60064f1985a1d5057cdfe04` | 兄弟组结束的 worktree 清理改为分离异步（消除主循环删除阻塞） |
| `7f11d1a0e985f7baf8253c913a1deab025e97a5d` | 测试 7/8 时序与 owner-candidate single-flight 断言对齐 |
| `4db8cad607424505ba5f50b48b3d611d0d7a02af` | 将分离进程启动收敛进 `h6_common.spawn_detached`（保持 lifecycle `Popen(` 静态不变量） |

`git diff --stat 4fb8c803..HEAD`：**14 files changed, 4144 insertions(+), 679 deletions(-)**。

关键文件 normalized SHA256（`4db8cad6`）：

| 文件 | normalized SHA256 |
|---|---|
| `tools/autoresearch/lifecycle.py` | `e75f986e7ad323b5a4f9da5a5ebaee3735735bb9b281356966769f00ade31375` |
| `tools/autoresearch/session_agent.py` | `b437f63c56328941128b69f49298399111630184e9118dc05866e3fab640b363` |
| `tools/autoresearch/experiment_supervisor.py` | `c2866885a07b9ba6ad417de686eaeb26e04bd1a6b0f63dad30863ded5616bac9` |
| `tools/autoresearch/containment.py` | `3848fdc757d57912e8bf894f49e0e5b80b9a6b23ea59ec47b5812ace668c4452` |
| `tools/autoresearch/gpu_check.py` | `ec9ea2fc557ca3551b0d175103423f0c16b1985238eeb5164e7af45542e1a9f3` |
| `tools/autoresearch/h6_common.py` | `6316ece229c98b1a548bc77cb525e2fa000301e63d27a4b8565bab33f4e2c808` |
| `tools/autoresearch/stage_config.json` | `f3185e3893a7406c38c8b6d58362e4418acd2e44e835e08cbdfebde9d59d3c70` |
| `tools/autoresearch/identity_pins.json` | `3d462f31e95a3b0d6364e1b6954c14c59a0b41c97a74e1737f85f4c76d4e2d26` |

`check_identity_pins_tree() == (True, [])`（最终 HEAD 实测）。

### 1.1 配置变更（默认关闭，生产零行为变化）

`stage_config.json` 仅新增两个顶层键，其余全部未变：

```json
"dual_algorithm": {"enabled": false, "algorithm_count": 2, "max_parallel_experiments": 2, "rule": "..."},
"gpu_policy": {"enabled": false, "gpu_idle_memory_mib_max": 800, "gpu_idle_util_percent_max": 10,
               "max_running_experiments": 2, "min_disk_free_gb": 20, "one_experiment_per_gpu": true,
               "retry_poll_seconds": 20, "rule": "..."}
```

## 2. 接口与契约审计（Worker Prompt / output_schema / Controller 提交接口）

- **最小改动方案**：不重写 Controller，不改变单候选默认链路；仅在 `dual_algorithm.enabled=true` 且任务 `algorithm_count==2` 时启用双变体路径。
- **队列（`session_agent.py`）**：`write_task` 持久化 `algorithm_count`/`variant_candidates`；双候选 `claim_task` 强制 `worktree_isolation=true`，在**同一 base commit** 创建两个 detached worktree（`_g1` / `_v2_g1`），第二个失败时回滚为 pending；`variant_worktrees`/`variant_candidates` 写入 task 记录与 submit payload；`reclaim_stale` 一并回收两个变体 worktree。
- **output_schema（bundle）**：`mode="dual_variant_bundle"`, `algorithm_count=2`, `variant_candidates=[A,B]`, `preflight_variant_indices=[0,1]`, `submit_calls=1`；输出为一个 JSON：`{"status":"IMPLEMENTATION_READY","candidate_id":A,"algorithm_count":2,"variants":[variantA_out, variantB_out]}`（evolve 另含共享 postmortem 顶层字段）。
- **校验**：`_validate_for_task` 在 bundle 模式下检查 variants 长度/顺序/预分配 candidate_id、逐变体 `NA.validate_candidate_output`、科学假设必须不同、evolve 需 postmortem；`preflight` 支持聚合或 `--variant-index 0/1`。
- **落地（`lifecycle.py::_apply_dual_variant_bundle`）**：先整体校验，再一次提交两份（任一失败原子回滚，不产生半落地）；每份在各自 worktree `commit_candidate_changes(..., root_checkout=False, remove_worktree=False)`，生成**同父（base）兄弟 commit** 与 `ar/<cid>-10ep` 分支引用并回读校验；postmortem 只应用一次；登记 lane `sibling_group`（`phase: 10ep → followup`，`deferred_failed`）。
- **调度（`_step_sibling_group`）**：per-candidate single-flight（扫描全部 Handle 而非指针）；`max_parallel_experiments` 限制；先并跑两个 10ep；10ep 完成后进入 followup，各自按 Gate 状态进入 30ep/200ep；GPU 门控不足时写 `waiting_resource_reason`+`retry_after_epoch` 排队不判失败；兄弟组全部结束后统一处理 postmortem/evolve；`ACCEPTED` 在兄弟组活动期间保持豁免。
- **Worker Prompt**：`h6-worker-gate/dual_candidate_worker_prompt.md`（17,762 B，sha256 `d24d8161…`）。3 个常驻自动化（`539764b5`/`9e8dc947`/`7044be3d`，`:00/:20/:40`）ACTIVE、模型 `custom-local:group/auto-research`，DB prompt 与文件一致（仅 db 少末尾换行）；§1 增加认领前契约预检：非 `algorithm_count==2` 任务不 claim 直接报告接口缺口，避免占租约 7200s。
- **自动化状态（只读 DB 核对）**：`deleted_at IS NULL` 仅 3 行且均为上述 ID；临时 staging 自动化 `42a58035…` 及 `e8779658…`/`e2dfbb20…` 已软删除；下次触发 `19:00 / 19:20 / 19:40`。

## 3. 实施期间发现并修复的真实缺陷

| # | 问题 | 发现方式 | 修复 |
|---|---|---|---|
| 1 | `_step_sibling_group` 只检查组级并发数，不检查单候选是否已有活动 Handle：B 先完成时对仍在跑的 A 重复启动实验，覆盖 `active_experiment_id` 并遗留孤儿 Handle，多个实验竞争同一 `verify/<sha>/result.json` | staging E2E 首轮出现 C700 attempts 2–9 | `_candidate_active_experiment(state,cand,stage)` 全 Handle 扫描；`_launch_stage10_experiment`/`validate_step`/`_step_sibling_group` 三处 single-flight 守卫；`_sib_active_handles` 修复陈旧指针；测试 7 覆盖 |
| 2 | 完成处理函数抛异常后主循环每 0.1s 热重试，逐 tick 重写 state | staging E2E 日志出现同步每步保存 + 异常风暴 | `_poll_experiments` except 分支写入 `retry_after_epoch` + `stage10_verify_retry`/stage30/200 退避状态 + `infra_retry_count`；`_step_sibling_group` 仅在 dirty 时 `save_state`；测试 8 覆盖 |
| 3 | Windows 上 `os.replace(state.json.tmp…, state.json)` 偶发 `PermissionError(5)`，使 MainLoop 崩溃 | staging E2E 实测 | `h6_common.write_json_atomic` 对 `PermissionError` 重试 6 次（0.04s·(i+1)），失败清理临时文件后抛出 |
| 4 | 兄弟组结束时同步 `git worktree remove --force` 在 Windows 安全删除垫片下阻塞 22.4s，主循环失去响应 | staging E2E `max_step_seconds=22.368` | `lifecycle._spawn_async_worktree_cleanup` 分离 fire-and-forget（`h6_common.spawn_detached`，`start_new_session=True` + `CREATE_NO_WINDOW`）；完成后仅标记 `experiment_worktree_cleanup_spawned_utc` / `exp_worktree_cleanup_deferred_utc`，失败留待后续 prune |
| 5 | 异步清理最初直接写在 `lifecycle.py` 用 `subprocess.Popen`，违反 Stage 1C 静态不变量（lifecycle 零 `Popen(`） | 1C 回归测试 `test_static_no_blocking_wait_in_lifecycle` 失败 | 抽到 `h6_common.spawn_detached`，lifecycle 调用公共 helper；静态不变量恢复 |

## 4. 测试矩阵（最终 HEAD `4db8cad6`）

### 4.1 默认配置回归（`dual_algorithm.enabled=false`、`gpu_policy.enabled=false`）

| 套件 | 用例 | 结果 | 耗时 | 日志（`infra_logs/`） | 日志 SHA256 |
|---|---|---|---|---|---|
| Stage 1A Queue | 13 | OK | 81.096s | `final_1a.log` | `f9f76b3b8480bdcf73f39c66013d29a95e4c97f942fd3b68f2e4244c84d2250f` |
| Stage 1B Lane | 8 | OK | 1.591s | `final_1b.log` | `17e77b9dde3a3999c8b773416cef20bc41e520352032c64ed681c76344816c36` |
| Stage 1C Async（含 1C-R/R2/extra） | 35 | OK | 39.916s | `final_1c.log` | `55a6a62e65cccb2748bc0f481b7522cae92f7bfe86d350b4af4ab6863cd811c7` |
| Phase1 extra | 5 | OK | 0.258s | `final_extra.log` | `e5bd556ba94aff32c8001a52efbc96591a82bab626ad84726f76d7b45f933a69` |
| GPU 队列门控 | 3 | OK | 5.838s | `final_gpu.log` | `467f798408abf99a93fe9287cb2ea4fabf66eefa5ebfd084b0ed8ced5f6e7ce6` |
| **合计** | **64** | **OK** | | | |

### 4.2 双候选端到端集成测试（8 项，`tools/autoresearch_infra_tests/test_dual_candidate_bundle.py`）

`Ran 8 tests in 232.023s — OK`（日志 `infra_logs/dual_candidate_bundle_final2.log`，sha256 `8b856047d97fd7618e5fd8b8d4cbf6f2b1d1407edb92a92336831880aa7a7c3b`）：

| # | 用例 | 验证点 | 结果 |
|---|---|---|---|
| 1 | 队列 bundle schema/fencing/双 worktree | `algorithm_count=2` 认领得到两个不同 base 的 detached worktree；bundle 校验/围栏；一次提交 done | PASS |
| 2 | 兄弟 commit 同父 + 代码隔离 | 两 commit parent 相同、改动文件互不重叠、分支引用正确、pins 通过 | PASS |
| 3 | 并跑 10ep + 真实 Gate + postmortem 延后 | 两个 10ep 同时活动；真实 `R.evaluate_gate`；组完成前不触发 postmortem | PASS |
| 4 | 一通过一失败独立晋级 | 通过者进 30ep，失败者不影响兄弟 | PASS |
| 5 | 非法变体 2 原子性 | 整体拒绝，不产生半个分支/兄弟候选 | PASS |
| 6 | GPU 忙排队不判失败 | `waiting_resource_reason`+`retry_after_epoch`，状态不失败 | PASS |
| 7 | 兄弟先完成时 single-flight | B 先完成后 A 始终 ≤1 个活动 Handle，不重复启动 | PASS |
| 8 | 完成处理异常退避 | 异常后设置未来 `retry_after_epoch`，owner 候选不立即重跑（兄弟可继续） | PASS |

### 4.3 POSIX 真实系统调用测试（Linux staging 主机 `hxz@10.108.12.142`，Python 3.10.20）

在最终 HEAD 用 `git archive` 打包到服务器全新 `/tmp` 目录执行（执行后已删除），`Ran 4 tests in 1.126s — OK`（日志 `infra_logs/posix_final_head.log`，sha256 `d66bd27a75ed042a02e4776f9652bb8020603c7a468195ba5150cbf0cb3a19fd`）：

- `test_posix_real_dir_fsync_and_failure_blocks_spawn`（真实目录 fsync；注入 fsync 失败 → `FactWriteError` 且不 Popen）
- `test_posix_main_pid_exits_group_survives_and_cancel`（root 退出后进程组仍存活，`killpg` 取消整组并确认）
- `test_posix_eperm_unknown_and_esrch_gone`（EPERM→UNKNOWN→cancel False/quarantine；ESRCH→GONE）
- `test_posix_fact_write_then_immediate_crash_durable`（`os._exit` 后 fact 仍可读）

## 5. Staging 原生 E2E 证据

### 5.1 原生 WorkBuddy 会话端到端（真实佣工流程，归档于 `dual_staging_run_native_368a5279/`）

- 隔离 staging 仓库 `dual_staging_run_native_368a5279/repo`（独立 `git init`，base `fdf889a959036cdf84cb8c9912327a64783bd365`，pins 匹配）。
- 任务 `candidate_C700_01_456967f6`（`algorithm_count=2`，候选 `C700`/`C701`，1D 非线性回归 toy 任务，纯 stdlib `fit_model`/`predict` 接口）由一次临时 WorkBuddy 原生自动化（`STAGING Dual Candidate E2E`，模型 `custom-local:group/auto-research`，cwd 为该 staging 仓库）触发新会话 `476b12b8-d0b8-4800-a5fe-85336718d65e` 认领（`claimed_by_is_real=true`，gen=1，自动创建两个变体 worktree）；该会话在两个 worktree 内分别编写了**两个不同机制的算法模块 + 单元测试 + 各 4 份科研文件 + 候选卡**，并**一次** bundle submit（`status=done`，`auto_normalization` 未触发）。
- 临时自动化随后已删除（DB `deleted_at` 已置位），`automation_update list` 仅余 3 个常驻。
- staging Controller（`run_dual_staging_controller.py`，调用真实 `L.apply_agent_output` bundle 钩子 + 真实 `ExperimentSupervisor` + 真实 `R.evaluate_gate`、本地 git 证据 commit 代替网络 push）结果（`infra_logs/staging_controller_run2.log`）：
  - 落地兄弟 commit `d06d3e74d2cac6136c6f71938d5fa06046434b6c`（C700）与 `6fba8e343f9131bcda11694da3c8835d9479a3be`（C701），共同 parent `fdf889a9…`（`same_parent=true`），`branch_refs_ok=true`，两 commit 上 pins 均为 `(True,[])`，改动文件完全不相交（各 7 文件）；落地 `land_seconds=1.576`。
  - 实验循环：两 10ep 并发（`saw_two_experiments_active_simultaneously=true`），均 `STAGE_PASSED`；随后各自晋级 30ep（并发启动），均 `ALGORITHM_GATE_FAILED`（30/200ep 历史 fixture 在当前 harness 下身份校验不过，回退为 fail fixture —— 属真实 Gate 对 fixture 的裁决，非代码错误）；兄弟组完成，`pending_postmortem_after=C701`，`state_status=RUNNING`。
  - **真实算法数值**：C700 `spectral_harmonic_ridge.py`（尺度等变全局谱假设空间 `span{1,u,sin(jω u),…}` + ridge）val MSE `1.568055946360079e-06`、train MSE `2.855089742328984e-09`，真实本地 `unittest` 11/11 OK；C701 `universal_kriging_rbf.py`（平稳平方指数核 Universal Kriging + 线性趋势）val MSE `1.1702065599963728e-07`、train MSE `2.0282234433075458e-13`，11/11 OK。

### 5.2 最终 HEAD 回放（`dual_staging/`，`infra_logs/staging_controller_replay_final2.log`）

用 `setup_dual_staging.py` 从 `_infra_v1_wt` 当前 HEAD 重建隔离 staging 仓库（base `37e2d846e33727a17d21c98824b773ba2b35b4f4`，pins 匹配），将原生会话产出的 7+7 个文件原样注入新认领的两个变体 worktree 并**原样提交同一份 `_out.json` bundle**（`SA.claim_task`/`SA.submit_output`，`ok=True`，`done`），再由 staging Controller 走真实落地与调度链路：

- `sha0=8fcb1729e5800bc95290b9adb205ec6b5f89d6d8`（C700）、`sha1=532da33d35f191427b5237bfe19125159c81792c`（C701），共同 parent `37e2d846…`，`pins_at_commits` 均 `(True,[])`，`land_seconds=2.519`。
- 实验循环：`iterations=98`，**`max_step_seconds=1.93`**（修复前 22.368s），`elapsed_seconds=15.53`，两实验并发 `true`，`experiments_total=4`，兄弟组结束后 `sibling_group_active_after=false`、`pending_postmortem_after=C701`、`state_status=RUNNING`。
- 两候选 toy 真实数值与原生轮完全一致（C700 `1.568055946360079e-06`、C701 `1.1702065599963728e-07`，unittest rc=0）。
- **异步 worktree 清理生效实测**：两候选 `experiment_worktree_cleanup_spawned_utc` 均已写入（`True`），`autoresearch-lifecycle/worktrees/` 目录为空、`git worktree list` 仅剩主仓库（清理子进程实际删除了两个 worktree），主循环未阻塞。
- 附带修了一个 staging 脚手架问题：`setup_dual_staging.py` 生成的 `staging_manifest.json` 原先缺 `dataset`/`required_interface`，导致实验脚本 `KeyError` 进入 `EXPERIMENT_INCOMPLETE` 重试；已在 setup 脚本中补齐字段并重跑（不影响被测生产代码）。

## 6. 阶段结论

| 模块 | 状态 | 证据 |
|---|---|---|
| Stage 1 收口（Fact 持久化 / 进程树包含 / 损坏恢复） | **VERIFIED**（Windows + 真实 Linux POSIX 4/4） | `4222dfbd`、§4.1、§4.3 |
| 简单 GPU/磁盘排队门控 | **VERIFIED**（单测 3/3；真实 GPU 判忙逻辑见测试 6） | `2213c07c`、§4.2 |
| 双候选 bundle 契约 + 兄弟 commit + 独立 10ep/30ep 调度 | **VERIFIED**（8 项集成测试 + staging 原生 E2E + 最终 HEAD 回放） | `9efd682b`、`09d7e21a`、`368a5279`、`7988d6ab`、`5b9ce143`、`7f11d1a0`、`4db8cad6` |
| 原生 Worker 自动化（3 个常驻，科研模型，双候选 prompt，预检保护） | **VERIFIED 配置**；生产契约未切换 | §2、§5.1 |
| 30ep/200ep 成功路径（真实 fixture 过 Gate → 晋级 200ep） | **PARTIAL** | 当前 harness 下历史 30/200ep fixture 身份校验不过，staging 仅走到「30ep 真实 Gate 判失败」分支；代码路径由测试 4 覆盖 |
| 正式 H6 GPU 训练实验 | **BLOCKED**（未授权部署生产） | — |
| 生产部署/切换、生产队列生成双候选任务 | **BLOCKED**（用户选择先隔离验收） | 生产仍单候选队列 `evolve_C041_01_7a4f055c` |

## 7. 残留 UNKNOWN / 风险（不夸大为 VERIFIED）

1. **[UNKNOWN]** 真实 H6 训练场景下远程 SSH runner 异步长跑、sshd HUP、30/200ep 成功路径的远端 Evidence 绑定与重试未在本轮运行验证（staging 用本地 fixture 与本地 git 证据 commit 代替网络 push）。
2. **[UNKNOWN]** 真实生产 GPU 上 `gpu_check` 对 `nvidia-smi` 解析与 `one_experiment_per_gpu` 判定的端到端表现（测试 6 使用注入的容量判定）。
3. **[INFERRED]** 生产即使以后启用双候选，仍需同步部署新版 `tools/autoresearch` 到 `glial-bicyc` 并生成 `algorithm_count=2` 任务；否则 3 个常驻自动化的预检保护会**不认领**现有单候选任务（设计如此，避免 claim 后无法提交而占租约 7200s）。当前生产 19:00/19:20/19:40 触发的会话预期只报告接口缺口、不改队列。
4. **[UNKNOWN]** 生产 Controller 自 `2026-12-25T08:41:25Z` 后无心跳（state 仍 `RUNNING`/`IMPLEMENTING_CANDIDATE`/C041，非本次操作导致）；是否重启或部署双候选代码由用户决定。

## 8. 回滚说明

- 代码分支独立（`executor/h6-infrastructure-v1`），生产未部署，无需回滚生产。
- 若后续部署后需回退：将 `stage_config.json` 的 `dual_algorithm.enabled` / `gpu_policy.enabled` 置回 `false` 即回到原单候选同步行为（两键默认 false，所有既有路径保持不变）；已生成的双候选任务记录带 `variant_worktrees`，可按 `session_agent.py` 的 reclaim/prune 流程清理残留 worktree。
- 若需回退代码本身：直接切回 `ar/C041-10ep` @ `d19df2cb` 或 `executor/h6-stage1` @ `4fb8c803`。

## 9. 本地证据路径（仓库外）

- 日志：`D:/Desktop/H6 generalization/infra_logs/{final_1a,final_1b,final_1c,final_extra,final_gpu,dual_candidate_bundle_final2,phase1_posix,posix_final_head,staging_controller_run2,staging_controller_replay_final2}.log`
- 原生 E2E 归档：`D:/Desktop/H6 generalization/dual_staging_run_native_368a5279/`（含 staging 仓库两兄弟 commit、`_out.json`、原生会话任务/输出记录、`staging_controller_report.json`）
- 最终 HEAD 回放：`D:/Desktop/H6 generalization/dual_staging/`（`staging_controller_report.json`）
- Worker prompt：`D:/Desktop/H6 generalization/h6-worker-gate/dual_candidate_worker_prompt.md`
