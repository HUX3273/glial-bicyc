# FSCCL-61 流水线审计

## 结论

`pipeline_fsccl60.py` 不能直接复用于 FSCCL-61。它包含 relaxed fallback、错误的 30ep 基线来源，以及会删除历史 run 的 `run_stage()`。

## 必须修复

### 1. 删除 relaxed fallback

当前：

```python
keep = [x[1] for x in rows if x[2]][:6]
if not keep:
    keep = [x[1] for x in sorted(...)[:2]]   # relaxed
```

FSCCL-61：

```python
keep = [x[1] for x in rows if x[2]]
if not keep:
    keep = []          # legitimate empty queue
```

30ep 同理，不允许 `worst >= -0.30` 的 fallback。

### 2. 30ep 基线

不得读取 `runs_fsccl40/30ep/summary.json`（原始 H6，约 35.11）。
必须读取：

```text
runs_fsccl60/pipeline/30ep_h6_control/h6_eff_summary.json
```

基线值：

- A_last `34.5033`；
- A_inc `43.2467`；
- Forget `8.7433`。

### 3. 单位

所有指标统一为百分数，只允许在读取处做一次转换。选择器单元测试必须覆盖：

- fraction 输入；
- percent 输入；
- 临界值；
- 缺失值；
- NaN；
- 负值；
- 全部候选失败；
- 多个候选同时通过。

### 4. 30ep 判定

必须同时实现：

- 任务级 final 均值不低于 H6_eff 超过 0.50pp 的检查；
- task-end acquisition 不低于 H6_eff 超过 0.75pp 的检查；
- 单 seed 不得支撑总体差异；
- t2/t7/t5 至少一个有有意义改善；
- 状态条件化增量，而非固定动作偏移；
- 与 State-shuffled 对照的差异。

### 5. 不可变 run

`run_stage()` 不得对已存在的 `run_dir` 执行 `shutil.rmtree`。FSCCL-61 使用：

```text
<arm>/s<seed>/<run_id>/
```

`run_id` 由 commit、config_hash、timestamp 组成；存在即拒绝启动。

## 当前状态

- FSCCL-61 选择器：未实现；
- FSCCL-61 单元测试：未实现；
- FSCCL-61 10ep 队列：未启动；
- 20 个机制：未实现。
