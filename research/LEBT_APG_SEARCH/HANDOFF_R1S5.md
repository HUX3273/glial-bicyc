# R1-S5 Handoff to Brain

日期：2026-11-30  
分支：`btapg-r1s4-lebt-apg-search`  
仓库：`D:\Desktop\基于谱隙的胶质实现\_gh`  
服务器：`hxz@10.108.12.142`，工作树 `/data/hxz/official_repro/BiCyc_btapg_r1s`  
结果根：`/data/hxz/official_repro/BiCyc_search_r1s5_all3`

## 当前最好结果

严格 all-three **未达成**。最好 Q03（10-task，30ep/task，seed1993）：

| 指标 | C0 两 seed 均值 | Q03 | Δ |
|---|---:|---:|---:|
| A_inc | 52.760 | 53.162 | +0.402 |
| A_last | 39.570 | 39.970 | +0.400 |
| Forget | 15.255 | 15.511 | +0.256（未过） |

`min3 = -0.256`。相对同 seed C0 s1993（53.128/40.200/15.389）：`+0.034/-0.230/+0.122`。

Q03 配置：

```text
LEBT start task = 5
GLIA_APG_START_TASK = 5
lambda_bi = 2.95
GLIA_APG_BLEND = 0.25
GLIA_APG_OLD_PROJ = 0.75
GLIA_APG_OLD_MIX = 0.75
GLIA_APG_OLD_K = 16
seed = 1993
```

复现配置：`research/LEBT_APG_SEARCH/current_config.json`  
完整报告：`research/LEBT_APG_SEARCH/RESULTS_R1S5.md`

## 为什么停在 0.256

- task0 已修好：Q03 45.3 vs C0 44.4。
- 剩余缺口在 task1（Q03 22.4 vs C0 24.9）和 task3（32.1 vs 32.8）；Forgetting 分量 task1 +3.6、task3 +2.4。
- APG 的 P 是全局收缩，不是选择性保护：β=0.1–3 饱和，old-proj λ .75→.85 只降 0.32；blend .25→.35 的 Forgetting 都是 15.511。
- λbi 是唯一有效杠杆，但已饱和：1.0→1.5→2.5→2.95 对应 Forget 20.38→18.33→16.09→15.51，A_inc 55.21→54.36→53.48→53.16。
- 延迟 LEBT（start5/6/8）不能保住早期任务：L10/L11/M05 Forgetting 20.38/20.37/18.81。

## 建议 Brain 下一步

不要再扩 APG 的 β/blend/old-proj 网格。建议三个方向，按优先级：

1. **Frozen early-task expert**
   - 在 task2 或 task4 保存冻结 backbone + 旧类原型。
   - eval 时按预测类范围路由（类 id < 30/40 用 expert，否则用当前模型）。
   - 目标：直接把 task1/task3 的漂移消掉，同时保留 Q03 的晚期增益。
   - 验收：先跑 seed1993 10-task，要求 `A_inc>52.76, A_last>39.57, Forget<15.25`；命中后 seed1994 复核。

2. **Early-task replay / task1-specific distillation**
   - 每类存 1–2 张 exemplar，或只对 task1/task3 的旧类加局部 KD。
   - 目标：不改全局 λbi，只补 task1/task3 的遗忘分量。
   - 注意：这会改变 memory budget，需要在报告中明确。

3. **Task-phase λ schedule**
   - 不再全局 λbi=2.95；task5–7 用较高 λ，task8–9 降回 2.5，避免 late plasticity 被过度压制。
   - 这是低成本消融，可与 1/2 组合。

## 不要重复的结论

- old-proj 单独或与 APG blend 组合：Forgetting 19.4–19.7，差 4+。
- APG 全量 C3：A_inc/A_last 低于 C0，Forget 仍 17.97。
- blend .25/.35 在 λbi2.95 下完全同分（15.511），没有继续调的价值。

## 执行状态

- `autoresearch` run `c271a2d258a444d0aa92f6fbc8ff9fed`：status active，iteration 1，retained metric `-0.256`，target `0.001`。
- 50 个设计已预注册在 `grid50.json`；实际完成 19 个完整 10-task（含 R1-S4 的 5 个），其余未跑/early-stop，不能当作已验证失败。
- Q03 seed1994 未完成（GPU OOM），因此当前最好结果仍是单 seed。
