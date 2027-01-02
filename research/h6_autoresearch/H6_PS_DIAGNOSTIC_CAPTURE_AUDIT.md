# H6-PS v1 Diagnostic Capture — Code-Level Path Audit（只读前置审计）

**前置条件 1（Controller/GPU 实时状态）**：`UTC 2027-01-02 07:01:35Z`，Controller `RUNNING / RUNNING_10EP`（PID 8720，心跳 `07:01:34Z`），C143 lane，`EXP-C144-10ep-1-4519e338 PROCESS_STARTED`，服务器 GPU3 正运行 C144 10ep P3（`remote_runner` PID 56468 / `run_h6_reset` PID 56498）。**按 Brain 前置条件，未启动任何 GPU 诊断任务，未抢占资源。**

**前置条件 2（代码级采集路径审计）**：以 `executor/h6-ps-v1` @ `7abd37fb5190d37f94e7a46c973bf97327767dd1` 为基准逐项核验，结论如下。

---

## A. H6 Gaussian 几何快照（证据 A）

### A0. 现有零改动通道（已存在，可直接env启用）
- `src/approach/bicyc_lebt.py:1014` `GLIA_DUMP_STATE_DIR`：在 `post_train_process` 尾部写出 `task{t}_state.npz`（`means`, `covs`, `covs_raw`, `task_offset`），见 v1 实现同位置。
- `src/approach/bicyc_lebt.py:1025` `GLIA_SAVE_MODEL_DIR`：保存 `task{t}_model.pth`（`self.model.state_dict()`）。
- 两者直接从进程环境读取，`fsccl74/run_h6_reset.py` 无需修改，文件写到运行目录外。可覆盖 Brain 要求的 `means/covs/covs_raw` 与后续重建 H6 特征空间；**但不含** `covs_inverted`、`class_ca_states`、正则化前后特征值/有效秩/条件数、逐类 null/owned 分布。

### A1. 需新增的只读诊断保存逻辑（默认关闭）
| 需求 | 最小接入点（精确位置） | 只读实现与不变量 |
|---|---|---|
| `covs_inverted`、`class_ca_states`、协方差特征值/有效秩/条件数 | `src/approach/bicyc_lebt_apg.py` `Appr.post_train_process`（:420，在 `super()` 与 `_h6ps_train_task_sidecar` 之后） | `self.covs.detach().cpu().clone()`、`self.covs_inverted`、`self.class_ca_states`；特征值用 `torch.linalg.eigvalsh` 只读计算，不写回任何属性；输出 `h6ps_diag/gaussian_task_{t:04d}.pt` |
| 每个生成类别对 null 尾部贡献 `U_{t,j}`、owned `G_{t,c}`、逐类 q90/q95/q99、生成类与最近 Gaussian 是否一致 | `src/approach/h6_plasticity_sidecar.py` `SidecarBank.recalibrate`（:313–360）或等价诊断孪生函数 | 使用与 :329 **完全相同**的本地种子公式 `self.run_seed ^ (len(self.sidecars)*1000003) ^ (min(owned)+1)*9176`、`:65 _safe_sample_gaussian`（float32 CPU、对称化 + 1e-6 jitter、确定性 `torch.Generator`）、`N_DRAWS_PER_CLASS=128`、`:56 h6_raw_logits_for_z` 与 `ca_factor`；用**独立的同种子生成器**采集，避免扰动任何现有采样流；导出逐生成类数组 `u_null_by_class[j]` 与 `u_owned_by_class[c]` 及贡献统计 |
| 校验与原 v1 一致性 | 同一诊断保存点 | 将重算的 α/γ/A 与 `gate_state` 原值逐位比较；若不一致立即标记「非严格复现」，不得用作反事实依据 |

---

## B. 真实图像逐样本融合证据（证据 B）

| 需求 | 最小接入点 | 只读实现与不变量 |
|---|---|---|
| H6 原始 raw-gate logits、`dist`、`gate`、融合后 logits、真实标签、预测、任务归属 | `src/approach/bicyc_lebt.py` `_evaluate_raw_gate`（:1737–1784），在 `_bank.residual` 之后、两个 `argmax` 之前及之后 | 引用已有张量 `.detach().cpu().clone()`；`t` 与 `target` 仅作**诊断标注**（推理路径仍不按 task-ID 路由）；不调用任何 RNG，不修改 `logits`/`tag_acc`/`taw_acc`/返回元组 |
| 每个 Sidecar 的逐类 margin、校准后 residual `r_tc`、Gaussian gate 输入 `u_t` 与最终 `g_t` | `src/approach/h6_plasticity_sidecar.py` `SidecarBank.residual`（:362–403） | 增加默认关闭的诊断采集分支（例如仅当 `self.diag_dir` 非空时写张量）；默认路径与 v1 逐位一致；`TaskSidecar.residual`（:241）与 `SidecarBank.residual` 内的所有计算本身保持原样，诊断只做拷贝 |
| 区分 train/test eval 调用 | 不修改 `Appr.eval` 调度：按 `main_incremental.py:285–310` 的确定性调用顺序，给 `_evaluate_raw_gate` 的每次调用分配纯 Python 自增 `call_idx` | 写 `h6ps_diag/eval_call_{idx:04d}.pt` + 索引 JSON；离线脚本按 `for t: (t+1) train evals, (t+1) test evals` 复原 split，无需改 MRO 或 eval 返回语义 |

---

## C. 不改变模型/RNG/训练/原始输出的核查清单
1. **模型与优化器**：诊断代码不触碰 `self.model`、`distiller`、`adapter`、`SidecarBank` 参数与 BN buffers，不构造新的 optimizer，不执行 `backward`/`step`。
2. **随机数流**：全部合成采样沿用 `SidecarBank.recalibrate` 的本地 `torch.Generator`；诊断采集使用独立同种子生成器，不调用 `torch.manual_seed`/全局 RNG，不改变 `torch.randn` 全局状态。
3. **计算与输出**：诊断张量均为已有值的 `.detach().cpu().clone()`；不增加/删减任何作用于 `logits`、`dist`、`gate`、`delta` 的浮点运算；默认关闭时诊断分支完全不执行。
4. **落盘与身份**：所有诊断文件写到 `GLIA_FSCCL61_RUN_DIR/h6ps_diag/`（以及既有 `GLIA_DUMP_STATE_DIR`/`GLIA_SAVE_MODEL_DIR`），位于 git 仓库之外，满足 `run_h6_reset.py:check_repo`（:57）clean-tree 要求；`FROZEN_H6_EFF`、26 项 identity pins、`lambda_bi=2.95` 均不变。
5. **严格复现边界（必须声明）**：为加入诊断代码而提交的新分支会改变 `source_manifest_sha256`（与 v1 `aa813831…` 不同），因此**诊断复跑不是 v1 的代码身份严格复现**。必须在诊断运行中逐位比对 `acc_tag` 矩阵与 `h6_ps/manifest.json` 的 α/γ/A；若出现任何差异，报告「非严格复现」并停止用于反事实。若比对一致，则可作为「数值等价的严格诊断复跑」，但分支/commit hash 差异仍须在报告中明示。
6. **可观测副作用**：仅增加 CPU 拷贝与磁盘 I/O（估计 P3 逐样本诊断 40–80 MB、耗时增量数分钟），可能轻微改变 wall-clock，但不改变任何训练/评测数值结果。

---

## D. 执行判定与停止条件
- **当前不启动 GPU**：Controller 正在 `RUNNING_10EP` 执行 C144（GPU3 占用且可能继续 claim）；等待 C143/C144 完成、Controller 进入空闲或获得 Brain 明确资源释放后再调度 P0/P3 seed0 10ep 诊断复跑。
- **实现前置**：在独立分支 `executor/h6-ps-diag`（从 v1 `7abd37fb` 建立，不修改 v1 归档）实现默认关闭的诊断采集，先用 CPU 单测证明「诊断开/关时 `_evaluate_raw_gate` 与 `SidecarBank.recalibrate` 输出逐位一致」，再提交干净工作树。
- **若上述第 1–5 条任一无法满足**（例如无法保证 RNG/输出不变或诊断文件落入仓库），必须立即停止并回报影响，不得把诊断复跑伪装成 v1 严格复现。
- 本轮不创建 v2 候选、不调整任何门控阈值、不进入 30ep。

**审计结论**：在现有代码结构上，**可以在不改变模型计算、RNG 流、训练过程与原始输出的前提下**以默认关闭的只读诊断分支补齐证据 A/B；现有 `GLIA_DUMP_STATE_DIR` / `GLIA_SAVE_MODEL_DIR` 已覆盖部分 A 而零代码改动，其余需最小诊断-only 增补。GPU 采集当前受 Controller C144 占用阻塞，待放行。
