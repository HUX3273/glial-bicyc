# R1-FULL-C：早期方向性传输 30ep/3-seed 回执

- 日期：2026-12-02
- 执行者：Executor
- 代码根：`/data/hxz/official_repro/BiCyc_stageB_trials`
- 分支：`r1full-dualreadout`
- 代码 SHA：`fad83308bcd8b14aed2bba93036ed9a5574c5a18`
- 协议提交：`549b3a8`（含 3-seed 预注册 gate；后续 `6f91ebd` 预注册 A_inc/A_last 0.3pp 容差）
- 结果根：`/data/hxz/official_repro/r1fullC`
- 协议：CIFAR-100 10×10，ResNet-18，30 epoch/task，batch 256；seed 0/1/2；Official readout 决策；每次 eval 同时保存 raw-gate。
- 其他 T05 配置不变：`GLIA_LEBT_START_TASK=5`，`GLIA_LEBT_LAMBDA_TASK_SCALES=0.339×5,1.0339×5`，LEBT/APG 其余参数沿用 T05。

## 1. 结论先行

**C1、C2 都没有通过 3-seed 晋级 gate；不启动 5-seed 确认，不讨论 200ep。**

- **C1（early D 优先，1.25/0.75；late 1.0/1.0）**：task0 最终 gap 与 C0 **完全相同**（−5.533 vs −5.533，配对 0.00）；但 task4 时 task0 比 C0 高 **+0.63**，3/3 seed 一致。这个早期保护在 task5–9 被完全吃掉：C1 的 task4→final 下降 **10.63**，C0 为 **10.00**。
- **C2（early A 优先，0.75/1.25；late 1.0/1.0）**：task0 最终 gap **−7.40**，比 C0 差 **1.87**；task4 已经低 1.03；Forget 恶化 0.43。early A 主导在早期就伤害旧任务保留。
- **关键机制信号**：candB（early D 优先 + late A 优先，1.25/0.75 → 0.75/1.25）在 task4 有 +0.57 的 task0 优势，final 仍保留 **+0.63**；C1 只有 early D，task4 +0.63 但 final 归零。**early D 建立保护，late A 主导的重分配负责让保护在后续任务中存活；单独 early D 不够，单独 early A 有害。**
- 这不是“再调一个 D/A 比例”的结果，而是支持一个**分阶段 D→A 调度**：早期 D 主导稳定旧坐标，后期 A 主导把旧知识映射到新坐标；两者缺一，早期收益会被后程传输抹掉。

## 2. 3-seed 主表

绝对值均为 Official readout；gap 相对同一个 Official 30ep seed0 基线（`A_inc 45.8971 / A_last 33.12 / Forget 9.5333 / cur9 28.0 / task0 53.8`）。

| Arm | task4 task0 | final task0 | task4→final 下降 | final task0 gap | A_inc gap | A_last gap | Forget Δ | cur9 gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C0 | 58.27 | 48.27 | 10.00 | −5.53 | +3.35 | +2.88 | +3.79 | 1.87 |
| C1 | **58.90** | 48.27 | 10.63 | −5.53 | +3.26 | +2.76 | +3.57 | 1.63 |
| C2 | 57.23 | 46.40 | 10.83 | −7.40 | +3.44 | +2.86 | +4.22 | 2.43 |
| candB（参照） | 58.83 | 48.90 | 9.93 | −4.90 | +3.33 | +2.95 | +3.16 | 1.33 |

`candB` 是上一轮 30ep/3-seed 的方向性信号，不是本轮 C0/C1/C2 三臂之一；放在这里只用于解释 early/late 交互。

**逐 seed final task0 gap：**

| seed | C0 | C1 | C2 |
|---:|---:|---:|---:|
| 0 | −5.80 | −5.80 | −7.50 |
| 1 | −4.80 | −4.90 | −7.20 |
| 2 | −6.00 | −5.90 | −7.50 |
| mean | −5.53 | −5.53 | −7.40 |

C1 的 task4 优势为 +0.6 / +0.5 / +0.8（3/3 正），但 final 差值为 0.0 / −0.1 / +0.1，均值 0.0。

## 3. Gate 判定

预注册 gate：task0 配对改善 3/3 方向一致且均值 ≥ +1.0pp；Forget 不恶化；A_inc/A_last 下降不超过 0.3pp；cur9 损失不超过 0.5pp；Official readout 成立。

| Arm | task0 配对均值 | 3/3 方向 | Forget | A_inc | A_last | cur9 | Gate |
|---|---:|---|---:|---:|---:|---:|---|
| C1 | 0.00 | 否（0/−0.1/+0.1） | −0.22（略好） | −0.09 | −0.12 | −0.23 | **失败：task0 未达 +1** |
| C2 | −1.87 | 否（3/3 更差） | +0.43（更差） | +0.09 | −0.02 | +0.57 | **失败：task0/Forget** |

C1 的 A_inc/A_last 下降都在 0.3pp 容差内，Forget 略好，cur9 损失 0.23pp；唯一硬失败是 task0 没有最终改善。C2 是明确的负结果。

## 4. 机制解读

1. **early D 不是无效，而是“暂时有效”**：C1 在 task4 的 task0 比 C0 高 0.63，说明 D 路优先确实在早期把新表征拉回旧坐标，保护了 task0 的即时可用性。
2. **没有 late A，早期收益会被后程抹掉**：C1 的 task4→final 下降 10.63，比 C0 的 10.00 更大；+0.63 的早期优势在 task5–9 全部损失。early D 建立了保护，但没有负责“让旧知识在新坐标中继续可用”的后期机制。
3. **late A 主导的重分配让早期收益存活**：candB 的 early D 优势与 C1 接近（task4 +0.57），但 late A 主导把 task4→final 下降压到 9.93，final 保留 +0.63。**early D 与 late A 是互补的，不是对称可互换的。**
4. **early A 主导有害**：C2 在 task4 就低 1.03，final 低 1.87，Forget 恶化 0.43；它把旧→新映射放得太早，旧坐标尚未稳定，反而破坏保留。A 路应主要在 late 阶段承担“旧知识在新坐标中的可用性”。

因此，当前最可检验的机制假设不是“D/A 比例”，而是 **phase-ordered D→A schedule**：early D-dominant 建立旧坐标保护，late A-dominant 维持旧知识在新坐标中的可用性。C1 与 candB 的差异正好构成这个假设的因果对照。

## 5. 资源与重复审计

- 3-seed 结果全部来自唯一结果根：C0=`C0_s0` + 同代码 `t05_s1/t05_s2`；C1=`C1_s0/s1/s2`；C2=`C2_s0/s1/s2`。每个根只有一个父进程，无重复启动。
- 按 8 卡指令曾并行启动 seeds3/4 作为 5-seed 稳健性数据；3-seed gate 失败后已全部停止，移入 `r1fullC/_aborted_5seed/`，**不纳入结果、不改变 gate**。没有用它们追溯晋级。
- C0 seed1/2 复用 `stageB_validate/t05_s1/s2`，与 C0_s0 同一 `bicyc_lebt_sha256=2cd50c75…`；C0_s0 的指标与 Stage A T05 seed0 逐位一致（`task0 −5.8`，`A_inc 49.0787` 等），说明复用基线可比。
- 全部 30ep run 均保存 55/55 点 `dual_readout/DIAG30_T05_s*.jsonl` 与 `metrics/trial_score.json`；Official readout 决策，raw-gate 仅记录。
- GPU7 上原有 1.3GB 旧作业未触碰；其余 GPU 已空闲。

## 6. 产物

- 3-seed 汇总：`/data/hxz/official_repro/r1fullC/metrics/seed_summary_3seed.json`
- C0：`r1fullC/C0_s0`、`stageB_validate/t05_s1`、`t05_s2`
- C1：`r1fullC/C1_s0/s1/s2`
- C2：`r1fullC/C2_s0/s1/s2`
- 协议：`/data/hxz/official_repro/BiCyc_stageB_trials/research/R1FULL_C/PROTOCOL.md`，commit `549b3a8`（代码 SHA `fad8330`）
- 本回执：同目录 `R1FULL_C_3SEED.md`

## 7. 对 Brain 的建议

1. **接受 C1/C2 的负结果**：early D 单独只能带来 task4 的暂时保护，不能改善 final task0；early A 单独有害。不要再扫 early D/A 比例。
2. **把 candB 重新定义为“phase-ordered D→A”机制候选，而不是一个比例候选**：early D=1.25/A=0.75，late D=0.75/A=1.25；其 +0.63 task0、−0.64 Forget 目前仍是小效应，不能晋级 200ep。
3. **下一步只做一个 2×2 缺格对照**：late-A-only（early 1.0/1.0，late 0.75/1.25）3 seeds，用来确认“early D 收益必须由 late A 保留”，而不是 late A 单独有效。历史 seed0 的 late-A-only 约 task0 −6.0，但需要 3 seeds 才能作为因果证据。
4. 若该缺格也支持交互，再对 phase-ordered 方案做 30ep/5-seed 确认；仍不启动 200ep。

## 8. 限制

- 30ep，不是 full-budget 结论；3 seeds 只能给方向与方差。
- C1 的 task4 优势 0.63 很小，且 final 归零；不能把“task4 改善”当作保留改善。
- candB 是上一轮数据，与本轮 C1/C2 不是同一批同时运行；但同一代码、同一协议、同一 Official 基线，可作为交互假设的参照，不作为正式对照。
- `cur9` 的种子方差较大（C0 SD 1.12），C1/C2 的 cur9 差异不宜过度解读。
