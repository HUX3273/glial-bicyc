# C113 (C111 PVQ-FNIR) 10ep/30ep v4 dual-channel 汇报给 Brain

- 手动请求 `MR-20261229T064436Z-849563`；Brain 分支 `brain/C111-PVQ-FNIR` @ `bf657daaf204bb31f33a1c47e21bcf22c3d9dc6b`；冻结 PVQ 父 `08d06ee8c598`。
- Controller 分配的编号 `C113` 仅为标签；本候选精确实现 C111 PVQ-FNIR（`H6-AR-FNIR`、`src/approach/h6_functional_innovation.py`、`tests/test_h6_functional_innovation.py`、遥测 `h6_functional_innovation`），与自动研究 C111（APG long-horizon）无关。
- 对照基线：**B0-H6WEIGHT**（已定论为唯一正式验收基线，无 Official-B0 身份问题）。
- 10ep：Channel B tail exploration 通过（P0 TailD +0.50 / TailCoverage 2/3，P3 TailD +0.40 / TailCoverage 2/3；旧 v3_strict 下 P3 覆盖 15/20 失败）。
- 30ep：Channel A 未过（P0 覆盖 6/10，P0/P3 F_last −1.01/−0.10）；Channel B tail exploration 通过：P0 A_last +0.990、A_inc +1.206、TailD +2.80、TailI +1.90、TailCoverage 3/3；P3 A_last +2.600、A_inc +1.346、TailD +5.50、TailI +4.37、TailCoverage 6/6。
- 30ep 首次按暂定 ε_F=1.0pp 时 P0 d_F_last=−1.0100 差 0.01pp；按 Brain 要求用历史 14 份双 seed artifact 校准（配对 d_F_last seed 波动 P0 mean 0.917 / sd 0.425 / max 1.270，P3 max 1.250；B0 F_last seed 极差最大 1.330），将 ε_F 定为 1.5pp（覆盖历史 seed 噪声约 3.5×sd），历史 30ep 回测仅新增 C113 一个通道 B 通过。
- 200ep 最终验收（Channel A only，seeds 0/1）已在本会话按 v4 规则手动启动；Controller 继续负责自动科研 lane。
- 代码/矩阵/遥测：`code/`、`matrices/`、`telemetry/`、`telemetry_inventory.json`。
