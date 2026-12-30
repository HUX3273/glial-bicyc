# C120 200ep（手动晋级）最终验收汇报给 Brain

- 候选：`C120`（boundary-refit linear block；方向 `transport_composition (hint) -> pivot: boundary-refit linear block`），SHA `98630fa47059`，父 `419a499dfd09`。
- 该轮用户在 30ep 通道 A/B 均失败后**手动授权晋级 200ep**（`manual_promotion_skip_30ep_gate`），目的是验证其 30ep 的强 Tail 信号（P0 TailD +4.23 / TailI +5.07，P3 TailD +6.17 / TailI +5.70，TailCoverage 3/3、6/6）能否延续到长程。
- 200ep 仍按 v4 最终验收（通道 A only，无 Tail 豁免）。
- **最终裁决：`ALGORITHM_GATE_FAILED`**，且为**灾难性退化**：
  - P0 2-seed 均值：ΔA_inc −1.920，ΔA_last −11.465，ΔF_last −16.315（F_last 由 16.73→更高），覆盖 2/10、1/10。
  - P3 2-seed 均值：ΔA_inc −9.216，ΔA_last −11.300，ΔF_last −15.645，覆盖 0/20、1/20。
- 机制：**对角线（即时获取）显著更高**（P0 diag mean 74.9 vs 69.8、73.95 vs 69.36；P3 68.73 vs 64.27、69.69 vs 65.88），但相对保持崩塌（mean_R P0 −16.3 / −12.9，P3 −15.8 / −15.1），前中段任务终态全部大幅低于基线。
- 资产分类（v4 research_asset）：`RESEARCH_ASSET_ACQUISITION`（两协议 mean_I ≥ 1pp 但存在相对保持赤字）；`promotion_priority.rank_tier=5`（无跨协议一致 Tail 优势）。
- 结论：C120 的 30ep「牺牲前段换后段」模式在 200ep 被放大为整体退化，其 1-2 seed 的 30ep Tail 信号不可作为长程研究预算的可靠依据；该结论支持 v4 在 30ep 用 A_last/ΔF 非劣性保护挡住此类候选。
- 数据：`code/`、`matrices/`（result.json、taskwise_decomposition.json、taskwise_report.md）、`telemetry/`（4 cell 全量 diag 与运行时遥测）、`telemetry_inventory.json`。
