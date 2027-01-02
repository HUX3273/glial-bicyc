# H6-PS v1 Gaussian Gate — Full Diagnostic Capture & Forensic Postmortem

**范围与授权**：按用户「Brain 直属实验直接调度服务器空闲 GPU、不经 Controller、全过程在本会话窗口」执行。Controller（PID 8720，`RUNNING`，自动科研 ≤4 卡）未受干扰；诊断、A/B 与 v1 对照复跑仅使用空闲 GPU0/1/6/7，任意时刻总占用 ≤8 卡。本轮**只读证据采集**：无 v2 候选、无训练预算/门控/融合位置/阈值修改、无晋级裁决。

---

## 1. 严格复现等价性证明（先决条件）

分支 `executor/h6-ps-diag` 从 v1 `7abd37fb5190d37f94e7a46c973bf97327767dd1` 建立，最终诊断提交 `e860b084ad1723f8aafc8a56be88190aac9964ea`；默认关闭（`GLIA_H6PS_DIAG=1` 才激活）。

严格等价性必须通过：**诊断开启的 P0/P3 seed0 10ep 复跑与 v1 Stage1 在 acc_tag 矩阵、30 个 gate_state（α/γ/A/valid）和 30 个 Sidecar checkpoint SHA256 上逐位一致**。

| 协议 | acc_tag 最大绝对差 | gate_state 差异 | Sidecar ckpt SHA 差异 | 诊断内部 α/γ/A 逐位复算 | 结论 |
|---|---:|---:|---:|---|---|
| P0 | **0.0** | 0 / 10 | 0 / 10 | 54 / 54 边界 exact | **STRICT_NUMERICAL_EQUIVALENCE = TRUE** |
| P3 | **0.0** | 0 / 20 | 0 / 20 | 209 / 209 边界 exact | **STRICT_NUMERICAL_EQUIVALENCE = TRUE** |

**调试记录（关键工程事实）**：初版诊断分支在 `bicyc_lebt_apg.Appr` 增加 `eval()` 覆盖，导致 task1 起训练损失与 gate_state 漂移（P0 acc_tag 差 0.025pp、P3 0.062pp）。通过精确 v1 同卡重复运行（`H6PS_10_P0_s0_REPEAT` / `H6PS_10_P3_s0_REPEAT`：P0 100/100、P3 200/200 epoch 行、`acc_tag`、`gate_state`、Sidecar ckpt SHA 全部逐位一致，证明服务器训练完全确定性）与 A/B 隔离（GPU 卡交换、`ISO_SIDECAR` 隔离、惰性导入）确认：漂移**完全由 `eval()` 覆盖引起**，与 GPU 非确定性、诊断采样或诊断环境变量无关。移除 `eval()` 覆盖后 1ep A/B 三组逐行全等（`AB_V1 == AB_NOEVAL_OFF == AB_NOEVAL_ON`），完整复跑达成上表逐位一致。诊断代码 `tests/test_h6_ps_diag_parity.py` 18/18 CPU 测试通过，全量 220 tests 失败集与 v1 基线相同（`NO_NEW_FAILURES`）。

---

## 2. 结构性发现：正式 runner 的评测路径从未调用融合算子（更正）

初版报告将 `diag/lebt_s0.jsonl` 的 `glial_mode=off` 解释为「LEBT 未激活 / 10ep 未达 onset energy」，**该解释不准确**：`glial_mode` 仅反映 `GLIA_GLIAL` 掩码调制开关（默认 `off`），不是 `lebt_active`。精确审计见 `_h6ps_audit/H6_PS_EVAL_PATH_AUDIT.md`。

真正根因：`fsccl74/run_h6_reset.py:81–102` 的 `patch_eval_official()` 在 `:456` 无条件 monkey-patch `bicyc_lebt.Appr.eval`：
- `lebt_active=True`（t≥5 实际为 True）时走 `super(lebt_mod.Appr, self).eval`，直接越过 `bicyc_lebt.Appr.eval` 进入 `bicyc.Appr.eval`（官方 L2 归一化 Bayes 读出）；
- `lebt_active=False` 时进入 `bicyc_lebt.Appr.eval`，但其 `:881` 早退同样落到 `bicyc.Appr.eval`。

因此 `_evaluate_raw_gate`（`bicyc_lebt.py:1737`）在正式 `acc_tag` 路径中**结构性不可达**，H6-PS 残差从未注入。ACT_PROBE 实证：t=0..4 共 30 次 `bicyc_lebt.Appr.eval` 入口调用（全 `lebt_active=False`），t≥5 零次入口调用但 `_lebt.snapshot` 正常，与严格诊断复跑 `eval_call_*.pt = 0` 完全一致。

直接后果：
1. v1 Stage1 的 P0 9/10、P3 10/20 实质是 H6 官方 L2 稳定路径表现，而非 Gaussian 门控融合的成败证据。
2. 证据 B（真实图像逐样本融合与五组反事实）在 10ep 匹配范围内 UNAVAILABLE；按代码事实，**30ep 原样 v1 同样必然零融合调用**，已按 Brain 停止规则不启动 30ep，待 Brain 裁决接入路线（架构修正到官方读出，或换不调用 `patch_eval_official()` 的诊断 harness）。

---

## 3. 证据 A：Gaussian 几何快照（严格等价复跑，Python 脚本可复算）

采集点：每任务 `post_train_process` 末尾，覆盖全部已见类别的 `means / covs / covs_raw / covs_inverted / class_ca_states`、`task_offset`、正则化后协方差特征值/有效秩/条件数，以及与 v1 完全同种子公式独立重采样的逐生成类 `U_{t,j}` 与逐拥有类 `G_{t,c}`（每类 128 draws，float32 CPU 本地 `torch.Generator`）。

### 3.1 问题 1：null q99 是否由少数异常 Gaussian 类别支配？（机制 A）
| 协议 | 有效边界数 | top1 生成类对全局 ≥q99 贡献比（min / 中位 / max） | 判读 |
|---|---:|---|---|
| P0 | 54 | 0.034 / **0.067** / 0.231 | 无单类支配 |
| P3 | 209 | 0.033 / **0.067** / 0.462 | 中位无单类支配，个别边界有单类强偏（最大 46.2%） |

**结论**：机制 A（少数异常 null 类别抬高全局 q99）**不是主导机制**；P3 的个别边界存在异常类，需按类归因，但不是系统性原因。

### 3.2 问题 2：owned 分布与 pooled γ / weak γ（机制 C / D）
| 协议 | pooled γ≤α（整模块关闭） | γ_weak > α 边界数 | 逐 owned 类 q50 > α 总数 | 零 owned 类超 α 的边界数 |
|---|---:|---:|---:|---:|
| P0 | **45 / 54** | 9 | 134 | 6 |
| P3 | **172 / 209** | 32 | 251 | 86 |

`γ_pooled` 与逐类 `γ_weak`（各类 q50 的中位数）并列比较显示：全局 owned 中位数系统性低于全局 null q99，但一部分类别单独可分。机制 C（全局聚合过度保守）有强支持；机制 D（owned 本身过弱）仅部分支持，且 10ep 下 sidecar 的正式分类贡献未被融合路径检验。

### 3.3 问题 3：owned / null 可分性（机制 B）
采用合成片段的 rank-statistic AUC 与 KS 距离：

| 协议 | AUC 均值 / 中位 / 最小–最大 | 判读 |
|---|---|---|
| P0 | 0.8337 / **0.8262** / 0.718–0.937 | 多数边界可分，非完全重叠 |
| P3 | 0.8085 / **0.7988** / 0.650–0.998 | 可分性下降但中位仍约 0.80 |

**结论**：owned/null 在 H6 min-distance 几何下存在真实部分重叠（机制 B 有支持），但**「分布高度不可分」不成立**；大量边界是「可分但被 q99/q50 全局硬阈值整模块关闭」（机制 C）。

### 3.4 问题 4：P0/P3 协议差异与协方差病态
| 协议 | 条件数中位（首任务→末任务） | 条件数最大 | 特征有效秩（首→末） |
|---|---:|---:|---:|
| P0 | 521 → 3,346 | 34,555 | 17.65 → 13.16 |
| P3 | **3,360 → 112,156** | **2,284,887** | **10.66 → 3.86** |

P3 的协方差病态随任务数显著恶化并伴随有效秩坍塌，说明 H6 Gaussian 距离在 P3 后段可靠性下降；这与 P3 门控有效率（33/209）低于 P0（9/54 按边界数比例）一致，但不能单独解释全部关闭。

### 3.5 机制归类（对应 Brain A/B/C/D）
- **A Gaussian null 失真**：**否（主要机制不成立）**，中位 top1 贡献仅 6.7%；P3 个别边界需单独检查。
- **B 真实几何重叠**：**部分支持**（AUC 中位 0.80–0.83，约 17–20% 配对重叠；P3 86/209 边界无任何 owned 类 q50 超过 α）。
- **C 聚合规则过度保守**：**强支持**（合成 owned/null 中位 AUC 0.80+，但 45/54 与 172/209 边界因全局 γ≤α 整模块关闭，32 个 P3 边界 γ_weak>α）。
- **D Sidecar 表征不足**：**部分支持但未检验**（10ep 正式融合路径未启用；既有 margin 校准有效率 P0 38/100、P3 42/100 仅指示类别校准，不等价于真实图像分类能力）。
- **P3 协方差因素**：**强支持**（条件数与有效秩恶化明显）。

---

## 4. 证据 B 与五组反事实：UNAVAILABLE（严格边界声明）

按第 2 节，`eval_call_*.pt = 0`，真实图像逐样本 raw/hyb/final logits、Sidecar margin/residual/gate 均无法从匹配 10ep 复跑中获得。原始 v1 归档与严格诊断归档均未被覆盖或伪造；五组反事实（gate-off、去全局 q99 硬拒绝、逐类门控、仅有效 margin 类、组合）**全部标注 UNAVAILABLE**。

要取得证据 B，需 Brain 明确授权一次 **LEBT 活跃** 的诊断采集（例如达到 onset 的 30ep 或显式改变实验设置），且须重新核验严格等价性；本轮未擅自执行。

---

## 5. 交付物与复算路径
- 报告：`_h6ps_audit/H6_PS_GATE_FORENSICS_FULL.md`
- 数据与脚本：`_h6ps_audit/gate_forensics_full/`（`analyze_full_forensics.py`、`full_forensics_summary.json`、`gaussian_boundary_{P0,P3}.csv`、`null_by_gen_class_{P0,P3}.csv`、`owned_by_class_{P0,P3}.csv`）
- 服务器：`/data/hxz/fsccl74_h6_autoresearch/h6ps_diag_runs/`（`H6PS_DIAG_10_{P0,P3}_s0/` 含 `gaussian_t*_sc*.pt`、`state/`、`models/`、`h6_ps/`；`outputs/`；`logs/`）、`h6ps_diag_runs/ab_test/`、`h6ps_v1_repeat/`
- 代码：`executor/h6-ps-diag` @ `e860b084`（v1 基线 `7abd37fb`）
- 复算：`/home/hxz/miniconda3/envs/jittor_env/bin/python /data/hxz/fsccl74_h6_autoresearch/h6ps_diag_runs/analyze_full_forensics.py`

**对 v2 的证据边界**：现有严格证据已足以否决「v1 原样全局 q99/q50 硬门控」，并支持优先研究「逐类/风险自适应门控 + P3 稳定化距离」；但真实图像误激活与旧类影响仍缺，且融合算子在正式 runner 中不可达（见 `_h6ps_audit/H6_PS_EVAL_PATH_AUDIT.md`）。在 Brain 裁决接入路线前，不应宣布 v1 算法失败或定案 v2 门控公式。
