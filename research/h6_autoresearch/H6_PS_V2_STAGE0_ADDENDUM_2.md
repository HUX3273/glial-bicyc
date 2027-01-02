# H6-PS v2 Stage 0 — Brain Review 2 剩余项独立增补报告（Addendum 2）

**本报告仅回应 `H6_PS_V2_STAGE0_BRAIN_REVIEW_2.md` 中未关闭的三项问题**：
独立 `sampler.generator`、持久 worker（persistent workers）RNG、下一任务实际数据顺序对照测试。
**不重复提交** `H6_PS_V2_STAGE0_REPORT.md` 与 `H6_PS_V2_STAGE0_ADDENDUM.md`；修正 A（采样协方差与官方精度矩阵分离）维持上轮"通过"裁决，本次未改动。

- **新代码提交**：`executor/h6-ps-v2 @ 4e84376bc92299d3d3a25f0c9ff8ac92512eb5d4`
  （父提交 `72902baa0152ff803d2b475f252127e8c53c0f0f`，即上一轮送审版本）
- **改动文件**：`src/approach/h6_plasticity_sidecar.py`、`tests/test_h6_ps_v2.py`
- **授权边界**：仅 CPU 修复与验证；**未启动 GPU、未创建候选编号**，Stage 0 仍待 Brain 签署。

---

## 1. 三个未关闭问题的根因与修复

| Review 2 问题 | 原实现缺口 | 新提交修复 |
|---|---|---|
| 独立 `sampler.generator` 不受影响 | `_loader_rng_guard` 只快照 `loader.generator` 与 `dataset.generator`；当 `DataLoader` 接收预构建 `RandomSampler(generator=g)` 时 `loader.generator is None`，`sampler.generator` 被漏掉；嵌套 `batch_sampler.sampler.generator` 同样漏掉 | `_loader_rng_objects()`（`:101`）沿 `generator / sampler / batch_sampler / dataset / data_source` 属性递归枚举所有显式 `torch.Generator`（visited 集防环）；`_loader_rng_guard()`（`:139`）统一快照/逐字节恢复 |
| 持久 worker RNG 不受影响 | `_train_task_body` 直接迭代共享的 `trn_loader` / `val_loader`；在 `num_workers>0, persistent_workers=True` 下，额外迭代会推进 worker 进程内局部 RNG（影响下一任务的数据增广/随机抽样），父进程 RNG 恢复无法撤销 | `_make_isolated_loader()`（`:149`）为 Sidecar 构建**私有单进程 loader**（`num_workers=0, persistent_workers=False`），仅**复制**共享 sampler generator 的当前状态（绝不推进）并显式设置私有 `RandomSampler`；`TaskSidecar.train_task()`（`:348`）只迭代私有 loader，**共享 loader 及其持久 worker 进程完全不被迭代/创建/推进** |
| 下一任务实际数据顺序对照测试 | 原 32 项测试未构造 `persistent_workers=True` + 独立 `sampler.generator` 的真实 loader 做 OFF/ON 对照 | 新增测试 20：真实 `DataLoader(num_workers=2, persistent_workers=True, sampler=RandomSampler(generator=g))` 连续两个 task epoch，对比 H6-PS OFF 与 ON 的下一任务实际 batch 索引序列、worker 局部 RNG 抽样值与 `sampler.generator` 状态逐位一致，并附"朴素迭代共享 loader"的可证伪对照 |

### 1.1 `_make_isolated_loader` 关键行为

- 同数据集、同 `batch_size`（含 `batch_sampler` 时从 `batch_sampler.batch_size` 推导）、同 `drop_last`、同 `collate_fn`、同 `pin_memory`；
- 顺序语义：`SequentialSampler` 保持顺序；`RandomSampler` 用私有 generator（状态从共享 `sampler.generator` **复制**，或由 per-task seed 派生）复现当前顺序；未知自定义 sampler 不被迭代/消费，Sidecar 使用自身确定性私有顺序；
- 整个 `train_task` 仍包裹在 `isolated_rng_state(seed)` + `_loader_rng_guard((trn_loader, val_loader))` 内（`:357`），因此主进程 Python/NumPy/CPU torch/CUDA RNG 与全部显式 generator 仍逐字节恢复；
- `train_meta` 新增审计字段 `isolated_loaders=True`、`shared_loaders_iterated=0`（`:404`）。

## 2. 第二轮复核新增测试与实测结果

在 Linux 生产环境（`/home/hxz/miniconda3/envs/jittor_env/bin/python`，torch 1.12.1，Python 3.10.20）对**提交 `4e84376bc` 的精确补丁树**执行：

| 测试 | 验证内容 | 结果 |
|---|---|---|
| 19 `test_19_independent_sampler_generator_isolation` | `DataLoader(sampler=RandomSampler(ds, generator=g_samp))`（`loader.generator is None`）与 `BatchSampler(RandomSampler(ds, generator=g_nested))` 两种独立 sampler generator；Sidecar 训练前后 Python/NumPy/CPU torch RNG、`g_samp`、`g_nested` 状态逐字节一致；`_loader_rng_objects` 枚举数=2；`train_meta` 审计字段为真 | PASS |
| 20 `test_20_persistent_workers_and_next_task_order_identical` | 真实 `num_workers=2, persistent_workers=True` + 独立 `sampler.generator`：task0 epoch →（H6-PS ON 执行 Sidecar 训练 / OFF 跳过）→ task1（下一任务）epoch；OFF 与 ON 的 t0/t1 实际 batch 索引序列、每样本 worker-local RNG 抽样值、`sampler.generator` 最终状态**逐位相等**；非平凡性：`t0 != t1`（worker RNG 确实随任务推进）；**可证伪对照**：若在中间朴素迭代共享 loader（`extra_shared_iter=True`），`t1` 与 `sampler.generator` 状态均发生改变（断言 `!=` 通过） | PASS |
| 21 `test_21_combined_explicit_generator_guard` | 同一 loader 同时挂载 `loader.generator`、独立 `sampler.generator`、`dataset.generator` 三个不同 generator；2 epoch 训练后三者与 Python/CPU torch RNG 全部逐字节恢复 | PASS |

**新增测试逐字输出**：

```
test_19_independent_sampler_generator_isolation (tests.test_h6_ps_v2.TestH6PSV2) ... ok
test_20_persistent_workers_and_next_task_order_identical (tests.test_h6_ps_v2.TestH6PSV2) ... ok
test_21_combined_explicit_generator_guard (tests.test_h6_ps_v2.TestH6PSV2) ... ok
----------------------------------------------------------------------
Ran 3 tests in 1.364s

OK
```

## 3. 回归与不变量核验（提交 `4e84376bc`）

| 项目 | 结果 |
|---|---|
| `tests/test_h6_ps_v2.py` | **21/21 PASS**（原 18 项 + 新增 19–21；原 18 项全部复跑通过） |
| `tests/test_h6_ps_integration.py` | **4/4 PASS** |
| 全量测试（`discover tests test_*.py`） | **234 tests**，相对基线 `72902baa`（231 tests）**NO_NEW_FAILURES**：基线 14 failures + 2 errors 的测试名集合与新版完全一致，新增 3 项全部通过 |
| 26 项 identity pins | 26/26 与基线逐字节一致（CRLF→LF 规范化） |
| source manifest（`src` + `fsccl74` + `fsccl61/pipeline`） | 55 文件，`c491c1b5c486dc145182d6cbfcace8a529b86bbc127920f9e4fd61a106b83a91` |
| `FROZEN_H6_EFF` / 资源预算 / λ=0.5 | 未改动（仍为 `2d93f81d…`；245,056 params/sidecar；λ=0.5） |
| flag-off 逐位一致 / 官方距离逐位一致 | 原测试 02 / 03 复跑 PASS |
| GPU / 候选编号 | 未启动、未创建 |

## 4. 状态

- 修正 A：维持通过（本次无改动）。
- 修正 B：本次提交补齐独立 `sampler.generator`、持久 worker RNG 与下一任务实际顺序对照三项证据，**待 Brain 基于新 commit `4e84376bc` 复核**。
- Stage 0：**未签署**；GPU：**未授权**；候选编号：**未创建**。
- 相关 GitHub 位置：
  - 代码：`executor/h6-ps-v2 @ 4e84376bc92299d3d3a25f0c9ff8ac92512eb5d4`
  - 本报告：`evidence/H6-PS-V2-STAGE0-ADDENDUM-2` 分支下 `research/h6_autoresearch/H6_PS_V2_STAGE0_ADDENDUM_2.md`
