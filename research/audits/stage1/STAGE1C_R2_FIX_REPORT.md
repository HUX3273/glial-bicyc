# STAGE 1C-R2 — Windows 进程身份、进程树终止与 Fact 持久化安全修复报告

- 项目：`HUX3273/glial-bicyc`
- 代码分支：`executor/h6-stage1`
- 修复基线：`2e3648ff519cddcb9a655505fd8178ebe6c0afdb`（Stage 1C-R）
- 修复 commit：`4fb8c803437c2f60cb89247cac5afce9c755601e`（已推送，远端 tip 一致）
- 变更（4 files，+698 / −142）：
  - `tools/autoresearch/experiment_supervisor.py` — normalized SHA256 `7dce683549a61761ef85227746bc026923cda60260974f54891e245a951241c4`（28,006 B）
  - `tools/autoresearch/lifecycle.py` — normalized SHA256 `8f0ff14aff02bcd17164340dcfc866ef257c20951f3b92a3b2138d2cb3feb435`（235,139 B）
  - `tools/autoresearch/identity_pins.json` — normalized `d332d93529a2d6dc5160bcda96135499fd0a61ce094d9afcc42889b2e0e913b9`（`check_identity_pins_tree() == (True, [])`）
  - `tools/autoresearch_stage1_tests/test_stage1c_async_experiment.py`（17 → 24 tests）
- 标注：**[VERIFIED]** 本阶段测试/静态检查实测；**[INFERRED]** 代码结构推导；**[UNKNOWN]** 留待后续 Stage；**[BLOCKED]** 受边界约束未执行。
- 状态：**仅提交 Brain 复审，不自行签发完整 Stage 1 验收**；未部署生产，未进入 Stage 2。

---

## 1. 复审新增问题 → 修复映射

### 1.1 Windows 进程创建时间读取的 64 位句柄风险（R11）

| 项 | 内容 |
|---|---|
| 原问题 | `process_start_epoch()` 直接 `ctypes.windll.kernel32.OpenProcess(...)`，未声明 `argtypes`/`restype`；64 位 Windows 下 ctypes 默认返回 `c_int`，`HANDLE`（指针宽度）可能被截断，导致 `GetProcessTimes` 失败或不可靠；身份底层不可靠则 attach/cancel 安全性不成立 |
| 修复 | `experiment_supervisor.py` 新增 `_win_kernel32()`（L60，线程安全缓存）：使用 `ctypes.WinDLL("kernel32", use_last_error=True)`，显式声明 `OpenProcess([DWORD, BOOL, DWORD] -> HANDLE)`、`GetExitCodeProcess([HANDLE, POINTER(DWORD)] -> BOOL)`、`GetProcessTimes([HANDLE, POINTER(FILETIME)×4] -> BOOL)`、`CloseHandle([HANDLE] -> BOOL)`（全部使用 `wintypes.HANDLE/BOOL/DWORD/FILETIME`）。`_win_start_epoch` 检查句柄非空、API 返回值，`finally` 中 `CloseHandle`。`pid_alive` 也改用同一显式类型路径 |
| 身份读取失败语义 | 新增 `pid_probe(pid)`（L144）返回 `{"alive": True/False/None, "start_epoch", "reason"}`：Windows `OpenProcess` 失败按 `GetLastError` 区分 `ERROR_INVALID_PARAMETER(87)` → `alive=False`（不存在）与 `ERROR_ACCESS_DENIED(5)` → `alive=None`（存在但不可核验）；`GetExitCodeProcess`/`GetProcessTimes` 失败 → `alive=None` 或 `start_epoch=None`；POSIX `PermissionError` → `alive=None`。`pid_identity_state`（L216）在 `alive is None` 或创建时间不可读（`probe.start_epoch` 与 `process_start_epoch` 均为 None）时返回 **`"unknown"`，绝不返回 `"dead"`**；`_watch_pid` 对 `unknown` 持续轮询而不发退出事件；reconcile 遇 `unknown` → `QUARANTINED`；`cancel` 遇 `unknown` → 返回 False（不杀） |
| 验证（R11） | 64 位检查 `sizeof(c_void_p)==8`；检查 `OpenProcess.restype == wintypes.HANDLE`、`GetProcessTimes/CloseHandle.restype == wintypes.BOOL`、`argtypes` 为 `DWORD/BOOL/DWORD`；当前进程创建时间非空且稳定、`alive_match`/错误时间 `alive_mismatch`/`None→unknown`；真实子进程创建时间与 `psutil.create_time()` 误差 <1.5s；退出子进程 → `dead`（或 `alive_mismatch`）；错误 PID → `dead`；注入 `probe alive=True,start=None` + `process_start_epoch=None` 与 `alive=None` → 均 `unknown`（不误判死亡） |

### 1.2 取消时可能误杀 PID 已复用的无关进程 + 进程树枚举语义（R12–R14）

| 项 | 内容 |
|---|---|
| 原问题 | `cancel()` 对自有 `Popen` 跳过身份检查直接 `_kill_tree(pid)`；`_capture_descendants()` 枚举异常返回 `[]` 与"成功且无子进程"不可区分；POSIX `killpg(..., 0)` 异常一律忽略，EPERM 被当作进程组已退出 |
| 取消前强制身份核验 | `cancel()`（L636）：**所有路径**在发出终止信号前都要求 `process_start_epoch` 非空且 `pid_identity_state(pid, start) == "alive_match"`；实际发信号统一经 `_safe_kill_tree()`（L422）再次即时核验身份，不匹配/未知/缺失即不发信号。自有 `Popen` 仅在 `proc.poll() is not None` 时用于跳过发信号（子进程已退出）；若 `proc.poll() is None` 但 OS 身份不匹配/未知 → 返回 False（fail-closed，不杀）。`alive_mismatch` 仅对非自有（attach/Handle）路径表示原进程已死、PID 已属他人 → 返回 True 但**绝不发信号**。`proc.poll() is not None` 分支仍要求 `_capture_descendants` 为 `SUCCESS` 且无存活子进程才返回 True |
| 进程树枚举分级 | `_capture_descendants(pid)`（L256）返回 `{"status": "SUCCESS"|"INCOMPLETE"|"UNAVAILABLE", "descendants": [...], "reason": ...}`：psutil 缺失 → `UNAVAILABLE`；`AccessDenied`/`children()` 异常/子进程身份不可读且仍存活 → `INCOMPLETE`；只有成功枚举（含 root 不存在→`SUCCESS` 空）才是 `SUCCESS`。空列表只在 `SUCCESS` 时有效 |
| `_tree_alive` fail-closed | `_tree_alive()`（L325）：根身份 `alive_match`/`unknown` → True；捕获 `status != SUCCESS` → True（不确认即按存活）；任一子进程 `alive_match`/`unknown` → True；POSIX `_group_alive()`（L303）仅 `ESRCH` 返回 False，`EPERM`/其他错误返回 None → 视为未确认（True）；Windows 在 `SUCCESS` 捕获且子进程均死亡时返回 False。`cancel` 只有在根 + 整棵树均确认死亡才返回 True，否则 False → 上层 `QUARANTINED` |
| 验证（R12–R14） | R12：① 自有短命子进程退出后模拟 PID 被无关 `sleep(30)` 复用 → `cancel` 返回 True 且无关进程存活；② 自有 `Popen` 仍存活但存储创建时间不匹配 → `cancel` 返回 False 且进程存活（证明即使持有 Popen 也做身份核验）；③ 真实自有子进程身份匹配 → `cancel` True 且 PID 确认死亡。R13：注入 psutil `AccessDenied` → `INCOMPLETE`、注入 psutil 缺失 → `UNAVAILABLE`，即使根 PID 已死 `_tree_alive` 仍 True；`SUCCESS` 空 + 根死 → False。R14：注入 `killpg` 抛 `PermissionError(EPERM)` → `_group_alive` 返回 None；`ESRCH` → False；正常 → True；`_tree_alive` 在 group_probe 返回 None/True 时 True、False 时 False |

### 1.3 Fact 文件写入失败仍允许启动实验（R15–R17）

| 项 | 内容 |
|---|---|
| 原问题 | `_write_fact()` `except Exception: pass` 吞掉失败；`start()` 即使 SPAWNING fact 写入失败仍执行 Popen；PROCESS_STARTED fact 失败也继续返回 Handle |
| 持久化协议 | 新增 `FactWriteError`（L44，携带 `pid/process_start_epoch/confirmed_dead/phase`）；`_write_fact()`（L402）改为：临时文件 `<name>.tmp.<uuid8>` → `write` → `flush()` → `os.fsync(fd)` → `os.replace(tmp, target)` → `_fsync_dir(facts_dir)`（POSIX 目录 fsync；Windows 无便携目录 fsync，注释说明依赖 NTFS `os.replace` 原子性）；任何异常清理临时文件并抛 `FactWriteError`，不再吞异常 |
| SPAWNING 前强制 | `start()`（L458）先 `_write_fact(SPAWNING)`，失败即抛 `FactWriteError(phase="spawning")`，**不打开日志、不 Popen**；生命周期 `_start_experiment`（L2668，L2732 处理）捕获无 pid 的 FactWriteError → `PROCESS_LOST`（无子进程） |
| PROCESS_STARTED 失败受控处理 | `start()` 在 Popen 后写 PROCESS_STARTED fact；失败时调用 `_abort_unpersisted_spawn()`（L433）：若子进程仍存活且身份可验证则捕获子树并终止、宽限/升级后确认死亡；抛出 `FactWriteError(phase="process_started", pid, process_start_epoch, confirmed_dead)`。生命周期处理：`confirmed_dead=True` → `PROCESS_LOST`（保留 pid/start_epoch 审计字段）；`confirmed_dead=False` → `_quarantine_experiment`（`QUARANTINED`，原因 `fact_write_failed_process_unconfirmed`，保留 pid/start/active_experiment_id/lane active，不自动重试）。`attach()` fact 写入失败也返回 `ok=False`（reconcile 转 QUARANTINED） |
| 验证（R15–R17） | R15：SPAWNING fact 写失败（注入 FactWriteError）→ `start` 抛错、命令的 marker 文件未产生（证明未 Popen）、`_procs` 空、fact 不存在；生命周期路径 → `PROCESS_LOST` 且 marker 不存在。R16：第 1 次 fact 成功、第 2 次（PROCESS_STARTED）失败 → 异常携带真实 pid/start_epoch、`confirmed_dead=True`、子进程确认死亡、fact 停留 `SPAWNING`；生命周期遇未确认死亡（注入 FactWriteError pid/start/confirmed_dead=False）→ `QUARANTINED`、pid/start 保留、候选 `experiment_quarantined`、active 保留。R17：`os.replace` 注入失败与 `os.fsync` 注入失败 → `_write_fact` 抛 `FactWriteError`、目标不存在、无 `.tmp.` 残留；`start` 在 fsync 失败时 phase=spawning 且未产生 marker；恢复协议在 intent 无 pid 且无 fact 时 → `QUARANTINED`（`missing_pid_and_fact`） |

---

## 2. 测试结果

- 环境：`Windows-11-10.0.26200-SP0`，runtime Python 3.12.6（64 位，`ctypes.sizeof(c_void_p)==8`），numpy 2.5.4；工作目录 `D:/Desktop/H6 generalization/_stage1_wt`；运行时间 2026-12-25 08:17:53Z–08:19:47Z。
- 命令：`python -m unittest -v tools.autoresearch_stage1_tests.test_stage1{a,b,c}_*`
- 结果：**45/45 OK**（退出码均 0）：

| 套件 | 用例数 | 结果 | 耗时 | 日志 | 日志 SHA256 |
|---|---|---|---|---|---|
| Stage 1A Queue | 13 | OK | 75.333s | `h6-worker-gate/stage1_logs/test_stage1a_queue_1cr2.log` | `5f79912378862fbf4a1c4ecc91ed99730d6466e891d746be81f7fc948766ad57` |
| Stage 1B Lane | 8 | OK | 1.527s | `h6-worker-gate/stage1_logs/test_stage1b_lane_state_1cr2.log` | `88d8b602ec3c55a10bc0ae141224230e1f7a71643ce2363f59ccb3867634d851` |
| Stage 1C Async（含 1C-R + R2） | 24 | OK | 37.348s | `h6-worker-gate/stage1_logs/test_stage1c_async_experiment_1cr2.log` | `916f0932afcfe293b21b2c663880fa640d90241395e46204c0375d60021de453` |

- 1A 1000 次交错复跑：`submit_first=505 / reclaim_first=495`，0 冲突。
- 静态/一致性：`check_identity_pins_tree() == (True, [])`；C01 静态断言通过（lifecycle 0 `proc.wait(`/`Popen(`；Supervisor 0 状态写入）；`py_compile` 通过；远端 `executor/h6-stage1` tip = 本地 HEAD = `4fb8c803437c2f60cb89247cac5afce9c755601e`；生产 `glial-bicyc` 仍 `ar/C041-10ep` @ `d19df2cb` 干净，Controller PID 57120 `RUNNING` / `IMPLEMENTING_CANDIDATE` / C041。

### R11–R17 新增测试明细

| 编号 | 测试名 | 输入/注入 | 验证的安全属性 | 结果 |
|---|---|---|---|---|
| R11 | `test_r11_windows_64bit_process_identity_api` | 真实当前进程/真实子进程/退出子进程/错误 PID/错误创建时间/注入 probe 失败 | 64 位 HANDLE 类型正确；创建时间与 psutil 一致；错误身份不匹配；身份读取失败 → `unknown` 而非 `dead` | PASS |
| R12 | `test_r12_popen_owned_cancel_identity_and_pid_reuse` | 自有 Popen 退出 + PID 复用无关进程；自有 Popen 存活 + 错误创建时间；自有 Popen 正常 | 不杀复用 PID 的无关进程；持有 Popen 也强制身份核验且不匹配不杀；正确身份可杀且确认死亡 | PASS |
| R13 | `test_r13_tree_enumeration_incomplete_or_unavailable_fail_closed` | 注入 psutil `AccessDenied`、psutil 缺失、SUCCESS 空 | `INCOMPLETE`/`UNAVAILABLE` 不当作空树，`_tree_alive` fail-closed；`SUCCESS` 空且根死才 False | PASS |
| R14 | `test_r14_posix_group_probe_eperm_fails_closed` | 注入 `killpg` 抛 `PermissionError(EPERM)` / `ProcessLookupError(ESRCH)` / 正常 | EPERM → None 且 `_tree_alive` 视为未确认；ESRCH → False | PASS |
| R15 | `test_r15_spawning_fact_write_failure_prevents_popen` | 注入 SPAWNING fact 写失败 + 真实命令写 marker | 未创建子进程（marker 不存在、`_procs` 空）；生命周期 → PROCESS_LOST 无 pid | PASS |
| R16 | `test_r16_process_started_fact_write_failure_controlled_abort` | 第 2 次 fact 写失败（真实 sleep 子进程）；生命周期注入未确认死亡异常 | 子进程被受控终止且 confirmed_dead；异常保留 pid/start；未确认死亡 → QUARANTINED 保留 active/pid | PASS |
| R17 | `test_r17_fact_atomic_replace_and_fsync_failure_fail_closed` | 注入 `os.replace` 失败、`os.fsync` 失败、fsync 失败下 start、无 fact 恢复 | 临时文件清理、目标不产生；SPAWNING 失败不 Popen；无 pid 无 fact → QUARANTINED | PASS |

---

## 3. 边界与残留风险（诚实标注）

1. **[INFERRED]** 身份核验与 `taskkill /T` 之间存在理论上的 PID 复用竞态窗口（核验后、发信号前进程退出且 PID 被复用）；已通过发信号前即时复核与 `alive_mismatch` 不杀降低风险，未使用 Job Object/cgroup 做内核级绑定（Stage 4 可加强）。
2. **[INFERRED]** 自有 `Popen` 子进程已退出时，若其孙进程已被重新挂载到其他父进程，psutil 无法再枚举；当前要求 `_capture_descendants` 为 `SUCCESS` 且无存活子进程才返回 True，否则 fail-closed。
3. **[INFERRED]** Windows 进程树枚举依赖 runtime python 的 `psutil`（生产 Controller 使用同一解释器，已实测可用）；缺失时 `UNAVAILABLE` → fail-closed。Windows 无目录 fsync，依赖 NTFS `os.replace` 原子性；POSIX 目录 fsync 已实现但未在真实 POSIX 主机运行测试。
4. **[PARTIAL]** R14 的 POSIX `EPERM`/`ESRCH` 分类通过注入 `killpg_fn` 在本机 Windows 测试验证逻辑；未在真实 Linux/macOS 主机执行 `os.killpg` 系统调用测试。
5. **[UNKNOWN]** 真实远端 SSH runner / sshd HUP、真实 GPU UUID lease 与磁盘 headroom（Stage 3/4/5）、WorkBuddy 不同 cwd 双 Worker 并发（Stage 2）、30/200ep 成功路径远端 Evidence 绑定重试、完整回滚演练仍未验证；未改写为 VERIFIED。
6. 未部署生产：`glial-bicyc` 仍 `ar/C041-10ep` @ `d19df2cb` 干净，Controller PID 57120 `RUNNING` / `IMPLEMENTING_CANDIDATE` / C041 全程未触碰；未启用 Lane B、未装 VNext、未启动第二 Worker、未跑正式 GPU 实验。

---

## 4. 结论

- 复审指出的三项新增缺口（Windows 64 位句柄、取消误杀/进程树枚举、Fact 写入失败）已按 R11–R17 修复并加入真实故障注入测试；1A/1B 未改动、原证据保留；总计 45/45 OK。
- 停在 Stage 1C-R2，**不自行签发完整 Stage 1 验收**，等待 Brain 复审源码与测试；Stage 2、Prompt VNext、第二 Worker、Lane B 继续暂停。
