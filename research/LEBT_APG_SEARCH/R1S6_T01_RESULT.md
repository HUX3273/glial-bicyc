# R1-S6 / T01：early-λ 去 confound 后首次双 seed 全三指标超过官方 BiCyC

协议：CIFAR-100 10×10，30 epoch/task，官方 BiCyC C0 两 seed 均值 `52.760 / 39.570 / 15.255`。候选 `T01_early1` 只改一个变量：在 Q03 的 APG/LEBT 配置上，把 task0–4 的 `lambda_bi` 从 2.95 乘 `0.339` 到 1.0；task5–9 保持 2.95。

## 结果

| seed | A_inc | A_last | Forget | 对同 seed C0 的 min3 |
|---:|---:|---:|---:|---:|
| 1993 | 53.854 | 41.080 | 15.233 | +0.156 |
| 1994 | 53.005 | 40.010 | 14.278 | +0.613 |
| **均值** | **53.430** | **40.545** | **14.756** | **+0.500** |

对 C0 两 seed 均值：`ΔA_inc=+0.670`，`ΔA_last=+0.975`，`ΔForget=-0.500`。两 seed 各自对同 seed C0 也都为正：s1993 `+0.726/+0.880/+0.156`，s1994 `+0.613/+1.070/+0.843`。

对 Q03：`ΔA_inc=+0.284`，`ΔA_last=+0.575`，`ΔForget=-0.755`。T01 在三个指标上同时优于 Q03，不是只拿遗忘换准确率。

## 逐任务最终准确率

| task | C0 s1993 | Q03 s1993 | T01 s1993 | T01 s1994 | T01 均值 |
|---:|---:|---:|---:|---:|---:|
| 0 | 44.4 | 45.3 | 42.7 | 44.3 | 43.5 |
| 1 | 24.9 | 22.4 | 23.9 | 23.0 | 23.45 |
| 2 | 37.8 | 37.6 | 39.6 | 40.5 | 40.05 |
| 3 | 32.8 | 32.1 | 34.6 | 32.3 | 33.45 |
| 4 | 50.5 | 50.1 | 51.4 | 50.6 | 51.0 |
| 5 | 34.2 | 34.4 | 35.4 | 34.9 | 35.15 |
| 6 | 48.3 | 44.5 | 47.1 | 45.4 | 46.25 |
| 7 | 40.3 | 42.9 | 43.9 | 40.6 | 42.25 |
| 8 | 46.0 | 45.4 | 46.8 | 45.9 | 46.35 |
| 9 | 42.8 | 45.0 | 45.4 | 42.6 | 44.0 |

## 机制解释

R051 把 Q03 的剩余损失定位到 task7→task1、task8→task3，以及 task6 acquisition 不足。T01 的结果说明：这些现象的更上游原因不是 late LEBT 本身，而是 **Q03 在 task0–4 就用了 2.95 的强蒸馏**。Q03 名义上 `GLIA_LEBT_START_TASK=5`，但非 LEBT 阶段仍走官方 `distill_bidirectional`，同样吃 `lambda_bi=2.95`，因此“LEBT 从 task5 启动”并不干净。

T01 把 early λ 降到 1.0 后：

- task5 acquisition `44.7→48.3`（+3.6），task6 acquisition `50.1→52.4`（+2.3），task4 acquisition `59.5→61.8`（+2.3）；早期可塑性恢复，直接补上 Q03 的 acquisition 缺口。
- task3 final `32.1→34.6`（+2.5），task2 `37.6→39.6`（+2.0），task6 `44.5→47.1`（+2.6）；late λ2.95 仍足以在 task7/8 保护这些旧任务。
- 代价是 task0 final `45.3→42.7`（-2.6），task0 forgetting `43.4→45.4`；early 阶段整体更可塑，task0 受到更多后续漂移。这是当前唯一明确负项。

因此 T01 不是“TCTC 已成功”，而是 **R056 task-conditioned λ 的最小有效版本**：它证明“何时强蒸馏”本身就是一个有效控制自由度，且必须先去掉 Q03 的 early-λ confound，才能判断 late transport 的真实作用。

## 边界

- s1993 的 Forget 只比同 seed C0 低 0.156，仍接近 seed 噪声；双 seed 均值 +0.500 更可信，但不能把单 seed 的 0.156 当作稳定机制优势。
- 第三个 seed 1995 正在运行；完成后应更新本表。
- T01 的 task0 退化说明 early λ 不能无限降低；下一步应测试 early scale 0.45–0.55 或 task0 专项保护，而不是继续全局降 λ。
- U01 的 task-conditioned projection 代码已修 SVD 维度 bug，但尚未重新跑完 10-task，不能计入结果。

## 复现

```bash
# 服务器
cd /data/hxz/official_repro/BiCyc_btapg_r1s
python scripts/run_lebt_apg_search.py \
  --configs research/LEBT_APG_SEARCH/grid_T1_only.json \
  --seeds 1993 1994 \
  --gpu-ids "1" --max-workers 1 \
  --results-root /data/hxz/official_repro/BiCyc_search_r1s6_tctc
```

T01 配置：`research/LEBT_APG_SEARCH/grid_T1.json` 第 1 项；关键 env 为
`GLIA_LEBT_LAMBDA_TASK_SCALES=0.339,0.339,0.339,0.339,0.339,1.0,1.0,1.0,1.0,1.0`。
