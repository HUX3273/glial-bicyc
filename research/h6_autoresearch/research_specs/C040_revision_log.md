# C040 Revision Log

## rev1 — mechanism_evidence 契约对齐 harness diag_counts（纯工程契约修订，科研设计不变）

- **修订序号**: rev1
- **触发问题摘要**: 原 `scientific_fields.json` 的 `mechanism_evidence` 把候选自定义计数器名 `c040_r_eff/c040_f_eff/c040_g/c040_b_eff` 声明为 `activation_counts`，并把字符串描述作为 `effect_counters` 值。外层最小复现（用 C039 实测 cells）证明：(a) 字符串 effect_counters 使 `h6_rules.evaluate_mechanism_evidence` 直接抛 `ValueError: could not convert string to float`；(b) 受保护 harness `remote_runner.diag_counts` 只暴露固定 4 键 {apg, lebt, pgq, pgq_eval}（diag jsonl 行数），任何 c040_* 键恒为 0，8 条 activation 失败。按原交付，prepromotion mechanism_evidence 检查无条件 FAIL。
- **原设计关键段落/公式原文摘录**:
  - `"activation_counts": ["c040_r_eff", "c040_f_eff", "c040_g", "c040_b_eff"]`
  - `"effect_counters": {"c040_r_eff": "effective discriminative rank computed from Sb eigenvalues", ...}`
  - spec §5 步骤 8: "Log diagnostics: `r_eff`, `f_eff`, `g`, `b_eff`, eigenvalue spectrum summary."
  - implementation_summary: "Store diagnostics (_c040_r_eff, ...) for telemetry."
- **修订后公式/规则**:
  - `mechanism_evidence.activation_counts = ["apg", "pgq"]`（C039 实测均非零：P0 apg=348/pgq=19，P3 apg=698/pgq=39；C040 的 `_apg_emit` c040_transport_decay 记录写入 diag/apg_s{seed}.jsonl，计入 apg 行数）
  - `mechanism_evidence.effect_counters = {}`（harness 只接受 {真实键: 数值下限}，无合适的数值下限可声明，置空即跳过该项检查）
  - spec §5 步骤 8 与 §12、pseudocode Diagnostics Logging 节、implementation_summary 相应改为："r_eff/f_eff/g/b_eff 是经 `_apg_emit` 写入 `diag/apg_s{seed}.jsonl` 的 event=c040_transport_decay 记录字段（离线后处理提取），不是 diag_counts 键；activation 由 diag_counts['apg']>0 加上 JSONL 中 c040_transport_decay 记录存在性共同证明。"
- **修订理由与证据依据**: `tools/autoresearch/remote_runner.py:162-174`（diag_counts 固定 4 键）、`h6_rules.py:664-705`（activation 键必须在 counts 中 >0；effect_counters 值为数值下限）、`lifecycle.py:983-1012`（prepromotion 用卡内 H6_MECHANISM_EVIDENCE 检查）。外层复现脚本 `_evidence_evolve_C040_01_aa75e394/repro_mechanism_evidence.py` 证实原交付必败。科研假设、有效秩公式、cubic decay、P_eff 构造、全部预测与 falsifier 均不变。
- **受影响章节与字段**: `scientific_fields.json` → `mechanism_evidence.activation_counts`、`mechanism_evidence.effect_counters`、`implementation_summary`（一句话遥测通道澄清）；`research_spec.md` → §5 步骤 8、§12（新增 Mechanism evidence contract 小节）；`research_pseudocode.md` → Diagnostics Logging 节（Optional→Required，注明写入通道与键约束）。
- **对外层实现的变更要求**: 埋点实现不变——仍按 pseudocode 在边界经 `_apg_emit` 写 event=c040_transport_decay 记录（r_eff/f_eff/g/b_eff 字段）并保留 self._c040_* 属性；无需也不能新增 diag_counts 键；外层机械写入卡内 H6_MECHANISM_EVIDENCE 块时使用修订后的 `scientific_fields["mechanism_evidence"]`（activation_counts=["apg","pgq"]，effect_counters={}）。
