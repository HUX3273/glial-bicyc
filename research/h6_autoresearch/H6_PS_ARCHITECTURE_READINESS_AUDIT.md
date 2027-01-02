# H6-PS Architecture Readiness Audit（Executor 只读工程审计）

**范围**：只读代码/状态审计；未占用 GPU、未修改任何生产代码、未新增候选编号、未提交实验、未选择 Sidecar 架构或融合公式、未对 C142 晋级做裁决。
**审计基线**：`glial-bicyc` 工作树 HEAD `5012e8776c03f3aa3209c85896c6672b0d1bc38e`（Controller 自动科研 C143 分支 `ar/C143-10ep`；H6 主干与 C142 `2c923832515f` 共享同一套冻结机制代码）。符号/接口在 C122–C143 间稳定；行号以本 HEAD 为准。
**核心问题**：能否在不破坏 H6 稳定路径的前提下，增加一条训练时独立、任务结束后冻结、推理时无 task-ID 的新类塑性路径？最小侵入接入点在哪里？

---

## 0. C142 保护与只读归档

- 只读检查：C142 已结束（`status=stage30_failed`、`stage_status=ALGORITHM_GATE_FAILED`），未运行 200ep；Controller 当前 `RUNNING / IMPLEMENTING_CANDIDATE`，C142 为 `pending_postmortem`，C143（`evolve_C143_01_9f49e631`）`agent_waiting`。未修改任何 C142 进程/配置/文件，未启动新实验。
- 已归档（只读拷贝）到 `_h6ps_audit/C142_archive/`：`C142/10ep/` 与 `C142/30ep/` 的 `manifest.json`、`result.json`、`report.md`、`source_manifest.json`、`mechanism_diagnostics/diag_counts.json`、`sync_record.json`，以及 `C142.md`、`validation_C142_30ep.log`、`verify_10ep_C142.log`、`validation_C142/`。
- 状态面板 30ep 裁决摘录（仅作事实记录，Executor 不作晋级判断）：P0 d_A_last +1.340 / d_A_inc +1.198 / F 改善 +2.250、覆盖 8/10；P3 d_A_last +1.960 / d_A_inc +1.483 / F 改善 +3.010、覆盖 11/20（报告表记为 11/16，gate reasons 记 11/20 < 16/20）；`gate_reasons=['P0.d_F_last not > 0 (-2.2500)', 'P3.d_F_last not > 0 (-3.0100)', 'coverage P3 seed0 11/20 < 16/20 (80%)']`。

---

## 1. 真实调用链（实际代码，不是理论架构）

### 1.1 训练-评估主循环
```
fsccl74/run_h6_reset.py:main()                       # 参数/env/身份校验/run_dir
  └─ src/main_incremental.py:main()                  # 任务循环 for t,(ncla) in enumerate(taskcla)
       ├─ LLL_Net.add_head(taskcla[t][1])            # src/networks/network.py:45，每任务加一个多头
       ├─ appr.train(t, trn_loader[t], val_loader[t])# src/approach/incremental_learning.py:53
       │   ├─ pre_train_process()
       │   ├─ train_loop()                           # src/approach/bicyc.py:340
       │   │   ├─ old_model = deepcopy(self.model)   # 冻结旧 backbone
       │   │   ├─ task_offset.append(...)
       │   │   ├─ train_backbone()                   # ★实际实现：src/approach/bicyc_apg.py:815
       │   │   │   ├─ features = self.model(images)  # resnet18, S=64
       │   │   │   ├─ _route_features()              # APG 梯度路由 → features_cls / features_kd
       │   │   │   ├─ criterion(features_cls,targets)# CE head（本地标签）
       │   │   │   └─ distill_bidirectional(..., targets=targets)  # bicyc_lebt.py:573 → _distill_routed:1025
       │   │   ├─ adapt_distributions()              # bicyc_lebt_apg.py:664 → bicyc_lebt.py:640 → _adapt_routed
       │   │   └─ create_distributions()             # bicyc.py:550（两视图池化建新 Gaussian）
       │   └─ post_train_process()                   # bicyc_lebt_apg.py:420（遥测/APG 支持刷新）
       └─ for u in range(t+1):
           ├─ appr.eval(u, tst_loader[u])            # 官方测试矩阵 acc_tag[t,u] 的来源
           └─ logger.log_result(acc_tag, ...)
```

### 1.2 实际推理评分链（关键：EBT/APG 活跃时不是 bicyc.py:eval）
```
bicyc_lebt_apg.Appr.eval(t, loader)   # :325 遥测包装 → super().eval()
  └─ bicyc_lebt.Appr.eval(t, loader)  # :873
       └─ self._evaluate_raw_gate(t, loader)         # ★PRIMARY READOUT: bicyc_lebt.py:1737
            ├─ features = self.model(images)         # S=64，raw（未 L2 归一化）
            ├─ diff = features.unsqueeze(1) - self.means.unsqueeze(0)
            ├─ dist = (diff @ covs_inverted @ diffᵀ).clamp_min(0)   # (B, n_seen≤100)
            ├─ gate = ca_protect_gate(dist, class_ca_states[:n], beta=0.08)
            ├─ logits = -(dist * gate)               # ★唯一 100 类分数张量（越大越好）
            └─ tag_preds = argmax(logits, dim=1)     # TAg，无 task-ID 选择
               taw_preds = argmax(logits[:, offset:offset+classes_in_tasks[t]], dim=1) + offset
       └─ 另调用 super().eval() 仅写入 _official_history（诊断，不影响 acc_tag）
```
`fsccl74/run_h6_reset.py:patch_eval_official()`（:85）会把 `bicyc_lebt.Appr.eval` 临时替换为官方归一化读出（诊断用途）；正式 H6-AR 的 `acc_tag` 由 `_evaluate_raw_gate` 产生。C142 讨论的 L2 归一化读出是 `bicyc.Appr.eval`（:682）与 `h6_c074_ttfc.two_view_dist` / `h6_c101_pvq.pooled_view_dist` 的路径，属于官方读出分支。

---

## 2. 精确定位表

| 项目 | 文件路径 | 类/函数 | 关键行 | 事实 |
|---|---|---|---|---|
| Backbone | `src/approach/models/resnet18.py` | `ResNet.forward` | 37, 81–94 | `bottleneck: Conv2d(512, num_features=64)` + `AdaptiveAvgPool2d(1)` → **特征维度 S=64**（runner `--S 64`，`fsccl74/run_h6_reset.py:418`） |
| 网络包装 | `src/networks/network.py` | `LLL_Net.add_head/forward` | 10–70 | 多头列表 `heads`，每任务加 `nn.Linear(64, ncla)`；`forward` 返回所有头 logits 列表，H6 的 Bayes 读出并不使用这些头 |
| 主类层次 | `src/approach/bicyc_lebt_apg.py` | `Appr(LEBTAppr, APGAppr)` | 59, 62 | MRO：`bicyc_lebt_apg.Appr` → `bicyc_lebt.Appr` → `bicyc_apg.Appr`/`bicyc.Appr`；`train_backbone` 来自 `bicyc_apg.py:815`，`eval` 来自 `bicyc_lebt_apg.py:325` |
| 训练循环 | `src/approach/bicyc_apg.py` | `Appr.train_backbone` | 815–1100 | `features = self.model(images)`；`_route_features`(:385) 输出 `features_cls`/`features_kd`；APG 算子 `self._apg`(:281)；`_apg_emit` 事件日志 |
| CE 分类器 | `src/approach/criterions/ce.py` | `CE.forward` | 7–20 | `head = Linear(64, local_C)`，输入本地标签（已减 `task_offset[t]`），仅用于训练 |
| 蒸馏/LEBT | `src/approach/bicyc_lebt.py` | `distill_bidirectional` / `_distill_bidirectional_raw` / `_distill_routed` | 573 / 616 / 1025 | `z_old=self.old_model(images)`；`D_g=ctl.wrap(distiller,"D")`、`A_g=ctl.wrap(adapter,"A")`；默认 `L_new2old=F.mse_loss(z_old_hat,z_old)` |
| Gaussian 传输与门控 | `src/approach/lebt_controller.py` | `LEBTController.__init__/build/wrap` | 450, 779, 1030 | `self.S=64`，`P_A`(:1030)、`P_D`(:1031) 均 64×64；`_disc` C003 判别基；`wrap()` 把 D/A MLP 路由到旧/新子空间 |
| 原型/协方差 | `src/approach/bicyc.py` | `create_distributions` / `adapt_distributions` | 550 / 596 | `self.means (n,64)`、`self.covs/covs_raw/covs_inverted (n,64,64)`；新类用 `self.model` 两视图池化建立；每任务末尾 `covs_inverted = inv(shrink/norm_cov(covs))` |
| 任务级状态 | `src/approach/bicyc.py` | `train_loop` / `__init__` | 340–369 / 189–208 | `classes_in_tasks`、`task_offset=[0,...]`、`train/val_data_loaders`、`old_model=deepcopy(model)`、`distiller_module`/`adapter_module`、`means/covs`；**全部存在于 Appr 实例内存** |
| 任务结束钩子 | `src/approach/incremental_learning.py`、`bicyc_lebt_apg.py` | `train()` / `post_train_process()` | 53–57 / 420 | `train()` 在 `train_loop()` 后调用 `post_train_process(t, trn_loader)`（当前仅遥测与 APG 支持刷新，无模型落盘） |
| 主读出 | `src/approach/bicyc_lebt.py` | `_evaluate_raw_gate` | 1737–1784 | **最小分数注入点**：`logits=-(dist*gate)`，(B,n_seen)，随后 `argmax`；`t` 仅用于 `offset`/`taw_acc` 切片 |
| 官方读出 | `src/approach/bicyc.py`、`h6_c074_ttfc.py`、`h6_c101_pvq.py` | `Appr.eval` / `two_view_dist` / `pooled_view_dist` | 682 / — / — | L2 归一化特征/原型 + `covs_inverted`；C101 PVQ 两视图池化查询 |
| 配置与冻结身份 | `src/approach/glia61/config.py` | `candidate_h6_config` / `FROZEN_H6_EFF` | 122–386 | 新开关须追加在 `H6InvariantConfig` 末尾以保持位置布局；不得改 `FROZEN_H6_EFF` |
| 运行器身份 | `fsccl74/run_h6_reset.py` | `check_repo` / `source_manifest` / `run_cfg` | 57–74, 294, 408–435 | `check_repo` 要求工作树 `git status --porcelain` 为空；`source_manifest` 哈希 `git ls-files src fsccl74 fsccl61/pipeline` 全部文件；`env.json` 记录 `GLIA_H6_VARIANT` 与 `GLIA_H6_RUN_SEED` |

---

## 3. Sidecar 工程约束评估（仅事实，不提方案）

### 3.1 能否不修改 H6 主干增加独立模块？
- **训练侧**：`main_incremental.py` 只调用 `appr.train/eval`，不继承/包装额外模块；`Appr` 没有插件或 hook 注册表。`post_train_process()` 存在但当前只做遥测。增加 `self.sidecars` 必然要修改 `Appr` 子类或 `Appr.train/eval`（即改动 `src/approach/` 主干文件）。
- **推理侧**：`_evaluate_raw_gate` 的 `logits = -(dist * gate)` 是唯一产出 100 类分数的张量，**没有现成的分数后处理接口**；要把 sidecar 残差并入类别竞争，必须在该函数 `argmax` 之前修改 `logits`，或 monkey-patch `eval`（runner 已有 `patch_eval_official` 的先例，但这是运行器内补丁，不是稳定扩展 API）。
- **结论**：可以在独立 worktree/候选分支中以最小侵入方式实现，但**无法做到「零修改 H6 主干代码」**；最小改动面是 1 个 `Appr` 子类扩展 + `_evaluate_raw_gate` 的一处 `logits` 注入点（或等价 eval hook）。

### 3.2 如何保存每个 Sidecar 参数与类别统计？
- 现有持久化只保存 `acc_taw`/`acc_tag` 矩阵（`logger.log_result`）与 `net.state_dict()`（`main_incremental.py:322`，且 runner 未传 `--save-models`，默认关闭）；**Appr 实例属性不落盘**。
- 每个 Sidecar 的参数、归一化/类别统计必须显式由新代码序列化，且应写入 `GLIA_FSCCL61_RUN_DIR`（`run_dir`，位于 git 仓库之外）而非仓库内——`check_repo` 要求工作树干净。
- 服务器 `source_manifest()` 会把新增的 `src/approach/h6_*sidecar*.py` 纳入清单：`source_manifest_sha256` 对新候选必然改变，这是预期身份变化；但 `identity_pins.json` 的 26 项受保护文件不含 `src/approach/*` 与 `fsccl74/run_h6_reset.py`，因此新增 sidecar 文件本身不触发 pin 漂移（仍需按候选流程刷新/校验 pin 一致性）。

### 3.3 如何确保先前 Sidecar 完全冻结？
- `Appr` 的 `self.model` 在每个任务的 `train_backbone` 中持续更新；`self.old_model = deepcopy(self.model)` 仅保留上一任务边界的快照，并非跨任务冻结。
- `post_train_process(t, trn_loader)` 在每个任务训练后自动调用，可作为「注册并冻结当前 Sidecar」的生命周期锚点；后续任务训练时只需不给旧 Sidecar 参数传 optimizer，且 `eval()` 调用前强制 `requires_grad_(False)` / `.eval()`。
- **共享特征漂移是最大工程风险**：若 Sidecar 消费 H6 `self.model(images)` 的 64 维特征，则任务 `s` 冻结的 Sidecar 在任务 `t>s` 时会面对已被后续任务改写的 `self.model` 特征 → 旧 Sidecar 统计失效。要规避，Sidecar 必须**从原始图像独立提取特征**（不共享可训练 backbone），或引入新的「按任务冻结特征提取器」机制（后者需额外模型状态与显存）。

### 3.4 推理无 task-ID 的合并现状
- H6 现有 `tag_preds = argmax(logits[:, :n_seen])` 已经是**无 task-ID 的 100 类统一竞争**（`eval(t, ...)` 中的 `t` 仅用于 TAw 切片与遥测，不选择模型/头）。
- 因此只要在 `logits` 上按类别索引叠加残差（而非按 `t` 切换专家），即可保持推理无 task-ID；但若 Sidecar 残差需要 `λ_t` 或归一化统计，这些必须作为**按类别/按模块的参数**随 `logits` 索引生效，不能依赖评测入参 `t`。

### 3.5 参数量 / 显存 / 推理计算增长（按实际维度估算）
| 方案形态（仅工程估算，非选型） | 每任务参数 | P3 20 任务总计 | 显存/存储 | 每图额外推理 | 共享特征漂移 |
|---|---:|---:|---:|---|---|
| 独立轻量 CNN（如 3 级 depthwise/小卷积 → 64-d） | ~0.2–0.4M | 4–8M（≈0.4–0.7× ResNet18） | 16–32 MB fp32 + 类别统计 | 20 次小网络前向（合计约 0.2–0.6 GFLOPs，接近或略低于一次 ResNet18 的 ~1.8 GFLOPs） | **无**（独立输入） |
| 共享 `self.model` 64-d 特征的低秩残差（rank r=8） | ~1–2k | <0.04M | <0.2 MB | 可忽略 | **致命**：旧 Sidecar 特征空间漂移 |
| 每任务独立 ResNet18 拷贝 | ~11M | ~220M | ~880 MB | 20×1.8 GFLOPs ≈ 36 GFLOPs/图 | 无，但不可接受 |

参考：H6 自身 `distiller_module`/`adapter_module` 各为 `Linear(64,64m)→GELU→Linear(64m,64)`（`bicyc.py:262`，`multiplier` 默认由 runner 传入），Gaussian 状态 100 类 × (means + covs + covs_raw + covs_inverted) ≈ 4.9 MB，LEBT `P_A/P_D` 各 64×64。

---

## 4. 接入方式对比（改动范围 / 兼容性风险 / 开销）

| 接入点 | 代码改动范围 | 兼容性风险 | 运行开销 | 可实现性 |
|---|---|---|---|---|
| A. `_evaluate_raw_gate` 的 `logits` 注入（`bicyc_lebt.py:1772`） | 1 处分数叠加 + 1 个 Appr 属性/方法 | 中：改变官方 TAg/TAw 分数；需确保 flag-off 逐位等价；需与 `patch_eval_official` 共存 | 每图 × Sidecar 数前向 | ✅ 最小侵入主读出入口 |
| B. `bicyc.Appr.eval` 的 `dist` 注入（`bicyc.py:701–736`） | 同上但作用于官方归一化读出 | 中：仅影响诊断分支/非 LEBT 路径，对当前活跃 H6-AR 主读出**无效** | 同上 | ⚠️ 不是主评分路径 |
| C. `post_train_process` 注册/冻结（`bicyc_lebt_apg.py:420`） | 追加 Sidecar 训练与冻结调用 | 低：默认 hook 已存在；需确保不触碰 `self.model` 优化器 | 训练期每任务一次 | ✅ 生命周期锚点 |
| D. `train_backbone` 内共享特征旁路（`bicyc_apg.py:917`） | 传入 `features` 到 Sidecar | **高**：共享特征漂移毁掉旧 Sidecar；且改变主干训练图 | 低 | ❌ 不建议作为无漂移方案 |
| E. `main_incremental.py` 任务循环外套一层管理器 | 修改顶层训练/评测编排 | 高：改动评测矩阵记录与 task 索引语义，易与现有 runner/证据链不兼容 | 取决于实现 | ⚠️ 侵入过大 |
| F. 仅用环境变量/配置开关，不碰 `src/approach/` | 无法挂载模块或注入分数 | — | — | ❌ 当前代码无法实现 |

---

## 5. 当前代码中「无法实现/不可假设」的清单

1. **不存在插件接口**：无法在不修改 `src/approach/bicyc_lebt.py` / `bicyc_lebt_apg.py` 的前提下挂载 Sidecar 或注入类别分数。
2. **不存在 Appr 状态持久化**：`logger.save_model` 只保存 `net.state_dict()`（且默认关闭），Sidecar 参数/统计必须新写序列化路径到 `run_dir`。
3. **主读出是 raw-feature + Ca gate，不是 L2 归一化读出**：`_evaluate_raw_gate`（`bicyc_lebt.py:1737`）才是 `acc_tag` 来源；仅改 `bicyc.Appr.eval` 或 `h6_c074_ttfc`/`h6_c101_pvq` 不会改变正式结果。
4. **共享 backbone 特征不可跨任务冻结**：`self.model` 每任务持续训练；若 Sidecar 消费它，旧 Sidecar 在长任务链后失效，除非新增独立的图像编码器或按任务冻结的特征提取器（后者需要新模型状态）。
5. **不能把「推理无 task-ID」寄望于 eval 入参 `t`**：`eval(u, tst_loader[u])` 的 `u` 来自外层评测矩阵循环，正式 TAg 只用 `argmax(logits)`；融合残差必须按类别索引生效，不可按 `u` 切换模块。
6. **不能在工作树内写运行时文件**：`run_h6_reset.py:check_repo` 拒绝 dirty tree；Sidecar 持久化必须写到 `GLIA_FSCCL61_RUN_DIR`。
7. **身份/可复现性边界**：新候选源码改动会改变 `source_manifest_sha256`（预期）；`FROZEN_H6_EFF` 与 `identity_pins.json` 26 项受保护文件不得被破坏，新增配置位须追加在 `H6InvariantConfig` 末尾。

---

## 6. 对核心问题的工程回答

> **能否在不破坏 H6 稳定路径的前提下，增加一条训练时独立、任务结束后冻结、推理时无 task-ID 的新类塑性路径？最小侵入接入点在哪里？**

**可以，但「不破坏稳定路径」指的是不改动 H6 的梯度/参数/高斯记忆语义，而不是零代码改动。** 最小侵入接入点为三处，全部位于现有生命周期钩子上：

1. **训练与冻结**：`incremental_learning.py:53–57` 已保证每任务 `train_loop → post_train_process`；在 `bicyc_lebt_apg.Appr.post_train_process`（:420）中用当前任务数据训练并注册一个**从原始图像独立提特征**的 Sidecar，随后 `.eval()` + `requires_grad_(False)`，并将参数/统计写入 `run_dir`，不进入 `self.model` 优化器。
2. **分数合并**：在 `bicyc_lebt.Appr._evaluate_raw_gate`（:1737）计算 `logits = -(dist*gate)` 之后、`tag_preds = argmax(logits)` 之前，按类别索引把所有已注册 Sidecar 的残差分数加到 `logits`；flag-off 时代码路径逐位不变，推理不依赖 task-ID。
3. **配置与身份**：在 `H6InvariantConfig` 末尾追加独立默认-off 开关与 `GLIA_H6_VARIANT` 新身份，保持 `FROZEN_H6_EFF` 与现有 26 项 pin 不变，提交干净工作树后由 `source_manifest` 生成新候选身份。

**最大未解除的工程风险**（需 Brain 在数学/架构设计中明确处理）：独立 Sidecar 对旧类的分数抢占（跨模块校准）、多 Sidecar 推理计算随任务数线性增长，以及 `patch_eval_official`/`_official_history` 诊断路径与新融合分数的语义一致性。Executor 不在此选择架构或融合公式。

---

## 7. 审计产出与状态
- 本报告：`_h6ps_audit/H6_PS_ARCHITECTURE_READINESS_AUDIT.md`
- C142 只读归档：`_h6ps_audit/C142_archive/`
- 全程无 GPU 使用、无生产代码修改、无候选提交、无晋级裁决；Controller 保持 RUNNING，未受干扰。
