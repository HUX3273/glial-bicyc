# H6-PS v1 — 正式评测路径接入审计（30ep 活跃路径诊断的前置阻断）

**结论先行**：在 `fsccl74/run_h6_reset.py` 的正式 runner 下，**任何预算（10ep/30ep/200ep）、任何协议（P0/P3）、任何 `lebt_active` 状态下，官方 `acc_tag` 评测都不会调用 `_evaluate_raw_gate`**。H6-PS v1 将残差融合接入 `_evaluate_raw_gate`，因此该融合算子在正式评测中**结构性不可达**。按 Brain「如果 30ep 仍然没有进入正式融合路径，立即停止，不再增加预算」的硬规则，**本轮不启动 30ep 诊断**，将这一架构接入失败证据直接回报 Brain 裁决。

---

## 1. 精确代码证据（v1 `7abd37fb` / 诊断分支 `e860b084`，同一 runner）

1. `fsccl74/run_h6_reset.py:81–102` `patch_eval_official()` 对 `approach.bicyc_lebt.Appr.eval` 做**无条件 monkey-patch**；调用点在 `:456`，位于 `import main_incremental; main_incremental.main(argv)` 之前。
   ```python
   def official_eval(self, t, val_loader):
       if getattr(self, "lebt_active", False):
           ...
           out = super(lebt_mod.Appr, self).eval(t, val_loader)  # 跳过 bicyc_lebt.Appr.eval
           ...
           return out
       return original(self, t, val_loader)                       # bicyc_lebt.Appr.eval
   lebt_mod.Appr.eval = official_eval
   ```
2. `MRO`（`approach.bicyc_lebt_apg.Appr`）：
   `bicyc_lebt_apg.Appr → bicyc_lebt.Appr → bicyc_apg.Appr → bicyc.Appr → Inc_Learning_Appr`。
   `bicyc_lebt_apg.Appr.eval`（`:335`）无条件 `out = super().eval(...)`。
3. 两条分支最终都落到官方 L2 归一化 Bayes 读出 `bicyc.Appr.eval`（`:682`）：
   - `lebt_active=True`：`super(lebt_mod.Appr, self).eval` 直接越过 `bicyc_lebt.Appr.eval`，进入 `bicyc_apg.Appr`（未覆盖 eval）→ `bicyc.Appr.eval`。
   - `lebt_active=False`：`original = bicyc_lebt.Appr.eval`；其 `:881` 的 `if not self.lebt_active or self.lebt_scope == "train": return super().eval(...)` 同样进入 `bicyc.Appr.eval`。
4. `_evaluate_raw_gate`（`bicyc_lebt.py:1737`）唯一的常规调用点是 `bicyc_lebt.Appr.eval:892`，而该行被上述 monkey-patch 在 `lebt_active=True` 时绕过、在 `lebt_active=False` 时因 `:881` 早退而不可达。因此 **`_evaluate_raw_gate` 在正式 runner 中为死路径**。

## 2. 实证复核（ACT_PROBE）

在独立副本 `repo_act_probe` 对 `bicyc_lebt.Appr.eval` 入口插入只读打印，运行 1ep P3 seed0（`GLIA_VAR=lebt`、`GLIA_LEBT_START_TASK=5`、`GLIA_LEBT_ONSET=fixed`、`GLIA_LEBT_SCOPE=full`，与 v1/30ep 完全一致）：

- 共 30 条入口打印，仅覆盖 `t=0..4`（每个 eval 2 次 train/test），全部 `lebt_active=False`、`glial_mode=off`。
- `t>=5` 的 eval 调用**零条入口打印**，而 `official_eval` 的 `self._lebt.snapshot("eval_before")` 未报错，证明 `lebt_active=True` 且 `_lebt` 已构建，但走的是 `super(lebt_mod.Appr, self).eval` 官方路径。
- 与严格诊断复跑 `eval_call_*.pt = 0`（P0/P3 均为 0）完全吻合。
- 备注：该探针因 `--repo` 与探针目录不一致，在训练与评测打印 `Done!` 之后的汇总阶段报 `ModuleNotFoundError: official_metrics`（`probe_rc=1`）；这不影响上述 eval 路径证据（入口打印、无异常 eval、`eval_call` 为 0），且正式严格复跑使用一致 repo 路径、两协议均 `rc=0`。

## 3. 对前一份取证报告的更正

`_h6ps_audit/H6_PS_GATE_FORENSICS_FULL.md` §2 中把 `glial_mode=off` 解释为「LEBT 未激活 / 10ep 未达到 onset energy」是**不准确的**：
- `glial_mode` 来自 `lebt_controller.glia_diag(t)` 的 `g.mode`，仅反映 `GLIA_GLIAL` 掩码调制开关（`glial_mask.build_from_env` 默认 `off`），**不是** `lebt_active` 指标。
- `lebt_active` 在 `t>=5` 实际为 True，但 runner 的 `patch_eval_official()` 强制官方 L2 评测，使 `_evaluate_raw_gate` 不可达。
- **结论不变且更强**：v1 Stage1 测到的是 H6 官方 L2 稳定路径，Sidecar 融合从未注入；只是根因从「onset 未达」修正为「runner 评测路径接入错误」。证据 A（Gaussian 几何）与严格等价性证明不受影响。

## 4. 对 30ep 活跃路径诊断的裁决

- Brain 已授权 30ep P0/P3 seed0、原样 v1、不改 onset/门控/融合位置；并明确「若 30ep 仍未进入正式融合路径，立即停止、不增加预算」。
- 由第 1 节代码事实可知，30ep 原样 v1 **必然**再次产生 `eval_call_*.pt = 0` 与零残差注入；启动它只会耗费约 1–2 小时 GPU 且信息增量为零。
- 因此**按停止规则不启动 30ep**，并请求 Brain 在以下两条路线中裁决：
  1. **架构修正（推荐）**：将 H6-PS 残差注入真正的官方评测读出（`bicyc.Appr.eval` 的 L2 归一化 Bayes logits，或 runner `official_eval` 的返回前），并明确这属于 v2 接入改动，需重新定义融合尺度/校准与严格等价性基线；
  2. **换评测 harness**：若 `_evaluate_raw_gate` + Ca gate 才是目标融合路径，则需 Brain 明确授权一个不调用 `patch_eval_official()` 的诊断 harness，且该 harness 与正式 `acc_tag` 口径不同，不能作为晋级证据。

## 5. 当前状态与交付
- 无新候选、无 v2、无门控/阈值/onset 修改；Controller PID 8720 仍 `RUNNING_200EP`（≤4 卡政策不变），GPU6/7 空闲，`/data` 266G 可用。
- 本审计：`_h6ps_audit/H6_PS_EVAL_PATH_AUDIT.md`；实证日志：`/data/hxz/fsccl74_h6_autoresearch/runs/ACT_PROBE_probe.log`。
