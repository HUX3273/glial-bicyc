# R051 — Q03 遗忘的逐阶段因果定位

协议：CIFAR-100 10×10，30 epoch/task，seed 1993；候选 `Q03_L5_lbi295_bl025`，参考官方 BiCyC C0 s1993（`53.128 / 40.200 / 15.389`）。本诊断只使用已有 raw log 的 `acc_tag` 三角矩阵，不依赖 checkpoint。

## 结论

Q03 的剩余缺口不是“所有旧任务均匀漂移”，而是三个可分开的事件：

1. **task1 的功能损失发生在学习 task7 时**。task1 在 task6 仍高于 C0（30.4 vs 29.7），到 task7 变成 27.8 vs 29.7；Q03 在 task7 多损失 2.6 点，C0 该阶段为 0。
2. **task3 的功能损失发生在学习 task8 时**。task3 在 task7 仍高于 C0（35.0 vs 33.8），到 task8 变成 32.5 vs 35.5；Q03 在 task8 多损失 4.2 点，C0 在该阶段反而回升 1.7 点。task9 又追回约 2.3 点，所以最终只剩 -0.7。
3. **task6 的 -3.8 主要是 acquisition 不足，不是遗忘**。task6 刚学完时 Q03 50.1 vs C0 52.3，final 44.5 vs 48.3；它在 task6 就已经落后，不能归因于后续 transport。

task0 已不是问题：final Q03 45.3 vs C0 44.4；虽然 task1 阶段一度落后 2.9，但后续恢复并反超。

## 逐任务定位

`firstBehind` = 首次低于 C0 超过 0.05 的训练阶段；`worstStage` = 候选相对 C0 多损失最大的阶段；正值表示候选更差。最终 gap 为 Q03 − C0。

| task | firstBehind | final gap | worst stage | worst gap |
|---:|---:|---:|---:|---:|
| 0 | 1 | +0.9 | 1 | +3.5 |
| 1 | 7 | -2.5 | 7 | +2.6 |
| 2 | 2 | -0.2 | 9 | +1.5 |
| 3 | 8 | -0.7 | 8 | +4.2 |
| 4 | 4 | -0.4 | 9 | +4.5 |
| 5 | 5 | +0.2 | 6 | +1.2 |
| 6 | 6 | -3.8 | 9 | +0.8 |
| 7 | — | +2.6 | 9 | +0.4 |
| 8 | 8 | -0.6 | 9 | -1.5 |
| 9 | — | +2.2 | — | — |

## 关键轨迹

task1：C0 `52.0 → 42.4 → 38.0 → 33.4 → 31.8 → 29.7 → 29.7 → 26.3 → 24.9`；Q03 `53.1 → 43.9 → 39.8 → 36.1 → 34.4 → 30.4 → 27.8 → 23.7 → 22.4`。

task3：C0 `44.4 → 42.3 → 39.6 → 35.4 → 33.8 → 35.5 → 32.8`；Q03 `46.1 → 42.5 → 40.7 → 36.9 → 35.0 → 32.5 → 32.1`。

这两个事件都不是“LEBT 从 task5 启动后持续均匀重写”，而是 **task7 对 task1、task8 对 task3 的阶段性/选择性干扰**。因此下一阶段应做 task-conditioned transport，而不是继续全局 λbi 的小数搜索。

## 复现

```bash
python scripts/r051_stage_drift.py \
  --cand-raw results/Q03_s1993_raw.txt \
  --ref-raw results/BTAPG_R1S/raw_logs/cifar100_icarl_bicyc_B0_s1993/raw_log-2026-11-29-20-11-06.txt \
  --out results/R051_Q03_vs_C0_30ep.json
```

JSON 中包含每个 task 的完整轨迹、逐阶段 damage、以及候选−参考的逐阶段差。
