# H6-AR-DABC 手动科研状态汇报给 Brain（截至 2026-12-28 19:09 CST）

## 结论先说明：本轮 DABC 尚未产生算法结果

Brain 的 `candidate/H6-AR-DABC`（@ `a09a261b`）已按你的设计转为手动科研请求并**正式派发**，但 Worker 尚未认领、尚未运行 CPU 测试或 GPU 10ep。**目前没有可汇报的 DABC 算法/逐任务结果**；本文件记录的是派发与验收约束状态，避免把自动科研 C091/C092 的结果误当成 DABC 结果。

## 手动科研身份与绑定

| 项目 | 值 |
|---|---|
| 请求 ID | `MR-20261228T092122Z-794da3` |
| 标题 | H6-AR-DABC（Dominance-Aware Block Clipping）CPU 验证与 10ep |
| 要求全文 | `manual_research/MR-20261228T092122Z-794da3.md`（Brain 原文逐字归档，SHA-256 `d8274c0eca08c4ecf03c45929fcc40326b46f73588ba95f932ad84e9666da461`） |
| 创建 / 派发 | 2026-12-28 09:21:22Z / 11:08:00Z |
| 绑定任务 | `evolve_C093_01_b547ceac`（`pending`，generation 0，未认领；`task.manual_research.binding=true`，`user_requirements` 与原文一致） |
| 绑定候选 | C093 / C094（双候选契约；`agent_waiting / agent_task_queued`，无 `candidate_sha`） |
| 自动恢复 | `auto_resume=true`，本轮完成后恢复自动科研 |
| 下一次 Worker 触发 | 19:20（3 条 Worker 自动化严格错峰 19:20 / 19:40 / 20:00） |
| Controller | PID 69232，`RUNNING`，identity pins 防护 `executor/h6-infrastructure-v1@b54ff770` 保留 |

## Brain 分支 / 任务书（未改动）

- 候选分支：`https://github.com/HUX3273/glial-bicyc/tree/candidate/H6-AR-DABC`（HEAD `a09a261b980ce41025f6096d04e7c9da7291f112`，父版本 `3e2b5361`）
- 任务书：`https://github.com/HUX3273/glial-bicyc/blob/candidate/H6-AR-DABC/research/analysis/H6_AR_DABC_EXECUTOR_TASKBOOK.md`

## Worker 必须逐条执行的验收门槛（已注入任务）

1. 保留 `executor/h6-infrastructure-v1@b54ff770` 的 identity-pin 快照键前缀修复，不回退。
2. 运行 `tests/test_h6_dabc_clip.py` 12 项专项测试、H6 foundation 测试与全量单测；验证参数分组（共享 `model+criterion` / 私有 `distiller+adapter`）完整互斥，所有 batch 总梯度范数 ≤ 1。
3. 确认 `H6-AR-DABC` 配置与 H6-AR 除新开关外完全一致；逐 batch `dabc_clip` 与 `h6_dabc_task_summary` 遥测到位（原全局 `clip_scale` 为 reference，实际 DABC 缩放独立记录）。
4. **Official-B0 基线身份核验**：`h6_verify.py` / `b0_10ep.json` 仍可能引用 `B0-H6WEIGHT`，不能冒充 Official-B0；否则结果仅作诊断数据，不能当正式晋级证据。
5. 以上通过后才运行 **10ep seed0 P0/P3**（`--variant H6-AR-DABC`）；暂不授权 30ep / 200ep。10ep 严格门槛：三项指标均严格优于匹配基线，P0 覆盖 ≥ 8/10、P3 ≥ 16/20。

## 近况澄清（避免混淆）

- 自动科研 C091（`dfd61c3e`，FSOR）与 C092（`0ebde932`，CMG）是 C091 Worker 在手动请求等待槽位期间产生的**自动候选**，与 DABC 无关；两者 10ep `ALGORITHM_GATE_FAILED`（C091 P0 9/10、P3 14/20；C092 P0 8/10、P3 14/20）。
- 上一轮**已完成**的手动科研（RGC-APG / SPTR，C089 / C090）结果见同分支 `research/h6_autoresearch/RGC_APG_C089_C090_BRAIN_REPORT.md` 及 `candidates/C089/10ep_full/`、`C090/10ep_full/`；两者均 10ep 覆盖未过、未晋级 30/200ep。

## 下一步

19:20 Worker 认领 `evolve_C093_01_b547ceac` 后执行上述 CPU 验收与 10ep；一旦有 C093/C094 的 10ep 结果与逐任务矩阵/遥测，将按同样方式导出完整代码、矩阵、telemetry 与报告到 GitHub 并再次向 Brain 汇报算法结论。
