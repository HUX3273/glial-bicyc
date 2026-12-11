# H6-TEMA v1 执行中止与失败分析

## 0. 结论

H6-TEMA v1 的 24-run 30ep 矩阵**没有完成**，已按任务书的 fail-closed 停止条件中止。

- 12/12 个同 commit H6 控制 run 全部 `COMPLETED`。
- 候选只完成了 P0/P1/P2 的 seed 0；这三项都出现**灾难性遗忘**，不是“小幅牺牲准确率”。
- P3 seed 0 在 task 12 的 `adapt_distributions` 中因协方差非正定崩溃，`run_record.json` 为 `FAILED`。
- 编排器在 `candidate seed 0` 波次失败后立即停止，没有启动后续 seed，也没有启动任何 200ep、autoresearch 或参数搜索。

**裁决：TEMA 当前实现不能继续跑剩余 seed；它不是可晋级的候选。** 失败原因不是 APG 起点、蒸馏强度或投影容量，而是 TEMA 改变了 `old_model` 后破坏了 `adapt_distributions` 的特征空间不变量。详见第 3 节。

## 1. 执行时间线

| 时间（UTC） | 事件 |
|---|---|
| 2026-12-11T11:39:24Z | 24-run 矩阵启动 |
| 2026-12-11T12:15Z 左右 | control seed 0 完成，进入 seed 1 |
| 2026-12-11T12:48Z 左右 | control seed 2 启动 |
| 2026-12-11T13:22Z 左右 | 12/12 H6 控制完成；candidate seed 0 启动 |
| 2026-12-11T13:45:41Z | candidate P3 s0 在 task 12 崩溃，`rc=1` |
| 2026-12-11T13:45Z 后 | 编排器记录 `stage wave failed: candidate seed 0` 并停止 |

正式 root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tema_v1_20261211`

## 2. 已产生的真实结果

### 2.1 seed 0 三指标（单位：pp）

| 协议 | 方法 | \(A_{last}\) | \(A_{inc}\) | paper \(F_{last}\) |
|---|---|---:|---:|---:|
| P0 | H6 控制 | 36.20 | 46.00 | 9.80 |
| P0 | H6-TEMA | **6.76** | **65.40** | **58.64** |
| P0 | 官方 B0（匹配） | 33.12 | 41.64 | 8.52 |
| P1 | H6 控制 | 35.04 | 45.52 | 10.48 |
| P1 | H6-TEMA | **8.07** | **65.66** | **57.59** |
| P1 | 官方 B0（匹配） | 31.81 | 41.49 | 9.68 |
| P2 | H6 控制 | 32.77 | 44.01 | 11.24 |
| P2 | H6-TEMA | **7.64** | **64.65** | **57.01** |
| P2 | 官方 B0（匹配） | 29.69 | 40.60 | 10.91 |
| P3 | H6 控制 | 22.79 | 35.76 | 12.97 |
| P3 | H6-TEMA | **FAILED** | — | — |
| P3 | 官方 B0（匹配） | 19.09 | 30.04 | 10.95 |

这不是“遗忘略差、准确率略低”。P0/P1/P2 的候选最终只保留最后一个任务，旧任务全部归零。例如 P0 候选的最终行是：

`[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 3.5, 64.1]`

十类旧任务中前八个任务全部 0.0%，只有最后两个任务还有少量残留。对应的 \(A_{last}\) 约为随机水平，\(F_{last}\) 约为 57–59 pp。

### 2.2 机制确实生效，不是“没启用”

P0/P1/P2 已完成候选的 `teacher_ema_runtime` 均通过：

- `h6_teacher_ema_enabled=true`
- T10 记录 9 次教师更新，task 0 只在 task 1 初始化一次
- 最终 task 0 权重 = `0.3678794412`（\(e^{-1}\)）
- `updated_once_per_incremental_task=true`
- `passed=true`

因此，失败不是开关没生效，也不是更新次数不对；是 TEMA 的数学作用方式与 H6 的 adapter/prototype 机制不兼容。

### 2.3 P3 的崩溃点

P3 candidate s0 在 task 12 完成 backbone 训练后、进入 `adapt_distributions` 时崩溃：

```text
torch._C._LinAlgError: torch.linalg_cholesky:
The factorization could not be completed because the input is not positive-definite
(the leading minor of order 55 is not positive-definite).
```

调用链：

```text
FSCCL76/run_protocol.py:1049
  -> src/main_incremental.py:285
  -> src/approach/bicyc.py:354  (adapt_distributions)
  -> src/approach/bicyc_lebt_apg.py:890
  -> src/approach/bicyc_lebt.py:469
  -> src/approach/bicyc_lebt.py:920  (_safe_mvn(old_means[c], old_covs[c]))
  -> src/approach/bicyc.py:753
  -> src/approach/bicyc.py:750
```

失败 run 已保留 `failure.json`、`run_record.json`、`diag/`、`audit/`、`class_order.json`、`data_identity.json` 和原始日志。该协方差非正定不是独立数值噪声，而是第 3 节特征空间错配的下游症状。

## 3. 根因：`old_model` 同时承担了两个互不兼容的角色

官方 BiCyC 的 `adapt_distributions` 使用 `self.old_model(images)` 作为 adapter 的旧特征来源（`src/approach/bicyc.py:626`；LEBT 路径为 `bicyc_lebt.py:812`）。同时，`self.means` / `self.covs` 保存的是**上一任务学生模型**特征空间中的原型：

- `train_loop` 在每个任务开始时执行 `self.old_model = copy.deepcopy(self.model).eval()`（`bicyc.py:346`）。
- `_adapt_routed` 在 adapter 训练前读取 `old_means = self.means.clone()`、`old_covs = self.covs.clone()`（`bicyc_lebt.py:754-755`）。
- 官方路径下 `old_model` 恰好就是上一任务学生，因此 `old_means/old_covs` 与 adapter 输入空间严格一致。

TEMA 把 `self.old_model` 替换成跨任务 EMA 历史教师（`bicyc_lebt_apg.py:546-550`）。于是从 task 2 开始：

\[
\text{adapter source space}=\mathcal{F}(\bar\theta_t),\qquad
\text{prototype space}=\mathcal{F}(\theta_{t-1}),
\]

两者不再是同一个特征空间。adapter 被训练去把历史教师的特征映射到当前学生，但随后被要求用它去搬运上一任务学生空间中的旧高斯原型；坐标系错位，旧类原型被系统性破坏，最终分类器只认最后一个任务。

这解释了为什么 task 1 还没有完全崩溃：task 1 的教师就是 task 0 模型，和上一任务学生一致；从 task 2 开始发生错配。P0 矩阵中 task 1 的旧类还有 77.3%，task 2 的 task 0/1 掉到 47.6/10.6，task 3 进一步掉到 6.5/0.5/12.7，正是这个机制的时间指纹。

**因此，TEMA 的真实作用范围不是“只影响 KD”，而是同时破坏了 adapter 的旧特征坐标。** 任务书里已经标注 `adapt_distributions` 也使用 `old_model`，但本轮结果表明这不是可忽略的混杂因素，而是决定性的不变量违反。

## 4. 停止决定与保留证据

按任务书停止条件，以下动作已经停止：

- 不启动 candidate seed 1/2；
- 不启动 P3 candidate 重跑；
- 不启动 200ep、autoresearch、参数搜索或其他数据集；
- 不把 P0/P1/P2 的 seed 0 结果包装成 3-seed 结论；
- 不使用未完成的候选结果与 B0 做“三指标同时改善”的裁决。

保留证据：

- 正式 root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_tema_v1_20261211`
- 控制 run：12 个，全部 `COMPLETED`
- 候选 run：P0/P1/P2 s0 三个 `COMPLETED`；P3 s0 一个 `FAILED`
- P3 失败证据：`P3_H6-TEMA_T20_s0_e771d97a7b8b_16ed8b2a08fe_H6-TEMA-v1-candidate/failure.json`
- 编排器状态：`_orchestrator_status.json` 中 `stage=candidate`、`seed=0`、`done=false`、`fails=[]`（外层 shell 记录了 `stage wave failed`；该文件不是性能结果）
- 日志：`_logs/control_*.log`、`_logs/candidate_*.log`
- 官方 `src/approach/bicyc.py` 未修改；TEMA 实现 HEAD 仍为 `e771d97a7b8baea7a9fd1616e3984e5af2129ce1`

## 5. 建议的下一步（需 Brain 授权，未执行）

不应继续把 TEMA 作为“改 old_model 即可”的候选。若还要检验“历史教师”假设，需要把两个角色拆开：

1. 保留 `self.old_model` 作为**上一任务学生**，专供 `adapt_distributions` 和已有原型空间使用；
2. 新增独立的 `self.kd_teacher`（历史 EMA），只在 `distill_bidirectional` 中替代 `old_model` 生成 KD 旧特征目标；
3. `kd_teacher` 的 EMA 不参与 adapter 的旧特征坐标，也不改变 `self.means/self.covs` 的空间；
4. 重新做 4 项单测、8 个 dry-run，并先跑 P0/P1 的 seed 0 小矩阵，确认不再出现“最后任务之外全零”的灾难性遗忘，再申请完整 24-run。

这不是在 TEMA 上再叠一个模块，而是修正 TEMA 与 H6 现有 adapter 的最小接口错误。是否按这个方向改写，需要 Brain 明确授权；当前没有启动任何新训练。

## 6. 一句话裁决

**H6-TEMA v1 在 seed 0 就暴露了结构性错误：它把历史教师放进了 `old_model`，同时破坏了 adapter 所依赖的上一任务学生特征空间，导致旧类原型整体失效；P3 的 Cholesky 崩溃只是同一问题的数值表现。矩阵已按 fail-closed 停止，不能把这三条 seed 0 结果当作 TEMA 的最终性能结论，也不能继续跑剩余 seed。**
