# H6-PS v2 Stage 0 — Brain Review 修订增补报告（Addendum）

**历史记录保留**：原 `H6_PS_V2_STAGE0_REPORT.md`（对应 `executor/h6-ps-v2 @ 800065b1`）作为历史证据保留，不改写。
**Brain 复核**：`H6_PS_V2_STAGE0_BRAIN_REVIEW.md`（`brain/h6-ps-v2-official-readout @ 5dc37bdd`，条件性拒绝 A/B 两项）。
**修订提交**：`executor/h6-ps-v2 @ 72902baa0152ff803d2b475f252127e8c53c0f0f`（在原 v2 分支上新增修正提交，未修改 v1、证据分支、官方 runner、LEBT onset、H6 协方差估计或 0.5 系数）。
**授权状态**：仅 CPU 修复与重新认证；**未启动 GPU、未创建候选编号**。

---

## 1. 修正 A — Gaussian 采样协方差与官方精度矩阵分离

`src/approach/h6_plasticity_sidecar.py::SidecarBank.recalibrate_official`：
- `:436` `precision = covs_inverted.detach().float().cpu()`（仅用于官方距离评分）；
- `:439` `sample_covs = None if covs is None else covs.detach().float().cpu()[:n]`（仅用于合成采样，来源为传入的 `self.covs`，非 `covs_raw`）；
- `:457–463` `covs is None` 时**直接 fail-closed**（`valid=False, A=0, reason="missing_sample_covs_fail_closed"`），绝不退回 precision；
- `:487` `zs = _safe_sample_gaussian(mu[j], sample_covs[j], N_DRAWS_PER_CLASS, gen)`，随后 `official_distance(zs, mu, precision, self.is_normalization)`；
- 采样-only 数值稳定：Cholesky 加 `1e-6 I` jitter（`:72`），不改动部署的 H6 协方差或精度。

## 2. 修正 B — Sidecar 完整生命周期 RNG 隔离

`src/approach/h6_plasticity_sidecar.py`：
- `:61 isolated_rng_state(seed)`：快照并恢复 Python `random`、NumPy `MT19937`、CPU torch 与全部 CUDA 设备 RNG 状态；仅在作用域内用 per-task seed 设定确定性随机流，**不是全局 `manual_seed` 捷径**；
- `:102 _loader_rng_guard(loaders)`：快照/恢复 `trn_loader` 与 `val_loader`（及其 dataset）自有的 `torch.Generator` 状态，防止 H6 共享 loader 采样顺序被推进；
- `:250 TaskSidecar.__init__(seed=...)`：编码 `TinySidecarCNN` 构造在隔离上下文中；
- `:263–271 train_task()`：以 `with isolated_rng_state(seed), _loader_rng_guard(...)` 包裹完整训练、原型提取与 margin 校准（`_train_task_body`）；
- `src/approach/bicyc_lebt_apg.py:469`：`sc = TaskSidecar(seed=seed)`，使用实际 per-task seed。

## 3. 新增/修订测试证据（32/32 OK；全量 235 tests `NO_NEW_FAILURES`）

| 新增组 | 内容 | 结果 |
|---|---|---|
| 14 | 非各向异性对角 SPD `diag([0.1,0.5,2.0,4.0,...])` + 逆精度：20,000 样本经验协方差相对误差 `<0.05` 对 `covs`，`>0.5` 对 `precision`；alpha/gamma/A 确定性 | PASS |
| 15 | 满 SPD 非对角协方差：经验协方差匹配 `covs` 而非 `precision` | PASS |
| 16 | 缺失 `covs` fail-closed：`valid=False, A=0, reason=missing_sample_covs_fail_closed`，残差全零 | PASS |
| 17 | 回归断言：spy `_safe_sample_gaussian` 捕获的协方差逐元素等于 `covs[0]`；`official_distance` 捕获的精度逐元素等于 `covs_inverted` | PASS |
| 18 | 完整生命周期 RNG：构造+训练+原型+margin 校准+官方校准前后 Python/NumPy/CPU torch/CUDA RNG 与 loader generator 逐字节一致；同 seed 同模型、异 seed 异初始化；H6 下一任务 RNG 抽签与 Sidecar 开/关一致 | PASS |

原有 13 组（含官方 runner 两分支可达、flag-off 逐位一致、官方距离逐位一致、类别级门控、冻结、持久化、身份隔离、资源预算）全部复跑通过；既有 T1–T12 测试已迁移显式传入 `covs`。

## 4. 重新核验清单

| 项目 | 结果 |
|---|---|
| 26 项 identity pins | 26/26 相对基 `7abd37fb` 未变 |
| source manifest | 55 文件 `9658fac21e9400b9d5b28d476012496b24176be8cc62d4c64dbff44e7449198a` |
| `FROZEN_H6_EFF` | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`（未变） |
| flag-off 逐位一致 / 官方距离逐位一致 | PASS（T1 / T3） |
| 资源预算 | 245,056 params/sidecar；P3 4,901,120 ≤ 8M；0.57278 GFLOPs/img ≤ 0.6；λ=0.5 未改 |
| GPU / 候选 | 未启动、未创建 |

提交 Brain 重新复核；仅在 Brain 明确签署 Stage 0 并释放 GPU 后，才进入 v2 10ep P0/P3 seed0 官方 runner 筛选。
