# FSCCL-74 200ep · Forget 口径审计

**记录时间：** 2026-12-09 18:50（UTC+8），在六 run 完成之后、正式裁决之前。  
**性质：** 这是对已有参考数据口径的事后审计，不是修改预注册门槛；Gate A/B 的方向和阈值没有改变。

## 1. 发现

Runner 的 `summary.json` 中 `Forget` 是 10-task 平均（F10，包含末端当前任务，且该任务 forget=0）。官方 `official5_paired_baseline.json` 的 `Forget` 是 9-task 平均（F9，排除末端当前任务）。两者不能直接比较。

| 来源 | F9（官方 200ep 口径） | F10（runner 汇总口径） |
|---|---:|---:|
| Official B0 200ep JSON | 16.431 | 14.788 |
| H6-RESET 200ep | 15.863 | 14.277 |
| H6-IUSM 200ep | 15.744 | 14.170 |
| Historical H6 200ep | 16.311 | 14.680 |

官方 200ep JSON 的 `Forget=16.431` 与 5 个 `acc_tag` 的 F9 重算完全一致；历史 H6 任务书的 `14.690` 是 F10，不是 F9。30ep 官方对照是 F10 vs F10（官方 8.840，IUSM 8.8467），因此 30ep 的“基本持平”结论不需要改写；但不能直接搬到 200ep 的 F9 讨论。

## 2. 处理

- Gate A：candidate F9 15.744 vs official F9 16.431；Forget 改善 0.687。
- Gate B：IUSM F9 15.744 vs RESET F9 15.863；差值 −0.119（改善）。F10 差值 −0.107，方向一致。
- 历史 H6：A_last 53.3067、A_inc 67.9867、F9 16.311、F10 14.680、cur9 63.8000。
- 正式表格同时保留 F9/F10，避免把不同口径的“14.69 vs 16.43”误读为性能差 1.7 分。

## 3. 影响

Gate A 的 A_last/A_inc 判断不变；Forget 条件用 F9 后仍满足。Gate B 的 Forget 条件用 F9 后仍满足；A_inc 仍为严格 0，Gate B 仍为 `NO-GO_200EP`。因此本审计不改变裁决，只修正报告口径。

`GATE_PREREGISTRATION.md` 中把历史 H6 Forget `14.69` 与官方 200ep `16.431` 并列时，未标注 F10/F9；本文件是该预注册文件的补充审计，不是重写预注册。
