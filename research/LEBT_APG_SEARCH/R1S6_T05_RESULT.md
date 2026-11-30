# R1-S6 / T05：三 seed 全部通过官方 BiCyC 三指标 Gate

协议：CIFAR-100 10×10，30 epoch/task；官方 BiCyC C0 两 seed 均值 `52.760 / 39.570 / 15.255`。T05 是 T01 的 late-λ 微调：task0–4 保持 `lambda_bi=1.0`，task5–9 从 2.95 提到 **3.05**（`GLIA_LEBT_LAMBDA_TASK_SCALES=0.339×5, 1.0339×5`），其余 Q03 APG 配置不变。

## 结果

| seed | A_inc | A_last | Forget | 对 C0 均值 min3 |
|---:|---:|---:|---:|---:|
| 1993 | 53.887 | 41.260 | 15.011 | +0.244 |
| 1994 | 52.992 | 39.920 | 14.267 | +0.232 |
| 1995 | 53.857 | 40.900 | 15.211 | +0.044 |
| **三 seed 均值** | **53.579** | **40.693** | **14.830** | **+0.425** |

对 C0 两 seed 均值：`ΔA_inc=+0.819`，`ΔA_last=+1.123`，`ΔForget=-0.425`。三个 seed 单独看也都为正：s1993 `+1.127/+1.690/+0.244`，s1994 `+0.232/+0.350/+0.988`，s1995 `+1.097/+1.330/+0.044`。

T01 的三 seed 为 `53.575 / 40.657 / 14.922`，其中 s1995 的 Forget `15.256` 比 Gate 高 0.001。T05 把 s1995 的 Forget 压到 `15.211`，三 seed 全部过线；代价是 s1994 的 A_inc/A_last 各低约 0.01/0.09，仍在 Gate 之上。

## 逐任务最终准确率

| task | T05 s1993 | T05 s1994 | T05 s1995 | C0 s1993 |
|---:|---:|---:|---:|---:|
| 0 | 43.1 | 44.1 | 43.6 | 44.4 |
| 1 | 24.2 | 23.1 | 21.9 | 24.9 |
| 2 | 39.6 | 40.3 | 41.1 | 37.8 |
| 3 | 35.3 | 32.4 | 33.6 | 32.8 |
| 4 | 51.7 | 51.2 | 50.3 | 50.5 |
| 5 | 35.6 | 34.5 | 33.6 | 34.2 |
| 6 | 47.2 | 45.6 | 46.6 | 48.3 |
| 7 | 43.3 | 39.9 | 43.8 | 40.3 |
| 8 | 47.0 | 45.8 | 48.9 | 46.0 |
| 9 | 45.6 | 42.3 | 45.6 | 42.8 |

T05 的收益主要来自 task2/3/4/7/8/9；task0/1/6 仍低于 C0 s1993。task0 final 43–44 vs C0 44.4，说明 early λ1 的代价仍在，只是没有破坏总量 Gate。

## 机制

R051 把 Q03 的剩余损失定位到 task7→task1、task8→task3 和 task6 acquisition。T01 证明更上游的原因是 Q03 在 task0–4 就用了 `lambda_bi=2.95`：名义上 `GLIA_LEBT_START_TASK=5`，但非 LEBT 路径仍走官方 `distill_bidirectional` 并吃同一个 `lambda_bi`，所以“LEBT 从 task5 启动”并不干净。

T05 的两段式 schedule 把这件事拆开：

1. **early λ1**：task0–4 恢复官方 C0 量级的可塑性，补回 task5/6 acquisition 和 task3/4 的后期保留；
2. **late λ3.05**：task5–9 用略高于 Q03 的蒸馏强度，把 task1/task3 的后期漂移压到 Gate 以下，同时不把 early acquisition 一起压掉。

这不是 TCTC 的 prototype-geometry 或 task-conditioned projection；它是 R056 的 task-conditioned λ 最小实现。TCTC 的 U01 代码已修 SVD 维度 bug，但没有完成 10-task，不能据此声称 TCTC 机制已被验证。

## 验收边界

- 三 seed 全部 `min3>0`，但 s1995 只有 `+0.044`，仍在 seed 噪声量级；不应把 T05 说成“大幅超过”。
- s1994 的 A_last 只有 `+0.350`，是当前最薄的准确率边；再多一个 seed 可能翻转。
- 当前没有 matched-budget isotropic、shuffled-risk 或 TCTC 对照，因此不能把收益归因于“选择性”本身；目前能说的是 early/late λ 两段式 schedule 有效。
- task0 仍是明确负项；如果下一步继续，应做 task0 专项保护或 early scale 0.36–0.40，而不是继续全局加 λ。
- 训练协议、数据、评价均未改动；T05 与 T01 只差 late λ 一个标量。

## 复现

```bash
cd /data/hxz/official_repro/BiCyc_btapg_r1s
python scripts/run_lebt_apg_search.py \
  --configs research/LEBT_APG_SEARCH/grid_T5.json \
  --seeds "1993 1994 1995" \
  --gpu-ids "1 2 6" --max-workers 3 \
  --results-root /data/hxz/official_repro/BiCyc_search_r1s6_tctc
```

T05 配置：`research/LEBT_APG_SEARCH/grid_T5.json`；原始逐 seed 矩阵在 `research/LEBT_APG_SEARCH/raw/T05_s199*_raw.txt`，汇总在 `T05_metrics.json`。
