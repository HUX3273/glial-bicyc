# H6-PS v1 Gaussian Gate Forensic Postmortem（只读离线）

**范围**：只读分析 `_h6ps_audit/stage1/`、`h6ps_runs/`、`runs/H6PS_10_{P0,P3}_s0/`；未训练、未重跑、未修改模型/门控/校准、未启动 GPU、未新增候选、未覆盖 v1 归档；反事实结果不作候选成绩。
**复算脚本**：`_h6ps_audit/gate_forensics/analyze_gate_forensics.py`（仅标准库，读归档 manifest/telemetry/diag，输出 CSV + `forensics_summary.json`）。

---

## 0. 数据边界（必须先声明，禁止伪造）
**可从归档精确复算**：每 Sidecar 的最终 α=q99(null)、γ=q50(owned)、A_t、valid/reason；每类 q95neg(b)、q50pos(q)、margin 有效标志；H6 任务级协方差条件数、特征有效秩、recency_logit_gap；真实 v1 任务矩阵及 I/D/R/Tail。

**归档缺失，因而无法复算（明确标注 UNAVAILABLE）**：
1. 每任务边界的 H6 `means`/`covs`/`covs_inverted`/`class_ca_states` 快照（runner 未开启 `--save-models`，也未设 `GLIA_DUMP_STATE_DIR`）；
2. 合成高斯样本逐类、逐 Sidecar 的 `U_{t,j}` / `G_{t,c}` 原始分布；
3. 真实图像上的逐样本 Sidecar cosine margin 与 H6 原始 logits / 残差张量。

因此 Brain 要求的 **证据 1（null q99 逐生成类别分解）、证据 2（owned 逐类高斯分位数）、证据 3（owned/null AUC、KS、重叠系数）以及证据 5（五组真实图像反事实矩阵）均无法从现有归档计算**，不能伪造，已在下方逐项标注缺失字段与原因。

---

## 1. 核心分离：owned 分数 vs null 上界

| 协议 | α=q99(null) 范围/中位 | γ=q50(owned) 范围/中位 | γ−α 范围 | A_t 范围/中位 | 有效门控 |
|---|---|---|---|---|---|
| P0 | 138.01–141.39 / **138.98** | 109.95–144.68 / **119.49** | **−28.12 … +4.87** | 56.34–64.61 / 60.15 | **1/10**（t=0） |
| P3 | 165.53–169.88 / **168.09** | 123.97–229.24 / **139.65** | **−44.80 … +63.18** | 79.78–118.64 / 87.64 | **3/20**（t=0,18,19） |

- **α 的协议内稳定性极高**：P0 全部 10 个 Sidecar 的 α 落在 138–141（跨度 3.4），P3 全部 20 个落在 165.5–169.9（跨度 4.4）。α 由**协议级 H6 Gaussian null 几何**决定，而非某个异常 Sidecar 或少数异常类别单独抬升；P3 的 α 系统性地比 P0 高约 **+29**。
- **γ 的 Sidecar 间波动极大**：P0 110–145、P3 124–229；除 t=0（以及 P3 t=18,19）外，绝大多数 Sidecar 的 `γ < α`，即**owned 高斯样本在 `u_t(z)=min_{j∉C_t} a_j d_j(z)` 下比 99% 的 null 样本更接近某个非拥有类**。
- 因此，从现有的聚合层面看，主导失败不是「owned 分数完全不存在」，也不是「少数异常 null 类别把 q99 顶高」，而是 **owned 的 `u_t` 中位数系统性低于全局 null q99**——两个问题同时存在但可分离：α 偏高且协议系统性（P3 更甚），γ 多数偏低且任务间高度不均。
- `null_false_open_frac ≈ 0.0100`、`owned_open_frac = 0.5000` 对全部 Sidecar 恒定：这是 α=q99(null)、γ=q50(owned) 定义的**同义反复**，只证明分位数实现一致，**不能**当作可分性证据（AUC/KS 仍 UNAVAILABLE）。

## 2. Owned / Null 可分性与类别均衡（证据 2/3 UNAVAILABLE 部分）
- 逐类 `G_{t,c}` 分位数、pooled γ vs weak γ、AUC、KS、重叠系数均需逐类合成样本 → **UNAVAILABLE**。
- 间接但可用的类别不均衡证据来自 margin 校准（见 §4）：即使在同一任务内，逐类 `q50pos ≤ q95neg+ε` 的失败率也很高，且 γ 跨度达 35（P0）/105（P3），说明 owned 侧确有明显类别不均衡；但不能替代高斯可分性检验。

## 3. 分数尺度与校准失效（证据 4，可精确复算）
| 协议 | 有效 margin 类别 | 中位 b(q95neg) | 中位 q(q50pos) | 有效类中位 gap(q−b) | 失败最重任务 |
|---|---:|---:|---:|---:|---|
| P0 | **38/100** | 见 `forensics_summary.json` | 同左 | 见 `per_class_margin_P0.csv` | t=6 (8/10 无效)、t=1/3/8 (7/10) |
| P3 | **42/100** | 同上 | 同上 | 同上 | t=11 (5/5 无效)、t=1/2/3/6/13 (4/5) |

- 逐类明细见 `per_class_margin_{P0,P3}.csv`。两类协议校准失败率接近（62% vs 58%），并非 P3 专属。
- 38/100 与 42/100 仅代表 **Sidecar cosine margin 通过 q50pos>q95neg+ε 的类别比例**，不等于分类准确率。但结合 γ 的大幅波动，说明 Sidecar 的 owned 证据本身存在显著类别/任务不均（机制 D 的部分证据）。
- 跨 Sidecar 尺度：A_t 在 P0 56–65、P3 80–119（P3 高约 45%），说明 H6 logits 尺度本身随协议与任务变化；设计中的 A_t 重缩放确实捕获了这一点，但未能修复 γ/α 排序。

## 4. 门控反事实（证据 5：UNAVAILABLE）
完全关闭门控、仅移除 q99 硬拒绝、逐类别门控、仅保留有效 margin 类别等五组反事实，均需要逐样本 Sidecar 分数与 H6 原始 logits（或每任务 H6 高斯快照以在真实图像上重算）。v1 归档未保存这些中间量；**按 Brain 指令不重跑、不伪造**。唯一可确证的事实是：v1 实际运行中只有 P0 t=0 与 P3 t=0,18,19 的 Sidecar 门控有效，其余 26 个 Sidecar 残差为零，因此 Stage1 的 P0/P3 成绩几乎完全由 H6 稳定路径 + 极少数早期/末期 Sidecar 决定。

## 5. P0 / P3 协议差异（证据 6，可精确复算）
| 指标 | P0（10×10） | P3（20×5） | 含义 |
|---|---:|---:|---|
| 有效门控 | 1/10 | 3/20 | P3 更多任务边界、更多非拥有类，门控更常关闭 |
| α 中位 | 138.98 | 168.09 (+29.1) | P3 null 上界系统性更高 |
| `cov_max_cond` 中位 / 最大 | 30,053 / 33,431 | **1,415,793 / 2,253,264** | **P3 协方差条件数约高 47×，存在严重病态** |
| `cov_median_cond` 中位 | 3,148 | **87,237** (约 28×) | P3 全类协方差普遍更病态 |
| `feature_effective_rank` 中位 | 8.58 | **3.89** | P3 H6 特征有效秩不到 P0 一半 |
| margin 有效类别 | 38/100 | 42/100 | 校准失败率相近，不是 P3 独占 |

明细见 `h6_telemetry_{P0,P3}.csv`。**回答 Brain 的四个协议问题**：
- P3 失败不只是非拥有类更多（90 vs 95，差 5 个），更伴随 α +29 与协方差病态 47×；
- **P3 确有显著更严重的 Gaussian 协方差估计问题**（条件数与特征有效秩证据明确）；
- Sidecar 训练质量本身无直接协议退化证据（owned margin 有效比例 P3 甚至略高，42 vs 38）；
- P0 的 1/10 与 P3 的 3/20 **同源**：均为 `γ=q50(owned) < α=q99(null)` 的全局排序失败，但 P3 叠加了更严重的 H6 协方差病态与更高 α。

## 6. 机制归类（基于现有证据，按 Brain 四类）
- **B. 真实类别重叠 / min-distance 几何：有支持（中高置信）**——α 在协议内极稳定、γ 系统性低于 α，表明 owned 样本在 H6 raw Gaussian 几何下更接近某些非拥有类；owned/null AUC 仍 UNAVAILABLE，不能最终定论。
- **A. Gaussian null 失真：部分支持（中置信）**——P3 协方差条件数 47×、有效秩减半，说明 null 分布建模本身在 P3 病态；但「少数类别支配全局 q99」因缺逐类合成分布尚不能证实（α 跨 Sidecar 极稳定反而不像单类异常）。
- **C. 聚合规则过度保守：有支持（中置信）**——全局 q99 与 pooled q50 两个标量一旦排序反转即整体关闭 Sidecar，无法保留 γ 较高（如 P3 t=0 γ=229、t=18 γ=177.5、P0 t=0 γ=144.7）的可用模块；逐类/风险自适应统计值得研究，但需 AUC/KS 证据支持。
- **D. Sidecar 表征不足：部分支持（中低置信）**——38/100、42/100 的有效 margin 校准与 γ 的大幅波动说明 owned 证据不均，但没有真实图像误激活与消融数据，不能据此否定独立 Sidecar 架构。

**结论边界**：现有证据优先指向「全局 Gaussian 门控统计（α/γ 排序、P3 协方差病态）」而非先否定 Sidecar 架构；但要完成 Brain 的 A/B/C/D 最终裁决，仍需补采每任务 H6 Gaussian 快照与逐样本分数（须由 Brain 授权新一轮受控诊断运行，本次只读任务不执行）。

## 7. 交付清单
- 本报告 `_h6ps_audit/H6_PS_GATE_FORENSICS.md`
- `_h6ps_audit/gate_forensics/`：`analyze_gate_forensics.py`（可复算脚本）、`per_sidecar_gate_{P0,P3}.csv`、`per_class_margin_{P0,P3}.csv`、`h6_telemetry_{P0,P3}.csv`、`forensics_summary.json`、原始归档拷贝（`H6PS_10_{P0,P3}_s0/{manifest.json,gate_state.pt,telemetry.json,lebt_s0.jsonl,apg_s0.jsonl}`）、`stage1_results.json`。
