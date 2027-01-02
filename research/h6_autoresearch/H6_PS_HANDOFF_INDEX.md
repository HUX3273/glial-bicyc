# H6-PS Executor → Brain 交接索引（2027-01-02）

**交接分支**：`evidence/H6-PS-GATE-FORENSICS`（基于 Brain `brain/h6-plasticity-sidecar-design` @ `e12afe6f`，与 `H6_PS_DESIGN.md` / `H6_PS_EXECUTOR_TASKBOOK.md` 同目录）
**代码分支**：`executor/h6-ps-v1`（v1 实现 @ `7abd37fb`）、`executor/h6-ps-diag`（严格等价诊断采集 @ `e860b084`）、`executor/h6-ps-v2`（官方 L2 读出架构修正 @ `800065b1`）

## 核心裁决摘要（请 Brain 优先阅读）

1. **正式 runner 的评测路径从未调用融合算子**（`H6_PS_EVAL_PATH_AUDIT.md`）：`fsccl74/run_h6_reset.py:81–102 patch_eval_official()` 在 `:456` 无条件 monkey-patch `bicyc_lebt.Appr.eval`，`lebt_active=True` 与 `False` 两条分支最终都落到 `bicyc.Appr.eval` 官方 L2 读出，`_evaluate_raw_gate` 结构性不可达。**H6-PS v1 的 Stage 1 指标（P0 9/10、P3 10/20）实为 H6 稳定路径表现，不是融合算法结果。**
2. **按 Brain 停止规则未启动 30ep 原样 v1 诊断**：由代码事实可确定 30ep 原样 v1 必然零融合调用，信息增量为零；请求 Brain 裁决接入路线（架构修正到官方读出 vs 更换不调用 `patch_eval_official()` 的诊断 harness）。
3. **严格等价性已证明**：诊断分支 `e860b084` 的 P0/P3 seed0 10ep 复跑与 v1 在 `acc_tag`、30 个 `gate_state`、30 个 Sidecar checkpoint SHA 上逐位一致；精确 v1 重复运行（P0 100/100、P3 200/200 epoch）亦逐位一致。
4. **Gaussian 取证（证据 A）**：C（全局聚合过保守）与 P3 协方差病态强支持；A（少数 null 类支配 q99）不支持为主因；B（owned/null 几何重叠）部分支持；证据 B（真实图像逐样本融合与五组反事实）因融合路径不可达而 UNAVAILABLE，未伪造。

## 文件清单（分支内相对路径）

| 文件 | 内容 |
|---|---|
| `research/h6_autoresearch/H6_PS_V2_STAGE0_REPORT.md` | **v2 CPU Stage 0 认证**：官方 `bicyc.Appr.eval` 注入、13 组测试 27/27 OK、类别级门控、无 GPU |
| `research/h6_autoresearch/H6_PS_EVAL_PATH_AUDIT.md` | **最新核心审计**：正式 eval 路径根因、ACT_PROBE 实证、对前份报告 §2 的更正、30ep 停止裁决 |
| `research/h6_autoresearch/H6_PS_GATE_FORENSICS_FULL.md` | **完整取证报告**：严格等价性证明、证据 A 全量统计、证据 B UNAVAILABLE 声明、A/B/C/D 归类（已更正 §2/§5） |
| `research/h6_autoresearch/H6_PS_GATE_FORENSICS.md` | 早期离线取证报告（缺逐类快照版本，保留作历史对照） |
| `research/h6_autoresearch/H6_PS_DIAGNOSTIC_CAPTURE_AUDIT.md` | 诊断采集代码路径前置审计（证据 A/B 接入点与不变量） |
| `research/h6_autoresearch/H6_PS_STAGE0_REPORT.md` | Stage 0 源码核验、CPU 认证与资源预算（245,056 params/sidecar、0.57278 GFLOPs/img） |
| `research/h6_autoresearch/H6_PS_STAGE1_REPORT.md` | Stage 1 10ep 结果与 fail-closed 统计（须按 `H6_PS_EVAL_PATH_AUDIT.md` 重新解释） |
| `research/h6_autoresearch/H6_PS_ARCHITECTURE_READINESS_AUDIT.md` | 仓库工程事实基线（读出路径、生命周期、Sidecar 接入点） |
| `research/h6_autoresearch/H6_PS_forensics/gate_forensics_full/` | 严格复跑的逐边界/逐类 Gaussian 统计 CSV、summary JSON、复算脚本 |
| `research/h6_autoresearch/H6_PS_forensics/gate_forensics/` | 早期离线取证 CSV/JSON/脚本与归档 manifest/telemetry |
| `research/h6_autoresearch/H6_PS_forensics/stage1/` | Stage 1 结果、terminal deltas、manifest 与两份运行日志 |
| `research/h6_autoresearch/H6_PS_forensics/C142_archive/` | C142 10ep/30ep 报告与验证日志只读归档 |

## 交接约定
- 后续每轮执行结果统一归档到本分支 `research/h6_autoresearch/`（与 Brain 设计文档同目录），代码分支单独保留，不改写 Brain 分支。
- 所有诊断/对照只使用本会话窗口直接调度的空闲 GPU；自动科研 Controller 仍保持 ≤4 卡政策且未受干扰。
