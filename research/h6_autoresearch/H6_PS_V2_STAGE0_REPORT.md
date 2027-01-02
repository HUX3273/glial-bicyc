# H6-PS v2 Stage 0 — CPU 实现与认证报告（交 Brain 复核，未授权 GPU）

**实现分支**：`executor/h6-ps-v2` @ `800065b1d3eec4995339fe8592461b12ab633ed8`（从 v1 `7abd37fb` 新建独立分支；v1 与证据分支均未改动）
**任务书**：Brain `brain/h6-ps-v2-official-readout` @ `c2424d72`（`H6_PS_V2_OFFICIAL_READOUT_DECISION.md` / `H6_PS_V2_EXECUTOR_TASKBOOK.md`）
**授权边界**：仅 CPU/代码实现与测试；**未启动任何 GPU 实验、未创建候选编号、未修改 LEBT onset / 门控系数 / 官方 runner**。

---

## 1. Preflight 表

| 项目 | 实测结果 |
|---|---|
| 实现基 commit | `7abd37fb5190d37f94e7a46c973bf97327767dd1`（v1），工作树干净 |
| 26 项 identity pins | 26/26 相对基 commit 逐字节未变 |
| source manifest | 55 文件 `c067889742ad477aece95f35d760c10538f77a1685fa2f58e83edde6a05f2274` |
| `FROZEN_H6_EFF` hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`（未变） |
| MRO | `bicyc_lebt_apg.Appr → bicyc_lebt.Appr → bicyc_apg.Appr → bicyc.Appr` |
| `patch_eval_official()` 两条分支 | `lebt_active=True` 走 `super(lebt_mod.Appr,self).eval` 直达 `bicyc.Appr.eval`；`False` 走 `bicyc_lebt.Appr.eval:881` 早退到 `bicyc.Appr.eval`；两者均到达 v2 注入点 |
| 目标分类器 | `--classifier bayes`（`GLIA_EVAL_PRIMARY=official`），非 `linear` |
| `H6_PS` 配置 | `use_plasticity_sidecar=True`，TTFC=False（单视图官方距离），其余 H6 operator 开关保持默认 |
| 持久化 | `GLIA_FSCCL61_RUN_DIR/h6_ps/`，schema_version=2，拒绝 v1 schema |
| 实时 Controller（preflight 时刻） | PID 8720 `RUNNING / IMPLEMENTING_CANDIDATE`（C145），`gate_policy=v4_dual_channel`，服务器 GPU 全空闲；本轮不占 GPU |

---

## 2. 实现要点

1. **`src/approach/bicyc.py::Appr.eval`**：官方 Bayes 距离 `dist` 计算后、两个预测前新增**独立守卫分支**；`_h6ps_bank_v2` 存在时 `ell_fused = -dist + delta`，`tag_preds/taw_preds` 均来自同一 `ell_fused`；无 bank 时原 `argmin(dist)` 代码逐位不变，无任何新浮点运算触碰 legacy 张量。
2. **`src/approach/bicyc_lebt.py`**：移除 v1 对 `_evaluate_raw_gate` 的全部注入（恢复官方路径纯净）。
3. **`src/approach/bicyc_lebt_apg.py`**：仅在 `use_plasticity_sidecar` 时构造 `_h6ps_bank_v2`（`is_normalization=self.is_normalization`），默认关闭不分配任何 SidecarBank；`post_train_process` 训练并冻结当前任务 Sidecar，随后调用 `recalibrate_official` 与 `save`（schema 2）。
4. **`src/approach/h6_plasticity_sidecar.py`**：
   - `official_distance()` 与 `bicyc.Appr.eval` 算术逐位一致（含 `is_normalization`，无 clamp、无 Ca）；
   - `recalibrate_official()`：本地确定性生成器在原始特征空间采样 → 官方距离 → pooled `alpha=Q99(u_null)`、**逐拥有类** `gamma_{t,c}=Q50(u_owned_c)`、官方 logits 的 `A_t=median_z[Q90_c-Q10_c]`；`gamma_{t,c}≤alpha+ε` 只关闭该类，不再整模块关闭；
   - `residual_official(images, dist_official, seen_classes)`：**无 task index / task-ID 参数**，遍历全部已存 Sidecar，仅写各自拥有列，`delta=0.5*A_t*g_{t,c}*r_{t,c}`；
   - 协方差遥测（eig min/max、条件数、有效秩、finite/SPD）与 non-finite/non-SPD/Cholesky 失败时 fail-closed；无条件数阈值、无协方差正则化改动；
   - schema_version=2，load 拒绝 v1 manifest/checkpoint。

---

## 3. Stage 0 测试结果（27/27 OK，全量 230 tests `NO_NEW_FAILURES`）

13 组强制测试全部通过（详见 `tests/test_h6_ps_v2.py` 与迁移后的 `tests/test_h6_plasticity_sidecar.py`、`tests/test_h6_ps_integration.py`）：

| # | 测试组 | 结果 |
|---|---|---|
| 1 | 官方 runner `patch_eval_official()` 两分支可达性与每 batch 恰好一次 bank 调用 | PASS |
| 2 | flag-off 逐位一致（矩阵/张量相等，无 bank 分配/文件） | PASS |
| 3 | `official_distance` 对归一化/非归一化与官方 eval 逐位相等 | PASS |
| 4 | 融合位置：官方距离后、双预测前；同一 fused logits；返回三元组不变 | PASS |
| 5 | 无 task-ID；所有 Sidecar 运行；仅拥有列非零 | PASS |
| 6 | 类别级门控：同一 Sidecar 内一类 fail-closed 另一类仍开放（toy：alpha=10, gamma_0=20, gamma_1=5 → delta[:,0]>0, delta[:,1]=0） | PASS |
| 7 | 官方几何校准：alpha / gamma_by_class / A_t 确定性复现、不改全局 RNG、协方差 SPD 遥测 | PASS |
| 8 | 官方分数尺度 A_t 与 NaN/非 SPD fail-closed（A=0, valid=False, delta=0） | PASS |
| 9 | 冻结与无回放：旧 Sidecar 权重/buffers/prototypes/margin calibration 跨边界不变，仅 gate/scale 元数据更新 | PASS |
| 10 | 持久化往返、checksum、schema v2；v1 manifest 被拒绝 | PASS |
| 11 | 配置/身份隔离：仅 H6_PS 开启；FROZEN_H6_EFF 与 identity pins 不变 | PASS |
| 12 | 确定性/RNG：固定种子复现校准，全局训练 RNG 不受扰动 | PASS |
| 13 | 资源预算：245,056 params/sidecar ≤ 400k；P3 总 4,901,120 ≤ 8M；0.57278 GFLOPs/img ≤ 0.6；λ=0.5 | PASS |

**资源画像（CPU 解析）**：`params/sidecar=245056`，`P3_total=4901120`，`GFLOPs/img/sidecar=0.02864`，`P3_total=0.57278`，checkpoint 约 0.98 MB/Sidecar。

---

## 4. 停止边界

Stage 0 已通过 CPU 全部认证，按任务书 §5/§6 **不启动 GPU、不进入 10ep、不创建候选编号**；等待 Brain 复核报告并明确释放 GPU 后，才进行 v2 10ep P0/P3 seed0 官方 runner 筛选（配对 seed 匹配官方 B0）。
