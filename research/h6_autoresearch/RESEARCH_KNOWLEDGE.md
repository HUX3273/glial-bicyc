# H6 Research Knowledge (accumulated, append-only increments)

This document records scientific knowledge, not raw experimental data.  Every
claim must distinguish verified fact, derivation, experimental observation,
hypothesis and unresolved question.  Raw matrices remain on
`autoresearch-evidence`.

## Baseline knowledge (from frozen historical candidates C001-C005)

### Verified experimental facts (historical policies, do not relabel)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed
  30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003,
  F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372,
  F_last +0.095 (coverage 13/20).  Affine anchor re-parameterization did not
  produce protocol-general long-horizon gains.
- C005 (A-map continuity / momentum-carry family, v2 policy, historical 2-seed):
  10ep PASSED (P0/P3 all six mean deltas positive, coverage 7/10 and 15/20);
  30ep FAILED confirmation: P0 mean A_last -0.290, A_inc +0.022, F_last -0.590,
  coverage 4/10 (0.40 < 0.50); P3 mean A_last +0.960, A_inc +0.358,
  F_last +0.035, coverage 13/20.  Lesson: short-horizon screening gain did not
  survive 30ep; P0 long-horizon degradation and terminal coverage loss are the
  bottleneck, not P3.
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6
  positive and no catastrophic metric threshold, but P0 coverage 50% exactly;
  demonstrates coverage/terminal stability is a recurring failure axis.
- C005 mechanism telemetry: momentum-carry counters were non-zero on all cells
  (restored buffers / optimizer steps), so activation alone is not sufficient
  evidence of benefit.

### Falsified or unsupported hypotheses
- "Re-parameterizing affine support anchors repeatedly" is not a path to
  protocol-general improvement (C001-C004).
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005).

### Unresolved scientific questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and
  F_last without terminal coverage collapse?
- How to measure composition error of Gaussian transport chains directly
  (optimizer continuity vs transport composition vs expressive basis)?
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap,
  long-horizon update-direction drift)?

### Directions worth pursuing
- A: boundary-local A-map optimizer continuity (beyond C005 carry).
- C: composition-aware Gaussian transport and moment-closure error control.
- D: discriminative LEBT/LEBT basis geometry.
- E: APG long-horizon diagnostics/interaction.
- B: affine support-extrapolation anchoring (lowest priority; family largely
  exhausted unless a materially new argument appears).

### Do not repeat
- Do not repeat plain affine anchor re-parameterization without new mechanism.
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere.
- Do not describe single-seed screening as cross-seed robustness.

## Knowledge increments (appended by Controller from validated agent postmortems)

<!-- H6_KNOWLEDGE_DESIGN candidate=C007 sha=ef8aefd15798877573367f492ba99365395a65df -->
## C007 — candidate design knowledge (hypotheses, not yet validated) (2026-12-22T12:42:40Z)

### Prior validated facts cited
  - C001-C005 show P0 terminal coverage as the recurring long-horizon failure axis.

### New hypotheses (unvalidated)
  - Within-class-whitened Fisher geometry with cover-based rank stabilizes the old-space protection subspace.

### Unresolved questions
  - Whether old-space basis rotation causally drives P0 coverage loss, or is merely correlated.

### Do not repeat
  - Plain affine anchor reparameterization
  - Momentum carry that wins only at 10ep


<!-- H6_KNOWLEDGE_INCREMENT candidate=C007 stage=30ep verdict=ALGORITHM_GATE_FAILED sha=ef8aefd15798877573367f492ba99365395a65df -->
## C007 — 30ep: ALGORITHM_GATE_FAILED (2026-12-22T14:18:34Z)

**Analysis summary:** C007 的旧空间 within-class-whitened Fisher 基在 P0/P3、10ep/30ep 的 seed0 运行中均实际激活，但候选卡所声称的 P0 长程稳定化没有实现。10ep 六项配对 delta 全为正；30ep 只剩四项为正，P0 的 A_last 与 F_last 反转为负，且 P0 终端覆盖从 7/10 降至 4/10，低于 50% 确认门限。P3 仍保持三项正 delta 和 12/20 覆盖，但 A_last/A_inc 的 screening 优势收缩。结论是：该实现作为“足以消除 P0 覆盖瓶颈”的机制被结果 falsify；由于缺少基旋转/秩/谱的机制专属诊断和同预算 efm_grad 消融，不能进一步断言 Fisher 几何本身完全无效或失败纯由基旋转导致。全部结论仅为 seed0 单种子 screening/confirmation 证据。

### Validated facts / experimental observations
  - 证据包 commit 4de37f28891701d87d9f83383cbbd88d2d45283b 的 14 个文件 SHA-256 全部与任务清单一致；候选代码 SHA 为 ef8aefd15798877573367f492ba99365395a65df，父提交为 5aca234927e9400717559ca521a4919d3278db99。
  - 实现把 H6-AR 的 spectral_basis_mode 从 efm_grad 改为 whitened_centers_fisher，新增 fisher_reg_rel=0.05 与 fisher_cover=0.90；lebt_controller.build() 向旧空间基传入 appr.covs_raw[:n_old]，新任务子空间仍沿用 C003 的 efm_grad 统计，QMC-GC 与 native APG 配置未改。
  - 机制诊断显示 LEBT 路径在 P0/P3 的 10ep 与 30ep 均非零：P0 lebt=10、P3 lebt=20；30ep 同时有 apg=920/1840、pgq=19/39、pgq_eval=55/210。由此可确认模块激活，不能仅据此确认机制产生有益效果。
  - 10ep seed0：P0 delta 为 A_last +1.390、A_inc +0.440、F_last +1.720，终端覆盖 7/10；P3 delta 为 A_last +1.680、A_inc +0.912、F_last +0.340，终端覆盖 14/20。六项均正，通过 screening。
  - 30ep seed0：P0 候选/B0 为 A_last 33.980/34.100、A_inc 47.009/46.748、F_last 9.540/9.130，对应 signed delta -0.120、+0.261、-0.410，终端覆盖 4/10。
  - 30ep seed0：P3 候选/B0 为 A_last 21.450/20.140、A_inc 35.248/34.955、F_last 10.860/11.200，对应 signed delta +1.310、+0.294、+0.340，终端覆盖 12/20。
  - 30ep 六项中有四项为正，但 P0 覆盖 0.40 低于 0.50，触发 catastrophic coverage 与 P0 coverage 两条 gate reason；P3 覆盖 0.60 本身通过覆盖要求。
  - P0 30ep 的 10 个终端 delta 中 4 正、6 负，前半段均值 +0.30、后半段均值 -0.54；P3 的 20 个终端 delta 中 12 正、1 零、7 负，前半段均值 -0.28、后半段均值 +2.90。前后半段仅作诊断，不进入算法。
  - 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。
### Falsified hypotheses
  - “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。
  - “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。
  - “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。
  - “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。
### Active but ineffective mechanisms
  - whitened_centers_fisher 旧空间基路径已激活，但未改善 P0 终端覆盖，且 P0 A_last/F_last 低于 B0，因此就候选卡目标而言是 active but ineffective。
  - cumulative Fisher-energy cover rank 选择随该路径执行，但证据只记录通用 lebt 激活计数，没有 rank、特征谱、子空间旋转或旧类路由覆盖的机制专属计数，无法量化其独立贡献。
  - P3 的正 delta 说明该路径可能对部分协议/阶段有利，但不能抵消 P0 的确认门失败，也不能据此宣称机制整体有效。
### Short-horizon vs long-horizon behavior
  - P0 的 signed delta 从 10ep 的 (+1.390, +0.440, +1.720) 变为 30ep 的 (-0.120, +0.261, -0.410)，A_last 与 F_last 的 screening 优势消失并反号。
  - P0 终端覆盖从 7/10 降至 4/10；30ep 后半段终端 delta 均值为 -0.54，说明退化在较晚任务段更明显。
  - P3 的 F_last delta 维持 +0.340，但 A_last 从 +1.680 降至 +1.310、A_inc 从 +0.912 降至 +0.294，覆盖从 14/20 降至 12/20。
  - P3 30ep 前半段终端 delta 均值为负、后半段较强为正，聚合收益具有明显的任务段异质性；下一步需要分解旧类保持与新类学习，而不是只看均值。
### Protocol P0 vs P3 differences
  - 失败集中在 P0（T10×10）：30ep 覆盖 40%，A_last/F_last 均负；P3（T20×5）覆盖 60%，三项 delta 均为正。
  - P0 的类别累积更多、边界更少，旧空间保护面临不同的组成压力；C007 的设计动机正是针对这一点，但结果没有兑现 P0 收益。
  - P3 的聚合指标通过并不足以挽救候选，因为确认门要求 P0/P3 都达到覆盖要求；这再次说明跨协议泛化不能用单一协议或 search_score 代替。
  - 与历史 C005 的描述性数字相比，C007 的 P0 A_last/F_last 负值较小，但 P0 覆盖同为 4/10；这不是受控消融，只能作为“聚合改善未必修复覆盖瓶颈”的旁证。
### Lessons
  - 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。
  - 后续机制必须记录 mechanism-specific effect counters，例如有效秩、特征谱、相邻边界主角度、旧类路由准确率、旧类 Gaussian 覆盖和终端覆盖，而不能只用通用模块计数。
  - P0 终端覆盖是反复出现的绑定约束；10ep 全正或较高 search_score 不能替代 30ep 的 P0 覆盖与符号稳定性检查。
  - 新的数值基构造需要 CPU 测试覆盖正交性、A-正交性、特征值顺序与 soft-mask 权重对齐；C007 未新增测试即进入 Verify。
  - 代码审查存在一个未验证风险：实现先计算特征值排序的 W，再对 V=L^-T W 做 SVD 并取 U，随后把按 ev 顺序计算的 energy 直接赋给 U 的列；SVD 可能重排或旋转列，需测试验证权重与方向是否仍一一对应。
  - 候选卡的 falsifier 应区分“结果否定了候选目标”与“因果机制被完全否定”；本次已满足前者，但因缺少消融和几何诊断，后者仍不可判定。
### Unresolved questions
  - C007 是否实际降低了旧空间基的旋转、秩损失或条件数恶化？当前证据没有这些量。
  - P0 覆盖下降的主因是判别基几何、Gaussian transport 组成误差、A-map 适配、APG 刷新，还是它们之间的交互？
  - 在相同 30ep seed0 条件下回退到 efm_grad，P0 覆盖会如何变化？没有受控消融。
  - SVD 后的 U 列与 Fisher 特征值排序的 energy 是否发生错配，且该错配是否影响实际路由？
  - 为什么 P3 在后半段收益较强而前半段存在负终端 delta？是否需要分解旧类保持与新类学习贡献？
  - 哪些 10ep 诊断能预测 30ep P0 覆盖崩塌：基旋转、旧类路由、transport residual、APG 更新幅度还是终端 delta 的异质性？
### Recommended next research directions
  - 在继续 D 方向变体前，先补充分的旧空间基几何与路由诊断，并用同一 30ep seed0 的 efm_grad 消融隔离 Fisher 路径；诊断只能使用已存储的充分统计量，不得把离线 held-out 信息写回 learner。
  - 若重访 Fisher 几何，先修复或实证排除 SVD 列顺序/旋转与 energy 权重错配，再讨论 rho 或 cover；不要仅调参重复 C007。
  - 若几何因果性仍不成立，按方向轮转优先探索 C（composition-aware Gaussian transport/moment closure）或 E（APG 长程刷新与旧类保护交互），避免继续堆叠未诊断的 LEBT 基变体。
  - 下一候选应把 P0 30ep 终端覆盖 ≥50% 作为首要 falsifier，并同时检查六项 delta 的符号稳定性；不能只追求 10ep 正信号或聚合分数。
  - 任何后续实验仍由 Controller 调度；本 postmortem 不建议重跑 C001-C007，也不改变种子、协议或评估制度。
### Do not repeat
  - 不要原样重复 C007 的 whitened Fisher + cumulative cover 组合，并继续声称其能稳定 P0 长程覆盖。
  - 不要把通用 lebt 激活计数当作机制有效性证据；必须提供机制专属的非零 effect counters。
  - 不要用 10ep 的全正结果推断 30ep 或 200ep 收益，也不要用单 seed 结果声称跨种子稳健性。
  - 不要在缺少几何诊断和消融的情况下继续盲调 fisher_reg_rel/fisher_cover。
  - 不要在 10ep/30ep 运行 seed1，不要运行 seed2/seed3，不要引入 P1/P2。
  - 不要修改或重跑历史证据，不要在 postmortem 中改仓库代码。
