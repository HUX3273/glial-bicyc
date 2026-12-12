# EXPERIMENT_PROTOCOL — 冻结的实验协议（改动需 Research Brain 授权）

## 1. 协议

| ID | 数据 | 任务结构 | 类别顺序 | 用途 |
|---|---|---|---|---|
| P0 | CIFAR-100 | T10，10×10 | canonical（iCaRL 顺序）| Stage1/2/3 |
| P3 | CIFAR-100 | T20，20×5 | canonical | Stage1/2/3（难例协议）|
| P1 | CIFAR-100 | T10，10×10 | 置换 A（`RandomState(20261210)`）| Stage2/3 |
| P2 | CIFAR-100 | T10，10×10 | 置换 B（`RandomState(20261211)`）| Stage2/3 |

数据划分身份由 `run_record.class_order_sha256` 固定；不得改动 loader、batch（256）、评估路径。

## 2. 阶段与预算

| 阶段 | 预算 | 种子 | 目录 |
|---|---|---|---|
| Stage 1 | 10 ep/task | 0,1,2 | `L*_20261212`（tag `C*`/`B0`）|
| Stage 2 | 30 ep/task | 0,1,2 | 同上 |
| Stage 3 | 200 ep/task | 0,1,2 | `R23_*`/`base200*` |

**预算是每 task 的总 epoch 数**，不是累计追加。

## 3. 官方指标（BiCyc ICLR26 附录 A.3.2, Eq.27）

实现：`h6pi/official_metrics.py`（版本 `official-eq27-v1`，source hash 随输出记录）。

```
A_last = Σ_i n_i A[K-1,i] / Σ_i n_i
A_inc  = (1/K) Σ_j [ Σ_{i≤j} n_i A[j,i] / Σ_{i≤j} n_i ]
F_last = Σ_i n_i max(0, max_{j≥i} A[j,i] − A[K-1,i]) / Σ_i n_i
```

矩阵方向：行 = 训练阶段 j，列 = 评估任务 i，仅 `j ≥ i` 有定义。单位：百分数。
历史 logger 的 `A_inc`（对角均值）与 `F_last`（无 0 截断、峰值范围 j≤i）**不等于**上述定义，仅作对照保留。

## 4. 晋级判据

- Stage1 PASS：实验有效；无灾难性退化；相对 B0 至少一个指标有可信正向信号，**或**全部指标落在噪声内且有机制依据。
- Stage2 PASS：同上 + 相比 10ep 无持续恶化 + 跨协议无"此消彼长"。
- Stage3 KEEP：200ep × 3 seeds × 全部协议，逐 seed 配对；至少一个此前未达标协议/指标有超噪声改善，且其他协议无超噪声退化。
- FINAL_SUCCESS：每协议三项严格不等式全部成立，且不由单一 seed 驱动。

噪声：P3/T20 30ep 的 B0 三 seed F_last 为 10.95/10.63/9.81（极差 1.14pp）→ **F_last 的 seed 噪声远大于 0.2pp**，
必须逐 seed 看方向一致性。

## 5. 运行与调度

```
python h6pi/schedule_wave.py --jobs <wave.json> --run-root <RUNS> --log-dir <LOGS> --allow-gpu0
```
- 一个 GPU 同时只跑一个作业；GPU0 仅用于 <100ep；GPU0/GPU1 曾出现 Xid 13/43 硬件异常，长跑避开。
- wave JSON 必须放在**仓库外**（`/data/hxz/runs_h6pi_waves/`），否则 dirty-tree 保护会拒绝启动。
- 同一时间只保留一个 wave 调度器。

## 6. 可复现性检查清单（每次启动新实验前）

`src/` 改动 → 服务器 `grep` + `git show --stat` 确认；带开关的候选先跑 1 epoch 冒烟确认观测日志行；
确认 `.pyc` mtime 晚于部署；run-root 唯一；seed ∈ {0,1,2}；协议/预算/基线配对一致。
