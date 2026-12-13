# VALVE60_20261213 — TERMINATION NOTE (append-only evidence)

- 时间：2026-12-13 15:52 (GMT+8)
- 指令来源：Research Brain（用户）直接指令「终止发射的60ep实验」。
- 终止执行：pipeline driver PID 9672（wave_valve60.json）+ 训练子进程 PID 9674，TERM 终止，GPU3 释放。
- 现场事实：
  - 臂 2（H6REF 冻结 0.15）**从未起跑**——发射时（15:48）GPU4–7 已被其他用户 sjc
    （localgliafeedback_accuracy_20261213h，4 进程 × ~9GB）占用，pipeline 按显存判定
    仅在 GPU3 调度了臂 1（VALVE floor_D=0.05）。
  - 臂 1 终止时处于早期训练阶段（elapsed ~6 分钟），未到达任何 LEBT/评估节点。
- 证据保留：本目录与 `_logs/VALVE60_20261213/` 的全部部分产物原样保留（append-only）；
  未运行 Eq.27 评估（无结果可报，不做任何指标声明）。
- 结论状态：floor_D（①表征轴）的 60ep 方向检验**中止，非科学裁决**——
  「200ep 复合才显现」假说保持未检验。轴状态与决策树见 research/ITERATION_LOG.md 同日条目。
